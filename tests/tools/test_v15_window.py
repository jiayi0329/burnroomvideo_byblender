"""Environment window guards only; no real SSH, service recreation or GPU."""
import ast,io,json,tempfile,unittest
from contextlib import redirect_stdout,redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from tools.integration import room8_v15_window as window
from render_engine.jobs.operation_logging import bind_context

def functions(cfg):
    tree=ast.parse(window.HOST)
    module=ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef)],type_ignores=[])
    env={'cfg':cfg,'Path':Path,'json':json}
    exec(compile(module,'window-functions-only','exec'),env);return env

class EnvironmentWindow(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        base=Path(self.temp.name).resolve();candidate=base/'candidate';candidate.mkdir()
        (candidate/'app-image.override.review.yml').write_text('fixture-closed-override',encoding='utf-8')
        old_paths=[f'/review/compose-{i}.yml' for i in range(1,5)]
        old_runtime={'image':'fixture-old','image_id':'fixture-old-id','compose_files':','.join(old_paths),
            'working_dir':'/review/install','project':'fixture-project'}
        source_files={'fixture_source.py':'1'*64}
        original={'manifest':{'runtime':old_runtime,'compose_sha256':{p:'0'*64 for p in old_paths},
            'evidence_hashes':{'fixture-input':'2'*64},'source_sha256':source_files,'image':'fixture-v15'}}
        deployed=base/'deployed.json'
        deployed.write_text(json.dumps({'deployed':True,'production_endpoint_verified':True,'inputs_unchanged':True,
            'gpu_used':False,'database_modified':False,'gpu_tasks_authorized':False,'public_deployment_authorized':False,
            'rollback_performed':False,'image':'fixture-v15','image_id':'sha256:9d276a88e00844438dee5c6143963b13d48ab0eb10242680d720d45164102de0',
            'source_sha256':source_files,'compose_files':','.join(old_paths+['/review/closed.yml'])}),encoding='utf-8')
        task=base/'task.json';task.write_text(json.dumps({'submission_draft':{'scene_code':'fixture','room_id':'Room8','asset_version':'fixture','layout_version_id':1}}),encoding='utf-8')
        evidence=base/'reviews';binding=evidence/'backup-bound-dafc70db338a46aaae321d9c8ab68594/binding.json'
        binding.parent.mkdir(parents=True);binding.write_text(json.dumps({'candidate_tar':str(candidate/'candidate.tar.gz')}),encoding='utf-8')
        for name,value in [('BASE',evidence),('TASK',task),('TASK_SHA',window.sha(task)),('DEPLOY',deployed),('configuration',lambda:original)]:
            patcher=patch.object(window,name,value);patcher.start();self.addCleanup(patcher.stop)

    def test_enable_config_pins_current_image_five_compose_and_private_root(self):
        c=window.config()
        self.assertEqual(len(c['base_compose_files']),5)
        self.assertEqual(set(c['compose_sha256']),set(c['base_compose_files']))
        self.assertEqual(c['runtime']['image_id'],'sha256:9d276a88e00844438dee5c6143963b13d48ab0eb10242680d720d45164102de0')
        self.assertIn('/evidence/code',c['overrides']['enable.yml'])
        self.assertIn('ROOM_JOB_V15_ENABLED: "0"',c['overrides']['close.yml'])

    def test_default_creates_only_review_and_logs_no_ssh(self):
        c=window.config();events=[]
        with tempfile.TemporaryDirectory() as folder,patch.object(window,'BASE',Path(folder)), \
            patch.object(window,'config',return_value=c),patch.object(window.subprocess,'run') as run, \
            patch.object(window,'JsonlSink',return_value=SimpleNamespace(write=events.append)),redirect_stdout(io.StringIO()):
            result=window.main([])
        run.assert_not_called();self.assertFalse(result['activation_approved'])
        self.assertTrue(any(e.get('operation')=='room.v15.window' and e.get('event')=='success' for e in events))

    def test_execution_missing_approval_plan_stops_before_config(self):
        with patch.object(window,'config') as config,patch.object(window.subprocess,'run') as run,redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):window.main(['--execute-approved-window'])
        config.assert_not_called();run.assert_not_called()

    def test_close_requires_real_bound_enable_receipt(self):
        with self.assertRaises(ValueError):window.config('close')
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'fixture.json';p.write_text('{}',encoding='utf-8')
            with self.assertRaises(ValueError):window.config('close',p,window.sha(p))

    def test_close_preserves_base_compose_and_rejects_altered_window_receipt(self):
        import hashlib
        c=window.config();original=window.BASE
        extra='/home/zhaojy/burnroom-prod/v15-window-fixture/enable.yml'
        r={'_test_fixture':True,'window_configured':True,'mode':'enable','render_enabled':True,
            'actual_runtime':{**c['runtime'],'compose_files':','.join(c['base_compose_files'])+','+extra},
            'base_compose_files':c['base_compose_files'],'base_compose_sha256':c['compose_sha256'],
            'compose_sha256':{**c['compose_sha256'],extra:hashlib.sha256(c['overrides']['enable.yml'].encode()).hexdigest()}}
        with tempfile.TemporaryDirectory() as folder,patch.object(window,'BASE',Path(folder)):
            binding=window.BASE/'backup-bound-dafc70db338a46aaae321d9c8ab68594/binding.json'
            binding.parent.mkdir();binding.write_bytes((original/'backup-bound-dafc70db338a46aaae321d9c8ab68594/binding.json').read_bytes())
            path=window.BASE/'fixture-receipt.json';path.write_text(json.dumps(r),encoding='utf-8')
            closed=window.config('close',path,window.sha(path))
            self.assertEqual(closed['base_compose_files'],c['base_compose_files'])
            r['compose_sha256'][extra]='0'*64;path.write_text(json.dumps(r),encoding='utf-8')
            with self.assertRaises(ValueError):window.config('close',path,window.sha(path))

    def test_only_app_environment_is_changed(self):
        c=window.config();env=functions(c)
        command=env['compose'](Path('/review/enable.yml'))
        files=[command[i+1] for i,v in enumerate(command) if v=='-f']
        self.assertEqual(files[:-1],c['base_compose_files'])
        self.assertEqual(command[-1],'app-server')
        self.assertIn('--no-deps',command);self.assertIn('--no-build',command)
        self.assertNotIn("method='POST'",window.HOST)
        self.assertNotIn('docker build',window.HOST)

    def test_activity_or_private_input_drift_prevents_close_or_enable(self):
        import base64
        c=window.config();env=functions(c);env['base64']=base64
        response={'activity':{'status_files_checked':1,'active_tasks':['fixture'],'invalid_status_files':0,'render_processes':0},'evidence_hashes':c['files']}
        env['command']=Mock(return_value=json.dumps(response))
        with self.assertRaises(ValueError):env['activity']('fixture-container')

    def test_original_readonly_lock_is_acquired_before_recreation(self):
        self.assertIn("lock=path.open('r')",window.HOST)
        self.assertIn('fcntl.LOCK_EX|fcntl.LOCK_NB',window.HOST)
        self.assertLess(window.HOST.index('fcntl.flock'),window.HOST.index('switched=True'))
        compile(window.HOST,'window-payload','exec')

    def test_unknown_outcome_is_not_retried_and_logs_failure(self):
        import subprocess
        c=window.config();events=[]
        with tempfile.TemporaryDirectory() as folder,patch.object(window,'BASE',Path(folder)), \
            patch.object(window.subprocess,'run',side_effect=subprocess.TimeoutExpired('ssh',1)) as run, \
            patch.object(window,'JsonlSink',return_value=SimpleNamespace(write=events.append)):
            with self.assertRaises(RuntimeError):window.execute(c)
            self.assertEqual(len(list(Path(folder).rglob('outcome-unknown.json'))),1)
        self.assertEqual(run.call_count,1)
        self.assertTrue(any(e.get('event')=='failure' for e in events))

if __name__=='__main__':unittest.main()
