"""Eight-Compose approved backup gates, using offline SSH/receipt fixtures."""
import io,json,subprocess,tempfile,unittest
from pathlib import Path
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import patch
from tools.integration import room8_v15_execution_backup as backup

class ExecutionBackupTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name).resolve()
        self.bundle=self.root/'bundle';self.bundle.mkdir()
        for name,value in [('ROOT',self.root),('BASE',self.root/'runs'),('BUNDLE',self.bundle)]:
            p=patch.object(backup,name,value);p.start();self.addCleanup(p.stop)
        paths=['/fixture/compose-'+str(i)+'.yml' for i in range(8)]
        self.cfg={'expected_runtime':{'compose_files':','.join(paths)},'compose_sha256':dict.fromkeys(paths,'a'*64),'trace_id':'fixture'}
        self.result={'backup_complete':True,'database_dump_format_checked':True,'running_image_unchanged':True,
            'compose_unchanged':True,'original_inputs_unchanged':True,'deployment_approved':False,'gpu_used':False,
            'production_rebuilt':False,'database_restore_tested':False,'full_data_volume_backup':False,'full_image_export':False,
            'protected_files':29,'backup_directory':'/data/zhaojy/burnroom-data/deploy-backups/fixture',
            'rollback_image':'burnroom-app:rollback-fixture','trace_id':'fixture','sha256':dict.fromkeys([
                *(f'compose-{i}.yml' for i in range(1,9)),'database.dump','package.tar.gz','room8-protected-selected.tar.gz',
                'rollback-image.override.yml','ROLLBACK_REVIEW_ONLY.txt','image-tag.txt'],'a'*64)}

    def test_default_no_ssh_and_execute_requires_pause(self):
        with patch.object(backup,'configuration',return_value=(self.cfg,'host')),patch.object(backup.subprocess,'run') as run,redirect_stdout(io.StringIO()):
            self.assertFalse(backup.main([])['backup_executed'])
            with self.assertRaises(SystemExit):backup.main(['--execute-approved-backup'])
            run.assert_not_called()

    def test_review_drift_rejected_before_ssh(self):
        (self.bundle/'closed-bound-review.json').write_text('{}')
        with patch.object(backup.subprocess,'run') as run:
            with self.assertRaisesRegex(ValueError,'review changed'):backup.configuration()
            run.assert_not_called()

    def test_success_is_correlated_and_second_execution_blocked(self):
        def reply(args,**kwargs):
            self.assertEqual(args[0],'ssh');self.assertEqual(kwargs['timeout'],1800)
            cfg=json.loads(kwargs['input'])
            return SimpleNamespace(returncode=0,stdout=json.dumps({**self.result,'trace_id':cfg['trace_id']}))
        with patch.object(backup,'configuration',return_value=(self.cfg,'approved_backup_only')),\
             patch.object(backup.subprocess,'run',side_effect=reply) as run,redirect_stdout(io.StringIO()):
            self.assertTrue(backup.main(['--execute-approved-backup','--submissions-paused'])['backup_complete'])
            with self.assertRaises(FileExistsError):backup.main(['--execute-approved-backup','--submissions-paused'])
            run.assert_called_once()
        self.assertTrue(any(e.get('stage')=='approved_backup_ssh' and e['event']=='success' for e in self.events()))

    def events(self):
        return [json.loads(s) for p in (self.root/'data/logs/v15-execution-backup').glob('*.jsonl') for s in p.read_text().splitlines()]

    def test_unknown_outcome_preserved_with_no_retry_and_failure_log(self):
        with patch.object(backup,'configuration',return_value=(self.cfg,'host')),\
             patch.object(backup.subprocess,'run',side_effect=subprocess.TimeoutExpired('ssh',1800)) as run:
            with self.assertRaisesRegex(RuntimeError,'no automatic retry'):backup.main(['--execute-approved-backup','--submissions-paused'])
            run.assert_called_once()
        self.assertTrue((self.bundle/'backup-execution-requested.json').exists())
        self.assertEqual(len(list((self.root/'runs').rglob('outcome-unknown.json'))),1)
        self.assertTrue(any(e['event']=='failure' for e in self.events()))

    def test_receipt_requires_all_eight_compose_and_29_files(self):
        backup.validate_receipt(self.result,self.cfg)
        for change in ({'protected_files':25},{'trace_id':'wrong'},{'gpu_used':True},{'production_rebuilt':True}):
            with self.assertRaises(ValueError):backup.validate_receipt({**self.result,**change},self.cfg)
        hashes={k:v for k,v in self.result['sha256'].items() if k!='compose-8.yml'}
        with self.assertRaises(ValueError):backup.validate_receipt({**self.result,'sha256':hashes},self.cfg)

    def test_remote_failure_preserves_receipt_without_exposing_raw_stderr(self):
        result={'backup_complete':False,'failed_stage':'activity_and_source_recheck','exception_type':'ValueError'}
        with patch.object(backup.subprocess,'run',return_value=SimpleNamespace(returncode=2,stdout=json.dumps(result))):
            with self.assertRaisesRegex(RuntimeError,'activity_and_source_recheck'):backup.execute(self.cfg,'host')
        self.assertEqual(len(list((self.root/'runs').rglob('backup-receipt.json'))),1)

if __name__=='__main__':unittest.main()
