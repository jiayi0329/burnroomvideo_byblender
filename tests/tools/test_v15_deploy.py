"""Local plans and extracted guard functions; no Docker, SSH or GPU execution."""
import ast,io,json,tempfile,unittest
from contextlib import redirect_stdout,redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,Mock
from tools.integration import room8_v15_deploy as deploy
from render_engine.jobs.operation_logging import bind_context

def functions(cfg=None):
    tree=ast.parse(deploy.HOST)
    module=ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef)],type_ignores=[])
    actual=deploy.configuration()
    env={'Path':Path,'json':json,'cfg':cfg or actual,'m':actual['manifest']}
    exec(compile(module,'guard-functions-only','exec'),env)
    return env

class AppUpdateReview(unittest.TestCase):
    def test_runtime_diagnosis_only_reads_metadata_even_when_runtime_differs(self):
        cfg=deploy.configuration()
        response={'readonly':True,'running_app_count':1,'deployed':False,'render_started':False,'runtime_mismatch_fields':['compose_files']}
        with tempfile.TemporaryDirectory() as folder,patch.object(deploy,'BASE',Path(folder)), \
            patch.object(deploy.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout=json.dumps(response))) as run:
            result=deploy.diagnose_runtime(cfg)
        self.assertEqual(result['runtime_mismatch_fields'],['compose_files'])
        self.assertNotIn('package',json.loads(run.call_args.kwargs['input']))
        self.assertNotIn('.Config.Env',deploy.RUNTIME_DIAGNOSE)
        self.assertNotIn("'up'",deploy.RUNTIME_DIAGNOSE)
    def test_default_plan_does_not_connect_or_claim_approval(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(deploy,'BASE',Path(folder)),patch.object(deploy.subprocess,'run') as run,redirect_stdout(io.StringIO()):
            value=deploy.main([])
        run.assert_not_called();self.assertFalse(value['deployment_approved'])

    def test_execute_missing_plan_or_pause_is_rejected_before_configuration(self):
        with patch.object(deploy,'configuration') as config,patch.object(deploy.subprocess,'run') as run,redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):deploy.main(['--execute-approved-app-update'])
        run.assert_not_called();config.assert_not_called()

    def test_package_and_file_list_drift_fail_closed(self):
        cfg=deploy.configuration();files=cfg['manifest']['source_sha256']
        with self.assertRaises(ValueError):deploy.validate_package(b'changed',files)
        import base64
        changed=dict(files);changed[next(iter(changed))]='0'*64
        with self.assertRaises(ValueError):deploy.validate_package(base64.b64decode(cfg['package']),changed)

    def test_review_descriptor_binds_package_backup_source_and_no_gpu(self):
        cfg=deploy.configuration();d=deploy.descriptor(cfg)
        self.assertEqual(d['package_sha256'],deploy.PACKAGE_SHA)
        self.assertEqual(d['backup_receipt_sha256'],deploy.BACKUP_SHA)
        self.assertFalse(d['gpu_authorized'])
        self.assertEqual(len(d['remote_payload_sha256']),64)

    def test_real_candidate_matches_remote_override_guard_and_head_is_readonly(self):
        import base64
        cfg=deploy.configuration();m=cfg['manifest']
        payload=deploy.validate_package(base64.b64decode(cfg['package']),m['source_sha256'])
        tree=ast.parse(deploy.HOST)
        checks=[n for n in ast.walk(tree) if isinstance(n,ast.Compare) and
            "payload['app-image.override.review.yml'].decode()" in ast.unparse(n.left)]
        self.assertEqual(len(checks),1)
        condition=ast.Expression(body=checks[0])
        self.assertTrue(eval(compile(condition,'actual-override-guard','eval'),{'payload':payload,'m':m}))
        self.assertIn("method='HEAD'",deploy.HOST)
        self.assertIn("response.headers.get('Accept-Ranges')=='bytes'",deploy.HOST)

    def test_changed_plan_never_opens_ssh(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(deploy,'BASE',Path(folder)),patch.object(deploy.subprocess,'run') as run:
            plan=Path(folder)/'plan.json';plan.write_text('{}',encoding='utf-8')
            with self.assertRaises(ValueError):deploy.main(['--execute-approved-app-update','--submissions-paused','--plan',str(plan),'--plan-sha',deploy.sha(plan)])
        run.assert_not_called()

    def test_compose_keeps_all_four_files_in_order_and_only_rebuilds_app(self):
        env=functions();cmd=env['compose'](Path('/review/override.yml'))
        files=[cmd[i+1] for i,v in enumerate(cmd) if v=='-f']
        self.assertEqual(files[:-1],env['m']['runtime']['compose_files'].split(','))
        self.assertEqual(cmd[-1],'app-server')
        self.assertIn('--no-deps',cmd);self.assertIn('--no-build',cmd)
        self.assertEqual(cmd[cmd.index('--pull')+1],'never')

    def test_active_task_or_changed_evidence_rejects_activity_gate(self):
        import base64
        env=functions();env['base64']=base64
        evidence=env['m']['evidence_hashes']
        good={'activity':{'status_files_checked':1,'active_tasks':[],'invalid_status_files':0,'render_processes':0},'evidence_hashes':evidence}
        for change in ({'active_tasks':['job']},{'invalid_status_files':1},{'render_processes':1}):
            env['command']=Mock(return_value=json.dumps({**good,'activity':{**good['activity'],**change}}))
            with self.assertRaises(ValueError):env['activity']('fixture-container')
        env['command']=Mock(return_value=json.dumps({**good,'evidence_hashes':{}}))
        with self.assertRaises(ValueError):env['activity']('fixture-container')

    def test_changed_compose_is_rejected(self):
        env=functions();env['digest']=lambda _: '0'*64
        with self.assertRaises(ValueError):env['compose_files_unchanged']()

    def test_live_acceptance_rejects_open_render_gates(self):
        env=functions();env['cfg']['accept_v15']=True
        profile={'enabled':False,'code_available':True,'baseline_id':'room8-v15-18s-movie03','fps':24,'frame_count':432,'resolution':[1280,720]}
        good={'direct_final_enabled':False,'render_enabled':False,'profiles':{'v15':profile}}
        env['time']=SimpleNamespace(sleep=lambda _: None)
        env['get']=Mock(return_value=good);env['wait_api']()
        for value in ({**good,'render_enabled':True},{**good,'profiles':{'v15':{**profile,'enabled':True}}}):
            env['get']=Mock(return_value=value)
            with self.assertRaises(RuntimeError):env['wait_api']()

    def test_mount_drift_is_rejected_and_lock_precedes_switch(self):
        env=functions();runtime=env['m']['runtime']
        labels={'com.docker.compose.project.config_files':runtime['compose_files'],
            'com.docker.compose.project.working_dir':runtime['working_dir'],'com.docker.compose.project':runtime['project']}
        mount={'Destination':'/app/data','Type':'bind','Source':'/data/zhaojy/burnroom-data/app-data','RW':False}
        raw='|'.join([json.dumps(labels),runtime['image'],runtime['image_id'],json.dumps([mount]),'true'])
        env['command']=Mock(side_effect=['fixture-id',raw])
        with self.assertRaises(ValueError):env['inspect_app']()
        self.assertLess(deploy.HOST.index('fcntl.flock'),deploy.HOST.index("transition=True"))

    def test_binding_change_is_rejected_before_remote_execution(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(deploy,'BINDING',Path(folder)/'binding.json'):
            deploy.BINDING.write_text('{}',encoding='utf-8')
            with self.assertRaises(ValueError):deploy.configuration()

    def test_readonly_asset_check_rejects_external_origin_and_wrong_bytes(self):
        import hashlib,urllib.request
        env=functions();env.update(urllib=__import__('urllib'),hashlib=hashlib,http_checks=[])
        asset={'id':1,'size_bytes':3,'sha256':hashlib.sha256(b'abc').hexdigest()}
        env['get']=Mock(return_value={'url':'http://untrusted.example:9000/object?signature=private'})
        with self.assertRaises(ValueError):env['asset_bytes'](asset)
        env['get']=Mock(return_value={'url':'http://172.25.76.201:9000/object?signature=private'})
        response=Mock();response.__enter__=Mock(return_value=response);response.__exit__=Mock(return_value=False)
        response.status=200;response.read.return_value=b'bad'
        opener=Mock();opener.open.return_value=response
        with patch.object(urllib.request,'build_opener',return_value=opener):
            with self.assertRaises(ValueError):env['asset_bytes'](asset)
            response.read.return_value=b'abc';env['asset_bytes'](asset)
        self.assertEqual(env['http_checks'][0]['sha256_verified'],True)
        self.assertNotIn('signature',json.dumps(env['http_checks']))

    def test_image_source_hash_mismatch_rejected(self):
        env=functions();env['command']=Mock(return_value='{}')
        with self.assertRaises(ValueError):env['source_hashes'](image='fixture-image')

    def test_remote_payload_has_shared_nonblocking_lock_and_safe_rollback(self):
        compile(deploy.HOST,'payload','exec')
        self.assertIn("'.room_animation_gpu.lock'",deploy.HOST)
        self.assertIn('fcntl.LOCK_EX|fcntl.LOCK_NB',deploy.HOST)
        self.assertIn('finally:',deploy.HOST)
        self.assertIn('maintenance_handle.close()',deploy.HOST)
        self.assertIn("maintenance_handle=lock.open('r',encoding='utf-8')",deploy.HOST)
        self.assertNotIn("lock.open('a+'",deploy.HOST)
        self.assertIn("activity(current if running else None)",deploy.HOST)
        self.assertIn("rollback_requires_review",deploy.HOST)
        self.assertNotIn("'POST'",deploy.HOST)
        self.assertIn("'--runtime','runc'",deploy.HOST)
        self.assertIn("profile['enabled'] is False",deploy.HOST)

    def test_unknown_ssh_outcome_preserved_without_retry_and_correlated_failure(self):
        import subprocess
        cfg=deploy.configuration();cfg.update(request_id='fixture-request',trace_id='fixture-trace')
        events=[]
        with tempfile.TemporaryDirectory() as folder,patch.object(deploy,'BASE',Path(folder)), \
             patch.object(deploy.subprocess,'run',side_effect=subprocess.TimeoutExpired('ssh',1)) as run, \
             bind_context(trace_id='fixture-trace',sink=SimpleNamespace(write=events.append)):
            with self.assertRaises(RuntimeError):deploy.execute(cfg)
            self.assertEqual(len(list(Path(folder).rglob('outcome-unknown.json'))),1)
        self.assertEqual(run.call_count,1)
        self.assertTrue(any(e.get('event')=='failure' and e.get('trace_id')=='fixture-trace' for e in events))

    def test_success_receipt_requires_closed_scope_and_actual_source_identity(self):
        cfg=deploy.configuration()
        result={'deployed':True,'production_endpoint_verified':True,'inputs_unchanged':True,
            'gpu_used':False,'database_modified':False,'gpu_tasks_authorized':False,
            'public_deployment_authorized':False,'rollback_performed':False,
            'image':cfg['manifest']['image'],'source_sha256':cfg['manifest']['source_sha256']}
        self.assertTrue(deploy.successful_receipt(result,cfg))
        for change in ({'gpu_used':True},{'database_modified':True},{'image':'other'},
            {'source_sha256':{}},{'inputs_unchanged':False},{'rollback_performed':True}):
            self.assertFalse(deploy.successful_receipt({**result,**change},cfg))

if __name__=='__main__':unittest.main()
