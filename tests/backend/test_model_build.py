"""Synthetic ASGI/process contract tests. Never invokes Blender or live resources."""
import io
import json
import os
import sys
import unittest
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch

from tests.backend import test_model_assets as fixtures
from backend.services import model_build as builds, model_build_runtime as runtime, model_assets
from render_engine.jobs.room_animation_job import write_json
from render_engine.jobs import operation_logging as logging


class ModelBuild(unittest.TestCase):
    reserve = fixtures.ModelAssets.reserve
    upload = fixtures.ModelAssets.upload

    def setUp(self):
        fixtures.ModelAssets.setUp(self)
        for replacement in (patch.dict(os.environ, {'MODEL_SPATIAL_PROCESS_ENABLED':'1', 'MODEL_SCENE_BUILD_ENABLED':'1'}),
                            patch.object(builds, 'worker_available', return_value=True)):
            replacement.start(); self.addCleanup(replacement.stop)
        asset, response = self.upload(fixtures.bundle(), 'scan_zip')
        self.assertEqual(response.status_code, 200)
        self.asset = asset
        parent = f'/api/model-assets/{asset}/spatial-versions'
        version = self.client.post(parent, json={'coordinate_basis':'raw_obj_xy', 'units':'metres', 'confirmed':True,
            'polygon':[[-.1,-.1],[1.1,-.1],[1.1,1.1],[-.1,1.1]]}, headers={'Idempotency-Key':'build-parent-source-key'}).json()['version']
        review = self.client.post(parent+'/'+version+'/reviews', json={'confirmed':True, 'height_basis':'engineering_assumption',
            'floor_z_m':0, 'roof_z_m':2, 'boundary_tolerance_m':.02, 'ignition_point_id':'new-point'}, headers={'Idempotency-Key':'build-parent-review-key'}).json()['review_id']
        self.payload = {'version':version, 'review_id':review, 'confirmed':True}
        self.url = f'/api/model-assets/{asset}/scene-builds'
        self.headers = {'Idempotency-Key':'cpu-build-original-key'}

    def reserved(self):
        with patch.object(builds, 'dispatch') as dispatch:
            response = self.client.post(self.url, json=self.payload, headers=self.headers)
            self.assertEqual(response.status_code, 202, response.text)
            dispatch.assert_called_once()
        return response.json()['job_id']

    def test_static_mode_has_no_spatial_preconditions_or_invented_parameters(self):
        asset,response=self.upload(fixtures.bundle(),'scan_zip',key='static-source-independent-upload')
        self.assertEqual(response.status_code,200)
        url=f'/api/model-assets/{asset}/scene-builds'
        body={'mode':'static_scan','units':'metres','units_confirmed':True,'confirmed':True}
        with patch.object(builds,'dispatch') as dispatch:
            response=self.client.post(url,json=body,headers=self.headers)
            self.assertEqual(response.status_code,202,response.text);dispatch.assert_called_once()
            self.assertEqual(self.client.post(url,json=body,headers=self.headers).json()['job_id'],response.json()['job_id'])
        job=builds.directory(asset,response.json()['job_id']);spec=builds.snapshot(job)
        source,context=builds.verify_inputs(asset,spec)
        request=runtime.copy_inputs(job,source,context,asset)
        self.assertIsNone(request['review']);self.assertIsNone(request['polygon'])
        self.assertEqual(request['mode'],'static_scan');self.assertEqual(request['triangle_count'],1)
        self.assertIsNone(spec['parent_report_sha256']);self.assertIsNone(spec['review_sha256'])
        self.assertTrue((job/'input/points.json').is_file())
        self.assertFalse((model_assets.directory(asset)/'spatial_versions').exists())
        (model_assets.directory(asset)/'files/mesh.obj').write_text('changed')
        with self.assertRaises(model_assets.AssetError):builds.verify_inputs(asset,spec)

    def test_static_mode_rejects_fire_parameters_and_unconfirmed_units(self):
        body={'mode':'static_scan','units':'metres','units_confirmed':True,'confirmed':True}
        for change in ({'units_confirmed':False},{'confirmed':False},{'units':'unknown'},{'roof_z_m':1.85},{'ignition_point_id':'22'},{'version':self.payload['version']}):
            with self.subTest(change=change),patch.object(builds,'dispatch') as dispatch:
                result=self.client.post(self.url,json={**body,**change},headers=self.headers)
                self.assertEqual(result.status_code,422,result.text);dispatch.assert_not_called()

    def test_async_idempotency_active_conflict_and_closed_gate_reuse(self):
        with patch.object(builds,'dispatch') as dispatch:
            first = self.client.post(self.url,json=self.payload,headers=self.headers)
            self.assertEqual(first.status_code,202,first.text)
            data=first.json(); self.assertEqual(data['state'],'created'); self.assertFalse(data['render_enabled'])
            self.assertTrue(data['trace_id']); self.assertTrue(data['request_id'])
            self.assertEqual(self.client.post(self.url,json=self.payload,headers=self.headers).json()['job_id'],data['job_id'])
            self.assertEqual(self.client.post(self.url,json={**self.payload,'review_id':'review-'+'a'*32},headers=self.headers).status_code,409)
            self.assertEqual(self.client.post(self.url,json=self.payload,headers={'Idempotency-Key':'different-cpu-build-key'}).status_code,409)
            with patch.dict(os.environ,{'MODEL_SCENE_BUILD_ENABLED':'0'}):
                self.assertTrue(self.client.post(self.url,json=self.payload,headers=self.headers).json()['reused'])
            dispatch.assert_called_once()
        self.assertEqual(self.client.get(self.url+'/'+data['job_id']+'/report').status_code,409)
        self.assertEqual(len(self.client.get(self.url).json()['jobs']),1)
        self.assertEqual(self.client.request('DELETE',f'/api/model-assets/{self.asset}',json={'confirm_delete':True}).status_code,409)
        self.assertEqual(model_assets.read(self.asset)['status'],'awaiting_spatial_configuration')

    def test_closed_gate_invalid_confirmation_and_missing_review_do_not_launch(self):
        with patch.object(builds,'dispatch') as dispatch:
            for bad in ({'confirmed':False},{'confirmed':1},{'render_frames':432},{'version':'Room8'}):
                self.assertEqual(self.client.post(self.url,json={**self.payload,**bad},headers=self.headers).status_code,422)
            with patch.dict(os.environ,{'MODEL_SCENE_BUILD_ENABLED':'0'}):
                self.assertEqual(self.client.post(self.url,json=self.payload,headers=self.headers).status_code,403)
            self.assertEqual(self.client.post(self.url,json={**self.payload,'review_id':'review-'+'f'*32},headers=self.headers).status_code,404)
            dispatch.assert_not_called()
        self.assertEqual(self.client.get(self.url).json()['jobs'],[])

    def test_failed_launch_is_queryable_and_never_automatically_retried(self):
        with patch.object(builds,'dispatch',side_effect=OSError('synthetic')) as dispatch:
            self.assertEqual(self.client.post(self.url,json=self.payload,headers=self.headers).status_code,503)
            again=self.client.post(self.url,json=self.payload,headers=self.headers)
            self.assertEqual(again.status_code,202,again.text)
            self.assertEqual(again.json()['state'],'failed'); self.assertTrue(again.json()['reused'])
            dispatch.assert_called_once()

    def test_snapshot_and_code_guards_are_not_bypassed(self):
        job_id=self.reserved(); job=builds.directory(self.asset,job_id)
        spec=builds.snapshot(job); changed={**spec['code_sha256']}; changed[next(iter(changed))]='0'*64
        with self.assertRaises(model_assets.AssetError): builds.verify_code({**spec,'code_sha256':changed})
        write_json(job/'configuration.json',{**spec,'asset_id':'asset-'+'a'*32})
        self.assertEqual(self.client.get(self.url+'/'+job_id).status_code,409)

    def test_resource_conflict_stops_without_invoking_blender(self):
        job_id=self.reserved()
        with patch.object(runtime,'gpu_lock',return_value=nullcontext(99)), patch('backend.services.room_job_service.check_idle',side_effect=RuntimeError('busy')), patch.object(runtime.subprocess,'Popen') as popen:
            with self.assertRaises(runtime.BuildFailure): runtime.execute(self.asset,job_id)
            popen.assert_not_called()
        result=self.client.get(self.url+'/'+job_id).json()
        self.assertEqual(result['state'],'failed'); self.assertEqual(result['error_code'],'scene_build_resource_busy')
        with self.assertRaises(runtime.BuildFailure): runtime.execute(self.asset,job_id)

    def test_copied_inputs_are_separate_and_byte_verified(self):
        job_id=self.reserved(); job=builds.directory(self.asset,job_id); spec=builds.snapshot(job)
        source,review=builds.verify_inputs(self.asset,spec)
        request=runtime.copy_inputs(job,source,review,self.asset)
        for entry in request['inputs']:
            self.assertEqual(model_assets.sha256(job/entry['path']),entry['sha256'])
            self.assertTrue((job/entry['path']).is_relative_to(job))
        self.assertEqual(request['review']['ignition']['root_position'],[0,0,.03])

    def test_synthetic_artifact_contract_download_and_tamper(self):
        job_id=self.reserved(); job=builds.directory(self.asset,job_id); spec=builds.snapshot(job)
        source,review=builds.verify_inputs(self.asset,spec)
        runtime.copy_inputs(job,source,review,self.asset)
        (job/'output').mkdir(); (job/'output/scene.blend').write_bytes(b'BLENDER-test-only-not-real-project')
        (job/'output/scene.glb').write_bytes(fixtures.glb())
        write_json(job/'output/checks.json',{'test_only_synthetic_contract':True, **{k:True for k in ('blend_reopened_identical','packed_textures_verified','glb_self_contained','raw_coordinates_preserved','uv_and_materials_present')}})
        usage=SimpleNamespace(ru_utime=1.,ru_stime=.1,ru_maxrss=123)
        with patch.dict(sys.modules,{'resource':SimpleNamespace(RUSAGE_CHILDREN=0,getrusage=lambda _:usage)}):
            result=runtime.validate_outputs(job,spec,{'elapsed_seconds':1,'sampled_peak_rss_bytes':100})
        self.assertEqual(len(result['outputs']),2); self.assertFalse(result['render_enabled'])
        write_json(job/'status.json',{'state':'awaiting_visual_review','phase':'technical_complete','technical_complete':True})
        self.assertEqual(self.client.get(self.url+'/'+job_id+'/files/scene.glb').content,fixtures.glb())
        self.assertEqual(self.client.head(self.url+'/'+job_id+'/files/scene.glb').status_code,200)
        self.assertEqual(self.client.get(self.url+'/'+job_id+'/files/blender.log').status_code,404)
        (job/'output/scene.glb').write_bytes(b'changed')
        self.assertEqual(self.client.get(self.url+'/'+job_id).status_code,409)
        self.assertEqual(self.client.get(self.url+'/'+job_id+'/files/scene.blend').status_code,409)

    def test_timeout_kills_worker_and_preserves_evidence(self):
        process=SimpleNamespace(poll=lambda:None,pid=123)
        with patch.object(runtime.time,'monotonic',side_effect=[0,2]),patch.object(runtime,'stop_child') as stop:
            with self.assertRaises(runtime.BuildFailure) as caught:runtime.supervise(process,self.root,{'timeout_seconds':1})
            self.assertEqual(caught.exception.code,'scene_build_timeout'); stop.assert_called_once_with(process)

    def test_parent_handoff_is_required(self):
        job_id=self.reserved(); job=builds.directory(self.asset,job_id)
        with patch.object(sys,'stdin',io.StringIO('')),patch.object(runtime,'execute') as execute:
            with self.assertRaises(runtime.BuildFailure):runtime.run_reserved(job)
            execute.assert_not_called()

    def test_operation_logs_have_real_context_and_no_payload(self):
        events=[]
        def capture(event,**fields):events.append({**logging.current_context(),**fields,'event':event})
        with patch.object(builds,'dispatch'),patch.object(logging,'emit',side_effect=capture):
            self.client.post(self.url,json=self.payload,headers=self.headers)
            self.client.post(self.url,json=self.payload,headers={'Idempotency-Key':'cpu-conflict-log-key'})
        terminal=[e for e in events if e.get('stage')=='submit_cpu_build' and e['event'] in ('success','failure')]
        self.assertEqual([e['event'] for e in terminal],['success','failure'])
        for event in terminal:
            self.assertTrue(event['trace_id']); self.assertTrue(event['request_id']); self.assertGreaterEqual(event['duration_ms'],0)
            self.assertNotIn('key',event); self.assertNotIn('request',event); self.assertNotIn('polygon',event)
