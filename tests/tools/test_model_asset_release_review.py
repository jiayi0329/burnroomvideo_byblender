"""Release review preparation only; no SSH, container, build or GPU execution."""
import ast
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.integration import model_asset_release_review as review


class ModelAssetReleaseReview(unittest.TestCase):
    def test_packager_has_all_review_modules_and_preserves_powershell_encoding(self):
        self.assertEqual(review.packager_gaps(), [])
        raw = (review.ROOT/'deploy/scripts/build.ps1').read_bytes()
        self.assertTrue(raw.startswith(b'\xef\xbb\xbf'))
        self.assertNotIn(b'\n', raw.replace(b'\r\n',b''))

    def test_local_binding_keeps_execution_unapproved_and_rejects_enabled_gate(self):
        with tempfile.TemporaryDirectory() as temporary:
            prepared = review.prepare(Path(temporary))
            manifest = json.loads(Path(prepared['review']).read_text())
            actual = {'readonly':True,'remote_files_written':False,
                      'source_sha256':{name:None for name in review.FILES},
                      'actual_runtime':{'image_id':'sha256:synthetic-review-only','compose_files':['/test/compose.yml']},
                      'compose_sha256':{'/test/compose.yml':'a'*64}, 'app_data_mount':{},
                      'gates_enabled':{name:False for name in review.GATES},'active_tasks':0,'invalid_status_files':0}
            runtime = Path(temporary)/'runtime.json'
            runtime.write_text(json.dumps(actual))
            result = review.bind_runtime(prepared['review'],runtime,review.digest(runtime.read_bytes()))
            self.assertEqual(result['changed_files'],len(manifest['files']))
            self.assertFalse(result['execution_approved'])
            bound = json.loads(Path(result['report']).read_text())
            self.assertIsNone(bound['candidate_image_id'])
            self.assertFalse(bound['backup_complete'])
            actual['gates_enabled'][review.GATES[0]]=True
            runtime.write_text(json.dumps(actual))
            with self.assertRaisesRegex(ValueError,'Closed gates'):
                review.bind_runtime(prepared['review'],runtime,review.digest(runtime.read_bytes()))

    def test_source_only_package_deterministic_and_logged(self):
        with tempfile.TemporaryDirectory() as temporary:
            first = review.prepare(Path(temporary))
            second = review.prepare(Path(temporary))
            a, b = Path(first['review']), Path(second['review'])
            self.assertEqual((a.parent/'source-review.tar.gz').read_bytes(), (b.parent/'source-review.tar.gz').read_bytes())
            manifest = json.loads(a.read_text())
            self.assertEqual(manifest['scope'], 'source_review_only_not_deployable')
            self.assertFalse(manifest['deployment_approved'])
            self.assertFalse(manifest['runtime_bound'])
            self.assertEqual(manifest['frozen_files_verified'], 75)
            self.assertEqual(set(manifest['files']), set(review.FILES))
            self.assertFalse(any(name.startswith(('data/', 'frontend/')) for name in manifest['files']))
            events = [json.loads(line) for p in (a.parent/'operations').glob('*.jsonl') for line in p.read_text().splitlines()]
            self.assertTrue(any(e['event']=='success' and e['operation']=='model.asset.release' and e['duration_ms']>=0 for e in events))

    def test_sha_rejection_before_ssh(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = review.prepare(Path(temporary))
            with patch.object(review.subprocess, 'run') as run:
                with self.assertRaisesRegex(ValueError, 'SHA mismatch'):
                    review.inspect_runtime(result['review'], '0'*64)
                run.assert_not_called()

    def test_probe_syntax_and_no_live_application_import(self):
        ast.parse(review.inspection_code(review.FILES), feature_version=(3,10))
        ast.parse(review.capability_probe(review.FILES), feature_version=(3,10))
        source = review.capability_probe(review.FILES)
        self.assertNotIn('import backend', source)
        self.assertNotIn('os.environ.items', source)
        self.assertNotIn('write_text', source)
        self.assertIn("'http_contract_verified':False", source)

    def test_bind_actual_runtime_difference_without_approval(self):
        with tempfile.TemporaryDirectory() as temporary:
            prepared = review.prepare(Path(temporary))
            source = json.loads(Path(prepared['review']).read_text())
            runtime = {'source_sha256': {name:None for name in review.FILES},
                       'gates_enabled': {name:False for name in review.GATES},
                       'active_tasks':0,'invalid_status_files':0,
                       'actual_runtime':{'image_id':'sha256:readonly-test'}}
            runtime['source_sha256']['backend/paths.py'] = source['files']['backend/paths.py']
            reply = type('Reply', (), {'returncode':0,'stdout':json.dumps(runtime)})()
            with patch.object(review.subprocess, 'run', return_value=reply):
                result = review.inspect_runtime(prepared['review'], prepared['review_sha256'])
            diff = json.loads(Path(result['report']).read_text())
            self.assertEqual(diff['differences']['backend/paths.py']['state'],'identical')
            self.assertEqual(diff['differences']['backend/api/model_assets.py']['state'],'missing')
            self.assertIn('deployment_not_approved', diff['blockers'])
            self.assertFalse(diff['deployed'])


if __name__ == '__main__':
    unittest.main()
