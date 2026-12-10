"""Pinned local config and mocked SSH; never performs a real backup."""
import io,json,tempfile,unittest
from contextlib import redirect_stdout,redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from tools.integration import room8_v15_backup as backup
from render_engine.jobs.operation_logging import bind_context

class BackupReview(unittest.TestCase):
    def test_default_is_plan_only_without_ssh(self):
        with patch.object(backup.subprocess,'run') as run,redirect_stdout(io.StringIO()):
            value=backup.main([])
        run.assert_not_called()
        self.assertFalse(value['backup_executed'])
        self.assertEqual(value['protected_input_files'],14)
        self.assertEqual(len(value['compose_sha256']),4)

    def test_execution_requires_pause_confirmation_before_config_or_ssh(self):
        with patch.object(backup,'configuration') as config,patch.object(backup.subprocess,'run') as run,redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):backup.main(['--execute-approved-backup'])
        run.assert_not_called();config.assert_not_called()

    def test_preflight_digest_drift_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'probe.json';path.write_text('{}',encoding='utf-8')
            with patch.object(backup,'PREFLIGHT',path),self.assertRaises(ValueError):backup.configuration()

    def test_payload_binds_new_compose_and_protected_private_inputs(self):
        cfg=backup.configuration()
        self.assertEqual(cfg['expected_runtime']['image_id'],backup.BASE_IMAGE_ID)
        self.assertEqual(len(cfg['compose_sha256']),4)
        self.assertEqual(sum('/evidence/code/' in n for n in cfg['files']),8)
        self.assertIn("os.umask(0o077)",backup.HOST)
        self.assertIn('room8-protected-selected.tar.gz',backup.HOST)
        for forbidden in ('docker restart','docker stop','command(compose','subprocess.run(compose','pg_restore --clean'):
            self.assertNotIn(forbidden,backup.HOST)
        self.assertIn('ROOM_JOB_V15_ENABLED',backup.HOST)
        self.assertIn('NOT EXECUTED',backup.HOST)
        compile(backup.HOST,'backup-payload','exec')
        compile(backup.ACTIVITY_PROBE,'activity-probe','exec')

    def test_failure_preserves_receipt_no_retry_and_logs_correlated_failure(self):
        events=[];cfg=backup.configuration()
        reply=SimpleNamespace(returncode=2,stdout=json.dumps({'_test_fixture':True,'backup_complete':False,'failed_stage':'runtime_recheck'}))
        with tempfile.TemporaryDirectory() as folder,patch.object(backup,'ROOT',Path(folder)), \
             patch.object(backup.subprocess,'run',return_value=reply) as run, \
             bind_context(trace_id='backup-fixture-trace',sink=SimpleNamespace(write=events.append)):
            with self.assertRaises(RuntimeError):backup.execute(cfg)
            self.assertEqual(len(list(Path(folder).rglob('backup-receipt.json'))),1)
        self.assertEqual(run.call_count,1)
        self.assertTrue(any(e.get('event')=='failure' and e.get('trace_id')=='backup-fixture-trace' for e in events))

if __name__=='__main__':unittest.main()
