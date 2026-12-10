"""Approved backup wrapper tests: no real SSH, database or Docker operations."""
import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from tools.integration import room8_v15_patch_backup as backup

class PatchBackup(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve();self.bundle=self.root/'bundle';self.bundle.mkdir()
        for name,value in [('ROOT',self.root),('BASE',self.root/'runs'),('BUNDLE',self.bundle)]:
            p=patch.object(backup,name,value);p.start();self.addCleanup(p.stop)
        paths=['/fixture/compose-'+str(i)+'.yml' for i in range(6)]
        self.cfg={'expected_runtime':{'compose_files':','.join(paths)},'compose_sha256':dict.fromkeys(paths,'a'*64)}
        self.result={'backup_complete':True,'database_dump_format_checked':True,'running_image_unchanged':True,
            'compose_unchanged':True,'original_inputs_unchanged':True,'deployment_approved':False,'gpu_used':False,
            'production_rebuilt':False,'database_restore_tested':False,'full_data_volume_backup':False,'full_image_export':False,
            'protected_files':25,'backup_directory':'/data/zhaojy/burnroom-data/deploy-backups/fixture',
            'rollback_image':'burnroom-app:rollback-fixture','sha256':dict.fromkeys([
                *(f'compose-{i}.yml' for i in range(1,7)),'database.dump','package.tar.gz','room8-protected-selected.tar.gz',
                'rollback-image.override.yml','ROLLBACK_REVIEW_ONLY.txt','image-tag.txt'],'a'*64)}

    def test_default_no_ssh_and_explicit_flag_requires_pause(self):
        with patch.object(backup,'configuration',return_value=(self.cfg,'host')),patch.object(backup.subprocess,'run') as run:
            self.assertFalse(backup.main([])['backup_executed'])
            with self.assertRaises(SystemExit):backup.main(['--execute-approved-backup'])
            run.assert_not_called()

    def test_changed_materials_fail_before_dependency_or_ssh(self):
        (self.bundle/'materials-review.json').write_text('{}')
        with patch.object(backup.materials,'configuration') as cfg,patch.object(backup.subprocess,'run') as run:
            with self.assertRaises(ValueError):backup.configuration()
            cfg.assert_not_called();run.assert_not_called()

    def test_one_ssh_backup_with_correlated_receipt_and_marker_blocks_repeat(self):
        def reply(args,**kwargs):
            self.assertEqual(args[0],'ssh');self.assertEqual(kwargs['timeout'],1800)
            self.assertIn('StrictHostKeyChecking=yes',args)
            cfg=json.loads(kwargs['input'])
            return SimpleNamespace(returncode=0,stdout=json.dumps({**self.result,'trace_id':cfg['trace_id']}))
        with patch.object(backup,'configuration',return_value=(self.cfg,'host_backup_only')),patch.object(backup.subprocess,'run',side_effect=reply) as run:
            result=backup.main(['--execute-approved-backup','--submissions-paused'])
            self.assertTrue(result['backup_complete']);self.assertTrue(Path(result['report']).is_file())
            with self.assertRaises(FileExistsError):backup.main(['--execute-approved-backup','--submissions-paused'])
            run.assert_called_once()
        events=[json.loads(line) for p in (self.root/'data/logs/v15-patch-backup').glob('*.jsonl') for line in p.read_text(encoding='utf-8').splitlines()]
        self.assertTrue(any(e.get('stage')=='approved_backup_ssh' and e.get('event')=='success' for e in events))

    def test_timeout_or_invalid_reply_keeps_marker_and_unknown_no_retry(self):
        with patch.object(backup,'configuration',return_value=(self.cfg,'host')),\
             patch.object(backup.subprocess,'run',side_effect=subprocess.TimeoutExpired('ssh',1800)) as run:
            with self.assertRaisesRegex(RuntimeError,'outcome unknown'):backup.main(['--execute-approved-backup','--submissions-paused'])
            self.assertTrue((self.bundle/'backup-execution-requested.json').is_file())
            self.assertEqual(len(list((self.root/'runs').glob('*/outcome-unknown.json'))),1)
            run.assert_called_once()
        events=[json.loads(line) for p in (self.root/'data/logs/v15-patch-backup').glob('*.jsonl') for line in p.read_text(encoding='utf-8').splitlines()]
        self.assertTrue(any(e.get('event')=='failure' for e in events))

    def test_backup_failure_preserves_receipt_and_reports_safe_stage(self):
        result={'backup_complete':False,'failed_stage':'activity_and_source_recheck','exception_type':'ValueError'}
        with patch.object(backup.subprocess,'run',return_value=SimpleNamespace(returncode=2,stdout=json.dumps(result))):
            with self.assertRaisesRegex(RuntimeError,'activity_and_source_recheck'):backup.execute(self.cfg,'host')
        self.assertEqual(len(list((self.root/'runs').glob('*/backup-receipt.json'))),1)

    def test_receipt_requires_25_files_six_compose_and_no_deployment(self):
        backup.validate_receipt(self.result)
        for changes in ({'protected_files':19},{'gpu_used':True},{'production_rebuilt':True},
                        {'backup_directory':'/tmp/wrong'},{'database_dump_format_checked':False}):
            with self.assertRaises(ValueError):backup.validate_receipt({**self.result,**changes})
        hashes={k:v for k,v in self.result['sha256'].items() if k!='compose-6.yml'}
        with self.assertRaises(ValueError):backup.validate_receipt({**self.result,'sha256':hashes})
