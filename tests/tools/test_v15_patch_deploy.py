"""Final app-only plan and rollback control flow using temporary fixtures."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock,patch
from tools.integration import room8_v15_patch_deploy as deploy
from tools.integration import v15_patch_deploy_payload as payload

class PatchDeploy(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        for name,value in [('ROOT',self.root),('BASE',self.root/'output')]:
            p=patch.object(deploy,name,value);p.start();self.addCleanup(p.stop)
        release=self.root/'release';release.mkdir()
        data=self.root/'data';data.mkdir();(data/'.room_animation_gpu.lock').write_text('')
        self.runtime={'image':'old-image','image_id':'sha256:old','compose_files':','.join('/fixture/c'+str(i) for i in range(6)),
            'working_dir':str(release/'burnroom-deploy-package'),'project':'fixture'}
        self.override='services:\n  app-server:\n    image: fixture-candidate\n    environment:\n      ROOM_JOB_RENDER_ENABLED: "0"\n      ROOM_JOB_V15_ENABLED: "0"\n      ROOM_JOB_V15_INPUT_ROOT: ""\n'
        self.cfg={'scope':'app_server_patch_only_and_guarded_rollback','manifest':{'runtime':self.runtime,
            'image':'fixture-candidate','image_id':deploy.IMAGE_ID,'base_image_id':'sha256:old','base_image_tag':'rollback-fixture',
            'source_sha256':{'module':'new'},'old_source_sha256':{'module':'old'},'backup_directory':str(self.root/'backup'),
            'backup_receipt':{'sha256':{'rollback-image.override.yml':'digest'}}},
            'override':self.override,'cpu_receipt_sha256':deploy.CPU_SHA,'backup_receipt_sha256':deploy.trial.BACKUP_SHA}
        self.cpu={'cpu_trial_complete':True,'runtime_unchanged':True,'inputs_unchanged':True,
            **dict.fromkeys(('gpu_used','deployed','production_rebuilt','database_modified','render_started'),False),
            'candidate_image_id':deploy.IMAGE_ID,'candidate_image':'fixture-candidate','candidate_sha256':'package',
            'backup_receipt_sha256':deploy.trial.BACKUP_SHA,'remote_backup_receipt_sha256':'remote',
            'trial':{'cpu_trial_complete':True,'nested_scene_guard_verified':True,'real_package_validate_passed':True,
                'installation_files_verified':172,'protected_inputs':14,'frozen_source_files':75,'schedule_frames':432,
                **dict.fromkeys(('gpu_used','render_started','database_accessed','production_code_replaced'),False)}}

    def test_default_review_and_missing_approval_never_ssh(self):
        with patch.object(deploy,'configuration',return_value=self.cfg),patch.object(deploy.subprocess,'run') as ssh,redirect_stdout(io.StringIO()):
            result=deploy.main([]);self.assertFalse(result['deployed'])
            self.assertEqual(json.loads(Path(result['plan']).read_text()),deploy.descriptor(self.cfg))
            with self.assertRaises(SystemExit):deploy.main(['--execute-approved-app-update'])
            ssh.assert_not_called()

    def test_changed_plan_rejected_before_ssh(self):
        with patch.object(deploy,'configuration',return_value=self.cfg),patch.object(deploy.subprocess,'run') as ssh,redirect_stdout(io.StringIO()):
            result=deploy.main([]);Path(result['plan']).write_text('{}')
            with self.assertRaises(ValueError):deploy.main(['--execute-approved-app-update','--submissions-paused','--plan',result['plan'],'--plan-sha',result['plan_sha256']])
            ssh.assert_not_called()

    def test_cpu_guard_rejects_wrong_actual_image_or_incomplete_real_inputs(self):
        cfg={'image':'fixture-candidate','candidate_sha256':'package','remote_backup_receipt_sha256':'remote'}
        deploy.verify_cpu(self.cpu,cfg)
        for changes in ({'candidate_image_id':'wrong'},{'deployed':True},{'gpu_used':True},
                {'trial':{**self.cpu['trial'],'installation_files_verified':1}}):
            with self.assertRaises(ValueError):deploy.verify_cpu({**self.cpu,**changes},cfg)

    def test_linux_cpu_receipt_excludes_response_only_field_and_preserves_local(self):
        result={**self.cpu,'remote_receipt':'/private/receipt.json'}
        content=deploy.remote_cpu_content(result)
        self.assertNotIn('remote_receipt',content);self.assertIn('remote_receipt',result)
        linux=json.dumps(content,indent=2).encode();windows=json.dumps(result,indent=2).replace('\n','\r\n').encode()
        self.assertNotEqual(deploy.sha(linux),deploy.sha(windows))
        self.assertIn("digest(cpu)==cfg['remote_cpu_receipt_sha256']",deploy.HOST)

    def result(self,request):
        return {'deployed':True,'deployment_approved':True,'production_endpoint_verified':True,'inputs_unchanged':True,
            **dict.fromkeys(('rollback_performed','render_enabled','gpu_used','database_modified','gpu_tasks_authorized','public_deployment_authorized'),False),
            'image':self.cfg['manifest']['image'],'image_id':deploy.IMAGE_ID,'source_sha256':self.cfg['manifest']['source_sha256'],
            'cpu_receipt_sha256':deploy.CPU_SHA,'backup_receipt_sha256':deploy.trial.BACKUP_SHA,'trace_id':request['trace_id']}

    def test_success_receipt_logs_and_duplicate_marker_blocks_ssh(self):
        def reply(args,**kwargs):
            self.assertEqual(args[0],'ssh');self.assertEqual(kwargs['timeout'],900)
            return SimpleNamespace(returncode=0,stdout=json.dumps(self.result(json.loads(kwargs['input']))))
        with patch.object(deploy,'configuration',return_value=self.cfg),patch.object(deploy.subprocess,'run',side_effect=reply) as ssh,redirect_stdout(io.StringIO()):
            review=deploy.main([]);args=['--execute-approved-app-update','--submissions-paused','--plan',review['plan'],'--plan-sha',review['plan_sha256']]
            result=deploy.main(args);self.assertTrue(Path(result['report']).is_file())
            with self.assertRaises(FileExistsError):deploy.main(args)
            ssh.assert_called_once()
        events=[json.loads(line) for p in (self.root/'data/logs/v15-patch-deploy').glob('*.jsonl') for line in p.read_text(encoding='utf-8').splitlines()]
        self.assertTrue(any(e.get('stage')=='approved_application_update' and e.get('event')=='success' for e in events))

    def test_unknown_result_preserves_marker_no_automatic_retry(self):
        with patch.object(deploy,'configuration',return_value=self.cfg),patch.object(deploy.subprocess,'run',side_effect=subprocess.TimeoutExpired('ssh',900)) as ssh,redirect_stdout(io.StringIO()):
            review=deploy.main([])
            with self.assertRaisesRegex(RuntimeError,'outcome unknown'):
                deploy.main(['--execute-approved-app-update','--submissions-paused','--plan',review['plan'],'--plan-sha',review['plan_sha256']])
            ssh.assert_called_once()
            self.assertEqual(len(list((self.root/'output').glob('launch-fix-deployment-*/outcome-unknown.json'))),1)
        events=[json.loads(line) for p in (self.root/'data/logs/v15-patch-deploy').glob('*.jsonl') for line in p.read_text(encoding='utf-8').splitlines()]
        self.assertTrue(any(e.get('event')=='failure' for e in events))

    def body(self,*,before_fail=False,smoke_fail=False,rollback_busy=False,lock_busy=False):
        env={'cfg':{**self.cfg,'request_id':'a'*32,'trace_id':'fixture-trace'},'m':self.cfg['manifest'],
            'phase':'initial_checks','target':None,'transition':False,'lock':None,'data_mount':None,'sys':sys}
        captured=[];actions=[];current={'rollback':False,'switched':False,'override':None}
        def path(value):
            return self.root/'release' if value=='/home/zhaojy/burnroom-prod' else Path(value)
        def require(ok):
            if not ok:raise ValueError('fixture_guard')
        def inspect(stopped=False):
            r=dict(self.runtime)
            if current['switched']:
                r.update(image='rollback-fixture' if current['rollback'] else 'fixture-candidate',
                    image_id='sha256:old' if current['rollback'] else deploy.IMAGE_ID,
                    compose_files=self.runtime['compose_files']+','+current['override'])
            return 'container',r,str(self.root/'data'),True
        def command(args,**kwargs):
            actions.append(args)
            current.update(switched=True,rollback=str(args[-1]).endswith('rollback-image.override.yml'),override=str(args[-1]))
        def note(name):env['phase']=name
        smoke=MagicMock(side_effect=[RuntimeError('acceptance_fixture'),None] if smoke_fail else None)
        activity=MagicMock(side_effect=[None,None,None,RuntimeError('active task')] if rollback_busy else None)
        env.update(Path=path,require=require,inspect_app=inspect,activity=activity,note=note,
            compose_files_unchanged=MagicMock(),closed_options=MagicMock(),verify_install=MagicMock(),
            verify_backup_and_cpu=MagicMock(side_effect=ValueError('backup') if before_fail else None),
            fcntl=SimpleNamespace(LOCK_EX=2,LOCK_NB=4,flock=MagicMock(side_effect=BlockingIOError() if lock_busy else None)),
            command=command,compose=lambda override:['docker','compose',str(override)],smoke=smoke,
            digest=lambda p:'digest',finish=lambda value:captured.append(value))
        try:exec(compile(payload.BODY,'deployment-body-fixture','exec'),env)
        except SystemExit as exc:self.assertEqual(exc.code,2)
        return captured[-1],actions,env

    def test_body_pre_switch_guard_failure_never_recreates_or_rolls_back(self):
        result,actions,env=self.body(before_fail=True)
        self.assertFalse(result['transition_attempted']);self.assertFalse(result['rollback_performed'])
        self.assertEqual(actions,[]);self.assertTrue(env['lock'].closed)

    def test_body_success_one_app_switch_and_input_source_checks(self):
        result,actions,env=self.body()
        self.assertTrue(result['deployed']);self.assertFalse(result['render_enabled']);self.assertEqual(len(actions),1)
        self.assertEqual(env['verify_install'].call_count,2);self.assertTrue(env['lock'].closed)

    def test_body_failed_acceptance_rolls_back_only_application(self):
        result,actions,env=self.body(smoke_fail=True)
        self.assertTrue(result['transition_attempted']);self.assertTrue(result['rollback_performed']);self.assertTrue(result['rollback_verified'])
        self.assertEqual(len(actions),2);self.assertTrue(actions[-1][-1].endswith('rollback-image.override.yml'))
        self.assertEqual(env['verify_install'].call_args.args[-1],self.cfg['manifest']['old_source_sha256'])

    def test_body_active_task_blocks_rollback_and_requires_review(self):
        result,actions,env=self.body(smoke_fail=True,rollback_busy=True)
        self.assertFalse(result['rollback_performed']);self.assertTrue(result['rollback_requires_review'])
        self.assertEqual(len(actions),1)

    def test_body_busy_original_lock_stops_before_switch(self):
        result,actions,env=self.body(lock_busy=True)
        self.assertEqual(result['failed_stage'],'acquire_original_maintenance_lock');self.assertEqual(actions,[])

    def test_reused_helpers_compile_without_old_build_or_restore_actions(self):
        compile(deploy.HOST,'app-patch-host','exec')
        self.assertIn("'--no-deps'",payload.HELPERS);self.assertIn("'--no-build'",payload.HELPERS)
        self.assertIn("'--pull','never','app-server'",payload.HELPERS)
        for forbidden in ("'build'",'pg_restore','pg_dump',"'POST'",'run_reserved','unlink','chmod'):
            self.assertNotIn(forbidden,deploy.HOST)
        self.assertIn("lock=path.open('r')",deploy.HOST)
