"""Preparation-only materials and inert CPU/backup payload tests."""
import base64
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools.integration import room8_v15_patch_materials as materials

class PatchMaterials(unittest.TestCase):
    def setUp(self):
        paths=['/fixture/compose-'+str(i)+'.yml' for i in range(5)]+['/fixture/window/close.yml']
        self.runtime={'project':'fixture','working_dir':'/fixture','compose_files':','.join(paths),'image':'fixture-image'}
        self.receipt={'actual_runtime':self.runtime,'compose_sha256':dict.fromkeys(paths,'a'*64)}
        self.cfg={'installation':{'fixture.py':'a'*64},'files':{'fixture/input.json':'b'*64},'private_root':'/app/data/private','trace_id':'cpu-fixture'}

    def test_preflight_must_be_verified_and_idle(self):
        good={'readonly':True,'runtime_verified':True,'compose_verified':True,'remote_files_written':False,
            'render_started':False,'verified_inputs':14,'activity':{'active_tasks':[],'invalid_status_files':0,'render_processes':0,'status_files_checked':10}}
        materials.verify_inspection(good)
        for changes in ({'verified_inputs':0},{'render_started':True},{'runtime_verified':False},
                        {'activity':{**good['activity'],'active_tasks':['fixture']}}):
            with self.assertRaises(ValueError):materials.verify_inspection({**good,**changes})

    def test_compose_templates_keep_six_paths_order_only_app(self):
        args=materials.compose_arguments(self.runtime,'/new/override.yml')
        self.assertEqual([args[i+1] for i,a in enumerate(args) if a=='-f'],self.runtime['compose_files'].split(',')+['/new/override.yml'])
        self.assertEqual(args[-1],'app-server');self.assertIn('--no-deps',args);self.assertIn('--no-build',args)
        with self.assertRaises(ValueError):materials.compose_arguments({**self.runtime,'compose_files':'/one'},'/override')

    def test_cpu_command_network_gpu_and_volume_isolation_and_exact_interpreter(self):
        args=materials.cpu_commands('fixture-image','/data/zhaojy/burnroom-data/app-data',self.cfg)
        for key,value in [('--network','none'),('--runtime','runc'),('--memory','2g'),('--cpus','2'),('--entrypoint','/usr/bin/python3')]:
            self.assertEqual(args[args.index(key)+1],value)
        self.assertIn('--read-only',args);self.assertIn('NVIDIA_VISIBLE_DEVICES=void',args)
        self.assertTrue(args[args.index('--mount')+1].endswith(',readonly'))
        self.assertEqual(json.loads(base64.b64decode(args[-1])),self.cfg)
        self.assertEqual(args[-2],materials.CPU_SOURCE)
        with self.assertRaises(ValueError):materials.cpu_commands('image','/wrong',self.cfg)

    def test_cpu_trial_keeps_original_guard_and_does_not_start_worker(self):
        compile(materials.CPU_SOURCE,'cpu-trial','exec')
        self.assertIn('Separate package output required',materials.CPU_SOURCE)
        self.assertIn('service.assemble',materials.CPU_SOURCE)
        self.assertIn('schedule=validate(control,code)',materials.CPU_SOURCE)
        for text in ('subprocess','bpy','create_summary','jobs.submit','run_reserved','Popen'):
            self.assertNotIn(text,materials.CPU_SOURCE)

    def test_backup_prefix_collects_six_hashes_without_modifying_failed_jobs(self):
        cfg={'expected_runtime':{'project':'fixture'},'failed_jobs':list(materials.FAILED_JOBS),'files':{'old':'0'*64}}
        stdin=io.StringIO(json.dumps(cfg));fake={str(i):str(i)*64 for i in range(6)}
        with patch('sys.stdin',stdin),patch('subprocess.check_output',side_effect=['container-fixture',json.dumps(fake)]) as query:
            exec(compile(materials.BACKUP_PREFIX,'backup-prefix','exec'),{})
            import sys
            result=json.load(sys.stdin)
        self.assertEqual(result['files'],{'old':'0'*64,**fake})
        args=query.call_args.args[0];self.assertEqual(args[3],'/usr/bin/python3')
        self.assertEqual(json.loads(base64.b64decode(args[-1])),list(materials.FAILED_JOBS))
        for text in ('write_text','write_bytes','unlink','chmod','UPDATE ','DELETE '):
            self.assertNotIn(text,materials.BACKUP_PREFIX)

    def test_generated_materials_are_non_executing_hashed_and_logged(self):
        old={'manifest':{'evidence_hashes':{'fixture/input.json':'b'*64}},'activity_probe':'probe_fixture'}
        manifest={'image':'fixture-candidate','expected_installation_sha256':{'module':'c'*64}}
        with tempfile.TemporaryDirectory() as tmp,patch.object(materials,'ROOT',Path(tmp)),patch.object(materials,'BASE',Path(tmp)/'output'),\
             patch.object(materials,'configuration',return_value=(self.receipt,old,manifest,b'helper')),\
             patch('subprocess.run') as run:
            result=materials.main([]);run.assert_not_called()
            folder=Path(result['review']).parent
            for name,digest in result['files_sha256'].items():
                self.assertEqual(materials.sha((folder/name).read_bytes()),digest)
            deploy=json.loads((folder/'deployment.review.json').read_text())
            self.assertFalse(deploy['executable']);self.assertFalse(deploy['gpu_render_authorized'])
            self.assertFalse(result['backup_executed']);self.assertFalse(result['cpu_trial_executed'])
            events=[json.loads(line) for p in (Path(tmp)/'data/logs/v15-patch-materials').glob('*.jsonl') for line in p.read_text(encoding='utf-8').splitlines()]
            self.assertTrue(any(e.get('operation')=='room.v15.patch_materials' and e.get('event')=='success' for e in events))
            compile((folder/'backup-host.review.py').read_text(encoding='utf-8'),'backup-host','exec')

    def test_fail_closed_before_source_access_on_changed_inspection(self):
        with tempfile.TemporaryDirectory() as tmp:
            inspection=Path(tmp)/'inspection.json';inspection.write_text('{}')
            with patch.object(materials,'INSPECTION',inspection),patch.object(materials.patch,'evidence') as evidence:
                with self.assertRaises(ValueError):materials.configuration()
                evidence.assert_not_called()
