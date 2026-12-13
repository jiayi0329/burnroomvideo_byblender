"""Independent task review/window fixtures; no real SSH, GPU or task POST."""
import io,json,subprocess,tempfile,unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from tools.integration import room8_v15_browser_task as window

class BrowserTaskTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name).resolve()
        self.base=self.root/'reviews';self.base.mkdir()
        for name,value in [('ROOT',self.root),('BASE',self.base)]:
            p=patch.object(window,name,value);p.start();self.addCleanup(p.stop)
        self.paths=['/fixture/compose-'+str(i)+'.yml' for i in range(9)]
        self.current={'runtime':{'image':'candidate','image_id':'sha256:actual','compose_files':','.join(self.paths),
            'project':'fixture','working_dir':'/fixture/project'},'compose_sha256':dict.fromkeys(self.paths,'a'*64),
            'files':{'fixture':'b'*64},'source_sha256':{'fixture.py':'c'*64},'activity_probe':'offline-probe'}
        p=patch.object(window,'base_configuration',return_value=self.current);p.start();self.addCleanup(p.stop)
        self.source={'scene_code':'scan','room_id':'Room8','asset_version':'version','layout_version_id':19}
        self.task={'source':self.source,'deployment_receipt_sha256':window.DEPLOY_SHA,'post_performed':False,'new_key_generated':False}
        for name in window.LOCAL_FILES:
            p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('fixture')

    def enabled(self):
        extra='/home/zhaojy/burnroom-prod/v15-window-'+'a'*32+'/enable.yml'
        value={'mode':'enable','window_configured':True,'render_enabled':True,'gpu_task_submitted':False,'database_modified':False,
            'actual_runtime':{**self.current['runtime'],'compose_files':','.join(self.paths+[extra])},
            'base_compose_files':self.paths,'base_compose_sha256':self.current['compose_sha256'],
            'compose_sha256':{**self.current['compose_sha256'],extra:window.sha(window.override('candidate',True).encode())}}
        path=self.base/'enable.json';path.write_text(json.dumps(value),encoding='utf-8');return path,value

    def test_enable_keeps_nine_current_compose_and_deployed_source(self):
        cfg=window.configuration(self.task)
        self.assertEqual(cfg['base_compose_files'],self.paths);self.assertEqual(cfg['source']['layout_version_id'],19)
        self.assertEqual(cfg['source_sha256'],self.current['source_sha256'])
        desc=window.descriptor(cfg,'d'*64)
        self.assertFalse(desc['task_submitted']);self.assertFalse(desc['new_key_generated'])

    def test_close_requires_actual_ten_compose_proof_and_keeps_nine_base(self):
        path,value=self.enabled();cfg=window.configuration(self.task,'close',path,window.sha(path.read_bytes()))
        self.assertEqual(len(cfg['runtime']['compose_files'].split(',')),10)
        self.assertEqual(cfg['base_compose_files'],self.paths)
        self.assertIn('ROOM_JOB_V15_ENABLED: "0"',cfg['overrides']['close.yml'])
        with self.assertRaises(ValueError):window.configuration(self.task,'close',path,'0'*64)
        value['compose_sha256'][self.paths[0]]='0'*64;path.write_text(json.dumps(value))
        with self.assertRaises(ValueError):window.configuration(self.task,'close',path,window.sha(path.read_bytes()))

    def test_prepare_is_get_only_preserves_reservation_and_no_key_or_browser(self):
        manifest=self.root/'configs/experiments/room8_v15_baseline.json';manifest.parent.mkdir(parents=True);manifest.write_text('{"limits":{}}')
        reservation=self.root/'data/v15-submission-reservations'/('1'*64+'.json');reservation.parent.mkdir(parents=True)
        old={'review':'1'*64,'key_sha256':'2'*64,'payload_sha256':'3'*64};reservation.write_text(json.dumps(old));before=reservation.read_bytes()
        profile={'baseline_id':'room8-v15-18s-movie03','preset':'story18','camera_mode':'storyboard','duration_seconds':18,
            'fps':24,'resolution':[1280,720],'frame_count':432,'cut_seconds':5,'custom_parameters_enabled':False,
            'requires_confirmation':True,'requires_idempotency_key':True,'code_available':True,'enabled':False}
        def read(path):
            return {'/local-service/status':{'read_only':True,'v15_submit_enabled':False},
                '/api/room-jobs/options':{'render_enabled':False,'profiles':{'v15':profile}},
                '/api/room-jobs/sources':{'sources':[self.source]},
                '/api/room-jobs?scene_code=scan&limit=100':{'jobs':[]}}[path]
        with patch.object(window,'read',side_effect=read),patch.object(window.subprocess,'run') as run:
            path,h,task,_=window.prepare_task()
        run.assert_not_called();self.assertEqual(reservation.read_bytes(),before)
        self.assertEqual(len(list(reservation.parent.iterdir())),1)
        self.assertFalse(task['submission_draft']['confirm_render']);self.assertFalse(task['new_key_generated'])
        self.assertFalse(Path(task['browser_profile']).exists());self.assertEqual(h,window.sha(path.read_bytes()))
        self.assertEqual(task['old_reservations_preserved'][0]['key_sha256'],old['key_sha256'])

    def test_closed_review_rejects_open_local_gate_before_any_preparation(self):
        with patch.object(window,'read',side_effect=[{'read_only':False},{'profiles':{}}]):
            with self.assertRaisesRegex(ValueError,'local submission closed'):window.prepare_task()
        self.assertEqual(list(self.base.iterdir()),[])

    def test_read_route_rejects_post_like_or_unexpected_endpoint(self):
        with patch.object(window.urllib.request,'urlopen') as fetch:
            for route in ('/api/render','/api/room-jobs/anything/delete','/api/room-jobs?scene_code=../bad&limit=100'):
                with self.assertRaises(ValueError):window.read(route)
            fetch.assert_not_called()

    def test_explicit_execution_requires_pinned_review_plan_and_pause(self):
        with patch.object(window.subprocess,'run') as run:
            with self.assertRaises(SystemExit):window.main(['--execute-approved-window'])
            run.assert_not_called()

    def test_unknown_result_retains_marker_and_blocks_second_attempt(self):
        cfg=window.configuration(self.task);plan=self.base/'plan.json';plan.write_text('{}')
        with patch.object(window.subprocess,'run',side_effect=subprocess.TimeoutExpired('ssh',600)) as run:
            with self.assertRaisesRegex(RuntimeError,'no retry'):window.execute(cfg,plan)
            with self.assertRaises(FileExistsError):window.execute(cfg,plan)
            run.assert_called_once()
        self.assertTrue((plan.parent/'execution-requested-enable.json').exists())
        self.assertEqual(len(list(self.base.rglob('outcome-unknown.json'))),1)

    def test_payload_adds_storage_gate_without_removing_original_guards(self):
        compile(window.HOST,'window','exec')
        for marker in ("path.open('r')",'fcntl.LOCK_EX|fcntl.LOCK_NB','--query-compute-apps=pid','output_storage_headroom','12*1024**3','verify_environment_and_readonly_contract'):
            self.assertIn(marker,window.HOST)
        self.assertNotIn("'POST'",window.HOST);self.assertNotIn("'blender'",window.HOST)

    def test_descriptor_binds_task_review_and_frontend_gate_bytes(self):
        cfg=window.configuration(self.task);a=window.descriptor(cfg,'a'*64);b=window.descriptor(cfg,'b'*64)
        self.assertNotEqual(a,b);self.assertEqual(len(a['local_submission_source_sha256']),4)
        file=self.root/window.LOCAL_FILES[0];file.write_text('changed')
        self.assertNotEqual(a,window.descriptor(cfg,'a'*64))

    def test_default_plan_has_success_and_failure_logs_without_ssh(self):
        path=self.base/'task-review.json';path.write_text(json.dumps(self.task))
        with patch.object(window,'prepare_task',return_value=(path,window.sha(path.read_bytes()),self.task,self.current)),\
             patch.object(window.subprocess,'run') as run,redirect_stdout(io.StringIO()):
            self.assertFalse(window.main([])['window_action_executed'])
            with patch.object(window,'configuration',side_effect=ValueError('changed proof')):
                with self.assertRaises(ValueError):window.main([])
            run.assert_not_called()
        events=[json.loads(s) for p in (self.root/'data/logs/v15-browser-task').glob('*.jsonl') for s in p.read_text().splitlines()]
        self.assertTrue(any(e['event']=='success' for e in events));self.assertTrue(any(e['event']=='failure' for e in events))

    def test_window_success_receipt_requires_exact_tenth_override(self):
        cfg=window.configuration(self.task);plan=self.base/'plan.json';plan.write_text('{}')
        def reply(args,**kwargs):
            value=json.loads(kwargs['input']);extra='/home/zhaojy/burnroom-prod/v15-window-'+value['request_id']+'/enable.yml'
            result={'window_configured':True,'mode':'enable','render_enabled':True,'trace_id':value['trace_id'],
                'gpu_task_submitted':False,'database_modified':False,'rollback_to_closed':False,
                'base_compose_files':self.paths,'base_compose_sha256':self.current['compose_sha256'],
                'compose_sha256':{**self.current['compose_sha256'],extra:window.sha(value['overrides']['enable.yml'].encode())},
                'actual_runtime':{**self.current['runtime'],'compose_files':','.join(self.paths+[extra])}}
            from types import SimpleNamespace
            return SimpleNamespace(returncode=0,stdout=json.dumps(result))
        with patch.object(window.subprocess,'run',side_effect=reply) as run:
            result=window.execute(cfg,plan)
            self.assertTrue(result['window_configured']);self.assertFalse(result['gpu_task_submitted'])
            run.assert_called_once()

if __name__=='__main__':unittest.main()
