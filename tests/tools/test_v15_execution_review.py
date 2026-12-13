"""Offline review/inspection control flow, no SSH, Docker, SQL or rendering."""
import base64,io,json,subprocess,tarfile,tempfile,unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from tools.integration import room8_v15_execution_review as review
from tools.integration.v15_execution_cpu import CPU_SOURCE

class ExecutionReviewTests(unittest.TestCase):
    def fixture(self):
        base=['/home/fixture/base-'+str(i)+'.yml' for i in range(7)]
        enabled='/home/zhaojy/burnroom-prod/v15-window-'+'a'*32+'/enable.yml'
        runtime={'image':'burnroom-app:fixture','image_id':'sha256:'+'b'*64,
            'compose_files':','.join(base),'project':'fixture','working_dir':'/home/fixture'}
        return {'runtime':runtime,'enabled_runtime':{**runtime,'compose_files':','.join(base+[enabled])},
            'compose_sha256':dict.fromkeys(base,review.sha(b'compose')),
            'enabled_compose_sha256':dict.fromkeys(base+[enabled],review.sha(b'compose')),
            'closed_override_sha256':review.sha(b'compose'),
            'installation':{review.MODULE:'0'*64},'files':{'fixture.json':'c'*64},
            'activity_probe':'offline-activity-fixture','private_root':'/app/data/private',
            'failed_job':review.FAILED_JOB}

    def test_candidate_only_replaces_adapter_and_is_deterministic(self):
        cfg=self.fixture();m,raw=review.candidate(cfg,b'# local adapter\n')
        self.assertEqual(raw,review.candidate(cfg,b'# local adapter\n')[1])
        with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as archive:
            self.assertEqual(set(archive.getnames()),{'Dockerfile.review','patch-manifest.json','install/'+review.MODULE})
            self.assertTrue(all(p.isfile() for p in archive.getmembers()))
            dockerfile=archive.extractfile('Dockerfile.review').read()
        self.assertNotIn(b'RUN ',dockerfile);self.assertIn(b'ROOM_JOB_RENDER_ENABLED=0',dockerfile)
        self.assertEqual(set(m['changed_files']),{review.MODULE})
        self.assertFalse(m['frozen_visual_sources_changed']);self.assertFalse(m['render_authorized'])

    def test_unchanged_or_invalid_adapter_rejected(self):
        cfg=self.fixture();source=b'pass\n';cfg['installation'][review.MODULE]=review.sha(source)
        with self.assertRaises(ValueError):review.candidate(cfg,source)
        with self.assertRaises(SyntaxError):review.candidate(cfg,b'def broken(')

    def test_cpu_trial_is_confined_and_reaches_real_frozen_prepare(self):
        args=review.cpu_command('candidate',{'trace_id':'offline'})
        for item in ('--read-only','none','runc','--memory','4g','NVIDIA_VISIBLE_DEVICES=void'):
            self.assertIn(item,args)
        self.assertIn('type=bind,source=/data/zhaojy/burnroom-data/app-data,target=/app/data,readonly',args)
        self.assertEqual(json.loads(base64.b64decode(args[-1])),{'trace_id':'offline'})
        self.assertNotIn('--gpus',args);self.assertNotIn('--privileged',args)
        compile(CPU_SOURCE,'cpu-source','exec')
        self.assertIn('from experiments.story18_prepare import prepare',CPU_SOURCE)
        self.assertIn('runtime.prepare_execution(job,spec,code)',CPU_SOURCE)
        self.assertIn('original_scene_guard_missing',CPU_SOURCE)
        self.assertNotIn('story18_runner',CPU_SOURCE)

    def host(self,mode='enabled',*,busy=False,drift=False):
        cfg=self.fixture();actual=dict(cfg['enabled_runtime'])
        if mode=='closed':
            actual={**cfg['runtime'],'compose_files':cfg['runtime']['compose_files']+',/home/zhaojy/burnroom-prod/v15-window-'+'c'*32+'/close.yml'}
        if drift:actual['image_id']='unexpected'
        labels={'com.docker.compose.project.config_files':actual['compose_files'],
            'com.docker.compose.project.working_dir':actual['working_dir'],
            'com.docker.compose.project':actual['project']}
        activity={'activity':{'active_tasks':['busy-job'] if busy else [],'invalid_status_files':0,'render_processes':0},'free_bytes':100000000000}
        info={'installation_files_verified':172,'failed_job_state':'failed','failed_job_sha256':{},
            'render_enabled':mode=='enabled','v15_enabled':mode=='enabled',
            'private_root_empty':mode=='closed','private_root_matches':mode=='enabled'}
        replies=['container','|'.join((json.dumps(labels),actual['image'],actual['image_id'])),json.dumps(activity),json.dumps(info)]
        output=io.StringIO()
        with patch('sys.stdin',io.StringIO(json.dumps(cfg))),redirect_stdout(output),\
             patch('subprocess.check_output',side_effect=replies) as query,\
             patch.object(Path,'read_bytes',return_value=b'compose'):
            try:exec(compile(review.READONLY_HOST,'host','exec'),{})
            except SystemExit as exc:self.assertEqual(exc.code,2)
        return json.loads(output.getvalue()),query.call_count

    def test_readonly_inspection_reports_open_without_claiming_closed(self):
        value,calls=self.host()
        self.assertEqual(calls,4);self.assertEqual(value['window_state'],'enabled')
        self.assertFalse(value['submission_gates_closed']);self.assertFalse(value['remote_files_written'])

    def test_readonly_inspection_accepts_only_hash_verified_closed_override(self):
        value,calls=self.host('closed')
        self.assertTrue(value['submission_gates_closed']);self.assertEqual(value['window_state'],'closed_override')
        self.assertEqual(len(value['compose_sha256']),8)

    def test_busy_or_drift_stops_before_further_probe(self):
        for kwargs,stage,calls in [({'busy':True},'protected_inputs_and_activity',3),
                                    ({'drift':True},'runtime_identity',2)]:
            value,observed=self.host(**kwargs)
            self.assertTrue(value['inspection_failed']);self.assertEqual(value['failed_stage'],stage)
            self.assertEqual(observed,calls)

    def test_default_prepares_only_and_logs_success(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(review,'ROOT',Path(tmp)),\
             patch.object(review,'configuration',return_value=self.fixture()),\
             patch.object(review,'prepare',return_value={'deployment_executable':False}) as prepare,\
             patch.object(review,'inspect_runtime') as inspect,patch.object(review.subprocess,'run') as run:
            with redirect_stdout(io.StringIO()):result=review.main([])
            self.assertFalse(result['deployment_executable']);prepare.assert_called_once();inspect.assert_not_called();run.assert_not_called()
            events=[json.loads(s) for p in (Path(tmp)/'data/logs/v15-execution-review').glob('*.jsonl') for s in p.read_text().splitlines()]
            self.assertTrue(any(e['event']=='success' and e['operation']=='room.v15.execution_review' for e in events))

    def test_unknown_ssh_outcome_is_retained_and_not_retried(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(review,'BASE',Path(tmp)),\
             patch.object(review.subprocess,'run',side_effect=subprocess.TimeoutExpired('ssh',240)) as run:
            with self.assertRaisesRegex(RuntimeError,'no automatic retry'):review.inspect_runtime(self.fixture())
            run.assert_called_once();self.assertEqual(len(list(Path(tmp).rglob('inspection-unknown.json'))),1)

    def test_configuration_failure_is_logged_without_remote_action(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(review,'ROOT',Path(tmp)),\
             patch.object(review,'configuration',side_effect=ValueError('review drift')),\
             patch.object(review.subprocess,'run') as run:
            with self.assertRaises(ValueError):review.main([])
            run.assert_not_called()
            events=[json.loads(s) for p in (Path(tmp)/'data/logs/v15-execution-review').glob('*.jsonl') for s in p.read_text().splitlines()]
            self.assertTrue(any(e['event']=='failure' for e in events))

    def test_generated_materials_remain_blocked_and_all_execution_files_are_hashed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);module=root/review.MODULE;module.parent.mkdir(parents=True);module.write_bytes(b'pass\n')
            with patch.object(review,'ROOT',root),patch.object(review,'BASE',root/'reviews'),\
                 patch('experiments.story18_package.verify_sources',return_value={'source_files':{}}),\
                 patch.object(review.subprocess,'run') as run:
                result=review.prepare(self.fixture())
            run.assert_not_called();self.assertFalse(result['deployment_executable'])
            path=Path(result['review']);value=json.loads(path.read_text())
            self.assertFalse(value['backup_bound']);self.assertFalse(value['cpu_trial_executed'])
            for name,h in value['files_sha256'].items():self.assertEqual(review.sha((path.parent/name).read_bytes()),h)
            deployment=json.loads((path.parent/'deployment.review.json').read_text())
            self.assertIsNone(deployment['actual_closed_runtime']);self.assertIsNone(deployment['candidate_image_id'])
            self.assertFalse(deployment['executable']);self.assertFalse(deployment['database_restore_allowed'])

    def test_readonly_payload_has_no_remote_mutations_or_full_environment_dump(self):
        compile(review.READONLY_HOST,'readonly','exec')
        for forbidden in ('write_text','write_bytes','unlink','chmod','docker compose','docker build','POST','os.environ'):
            self.assertNotIn(forbidden,review.READONLY_HOST)

    def closed_fixture(self):
        cfg=self.fixture();name='/home/zhaojy/burnroom-prod/v15-window-'+'d'*32+'/close.yml'
        value={'mode':'close','window_configured':True,'render_enabled':False,'rollback_to_closed':False,
            'gpu_task_submitted':False,'database_modified':False,'actual_runtime':{
                **cfg['runtime'],'compose_files':cfg['runtime']['compose_files']+','+name},
            'base_compose_files':cfg['runtime']['compose_files'].split(','),
            'base_compose_sha256':cfg['compose_sha256'],
            'compose_sha256':{**cfg['compose_sha256'],name:review.sha(review.override(cfg['runtime']['image'],False).encode())}}
        return cfg,value

    def test_closed_binding_preserves_all_eight_actual_compose_files(self):
        cfg,value=self.closed_fixture();runtime,hashes=review.validate_closed(cfg,value)
        self.assertEqual(len(hashes),8);self.assertEqual(runtime,value['actual_runtime'])

    def test_closed_binding_rejects_enabled_rollback_or_image_drift(self):
        for key,bad in [('render_enabled',True),('rollback_to_closed',True),('database_modified',True),('gpu_task_submitted',True)]:
            cfg,value=self.closed_fixture();value[key]=bad
            with self.assertRaises(ValueError):review.validate_closed(cfg,value)
        cfg,value=self.closed_fixture();value['actual_runtime']['image_id']='unexpected'
        with self.assertRaises(ValueError):review.validate_closed(cfg,value)

    def test_closed_binding_rejects_compose_hash_or_order_drift(self):
        cfg,value=self.closed_fixture();value['compose_sha256'][next(iter(value['compose_sha256']))]='0'*64
        with self.assertRaises(ValueError):review.validate_closed(cfg,value)
        cfg,value=self.closed_fixture();value['actual_runtime']['compose_files']=','.join(reversed(value['actual_runtime']['compose_files'].split(',')))
        with self.assertRaises(ValueError):review.validate_closed(cfg,value)

if __name__=='__main__':unittest.main()
