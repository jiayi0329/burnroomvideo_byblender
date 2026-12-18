import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.integration import vendor_cloud_probe as probe
from backend.services.model_assets import AssetError


class VendorReadonlyProbeTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)

    def test_list_then_explicit_metadata_only_with_restored_environment(self):
        rows={'scenes':[{'scene_code':'NEW-SCAN','name':'private scene name'}]}
        observed=[]
        def inspect(code):
            observed.append(code)
            self.assertEqual(os.environ['DK_APPKEY'],'offline-secret-value')
            self.assertEqual(os.environ['DK_CLOUD_IMPORT_ENABLED'],'0')
            self.assertEqual(os.environ['MODEL_ASSET_UPLOAD_ENABLED'],'0')
            return {'scene_code':code,'files':['mesh.obj','mesh.mtl','texture.jpg'],
                    'download_hosts':['files.vendor.example'],'point_count':3}
        with patch.dict(os.environ,{'DK_APPKEY':'original-value','DK_CLOUD_IMPORT_ENABLED':'1'}), \
             patch.object(probe.cloud,'scenes',return_value=rows), \
             patch.object(probe.cloud,'inspect_scene',side_effect=inspect), \
             patch.object(probe.cloud,'import_scene',side_effect=AssertionError('import forbidden')), \
             patch.object(probe.cloud,'new_session',side_effect=AssertionError('download forbidden')):
            result=probe.run_probe('offline-secret-value',self.root,choose=lambda:'NEW-SCAN')
            self.assertTrue(result['probe_passed']);self.assertEqual(observed,['NEW-SCAN'])
            self.assertEqual(os.environ['DK_APPKEY'],'original-value')
            self.assertEqual(os.environ['DK_CLOUD_IMPORT_ENABLED'],'1')
        evidence='\n'.join(p.read_text() for p in self.root.rglob('*') if p.is_file())
        self.assertNotIn('offline-secret-value',evidence)
        self.assertNotIn('private scene name',evidence)
        self.assertFalse(result['model_downloaded']);self.assertFalse(result['asset_registered'])

    def test_empty_selection_does_not_inspect_or_auto_choose_first_scene(self):
        with patch.object(probe.cloud,'scenes',return_value={'scenes':[{'scene_code':'FIRST'}]}), \
             patch.object(probe.cloud,'inspect_scene') as inspect:
            result=probe.run_probe('offline-secret-value',self.root,choose=lambda:'')
        self.assertTrue(result['probe_passed']);self.assertFalse(result['scene_inspected']);inspect.assert_not_called()

    def test_vendor_echo_of_secret_is_redacted_before_terminal_display(self):
        displayed=[]
        with patch.object(probe.cloud,'scenes',return_value={'scenes':[{'scene_code':'NEW','name':'offline-secret-value'}]}):
            probe.run_probe('offline-secret-value',self.root,display=displayed.append)
        self.assertNotIn('offline-secret-value',json.dumps(displayed))

    def test_failure_is_sanitized_preserved_and_never_retried(self):
        with patch.object(probe.cloud,'scenes',side_effect=AssetError(502,'vendor_api_rejected')) as call:
            result=probe.run_probe('offline-secret-value',self.root)
        self.assertFalse(result['probe_passed']);self.assertEqual(call.call_count,1)
        self.assertEqual(result['error_code'],'vendor_api_rejected')
        report=json.loads(Path(result['report']).read_text())
        self.assertFalse(report['automatic_retry'])
        events=[json.loads(line) for p in self.root.rglob('*.jsonl') for line in p.read_text().splitlines()]
        self.assertTrue(any(e.get('event')=='failure' for e in events))
        self.assertTrue(all(e.get('trace_id')==result['trace_id'] for e in events))

    def test_explicit_network_opt_in_required_before_credential_prompt(self):
        with patch.object(probe.getpass,'getpass') as prompt, patch.object(probe.cloud,'scenes') as request:
            with self.assertRaises(SystemExit):probe.main([])
        prompt.assert_not_called();request.assert_not_called()

    def test_cancelled_secret_makes_no_requests(self):
        with patch.dict(os.environ,{'DK_APPKEY':''}), patch.object(probe.getpass,'getpass',return_value=''), \
             patch.object(probe.sys.stdin,'isatty',return_value=True), \
             patch.object(probe.cloud,'scenes') as request:
            self.assertEqual(probe.main(['--allow-network','--list-only']),0)
        request.assert_not_called()

    def test_noninteractive_input_never_falls_back_to_echoing_secret(self):
        with patch.object(probe.sys.stdin,'isatty',return_value=False), \
             patch.object(probe.getpass,'getpass') as prompt, patch.object(probe.cloud,'scenes') as request:
            self.assertEqual(probe.main(['--allow-network']),2)
        prompt.assert_not_called();request.assert_not_called()

    def test_bad_scene_rejected_before_query(self):
        with patch.object(probe.cloud,'scenes') as request:
            with self.assertRaises(AssetError):probe.run_probe('offline-secret-value',self.root,scene='../bad')
        request.assert_not_called()


if __name__=='__main__':unittest.main()
