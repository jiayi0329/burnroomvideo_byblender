"""CPU trial planner/guards with temporary fixtures, no real SSH/Docker."""
import base64
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from tools.integration import room8_v15_patch_trial as trial
from tools.integration import room8_v15_patch_review as review

class PatchTrial(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        for name,value in [('ROOT',self.root),('BASE',self.root/'output')]:
            p=patch.object(trial,name,value);p.start();self.addCleanup(p.stop)
        paths=['/fixture/compose-'+str(i)+'.yml' for i in range(5)]+['/fixture/close.yml']
        self.runtime={'image':'burnroom-app:v15-web-359bb469cd08','image_id':review.BASE_IMAGE_ID,
            'compose_files':','.join(paths),'working_dir':'/fixture','project':'fixture'}
        receipt={'mode':'close','window_configured':True,'render_enabled':False,'gpu_task_submitted':False,
            'database_modified':False,'actual_runtime':self.runtime,'base_compose_files':paths[:-1],
            'compose_sha256':dict.fromkeys(paths,review.digest(b'compose'))}
        manifest,raw=review.candidate(b'value=1\n',receipt,{review.MODULE:'0'*64})
        self.cfg={'scope':'candidate_build_cpu_trial_only','runtime':self.runtime,'compose_sha256':receipt['compose_sha256'],
            'candidate':base64.b64encode(raw).decode(),'candidate_sha256':review.digest(raw),'image':manifest['image'],
            'installation':manifest['expected_installation_sha256'],'trace_id':'fixture-trace',
            'backup_receipt_sha256':trial.BACKUP_SHA,'remote_backup_receipt_sha256':'c'*64,'data_mount':str(self.root/'data'),
            'files':{'fixture':'f'*64},'activity_probe':'probe-fixture'}

    def test_default_prepares_only_and_missing_approval_flags_never_ssh(self):
        with patch.object(trial,'configuration',return_value=self.cfg),patch.object(trial.subprocess,'run') as run:
            result=trial.main([])
            self.assertEqual(json.loads(Path(result['plan']).read_text()),trial.descriptor(self.cfg))
            self.assertFalse(result['cpu_trial_executed'])
            with self.assertRaises(SystemExit):trial.main(['--execute-approved-cpu-trial'])
            run.assert_not_called()

    def test_modified_plan_rejected_before_ssh(self):
        with patch.object(trial,'configuration',return_value=self.cfg),patch.object(trial.subprocess,'run') as run:
            result=trial.main([]);path=Path(result['plan']);path.write_text('{}')
            with self.assertRaisesRegex(ValueError,'plan changed'):
                trial.main(['--execute-approved-cpu-trial','--submissions-paused','--plan',str(path),'--plan-sha',result['plan_sha256']])
            run.assert_not_called()

    def test_changed_backup_hash_rejected_before_reading_other_receipts(self):
        path=self.root/'backup.json';path.write_text('{}')
        with patch.object(trial,'BACKUP',path),patch.object(trial.backup,'configuration',return_value=({},'')):
            with self.assertRaisesRegex(ValueError,'backup receipt changed'):trial.configuration()

    def test_remote_receipt_sha_binds_linux_writer_not_windows_local_copy(self):
        receipt={'backup_complete':True,'sha256':{'compose-6.yml':'a'*64}}
        linux=json.dumps(receipt,indent=2).encode('utf-8')
        windows=linux.replace(b'\n',b'\r\n')
        self.assertNotEqual(trial.sha(linux),trial.sha(windows))
        self.assertEqual(trial.remote_receipt_digest(receipt),trial.sha(linux))
        self.assertEqual(json.loads(linux),json.loads(windows))
        self.assertIn("safe_detail['actual_remote_receipt_sha256']==cfg['remote_backup_receipt_sha256']",trial.HOST)
        self.assertNotIn("replace(b'\\r\\n'",trial.HOST)

    def test_success_correlated_log_and_single_execution_marker(self):
        def run(args,**kwargs):
            self.assertEqual(args[0],'ssh');self.assertEqual(kwargs['timeout'],900)
            request=json.loads(kwargs['input'])
            result={'cpu_trial_complete':True,'runtime_unchanged':True,'inputs_unchanged':True,
                'trace_id':request['trace_id'],'backup_receipt_sha256':trial.BACKUP_SHA,
                'remote_backup_receipt_sha256':request['remote_backup_receipt_sha256'],
                'candidate_sha256':request['candidate_sha256'],'candidate_image':request['image'],
                'candidate_image_id':'sha256:fixture','gpu_used':False,'deployed':False,'production_rebuilt':False,
                'database_modified':False,'render_started':False}
            return SimpleNamespace(returncode=0,stdout=json.dumps(result))
        with patch.object(trial,'configuration',return_value=self.cfg),patch.object(trial.subprocess,'run',side_effect=run) as ssh:
            review_result=trial.main([])
            args=['--execute-approved-cpu-trial','--submissions-paused','--plan',review_result['plan'],'--plan-sha',review_result['plan_sha256']]
            result=trial.main(args);self.assertTrue(Path(result['report']).is_file())
            with self.assertRaises(FileExistsError):trial.main(args)
            ssh.assert_called_once()
        events=[json.loads(line) for p in (self.root/'data/logs/v15-patch-trial').glob('*.jsonl') for line in p.read_text(encoding='utf-8').splitlines()]
        self.assertTrue(any(e.get('stage')=='approved_cpu_trial_ssh' and e.get('event')=='success' for e in events))

    def test_timeout_is_unknown_no_automatic_retry_and_failure_log(self):
        with patch.object(trial,'configuration',return_value=self.cfg),patch.object(trial.subprocess,'run',side_effect=subprocess.TimeoutExpired('ssh',900)) as ssh:
            result=trial.main([])
            with self.assertRaisesRegex(RuntimeError,'outcome unknown'):
                trial.main(['--execute-approved-cpu-trial','--submissions-paused','--plan',result['plan'],'--plan-sha',result['plan_sha256']])
            self.assertEqual(len(list((self.root/'output').glob('launch-fix-cpu-execution-*/outcome-unknown.json'))),1)
            ssh.assert_called_once()
        events=[json.loads(line) for p in (self.root/'data/logs/v15-patch-trial').glob('*.jsonl') for line in p.read_text(encoding='utf-8').splitlines()]
        self.assertTrue(any(e.get('event')=='failure' for e in events))

    def host(self,cfg,query=None,flock=None):
        output=io.StringIO()
        fcntl=SimpleNamespace(flock=flock or MagicMock(),LOCK_EX=2,LOCK_NB=4)
        with patch.dict(sys.modules,{'fcntl':fcntl}),patch('sys.stdin',io.StringIO(json.dumps(cfg))),\
             redirect_stdout(output),patch('subprocess.check_output',side_effect=query) as commands,\
             patch('subprocess.run') as mutations:
            with self.assertRaises(SystemExit) as error:exec(compile(trial.HOST,'cpu-host-fixture','exec'),{})
            self.assertEqual(error.exception.code,2)
        return json.loads(output.getvalue()),commands,mutations

    def test_host_bad_candidate_sha_stops_before_docker(self):
        result,query,mutations=self.host({**self.cfg,'candidate_sha256':'0'*64})
        self.assertEqual(result['failed_stage'],'validate_configuration')
        query.assert_not_called();mutations.assert_not_called()

    def test_host_runtime_drift_stops_before_lock_or_build(self):
        labels={'com.docker.compose.project.config_files':self.runtime['compose_files'],
            'com.docker.compose.project':self.runtime['project'],'com.docker.compose.project.working_dir':self.runtime['working_dir']}
        result,query,mutations=self.host(self.cfg,['container','|'.join((json.dumps(labels),self.runtime['image'],'wrong','[]'))])
        self.assertEqual(result['failed_stage'],'verify_runtime_compose_inputs');mutations.assert_not_called()
        self.assertFalse(result['deployed'])

    def test_host_original_lock_busy_stops_before_backup_or_build(self):
        data=self.root/'data';data.mkdir();(data/'.room_animation_gpu.lock').write_text('')
        paths=[]
        for i in range(6):
            p=self.root/f'compose-{i}.yml';p.write_bytes(b'compose');paths.append(p.as_posix())
        runtime={**self.runtime,'compose_files':','.join(paths)}
        receipt={'mode':'close','window_configured':True,'render_enabled':False,'gpu_task_submitted':False,'database_modified':False,
            'actual_runtime':runtime,'base_compose_files':paths[:-1],'compose_sha256':dict.fromkeys(paths,review.digest(b'compose'))}
        # Keep the required sixth close path in the synthetic fixture.
        last=self.root/'close.yml';last.write_bytes(b'compose');paths[-1]=last.as_posix()
        runtime['compose_files']=','.join(paths);receipt['compose_sha256']=dict.fromkeys(paths,review.digest(b'compose'))
        _,raw=review.candidate(b'value=1\n',receipt,{review.MODULE:'0'*64})
        cfg={**self.cfg,'runtime':runtime,'compose_sha256':receipt['compose_sha256'],'candidate':base64.b64encode(raw).decode(),'candidate_sha256':review.digest(raw)}
        labels={'com.docker.compose.project.config_files':runtime['compose_files'],'com.docker.compose.project':'fixture','com.docker.compose.project.working_dir':'/fixture'}
        mounts=[{'Destination':'/app/data','Type':'bind','RW':True,'Source':str(data)}]
        activity={'activity':{'status_files_checked':10,'active_tasks':[],'invalid_status_files':0,'render_processes':0},'evidence_hashes':cfg['files']}
        result,query,mutations=self.host(cfg,['container','|'.join((json.dumps(labels),runtime['image'],runtime['image_id'],json.dumps(mounts))),json.dumps(activity)],MagicMock(side_effect=BlockingIOError()))
        self.assertEqual(result['failed_stage'],'acquire_original_maintenance_lock');mutations.assert_not_called()

    def test_payload_has_no_service_switch_and_stops_only_own_timed_out_trial(self):
        compile(trial.HOST,'host','exec')
        for forbidden in ("'compose'","'up'",'pg_restore',"'chmod'",'unlink','gpu_lock('):
            self.assertNotIn(forbidden,trial.HOST)
        self.assertIn("lock=path.open('r')",trial.HOST)
        self.assertIn('burnroom.cpu-trial.request',trial.HOST)
        self.assertLess(trial.HOST.index("require(owner==cfg['request_id'])"),trial.HOST.index("query(['docker','stop'"))
