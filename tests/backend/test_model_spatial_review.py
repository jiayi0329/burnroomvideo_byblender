"""Local synthetic ASGI/file tests; no Blender, database or live service."""
import io
import json
import os
import unittest
import zipfile
from unittest.mock import patch

from tests.backend import test_model_assets as fixtures
from backend.services import model_spatial, model_spatial_review, model_assets
from render_engine.jobs import operation_logging as logging


def scan(rows, obj=None):
    output = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(fixtures.bundle())) as source, zipfile.ZipFile(output, 'w') as target:
        for name in source.namelist():
            data = source.read(name)
            if name == 'points.json': data = json.dumps({'points': rows}).encode()
            if name == 'mesh.obj' and obj is not None: data = obj.encode()
            target.writestr(name, data)
    return output.getvalue()


class SpatialReview(unittest.TestCase):
    reserve = fixtures.ModelAssets.reserve
    upload = fixtures.ModelAssets.upload

    def setUp(self):
        fixtures.ModelAssets.setUp(self)
        flag = patch.dict(os.environ, {'MODEL_SPATIAL_PROCESS_ENABLED': '1'})
        flag.start(); self.addCleanup(flag.stop)

    def prepared(self, rows=None):
        rows = rows or [{'id': 'camera-A', 'position': [.2, .2, 5]},
                        {'id': 'door-B', 'position': [-.1, .3, 1]},
                        {'id': 'outside-C', 'position': [3, 3, 1]}]
        asset, response = self.upload(scan(rows), 'scan_zip')
        self.assertEqual(response.status_code, 200, response.text)
        result = self.client.post(f'/api/model-assets/{asset}/spatial-versions', headers={'Idempotency-Key': 'review-parent-original-key'},
            json={'polygon': [[-.1,-.1],[1.1,-.1],[1.1,1.1],[-.1,1.1]], 'coordinate_basis': 'raw_obj_xy', 'units': 'metres', 'confirmed': True})
        self.assertEqual(result.status_code, 201, result.text)
        return asset, result.json()['version']

    def payload(self):
        return {'confirmed': True, 'height_basis': 'engineering_assumption', 'floor_z_m': 0,
                'roof_z_m': 2, 'boundary_tolerance_m': .02, 'ignition_point_id': 'camera-A'}

    def test_actual_surface_projection_membership_and_immutable_replay(self):
        asset, version = self.prepared()
        url = f'/api/model-assets/{asset}/spatial-versions/{version}/reviews'
        headers = {'Idempotency-Key': 'review-save-original-key'}
        parent = model_spatial.version_path(asset, version)/'report.json'
        before = parent.read_bytes()
        result = self.client.post(url, json=self.payload(), headers=headers)
        self.assertEqual(result.status_code, 201, result.text)
        data = result.json()
        self.assertEqual(data['counts'], {'interior': 1, 'boundary': 1, 'outside': 1})
        self.assertEqual(data['ignition']['root_position'], [.2,.2,.03])
        self.assertEqual(data['ignition']['source_position'][2], 5)
        self.assertFalse(data['points'][0]['within_configured_height'])
        self.assertFalse(data['height_is_measured']); self.assertFalse(data['render_enabled'])
        self.assertFalse(data['spatial_approved']); self.assertTrue(data['trace_id']); self.assertTrue(data['request_id'])
        self.assertEqual(self.client.post(url, json=self.payload(), headers=headers).json()['review_id'], data['review_id'])
        self.assertEqual(self.client.post(url, json={**self.payload(), 'roof_z_m':3}, headers=headers).status_code, 409)
        self.assertEqual(len(self.client.get(url).json()['reviews']), 1)
        self.assertEqual(self.client.get(url+'/'+data['review_id']).status_code, 200)
        self.assertEqual(parent.read_bytes(), before)
        self.assertEqual(model_assets.read(asset)['status'], 'awaiting_spatial_configuration')
        path = parent.parent/'reviews'/data['review_id']/'report.json'
        path.write_text('{}', encoding='utf-8')
        self.assertEqual(self.client.get(url+'/'+data['review_id']).status_code, 409)

    def test_invalid_context_and_gate_reject_without_saved_review(self):
        asset, version = self.prepared()
        url = f'/api/model-assets/{asset}/spatial-versions/{version}/reviews'
        for change in ({'confirmed':False}, {'roof_z_m':0}, {'floor_z_m':1},
                       {'floor_z_m':True}, {'boundary_tolerance_m':0}, {'height_basis':'measured'},
                       {'ignition_point_id':'door-B'}, {'ignition_point_id':'outside-C'}, {'ignition_point_id':'22'}):
            with self.subTest(change=change):
                response=self.client.post(url, json={**self.payload(), **change}, headers={'Idempotency-Key':'review-invalid-original-key'})
                self.assertEqual(response.status_code, 422, response.text)
        with patch.dict(os.environ, {'MODEL_SPATIAL_PROCESS_ENABLED':'0'}):
            self.assertEqual(self.client.post(url, json=self.payload(), headers={'Idempotency-Key':'review-disabled-key'}).status_code,403)
            self.assertEqual(self.client.get(f'/api/model-assets/{asset}/spatial-points').status_code,200)
        self.assertEqual(self.client.get(url).json(), {'reviews':[]})

    def test_unsupported_and_duplicate_point_schema_are_explicit(self):
        for rows in ([{'id':'x','xyz':[0,0,0]}], [{'id':'x','position':[0,0,0]}, {'id':'x','position':[1,1,1]}]):
            with self.subTest(rows=rows):
                asset, response = self.upload(scan(rows), 'scan_zip', key='schema-test-'+str(len(rows))*20)
                self.assertEqual(response.status_code,200,response.text)
                self.assertEqual(self.client.get(f'/api/model-assets/{asset}/spatial-points').status_code,422)

    def test_glb_does_not_enter_spatial_context(self):
        asset, _ = self.upload(fixtures.glb())
        self.assertEqual(self.client.get(f'/api/model-assets/{asset}/spatial-points').status_code,409)

    def test_no_surface_under_interior_point_rejected(self):
        asset, version = self.prepared([{'id':'camera-A','position':[.9,.9,5]}])
        response = self.client.post(f'/api/model-assets/{asset}/spatial-versions/{version}/reviews', json=self.payload(), headers={'Idempotency-Key':'no-surface-review-key'})
        self.assertEqual(response.status_code,422,response.text)
        self.assertEqual(response.json()['detail']['code'],'ignition_low_surface_not_found')

    def test_multiple_height_surfaces_are_not_silently_chosen(self):
        mesh = {'vertices': [(0,0,0),(1,0,0),(0,1,0),(0,0,.1),(1,0,.1),(0,1,.1)],
                'faces':[{'corners':[(0,0),(1,0),(2,0)]}, {'corners':[(3,0),(4,0),(5,0)]}]}
        with self.assertRaises(model_assets.AssetError) as caught:
            model_spatial_review.surface_projection(mesh, [.2,.2], 0)
        self.assertEqual(caught.exception.code,'ignition_low_surface_ambiguous')

    def test_context_logs_have_real_ids_and_no_point_body(self):
        asset, version = self.prepared()
        events=[]
        def capture(event, **fields): events.append({**logging.current_context(), **fields, 'event':event})
        url=f'/api/model-assets/{asset}/spatial-versions/{version}/reviews'
        with patch.object(logging,'emit',side_effect=capture):
            self.client.post(url,json=self.payload(),headers={'Idempotency-Key':'review-logging-success'})
            self.client.post(url,json={**self.payload(),'ignition_point_id':'door-B'},headers={'Idempotency-Key':'review-logging-failure'})
        terminal=[e for e in events if e.get('stage')=='save_context_review' and e['event'] in ('success','failure')]
        self.assertEqual([e['event'] for e in terminal],['success','failure'])
        for event in terminal:
            self.assertTrue(event['trace_id']); self.assertTrue(event['request_id']); self.assertGreaterEqual(event['duration_ms'],0)
            self.assertNotIn('points',event); self.assertNotIn('configuration',event); self.assertNotIn('idempotency_key',event)
