import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.integration import vendor_api_diagnose as diagnose
from backend.services import vendor_cloud as cloud


class VendorDiagnosisTests(unittest.TestCase):
    def test_explicit_scene_diagnosis_does_not_list_or_download(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(cloud,'vendor_json',return_value=[]) as call,patch.object(cloud,'new_session') as download:
            result=diagnose.diagnose('offline-secret-value','NEW-SCAN',Path(tmp),scene_only=True)
        self.assertEqual([c.args[0] for c in call.call_args_list],['/scene/getSceneObj','/scene/getScenePointInfo'])
        self.assertEqual(result['query_scope'],'selected_scene_metadata_only')
        self.assertFalse(result['model_downloaded']);download.assert_not_called()

    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)

    def test_stops_at_exact_rejected_endpoint_no_retry_or_download(self):
        error=cloud.VendorResponseError('/scene/getSceneObj',200,{'code':123,'success':False,'message':'请求频繁 offline-secret-value https://private.example'})
        with patch.object(cloud,'vendor_json',side_effect=[{'list':[]},error]) as call, \
             patch.object(cloud,'new_session',side_effect=AssertionError('downloads forbidden')), \
             patch.object(cloud,'import_scene',side_effect=AssertionError('imports forbidden')):
            result=diagnose.diagnose('offline-secret-value','NEW-SCAN',self.root)
        self.assertEqual(call.call_count,2)
        self.assertEqual(result['stopped_at'],'/scene/getSceneObj')
        self.assertEqual(result['checks'][1]['diagnostic']['vendor_code'],123)
        self.assertEqual(result['checks'][1]['diagnostic']['category_hint'],'rate_limit')
        self.assertFalse(result['model_downloaded']);self.assertFalse(result['asset_registered'])
        text='\n'.join(p.read_text() for p in self.root.rglob('*') if p.is_file())
        self.assertNotIn('offline-secret-value',text);self.assertNotIn('private.example',text)
        events=[json.loads(line) for p in self.root.rglob('*.jsonl') for line in p.read_text().splitlines()]
        self.assertTrue(any(e['event']=='failure' for e in events))

    def test_success_calls_each_read_api_once_only(self):
        with patch.object(cloud,'vendor_json',return_value=[]) as call:
            result=diagnose.diagnose('offline-secret-value','NEW-SCAN',self.root)
        self.assertTrue(result['all_read_apis_accepted']);self.assertEqual(call.call_count,3)
        self.assertEqual([c.args[0] for c in call.call_args_list],['/scene/getSceneList','/scene/getSceneObj','/scene/getScenePointInfo'])

    def test_http_authorization_status_has_no_raw_error_body(self):
        error=cloud.VendorResponseError('/scene/getSceneList',401)
        self.assertEqual(error.diagnostic['category_hint'],'authorization_or_permission')
        self.assertIsNone(error.diagnostic['vendor_code'])

    def test_no_network_opt_in_no_secret_prompt(self):
        with patch.object(diagnose.getpass,'getpass') as prompt:
            with self.assertRaises(SystemExit):diagnose.main(['--scene-code','NEW-SCAN'])
        prompt.assert_not_called()


if __name__=='__main__':unittest.main()
