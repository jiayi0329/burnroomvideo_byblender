"""No Docker or SSH: output-adapter CPU review and one-shot control flow."""
import io,json,subprocess,tempfile,unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from tools.integration import room8_v15_execution_trial as trial
from tools.integration.v15_patch_trial_payload import HOST as ORIGINAL_HOST

class ExecutionTrialTests(unittest.TestCase):
    def cfg(self):
        return {'image':'candidate-fixture','candidate_sha256':'a'*64,'remote_backup_receipt_sha256':'b'*64}

    def test_adapted_host_preserves_maintenance_and_resource_gates(self):
        compile(trial.HOST,'host','exec')
        self.assertIn('install/backend/services/room_v15_runtime.py',trial.HOST)
        self.assertNotIn('install/backend/services/room_v15_service.py',trial.HOST)
        self.assertIn('install/backend/services/room_v15_service.py',ORIGINAL_HOST)
        for marker in ("path.open('r')",'fcntl.LOCK_EX|fcntl.LOCK_NB','verify_remote_backup_receipt',
                       'verify_candidate_tag_absent','--network=none','--pull=false','verify_production_unchanged',
                       'cpu_prepare_passed','original_scene_guard_verified','source_guards_verified'):
            self.assertIn(marker,trial.HOST)
        self.assertNotIn("'docker','compose'",trial.HOST)

    def test_default_is_local_plan_only(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(trial,'ROOT',Path(tmp)),patch.object(trial,'BASE',Path(tmp)/'reviews'),\
             patch.object(trial,'configuration',return_value=self.cfg()),patch.object(trial.subprocess,'run') as run,redirect_stdout(io.StringIO()):
            result=trial.main([])
            self.assertFalse(result['cpu_trial_executed']);self.assertTrue(Path(result['plan']).exists());run.assert_not_called()
            events=[json.loads(s) for p in (Path(tmp)/'data/logs/v15-execution-trial').glob('*.jsonl') for s in p.read_text().splitlines()]
            self.assertTrue(any(e['event']=='success' for e in events))

    def test_execution_requires_approval_plan_and_paused_submissions(self):
        with patch.object(trial,'configuration') as cfg,patch.object(trial.subprocess,'run') as run:
            with self.assertRaises(SystemExit):trial.main(['--execute-approved-cpu-trial'])
            cfg.assert_not_called();run.assert_not_called()

    def test_descriptor_binds_backup_source_host_and_configuration(self):
        a=trial.descriptor(self.cfg());b=trial.descriptor({**self.cfg(),'image':'changed'})
        self.assertNotEqual(a['configuration_sha256'],b['configuration_sha256'])
        self.assertEqual(a['backup_receipt_sha256'],trial.BACKUP_SHA)
        self.assertFalse(a['production_switch_authorized']);self.assertFalse(a['gpu_authorized'])

    def test_changed_backup_rejected_before_remote(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'receipt.json';path.write_text('{}')
            with patch.object(trial,'BACKUP',path),patch.object(trial.backup,'configuration',return_value=({},'host')),\
                 patch.object(trial.subprocess,'run') as run:
                with self.assertRaisesRegex(ValueError,'backup receipt changed'):trial.configuration()
                run.assert_not_called()

    def test_unknown_execution_keeps_marker_and_never_retries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);plan=root/'plan.json';plan.write_text('{}')
            with patch.object(trial,'BASE',root/'runs'),patch.object(trial.subprocess,'run',side_effect=subprocess.TimeoutExpired('ssh',900)) as run:
                with self.assertRaisesRegex(RuntimeError,'no retry'):trial.execute(self.cfg(),plan)
                self.assertTrue((root/'execution-requested.json').exists())
                self.assertEqual(len(list((root/'runs').rglob('outcome-unknown.json'))),1)
                with self.assertRaises(FileExistsError):trial.execute(self.cfg(),plan)
                run.assert_called_once()

    def test_configuration_failure_logs_and_stops(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(trial,'ROOT',Path(tmp)),\
             patch.object(trial,'configuration',side_effect=ValueError('changed evidence')),patch.object(trial.subprocess,'run') as run:
            with self.assertRaises(ValueError):trial.main([])
            run.assert_not_called()
            events=[json.loads(s) for p in (Path(tmp)/'data/logs/v15-execution-trial').glob('*.jsonl') for s in p.read_text().splitlines()]
            self.assertTrue(any(e['event']=='failure' for e in events))

if __name__=='__main__':unittest.main()
