from tests.backend.test_model_assets import ModelAssets,bundle,glb

class Spatial(ModelAssets):
    def test_invalid_boundaries_and_closed_gate_do_not_create_versions(self):
        from unittest.mock import patch
        import os
        asset_id,_=self.upload(bundle(),'scan_zip')
        body={'polygon':[[0,0],[1,0],[0,1]],'coordinate_basis':'raw_obj_xy','units':'metres','confirmed':True}
        url=f'/api/model-assets/{asset_id}/spatial-versions';headers={'Idempotency-Key':'invalid-spatial-test-key'}
        for polygon in ([[0,0],[1,1],[0,1],[1,0]],[[0,0],[1,0],[0,0]],[[10,10],[11,10],[10,11]],[[True,0],[1,0],[0,1]]):
            self.assertEqual(self.client.post(url,json={**body,'polygon':polygon},headers=headers).status_code,422)
        with patch.dict(os.environ,{'MODEL_SPATIAL_PROCESS_ENABLED':'0'}):
            self.assertEqual(self.client.post(url,json=body,headers=headers).status_code,403)
        self.assertEqual(self.client.get(url).json()['versions'],[])
    def setUp(self):
        super().setUp()
        from unittest.mock import patch
        import os
        flag=patch.dict(os.environ,{'MODEL_SPATIAL_PROCESS_ENABLED':'1'});flag.start();self.addCleanup(flag.stop)
    def test_processing_logs_success_and_failure_without_configuration_body(self):
        from unittest.mock import patch
        from render_engine.jobs import operation_logging as log
        asset_id,_=self.upload(bundle(),'scan_zip');events=[]
        body={'polygon':[[-.1,-.1],[1.1,-.1],[1.1,1.1],[-.1,1.1]],'coordinate_basis':'raw_obj_xy','units':'metres','confirmed':True}
        def capture(event,**fields):events.append({**log.current_context(),**fields,'event':event})
        with patch.object(log,'emit',side_effect=capture):
            self.client.post(f'/api/model-assets/{asset_id}/spatial-versions',json=body,headers={'Idempotency-Key':'spatial-log-valid-key'})
            self.client.post(f'/api/model-assets/{asset_id}/spatial-versions',json={**body,'confirmed':False},headers={'Idempotency-Key':'spatial-log-invalid-key'})
        terminal=[e for e in events if e.get('stage')=='save_configuration_and_clip' and e['event'] in ('success','failure')]
        self.assertEqual([e['event'] for e in terminal],['success','failure'])
        for event in terminal:
            self.assertTrue(event['trace_id']);self.assertTrue(event['request_id']);self.assertGreaterEqual(event['duration_ms'],0)
            self.assertNotIn('polygon',event);self.assertNotIn('idempotency_key',event)
    def test_save_derived_version_replay_download_and_tamper(self):
        from backend.services import model_assets,model_spatial
        from render_engine.geometry.room_source_io import read_obj
        asset_id,_=self.upload(bundle(),'scan_zip')
        body={'polygon':[[-.1,-.1],[1.1,-.1],[1.1,1.1],[-.1,1.1]],'coordinate_basis':'raw_obj_xy','units':'metres','confirmed':True}
        url=f'/api/model-assets/{asset_id}/spatial-versions';headers={'Idempotency-Key':'spatial-test-original-key'}
        first=self.client.post(url,json=body,headers=headers)
        self.assertEqual(first.status_code,201,first.text)
        version=first.json()['version'];folder=model_spatial.version_path(asset_id,version)
        self.assertEqual(len(read_obj(folder/'assets/mesh.obj')['faces']),first.json()['triangle_count'])
        self.assertEqual(self.client.post(url,json=body,headers=headers).json()['version'],version)
        changed={**body,'polygon':[[0,0],[1,0],[0,1]]}
        self.assertEqual(self.client.post(url,json=changed,headers=headers).status_code,409)
        self.assertEqual(len(self.client.get(url).json()['versions']),1)
        self.assertEqual(self.client.get(url+'/'+version+'/files/assets/mesh.obj').status_code,200)
        self.assertEqual(self.client.get(url+'/'+version+'/files/derived.zip').status_code,200)
        self.assertEqual(self.client.get(url+'/'+version+'/files/report.json').status_code,404)
        self.assertEqual(model_assets.read(asset_id)['status'],'awaiting_spatial_configuration')
        (folder/'assets/mesh.obj').write_text('changed')
        self.assertEqual(self.client.get(url+'/'+version).status_code,409)
    def test_explicit_boundary_clips_actual_uploaded_mesh_without_room8_defaults(self):
        asset_id,response=self.upload(bundle(),'scan_zip')
        self.assertEqual(response.status_code,200)
        body={'polygon':[[-.1,-.1],[1.1,-.1],[1.1,1.1],[-.1,1.1]],'coordinate_basis':'raw_obj_xy','units':'metres','confirmed':True}
        result=self.client.post(f'/api/model-assets/{asset_id}/spatial-preview',json=body)
        self.assertEqual(result.status_code,200,result.text)
        self.assertGreater(result.json()['triangle_count'],0)
        self.assertFalse(result.json()['persisted']);self.assertIsNone(result.json()['ignition_point'])
        self.assertEqual(self.client.get(f'/api/model-assets/{asset_id}').json()['status'],'awaiting_spatial_configuration')

    def test_glb_and_unconfirmed_configuration_are_rejected(self):
        asset_id,_=self.upload(glb())
        body={'polygon':[[0,0],[1,0],[0,1]],'coordinate_basis':'raw_obj_xy','units':'metres','confirmed':True}
        self.assertEqual(self.client.post(f'/api/model-assets/{asset_id}/spatial-preview',json=body).status_code,409)
