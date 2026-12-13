"""Output-adapter final plan, exact eight-Compose preservation and rollback gates.

SSH, process and Linux lock control flow use offline fixtures only.
"""
import ast,io,json,subprocess,tempfile,unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from tools.integration import room8_v15_execution_deploy as deploy,v15_patch_deploy_payload as payload
from tests.tools import test_v15_patch_deploy as legacy

class ExecutionDeployTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name).resolve()
        for name,value in [('ROOT',self.root),('BASE',self.root/'reviews')]:
            p=patch.object(deploy,name,value);p.start();self.addCleanup(p.stop)
        runtime={'image':'old-image','image_id':'sha256:old','compose_files':','.join('/fixture/'+str(i) for i in range(8)),
            'working_dir':'/fixture/work','project':'fixture'}
        self.cfg={'scope':'app_server_patch_only_and_guarded_rollback','manifest':{'runtime':runtime,
            'image':'new-image','image_id':deploy.IMAGE_ID,'source_sha256':{'adapter':'new'}},'override':'closed override'}

    def test_default_never_ssh_and_explicit_approval_requires_plan(self):
        with patch.object(deploy,'configuration',return_value=self.cfg),patch.object(deploy.subprocess,'run') as run,redirect_stdout(io.StringIO()):
            value=deploy.main([]);self.assertFalse(value['deployed']);self.assertTrue(Path(value['plan']).is_file())
            with self.assertRaises(SystemExit):deploy.main(['--execute-approved-app-update'])
            run.assert_not_called()

    def test_changed_plan_rejected_before_ssh(self):
        with patch.object(deploy,'configuration',return_value=self.cfg),patch.object(deploy.subprocess,'run') as run,redirect_stdout(io.StringIO()):
            value=deploy.main([]);Path(value['plan']).write_text('{}')
            with self.assertRaises(ValueError):deploy.main(['--execute-approved-app-update','--submissions-paused','--plan',value['plan'],'--plan-sha',value['plan_sha256']])
            run.assert_not_called()

    def test_cpu_guard_requires_actual_candidate_and_real_prepare(self):
        cfg={'image':'candidate','candidate_sha256':'package','remote_backup_receipt_sha256':'remote'}
        value={'cpu_trial_complete':True,'runtime_unchanged':True,'inputs_unchanged':True,
            **dict.fromkeys(('gpu_used','deployed','production_rebuilt','database_modified','render_started'),False),
            'candidate_image_id':deploy.IMAGE_ID,'candidate_image':'candidate','candidate_sha256':'package',
            'backup_receipt_sha256':deploy.trial.BACKUP_SHA,'remote_backup_receipt_sha256':'remote',
            'trial':{**dict.fromkeys(('cpu_trial_complete','cpu_prepare_passed','original_scene_guard_verified','source_guards_verified'),True),
                'installation_files_verified':172,'frozen_source_files':75,
                **dict.fromkeys(('gpu_used','render_started','database_accessed','production_code_replaced'),False)}}
        deploy.verify_cpu(value,cfg)
        for changes in ({'candidate_image_id':'wrong'},{'gpu_used':True},{'trial':{**value['trial'],'cpu_prepare_passed':False}}):
            with self.assertRaises(ValueError):deploy.verify_cpu({**value,**changes},cfg)

    def test_remote_receipt_representation_is_separate_from_local_bytes(self):
        value={'cpu_trial_complete':True,'remote_receipt':'/private/receipt.json'}
        content=deploy.remote_cpu_content(value)
        self.assertNotIn('remote_receipt',content);self.assertIn('remote_receipt',value)
        self.assertNotEqual(deploy.sha(json.dumps(content,indent=2).encode()),deploy.sha(json.dumps(value,indent=2).encode()))

    def result(self,cfg):
        return {'deployed':True,'deployment_approved':True,'production_endpoint_verified':True,'inputs_unchanged':True,
            **dict.fromkeys(('rollback_performed','render_enabled','gpu_used','database_modified','gpu_tasks_authorized','public_deployment_authorized'),False),
            'image':cfg['manifest']['image'],'image_id':deploy.IMAGE_ID,'source_sha256':cfg['manifest']['source_sha256'],
            'cpu_receipt_sha256':deploy.CPU_SHA,'backup_receipt_sha256':deploy.trial.BACKUP_SHA,'trace_id':cfg['trace_id'],
            'compose_files':cfg['manifest']['runtime']['compose_files']+',/home/zhaojy/burnroom-prod/v15-patch-update-'+cfg['request_id']+'/app-image.override.review.yml'}

    def test_success_is_logged_and_repeat_cannot_switch_again(self):
        def reply(args,**kwargs):
            self.assertEqual(args[0],'ssh');cfg=json.loads(kwargs['input'])
            return SimpleNamespace(returncode=0,stdout=json.dumps(self.result(cfg)))
        with patch.object(deploy,'configuration',return_value=self.cfg),patch.object(deploy.subprocess,'run',side_effect=reply) as run,redirect_stdout(io.StringIO()):
            value=deploy.main([]);args=['--execute-approved-app-update','--submissions-paused','--plan',value['plan'],'--plan-sha',value['plan_sha256']]
            self.assertTrue(deploy.main(args)['deployed'])
            with self.assertRaises(FileExistsError):deploy.main(args)
            run.assert_called_once()
        self.assertTrue(any(e.get('stage')=='approved_application_update' and e['event']=='success' for e in self.events()))

    def events(self):
        return [json.loads(s) for p in (self.root/'data/logs/v15-execution-deploy').glob('*.jsonl') for s in p.read_text().splitlines()]

    def test_unknown_result_preserves_marker_and_failure_log(self):
        with patch.object(deploy,'configuration',return_value=self.cfg),patch.object(deploy.subprocess,'run',side_effect=subprocess.TimeoutExpired('ssh',900)) as run,redirect_stdout(io.StringIO()):
            value=deploy.main([])
            with self.assertRaisesRegex(RuntimeError,'outcome unknown'):deploy.main(['--execute-approved-app-update','--submissions-paused','--plan',value['plan'],'--plan-sha',value['plan_sha256']])
            run.assert_called_once();self.assertEqual(len(list(deploy.BASE.rglob('outcome-unknown.json'))),1)
        self.assertTrue(any(e['event']=='failure' for e in self.events()))

    def test_compose_helper_preserves_eight_files_and_only_targets_app(self):
        node=next(n for n in ast.parse(payload.HELPERS).body if isinstance(n,ast.FunctionDef) and n.name=='compose')
        ns={'m':self.cfg['manifest']};exec(compile(ast.Module(body=[node],type_ignores=[]),'compose','exec'),ns)
        command=ns['compose']('/new/override.yml')
        actual=[command[i+1] for i,x in enumerate(command) if x=='-f']
        self.assertEqual(actual,self.cfg['manifest']['runtime']['compose_files'].split(',')+['/new/override.yml'])
        self.assertEqual(command[-1],'app-server');self.assertIn('--no-deps',command);self.assertIn('--no-build',command)

    def test_unchanged_remote_payload_keeps_rollback_gates(self):
        self.assertEqual(deploy.HOST,payload.HOST)
        for options,expected_actions,rolled_back in [({},1,False),({'smoke_fail':True},2,True),
                ({'smoke_fail':True,'rollback_busy':True},1,False),({'lock_busy':True},0,False)]:
            case=legacy.PatchDeploy(methodName='runTest');case.setUp()
            try:
                case.runtime['compose_files']=','.join('/fixture/c'+str(i) for i in range(8))
                value,actions,_=case.body(**options)
                self.assertEqual(len(actions),expected_actions);self.assertEqual(value['rollback_performed'],rolled_back)
            finally:case.doCleanups()

if __name__=='__main__':unittest.main()
