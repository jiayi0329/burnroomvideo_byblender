import ast
import base64
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools.integration.scene_import_storage_trial_review import HOST,execute,remote_probe


class StorageTrialReviewTests(unittest.TestCase):
    def test_crlf_plan_transport_uses_original_bytes(self):
        from types import SimpleNamespace
        import tools.integration.scene_import_storage_trial_review as module
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);bundle=b'opaque-pinned-bundle'
            plan={'scope':'one_isolated_postgres_minio_api_trial_no_vendor_no_worker',
                  'host_executor_sha256':hashlib.sha256(HOST.encode()).hexdigest(),
                  'local_executor_sha256':hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest(),
                  'runtime_probe_sha256':hashlib.sha256(remote_probe().encode()).hexdigest(),
                  'bundle_sha256':hashlib.sha256(bundle).hexdigest()}
            raw=json.dumps(plan,indent=2).replace('\n','\r\n').encode()
            path=folder/'plan.json';path.write_bytes(raw);(folder/'bundle.tar.gz').write_bytes(bundle)
            expected=hashlib.sha256(raw).hexdigest()
            with patch('subprocess.run',return_value=SimpleNamespace(returncode=0,stdout='{"trial_complete":true}')) as run:
                execute(path,expected)
            payload=json.loads(run.call_args.kwargs['input'])
            self.assertEqual(base64.b64decode(payload['plan_bytes']),raw)
            self.assertEqual(hashlib.sha256(base64.b64decode(payload['plan_bytes'])).hexdigest(),expected)
            self.assertIn("sha(plan_raw)!=cfg['plan_sha256']",HOST)
    def test_host_compiles_and_isolates_storage(self):
        compile(HOST,'<storage-host>','exec')
        for required in ("'--internal'","'--runtime','runc'","'--memory','4g'","'NVIDIA_VISIBLE_DEVICES':'void'","fcntl.LOCK_EX|fcntl.LOCK_NB",'Cleanup ownership differs'):
            self.assertIn(required,HOST)
        for forbidden in ("'pull'","'--publish'","'--gpus'","target=/var/run/docker.sock"):
            self.assertNotIn(forbidden,HOST)
        self.assertIn("'expected_lock'",HOST)

    def test_changed_plan_never_connects(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'plan.json';path.write_text('{}',encoding='utf-8')
            with patch('subprocess.run',side_effect=AssertionError('SSH forbidden')):
                with self.assertRaisesRegex(ValueError,'SHA changed'):execute(path,'0'*64)
            self.assertFalse((path.parent/'execution-requested.json').exists())

    def test_driver_has_no_vendor_download_or_blender_execution(self):
        path=Path(__file__).resolve().parents[2]/'tools/integration/scene_import_storage_trial.py'
        tree=ast.parse(path.read_text(encoding='utf-8'))
        calls=[ast.unparse(node.func) for node in ast.walk(tree) if isinstance(node,ast.Call)]
        self.assertNotIn('run_claimed',calls)
        self.assertFalse(any('fetch_scan_bundle' in call or 'render.render' in call for call in calls))
        self.assertIn('migrate',calls)
