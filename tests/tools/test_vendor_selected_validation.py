import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from tools.integration.vendor_local_validation import prepare_selected,configuration,prepare_selected_recovery,digest


class SelectedValidationTests(unittest.TestCase):
    def test_scoped_recovery_preserves_marker_and_obj_pin(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);code=self.fixture(root)
            original=prepare_selected(root,code,root/'out');plan=Path(original['plan'])
            marker=plan.parent/'execution-requested.json';marker.write_text(json.dumps({'plan_sha256':original['plan_sha256']}))
            candidate=plan.parent/'candidate';candidate.mkdir();failed=candidate/'validation-report.json'
            value={'scene_code':code,'plan_sha256':original['plan_sha256'],'error_code':'vendor_request_failed',
                'validation_passed':False,'downloaded_source_files':[],'model_downloaded':False,
                'asset_registered':False,'blender_started':False,'render_started':False,'production_modified':False}
            failed.write_text(json.dumps(value))
            diagnostic=root/'diagnosis.json';diagnostic.write_text(json.dumps({'scene_code':code,
                'query_scope':'selected_scene_metadata_only','all_read_apis_accepted':True,
                'checks':[{'endpoint':p,'accepted':True} for p in ('/scene/getSceneObj','/scene/getScenePointInfo')]}))
            recovered=prepare_selected_recovery(root,code,failed,digest(failed),diagnostic,digest(diagnostic),root/'out')
            _,cfg=configuration(recovered['plan'],recovered['plan_sha256'])
            self.assertEqual(cfg['metadata_query_sequence'],['/scene/getSceneObj','/scene/getScenePointInfo'])
            self.assertTrue(marker.exists());self.assertIn('expected_obj_sha256',cfg)

    def fixture(self,root):
        code='KK-TEST';obj=root/(code+'.obj');obj.write_bytes(b'v 0 0 0\n')
        meta={'scene_code':code,'files':['mesh.obj','mesh.mtl','texture1.jpg'],'point_count':20,
              'point_schema':'scanner_pose_device_v1','download_hosts':['4dkk.4dage.com']}
        (root/'selected-metadata.json').write_text(json.dumps(meta),encoding='utf-8')
        (root/'comparison.json').write_text(json.dumps([{'scene_code':code,'gallery':'previews/index.html',
            'obj_sha256':hashlib.sha256(obj.read_bytes()).hexdigest()}]),encoding='utf-8')
        preview=root/'previews';preview.mkdir();(preview/'image.jpg').write_bytes(b'fixture')
        (preview/'preview-report.json').write_text(json.dumps({'scene_code':code,'preview_ready':True,'images':[
            {'file':'image.jpg','sha256':hashlib.sha256(b'fixture').hexdigest()}]}),encoding='utf-8')
        return code

    def test_selection_pins_obj_and_point_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);code=self.fixture(root)
            result=prepare_selected(root,code,root/'out')
            _,cfg=configuration(result['plan'],result['plan_sha256'])
            self.assertEqual(cfg['scene']['point_count'],20)
            self.assertEqual(cfg['expected_obj_sha256'],hashlib.sha256((root/(code+'.obj')).read_bytes()).hexdigest())
            self.assertFalse(cfg['production_change_authorized'])

    def test_other_scene_or_changed_obj_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);code=self.fixture(root)
            with self.assertRaises(ValueError):prepare_selected(root,'OTHER',root/'out')
            (root/(code+'.obj')).write_bytes(b'changed')
            with self.assertRaises(ValueError):prepare_selected(root,code,root/'out')
