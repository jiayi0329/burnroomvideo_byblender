"""Point import adapter regression, no network, real import or Blender."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch
from tests.backend import test_model_assets as fixtures
from tests.backend.test_model_spatial_review import scan
from backend.services.model_point_adapter import adapt
from backend.services.model_assets import AssetError
from render_engine.jobs import operation_logging as logging


def legacy():return {'device':22,'id':'original-record-A','pose':{'translation':{'x':.2,'y':.2,'z':5},'rotation':{'w':1,'x':0,'y':0,'z':0}}}


class Adapter(unittest.TestCase):
    def test_old_id_coordinates_and_pose_are_preserved_without_mutation(self):
        raw=[legacy()];before=deepcopy(raw);result=adapt(raw)
        self.assertEqual(result['source_schema'],'scanner_pose_device_v1')
        self.assertEqual(result['points'][0]['id'],'22');self.assertEqual(result['points'][0]['source_id'],'original-record-A')
        self.assertEqual(result['points'][0]['position'],[.2,.2,5]);self.assertEqual(result['points'][0]['source_pose'],raw[0]['pose'])
        self.assertEqual(result['points'][0]['source_device'],22);self.assertEqual(raw,before)
        result['points'][0]['source_pose']['translation']['x']=100
        self.assertEqual(raw,before)

    def test_canonical_compatibility_keeps_identifier_type_in_source(self):
        result=adapt({'points':[{'id':7,'position':[1,2,3]}]})
        self.assertEqual(result['points'][0],{'id':'7','position':[1,2,3],'source_id':7})
        self.assertFalse(result['coordinates_transformed']);self.assertFalse(result['source_file_modified'])

    def test_ambiguous_mixed_and_duplicate_rows_are_rejected(self):
        cases=[[{**legacy(),'position':[.2,.2,5]}],[legacy(),{'id':'x','position':[1,2,3]}],[legacy(),legacy()],
               [{**legacy(),'x':9,'y':.2,'z':5}]]
        for raw in cases:
            with self.subTest(raw=raw),self.assertRaises(AssetError):adapt(raw)

    def test_bad_numbers_identifiers_and_rotation_are_rejected(self):
        cases=[{**legacy(),'device':True},{**legacy(),'device':'not-device'},
               {'device':1,'pose':{'translation':{'x':True,'y':0,'z':0}}},
               {'device':1,'pose':{'translation':{'x':float('nan'),'y':0,'z':0}}},
               {'device':1,'pose':{'translation':{'x':0,'y':0,'z':0},'rotation':{'w':0,'x':0,'y':0,'z':0}}}]
        for row in cases:
            with self.subTest(),self.assertRaises(AssetError):adapt([row])


class AdapterApi(unittest.TestCase):
    reserve=fixtures.ModelAssets.reserve;upload=fixtures.ModelAssets.upload
    def setUp(self):fixtures.ModelAssets.setUp(self)

    def test_legacy_upload_read_view_logs_and_original_bytes_stay_intact(self):
        from backend.services.model_assets import directory
        from hashlib import sha256
        data=scan([legacy()]);asset,response=self.upload(data,'scan_zip');self.assertEqual(response.status_code,200)
        path=directory(asset)/'files/points.json';before=path.read_bytes();events=[]
        bad_asset,response=self.upload(scan([{**legacy(),'position':[.2,.2,5]}]),'scan_zip',key='adapter-ambiguous-upload-key')
        self.assertEqual(response.status_code,200)
        def capture(event,**fields):events.append({**logging.current_context(),**fields,'event':event})
        with patch.object(logging,'emit',side_effect=capture):
            good=self.client.get(f'/api/model-assets/{asset}/spatial-points')
            bad=self.client.get(f'/api/model-assets/{bad_asset}/spatial-points')
        self.assertEqual(good.status_code,200,good.text);self.assertEqual(bad.status_code,422,bad.text)
        result=good.json();self.assertEqual(result['points_sha256'],sha256(before).hexdigest())
        self.assertEqual(result['points'][0]['source_pose'],legacy()['pose']);self.assertEqual(path.read_bytes(),before)
        terminal=[e for e in events if e.get('stage')=='read_uploaded_points' and e['event'] in ('success','failure')]
        self.assertEqual([e['event'] for e in terminal],['success','failure'])
        for event in terminal:
            self.assertTrue(event['trace_id']);self.assertTrue(event['request_id']);self.assertGreaterEqual(event['duration_ms'],0)
            self.assertNotIn('pose',event);self.assertNotIn('points',event)
