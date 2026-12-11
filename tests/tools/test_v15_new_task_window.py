"""New independent task window: seven/eight Compose and missing-key gates only."""
import io,json,subprocess,tempfile,unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from tools.integration import room8_v15_new_task_window as window

class NewWindow(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve();base=self.root/'review';base.mkdir()
        self.paths=[f'/fixture/compose-{i}.yml' for i in range(7)]
        self.runtime={'image':'fixture-patched-image','image_id':window.deployed.IMAGE_ID,'compose_files':','.join(self.paths),'project':'fixture','working_dir':'/fixture/app'}
        self.current={'runtime':self.runtime,'compose_sha256':dict.fromkeys(self.paths,'a'*64),'files':{'fixture/input':'b'*64},'activity_probe':'fixture-probe'}
        decision={'old_key_available':False,'old_key_binding_proven':False,'old_key_replay_allowed':False,'new_key_generated':False,
            'task_submitted':False,'gpu_authorized':False,'next_task_draft':{'scene_code':'fixture','room_id':'Room8','asset_version':'v1','layout_version_id':7}}
        missing=base/'missing.json';missing.write_text(json.dumps(decision),encoding='utf-8')
        for name,value in [('ROOT',self.root),('BASE',base),('MISSING',missing),('MISSING_SHA',window.sha(missing.read_bytes()))]:
            p=patch.object(window,name,value);p.start();self.addCleanup(p.stop)
        for module,name,value in [(window.pending,'configuration',lambda:self.current),(window.deployed,'configuration',lambda:{'manifest':{'source_sha256':{'fixture.py':'c'*64}}})]:
            p=patch.object(module,name,value);p.start();self.addCleanup(p.stop)
        for name in ('frontend/local/submission-reservation.ts','frontend/local/readonly-proxy.ts','frontend/src/features/jobs/TestSubmissionPanel.tsx','frontend/src/features/jobs/submission.ts'):
            path=self.root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('fixture')

    def enabled_receipt(self):
        extra='/home/zhaojy/burnroom-prod/v15-window-fixture/enable.yml'
        return {'window_configured':True,'mode':'enable','render_enabled':True,'gpu_task_submitted':False,'database_modified':False,
            'actual_runtime':{**self.runtime,'compose_files':','.join(self.paths+[extra])},'base_compose_files':self.paths,
            'base_compose_sha256':self.current['compose_sha256'],
            'compose_sha256':{**self.current['compose_sha256'],extra:window.sha(window.override(self.runtime['image'],True).encode())}}

    def test_enable_uses_seven_current_sources_and_keeps_task_outside_executor(self):
        cfg=window.configuration()
        self.assertEqual(len(cfg['base_compose_files']),7)
        self.assertEqual(cfg['runtime']['image_id'],window.deployed.IMAGE_ID)
        self.assertEqual(cfg['source']['layout_version_id'],7)
        self.assertIn('ROOM_JOB_V15_ENABLED: "1"',cfg['overrides']['enable.yml'])
        self.assertIn('ROOM_JOB_V15_INPUT_ROOT: ""',cfg['overrides']['close.yml'])
        self.assertFalse(window.descriptor(cfg)['key_generated'])

    def test_changed_missing_evidence_or_old_runtime_rejected(self):
        window.MISSING.write_text('{}')
        with self.assertRaises(ValueError):window.configuration()

    def test_close_requires_exact_actual_eight_compose_receipt(self):
        path=window.BASE/'enable.json';r=self.enabled_receipt();path.write_text(json.dumps(r),encoding='utf-8')
        cfg=window.configuration('close',path,window.sha(path.read_bytes()))
        self.assertEqual(len(cfg['runtime']['compose_files'].split(',')),8)
        self.assertEqual(len(cfg['base_compose_files']),7)
        r['compose_sha256'][r['actual_runtime']['compose_files'].split(',')[-1]]='0'*64
        path.write_text(json.dumps(r),encoding='utf-8')
        with self.assertRaises(ValueError):window.configuration('close',path,window.sha(path.read_bytes()))
        with self.assertRaises(ValueError):window.configuration('close')

    def test_default_local_only_and_plan_drift_stops_ssh(self):
        with patch.object(window.subprocess,'run') as ssh,redirect_stdout(io.StringIO()):
            result=window.main([]);self.assertFalse(result['key_generated']);self.assertFalse(result['gpu_task_submitted'])
            plan=Path(result['plan']);plan.write_text('{}')
            with self.assertRaises(ValueError):window.main(['--execute-approved-window','--submissions-paused','--plan',str(plan),'--plan-sha',result['plan_sha256']])
            with self.assertRaises(SystemExit):window.main(['--execute-approved-window'])
            ssh.assert_not_called()

    def test_unknown_ssh_result_keeps_marker_and_failure_log(self):
        with patch.object(window.subprocess,'run',side_effect=subprocess.TimeoutExpired('ssh',600)) as ssh,redirect_stdout(io.StringIO()):
            result=window.main([])
            with self.assertRaisesRegex(RuntimeError,'unknown'):
                window.main(['--execute-approved-window','--submissions-paused','--plan',result['plan'],'--plan-sha',result['plan_sha256']])
            self.assertTrue((Path(result['plan']).parent/'execution-requested.json').exists());ssh.assert_called_once()
        events=[json.loads(line) for p in (self.root/'data/logs/v15-new-window').glob('*.jsonl') for line in p.read_text().splitlines()]
        self.assertTrue(any(e.get('event')=='failure' for e in events))

    def test_success_validates_actual_eighth_compose_and_blocks_duplicate_execution(self):
        from types import SimpleNamespace
        def reply(args,**kwargs):
            cfg=json.loads(kwargs['input'])
            extra='/home/zhaojy/burnroom-prod/v15-window-'+cfg['request_id']+'/enable.yml'
            result={**self.enabled_receipt(),'trace_id':cfg['trace_id'],'rollback_to_closed':False,
                'actual_runtime':{**self.runtime,'compose_files':','.join(self.paths+[extra])},
                'compose_sha256':{**self.current['compose_sha256'],extra:window.sha(cfg['overrides']['enable.yml'].encode())}}
            return SimpleNamespace(returncode=0,stdout=json.dumps(result))
        with patch.object(window.subprocess,'run',side_effect=reply) as ssh,redirect_stdout(io.StringIO()):
            review=window.main([]);args=['--execute-approved-window','--submissions-paused','--plan',review['plan'],'--plan-sha',review['plan_sha256']]
            result=window.main(args);self.assertTrue(result['window_configured'])
            with self.assertRaises(FileExistsError):window.main(args)
            ssh.assert_called_once()

    def test_original_payload_retains_gpu_idle_original_lock_and_no_post(self):
        self.assertIn("lock=path.open('r')",window.HOST)
        self.assertIn("'--query-compute-apps=pid'",window.HOST)
        self.assertIn("'--query-gpu=index,memory.free,utilization.gpu'",window.HOST)
        self.assertIn("'/usr/bin/python3'",window.HOST)
        self.assertNotIn("'POST'",window.HOST)
        self.assertNotIn('blender -b',window.HOST)
