import hashlib
import json
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch,MagicMock
from tools.integration.scene_import_production_host import coordinate


class HostFaultTests(unittest.TestCase):
    def exercise(self,failed=None,rollback_failed=False):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve(); data=root/'data';data.mkdir();lock=data/'.room_animation_gpu.lock';lock.write_bytes(b'')
            info=lock.stat();release=root/'release';release.mkdir();old=root/'backup';old.mkdir()
            rb=old/'rollback-image.override.yml';rb.write_bytes(b'fixture')
            runtime={'image':'original','image_id':'old','project':'fixture','compose_files':['base'],'working_dir':'fixture'}
            snapshot={'actual_runtime':runtime,'compose_sha256':{'base':'sha'},'active_tasks':0,'invalid_status_files':0,
                      'blender_pids':[],'gpu_pids':[],'gpu_query_ok':True,'app_data_mount':{'Source':str(data)}}
            text='services: {}\n'
            cfg={'expected_runtime':runtime,'compose_sha256':{'base':'sha'},'protected_inputs':{'fixture':'sha'},
                 'probe':'print('+repr(json.dumps(snapshot))+')','activity_probe':'fixture-activity',
                 'candidate_image':'candidate','candidate_image_id':'new','postgres_container_id':'pg',
                 'expected_lock':{'inode':info.st_ino,'device':info.st_dev},'migration_base64':'fixture','migration_sha256':'sha',
                 'storage_program_sha256':'sha','override_text':text,'override_sha256':hashlib.sha256(text.encode()).hexdigest(),
                 'http_program':'fixture-http','http_checks':[]}
            backup={'backup_directory':str(old),'rollback_image':'rollback','sha256':{rb.name:hashlib.sha256(rb.read_bytes()).hexdigest()}}
            def query(args,**kwargs):
                if args[:3]==['docker','image','inspect']:return 'new'
                if args[:3]==['docker','ps','-q']:
                    return 'pg' if any('service=postgres' in v for v in args) else 'app'
                if 'fixture-activity' in args:return json.dumps({'evidence_hashes':cfg['protected_inputs'],'activity':{'active_tasks':[],'invalid_status_files':0}})
                if any('import os,json' in v for v in args):return '{}'
                if failed=='http':raise __import__('subprocess').CalledProcessError(1,args)
                return json.dumps({'verified':True})
            mocks={name:MagicMock(return_value=value) for name,value in
                   [('backup',backup),('storage',{'result':{'success':True}}),('switch_app',{}),
                    ('reconcile',{'verified':True,'state':'candidate','mount_verified':True}),('rollback',{'verified':True})]}
            mapping={'backup':'backup','storage':'storage','switch_app':'switch_app'}
            if failed in mapping:mocks[mapping[failed]].side_effect=RuntimeError('sensitive')
            if rollback_failed:mocks['rollback'].side_effect=RuntimeError('sensitive')
            from contextlib import ExitStack
            with ExitStack() as stack:
                stack.enter_context(patch.dict('sys.modules',{'fcntl':types.SimpleNamespace(flock=lambda *a:None,LOCK_EX=2,LOCK_NB=4)}))
                for name,mock in mocks.items():stack.enter_context(patch('tools.integration.scene_import_production_host.'+name,mock))
                stack.enter_context(patch('tools.integration.scene_import_production_host.subprocess.check_output',side_effect=query))
                stack.enter_context(patch('tools.integration.scene_import_production_host.subprocess.run'))
                stack.enter_context(patch('tools.integration.scene_import_production_host.time.sleep'))
                result=coordinate(cfg,release,authorized=True)
            persisted=json.loads((release/'receipt.json').read_text(encoding='utf-8'))
            self.assertEqual(persisted,result);self.assertNotIn('sensitive',str(result))
            return result,mocks

    def test_happy_path_persists_success(self):
        result,_=self.exercise();self.assertTrue(result['success'])

    def test_backup_and_storage_failure_do_not_switch(self):
        for name in ('backup','storage'):
            result,mocks=self.exercise(name)
            self.assertFalse(result['success']);mocks['switch_app'].assert_not_called();mocks['rollback'].assert_not_called()

    def test_switch_and_http_failures_reconcile_then_rollback(self):
        for name in ('switch_app','http'):
            result,mocks=self.exercise(name)
            self.assertEqual(result['rollback'],'verified');mocks['rollback'].assert_called_once()

    def test_failed_rollback_retains_failure(self):
        result,_=self.exercise('switch_app',rollback_failed=True)
        self.assertFalse(result['success']);self.assertEqual(result['rollback'],'blocked_or_failed')
