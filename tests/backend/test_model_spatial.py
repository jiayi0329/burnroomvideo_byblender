from tests.backend.test_model_assets import ModelAssets,bundle,glb

class Spatial(ModelAssets):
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
