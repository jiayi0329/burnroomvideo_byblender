"""V15 API integration with temporary files and mocked GPU/process/SQL only.

Synthetic PNG headers and video bytes exercise evidence validation and Range;
they are NOT Blender output, a media decode test, or a real service response.
"""
from contextlib import contextmanager
from copy import deepcopy
import io,json,os,struct,shutil
from pathlib import Path
from unittest.mock import patch,MagicMock
from tests.backend.test_room_jobs import JobsFixture
from backend.services import room_job_service as jobs,room_v15_service as service,room_v15_runtime as runtime
from render_engine.jobs import room_animation_job as contract
from experiments.story18_contract import requests
from experiments.story18_clock import interpolate


class V15Jobs(JobsFixture):
    def setUp(self):
        super().setUp()
        self.v15={**self.payload,'style_preset':'v15','preset':'story18','camera_mode':'storyboard','baseline_id':service.BASELINE}
        self.private=self.root/'private';self.private.mkdir()

    @contextmanager
    def v15_stubs(self):
        def assemble(source,job,inputs):
            code=job/'packages/fixture/code';code.mkdir(parents=True)
            self.write(code/'movie-control.json',{'approved':True,'asset':str(source.asset),'points':str(source.scene/'points.json')})
            return code,contract.digest(code/'movie-control.json')
        with self.launch_stubs() as stub,patch.dict(os.environ,{'ROOM_JOB_V15_ENABLED':'1','ROOM_JOB_V15_INPUT_ROOT':str(self.private)}),\
             patch.object(service,'verify_inputs',return_value=self.private) as verify,\
             patch.object(service,'assemble',side_effect=assemble) as pack:
            stub.verify=verify;stub.pack=pack;yield stub

    def reserve(self):
        response=self.post(self.v15,**{'X-Trace-ID':'v15-api-test'})
        self.assertEqual(response.status_code,202,response.text)
        job=jobs.job_directory(self.scene.name,response.json()['job_id'])
        return job,jobs.snapshot(job,self.scene.name),response.json()

    def test_options_v15_default_closed_and_no_runtime_paths(self):
        with patch.dict(os.environ,{'ROOM_JOB_V15_ENABLED':'0','ROOM_JOB_V15_INPUT_ROOT':''}):
            response=self.client.get('/api/room-jobs/options');p=response.json()['profiles']['v15']
        self.assertFalse(p['enabled']);self.assertEqual(p['frame_count'],432);self.assertEqual(p['baseline_id'],service.BASELINE)
        self.assertEqual(response.json()['presets']['test']['duration_seconds'],4)
        self.assertNotIn(str(self.root),response.text)

    def test_disabled_or_missing_inputs_never_reserves_or_launches(self):
        with self.v15_stubs() as stub:
            for env in ({'ROOM_JOB_RENDER_ENABLED':'0'},{'ROOM_JOB_V15_ENABLED':'0'},{'ROOM_JOB_V15_INPUT_ROOT':''}):
                with patch.dict(os.environ,env):self.assertEqual(self.post(self.v15).status_code,503)
        stub.popen.assert_not_called();stub.verify.assert_not_called();stub.summary.assert_not_called()

    def test_rejects_mixed_profiles_custom_paths_and_parameters(self):
        invalid=[{'preset':'final'},{'preset':'test'},{'camera_mode':'overview'},{'baseline_id':'wrong'},
                 {'approval_job_id':'old-r3-job'},{'duration_seconds':12},{'fps':12},{'config':'/private/file'},
                 {'room_id':'Room9'},{'confirm_render':1},{'style_preset':'r3'}]
        with patch.object(jobs,'submit') as submit:
            for changes in invalid:self.assertEqual(self.post({**self.v15,**changes}).status_code,422,changes)
        submit.assert_not_called()

    def test_job_created_async_handoff_after_unlock_and_correlated_trace(self):
        with self.v15_stubs() as stub:job,spec,result=self.reserve()
        self.assertEqual((result['style_preset'],result['preset'],result['camera_mode']),('v15','story18','storyboard'))
        self.assertEqual((result['total_frames'],result['completed_frames'],result['runtime_state']),(432,0,'created'))
        self.assertEqual((result['baseline_id'],result['submission_trace_id']),(service.BASELINE,'v15-api-test'))
        self.assertNotIn(str(self.root),json.dumps(result));self.assertNotIn('package_code',result)
        stub.process.stdin.write.assert_called_once_with(b'go\n')
        stub.preflight.assert_called_once();stub.verify.assert_called_once();stub.pack.assert_called_once()
        self.assertIn('backend.cli.run_room_job',stub.popen.call_args.args[0]);self.assertNotIn('blender',stub.popen.call_args.args[0])
        env=json.loads(stub.popen.call_args.kwargs['env']['BURNROOM_OPERATION_CONTEXT'])
        self.assertEqual((env['trace_id'],env['job_id']),('v15-api-test',job.name))
        self.assertTrue(any(e.get('operation')=='room.api.v15' and e.get('event')=='accepted' and e.get('job_id')==job.name for e in self.events()))

    def test_same_key_reuses_even_after_policy_closes_and_changed_request_conflicts(self):
        with self.v15_stubs() as stub:
            job,spec,result=self.reserve()
            with patch.dict(os.environ,{'ROOM_JOB_V15_ENABLED':'0'}):
                retry=self.post(self.v15);self.assertEqual(retry.status_code,202);self.assertTrue(retry.json()['reused'])
            self.assertEqual(self.post({**self.v15,'layout_version_id':2}).status_code,409)
        stub.popen.assert_called_once();stub.pack.assert_called_once()

    def test_gpu_busy_and_fingerprint_failures_never_launch(self):
        with self.v15_stubs() as stub:
            with patch.object(jobs.launcher,'busy_processes',side_effect=RuntimeError('busy')):
                self.assertEqual(self.post(self.v15).status_code,409)
            stub.verify.side_effect=ValueError('sensitive-private-path')
            response=self.post(self.v15);self.assertEqual(response.status_code,409);self.assertNotIn('sensitive',response.text)
        stub.popen.assert_not_called();stub.pack.assert_not_called();stub.summary.assert_not_called()

    def test_failed_launch_retains_reservation_and_retry_does_not_restart(self):
        with self.v15_stubs() as stub:
            stub.popen.side_effect=OSError('private failure')
            first=self.post(self.v15);self.assertEqual(first.status_code,409);self.assertNotIn('private failure',first.text)
            retry=self.post(self.v15);self.assertEqual(retry.status_code,202)
            self.assertEqual(retry.json()['runtime_state'],'failed');self.assertTrue(retry.json()['reused'])
        stub.popen.assert_called_once();stub.sync.assert_called_once()

    def test_database_summary_uses_v15_identity_without_schema_change(self):
        with self.v15_stubs():job,spec,_=self.reserve()
        conn=MagicMock();context=MagicMock();context.__enter__.return_value=conn
        conn.execute.side_effect=[MagicMock(),MagicMock(**{'fetchone.return_value':None}),MagicMock(**{'fetchone.return_value':{'id':123}})]
        with patch.object(jobs.repository,'catalog_connection',return_value=context),patch.object(jobs.repository,'binding',return_value=self.source.identity):
            self.assertEqual(jobs.repository.create_summary(self.source,job,spec),123)
        metadata=conn.execute.call_args.args[1][-1].obj
        self.assertEqual((metadata['style_preset'],metadata['baseline_id'],metadata['human_acceptance']),('v15',service.BASELINE,'not_recorded'))

    def test_v15_private_input_path_must_be_within_data_root(self):
        with patch.dict(os.environ,{'ROOM_JOB_V15_INPUT_ROOT':str(self.root.parent)}):
            with self.assertRaises(jobs.JobError):service.private_root()

    def test_baseline_source_and_private_sidecar_hashes_are_actually_checked(self):
        (self.private/'private.json').write_bytes(b'{}');candidate=self.asset.parent/'candidate.json';candidate.write_bytes(b'{}')
        manifest={'private_inputs':{'private.json':contract.digest(self.private/'private.json')},
            'asset_binding':{'room.blend':contract.digest(self.asset/'room.blend')},'candidate_sha256':contract.digest(candidate)}
        with patch.dict(os.environ,{'ROOM_JOB_V15_INPUT_ROOT':str(self.private)}),\
             patch('experiments.story18_package.verify_sources',return_value=manifest):
            self.assertEqual(service.verify_inputs(self.source),self.private)
            (self.private/'private.json').write_bytes(b'changed')
            with self.assertRaises(jobs.JobError):service.verify_inputs(self.source)

    def test_wrong_asset_and_room_boundary_are_rejected(self):
        candidate=self.asset.parent/'candidate.json';candidate.write_bytes(b'{}')
        manifest={'private_inputs':{},'asset_binding':{'room.blend':contract.digest(self.asset/'room.blend')},
            'candidate_sha256':contract.digest(candidate)}
        with patch.dict(os.environ,{'ROOM_JOB_V15_INPUT_ROOT':str(self.private)}),patch('experiments.story18_package.verify_sources',return_value=manifest):
            manifest['asset_binding']['room.blend']='0'*64
            with self.assertRaises(jobs.JobError):service.verify_inputs(self.source)
            manifest['asset_binding']['room.blend']=contract.digest(self.asset/'room.blend');candidate.write_bytes(b'changed')
            with self.assertRaises(jobs.JobError):service.verify_inputs(self.source)

    def test_package_authorization_is_server_only_and_revocable(self):
        staged_roots=[]
        def prepare(root,inputs,output,asset,points):
            # Reproduce the real frozen packager's scene/output exclusion.
            self.assertFalse(Path(output).is_relative_to(Path(points).parent))
            staged_roots.append(Path(output).parent)
            code=(Path(output)/'assembly/code').resolve();code.mkdir(parents=True)
            self.write(code/'movie-control.json',{'approved':False})
            return {'code_root':str(code)}
        for enabled in (False,True):
            job=self.job.parent/('new-api-'+str(enabled));job.mkdir()
            with patch('experiments.story18_package.prepare',side_effect=prepare),\
                 patch('experiments.story18_contract.validate') as validate,patch.object(service,'capability',return_value={'enabled':enabled}):
                if not enabled:
                    with self.assertRaises(jobs.JobError):service.assemble(self.source,job,self.private)
                    validate.assert_not_called()
                else:
                    result,h=service.assemble(self.source,job,self.private)
                    self.assertEqual(result,job/'packages/assembly/code')
                    self.assertEqual(h,contract.digest(result/'movie-control.json'))
                    self.assertTrue(contract.read_json(result/'movie-control.json')['approved'])
                    validate.assert_called_once()
                    self.assertIn('trace_id',contract.read_json(result/'movie-control.json'))
        self.assertTrue(all(not p.exists() for p in staged_roots))

    def test_assembly_failure_reserves_original_key_before_retry(self):
        with self.v15_stubs() as stub:
            stub.pack.side_effect=ValueError('Separate package output required')
            response=self.post(self.v15)
            self.assertEqual(response.status_code,409)
            index=jobs.index_path('synthetic-key-1')
            record=contract.read_json(index)
            job=jobs.job_directory(self.scene.name,record['job_id'])
            before=sorted(job.parent.iterdir())
            retry=self.post(self.v15)
            self.assertEqual(retry.status_code,202,retry.text)
            self.assertTrue(retry.json()['reused'])
            self.assertEqual(retry.json()['job_id'],job.name)
            self.assertEqual(retry.json()['runtime_state'],'failed')
            self.assertEqual(sorted(job.parent.iterdir()),before)
            stub.pack.assert_called_once();stub.popen.assert_not_called()
            self.assertTrue(any(e.get('stage')=='reserve_and_assemble' and e.get('event')=='failure' for e in self.events()))

    def test_real_packager_keeps_scene_guard_and_publishes_isolated_package(self):
        from experiments.story18_package import prepare
        runtime_root=self.root/'synthetic-runtime'
        self.write(self.private/'story-spec.json',{})
        self.write(self.private/'story-cameras.json',{'cameras':{}})
        manifest={'baseline_id':service.BASELINE,'user_visual_confirmation':True,'mentor_visual_approval':False,
            'source_files':{},'private_inputs':{name:contract.digest(self.private/name)
                for name in ('story-spec.json','story-cameras.json')},'limits':{},'parent_story':{}}
        (runtime_root/service.MANIFEST).parent.mkdir(parents=True)
        source=runtime_root/'configs/experiments/fixture.json';source.write_bytes(b'{}')
        manifest['source_files']={'configs/experiments/fixture.json':{'sha256':contract.digest(source)}}
        self.write(runtime_root/service.MANIFEST,manifest)
        job=self.job.parent/'real-packager-fixture';job.mkdir()
        with self.assertRaisesRegex(ValueError,'Separate package output required'):
            prepare(runtime_root,self.private,job/'packages',str(self.source.asset),str(self.scene/'points.json'))
        with patch.object(service,'runtime_source_root',return_value=runtime_root),\
             patch.object(service,'capability',return_value={'enabled':True}),\
             patch('experiments.story18_contract.validate') as validate:
            code,h=service.assemble(self.source,job,self.private)
        self.assertTrue(code.is_relative_to(job));self.assertTrue(code.is_dir())
        control=contract.read_json(code/'movie-control.json')
        self.assertEqual(control['asset'],str(self.source.asset))
        self.assertEqual(control['points'],str(self.scene/'points.json'))
        self.assertEqual(h,contract.digest(code/'movie-control.json'))
        validate.assert_called_once()

    def test_child_missing_handoff_or_withdrawn_policy_stops_before_engine(self):
        with self.v15_stubs() as stub:
            job,spec,result=self.reserve();self.write(job/'api_launch.json',{'pid':os.getpid()})
            with patch('sys.stdin',io.StringIO('')),patch.object(runtime,'package_code') as pack:
                with self.assertRaisesRegex(ValueError,'Missing parent'):jobs.run_reserved(job)
                pack.assert_not_called()
            self.write(job/'status.json',{'state':'created'})  # Separate test scenario, not a production retry.
            with patch('sys.stdin',io.StringIO('go\n')),patch.dict(os.environ,{'ROOM_JOB_V15_ENABLED':'0'}),patch.object(runtime,'package_code') as pack:
                with self.assertRaisesRegex(runtime.V15Failure,'v15_policy_withdrawn'):jobs.run_reserved(job)
                pack.assert_not_called()
        self.assertEqual(jobs.read_document(job,'status.json')['state'],'failed')
        stub.popen.assert_called_once()

    def test_terminal_reservation_cannot_be_relaunched_or_relabelled_failed(self):
        with self.v15_stubs():
            job,spec,_=self.reserve();self.write(job/'status.json',{'state':'awaiting_visual_review'})
            before=(job/'status.json').read_bytes()
            with patch('sys.stdin',io.StringIO('go\n')),patch.object(runtime,'package_code') as pack:
                with self.assertRaisesRegex(ValueError,'already consumed'):jobs.run_reserved(job)
                pack.assert_not_called()
            self.assertEqual((job/'status.json').read_bytes(),before)

    def test_engine_output_requires_confined_directory_not_publication_file(self):
        with self.v15_stubs():job,spec,result=self.reserve()
        code=job/spec['v15']['package_code'];self.assertIsNone(runtime.engine_output(job,code))
        output=code.parent/'movie-output';output.mkdir();run=output/'a2-fixture';run.mkdir()
        self.assertEqual(runtime.engine_output(job,code),run)
        with self.assertRaises(ValueError):service.directory(job,self.root)

    def engine_fixture(self,job,spec):
        code=job/spec['v15']['package_code'];out=code.parent/'movie-output/a2-unit-fixture';(out/'frames').mkdir(parents=True)
        camera={'type':'ORTHO','position':[1,2,3],'target':[0,0,0],'lens':18,'ortho_scale':13,
            'sensor_width':36,'clip_start':.03,'clip_end':1000,'sensor_fit':'AUTO','dof':False}
        control={'cameras':{'ignition':camera,'overview':camera}}
        self.write(code/'movie-control.json',control);self.write(code/'approved-first3.json',{})
        spec['v15']['control_sha256']=contract.digest(code/'movie-control.json');spec.pop('signature');spec['signature']=contract.fingerprint(spec)
        self.write(job/'config_snapshot.json',spec)
        request=jobs.read_document(job,'api_request.json');request['snapshot_signature']=spec['signature'];self.write(job/'api_request.json',request)
        records=[]
        for q in requests():
            p=out/f"frames/frame_{q['output_frame']:06d}.png"
            p.write_bytes(b'\x89PNG\r\n\x1a\n'+b'\0'*4+b'IHDR'+struct.pack('>II',1280,720)+str(q['output_frame']).encode())
            t=q['seconds'];records.append({'request':q,'file':p.relative_to(out).as_posix(),'sha256':contract.digest(p),
                'effective_camera':dict(camera,object='Story_'+q['camera']),'render_seconds':.01,
                'renderer':{'available':True,'vendor':'NVIDIA','renderer':'NVIDIA unit test fixture'},
                'story18_clock':{'seconds':t,'progress_seconds':interpolate(t),'motion_seconds':t,
                    'smoke_transport':'real_age_after_retimed_source_start','motion_materials':['unit-test-only']}})
        (out/'frames.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in records),encoding='utf-8')
        engine={'config':{},'guards':{}};engine['signature']=contract.fingerprint(engine)
        self.write(out/'snapshot.json',engine);self.write(out/'render-manifest.json',{'signature':engine['signature'],'worker_complete':True,'frames':records})
        self.write(out/'ffprobe.json',{'streams':[{'codec_name':'h264','width':1280,'height':720,'pix_fmt':'yuv420p','avg_frame_rate':'24/1','nb_read_frames':'432','duration':'18'}]})
        (out/'decode.log').write_bytes(b'');(out/'room8_story18.mp4').write_bytes(b'synthetic-v15-video-not-media')
        self.write(out/'video-receipt.json',{'scope':'room8_v15_18s_432frames','rendered':True,'inputs_unchanged':True,
            'full_decode_passed':True,'file':'room8_story18.mp4','frames':432,'fps':24,'duration_s':18,'resolution':[1280,720],
            'config_sha256':spec['v15']['control_sha256'],'sha256':contract.digest(out/'room8_story18.mp4'),
            'bytes':(out/'room8_story18.mp4').stat().st_size})
        return out,records

    def test_real_record_adapter_progress_then_verified_range_and_reuse(self):
        historical=(self.job/'fire_final.mp4').read_bytes()
        with self.v15_stubs() as stub:
            job,spec,result=self.reserve();out,records=self.engine_fixture(job,spec)
            rows=runtime.progress(job,spec,out);runtime.publish_progress(job,spec,rows[:120],4.2)
            read=self.client.get(f'/api/room-jobs/{job.name}?scene_code={self.scene.name}').json()
            self.assertEqual((read['runtime_state'],read['completed_frames']),('rendering',120));self.assertFalse(read['video_available'])
            runtime.finish(job,spec,out,12.3)
            endpoint=f'/api/room-jobs/{job.name}/video?scene_code={self.scene.name}'
            video=self.client.get(endpoint,headers={'Range':'bytes=0-0'})
            self.assertEqual((video.status_code,video.content),(206,b's'))
            self.assertEqual(self.client.head(endpoint).status_code,200)
            read=self.post(self.v15).json();self.assertTrue(read['reused']);self.assertTrue(read['technical_complete'])
            self.assertEqual((read['completed_frames'],read['human_acceptance']),(432,'not_recorded'))
            self.assertEqual(self.client.get(endpoint,headers={'Range':'bytes=999-'}).status_code,416)
        stub.popen.assert_called_once();self.assertEqual((self.job/'fire_final.mp4').read_bytes(),historical)

    def test_invalid_engine_manifest_never_publishes_success_or_video(self):
        with self.v15_stubs():
            job,spec,_=self.reserve();out,records=self.engine_fixture(job,spec)
            m=contract.read_json(out/'render-manifest.json');m['worker_complete']=False;self.write(out/'render-manifest.json',m)
            with self.assertRaises(ValueError):runtime.finish(job,spec,out,1)
        self.assertFalse((job/'room8_story18.mp4').exists());self.assertEqual(jobs.read_document(job,'status.json')['state'],'created')

    def test_reserved_coordinator_dispatches_only_guarded_engine_and_publishes_evidence(self):
        with self.v15_stubs() as stub:
            job,spec,_=self.reserve();out,records=self.engine_fixture(job,spec)
            record=jobs.read_document(job,'api_request.json');record['snapshot_signature']=spec['signature'];self.write(job/'api_request.json',record)
            self.write(job/'api_launch.json',{'pid':os.getpid()})
            code=job/spec['v15']['package_code']
            with patch('experiments.story18_contract.validate'):
                execution=runtime.prepare_execution(job,spec,code)
            external=execution.parent/'movie-output'/out.name
            external.parent.mkdir();shutil.move(str(out),str(external))
            process=MagicMock(returncode=0);process.poll.side_effect=[None,0]
            with patch('sys.stdin',io.StringIO('go\n')),patch.object(runtime,'package_code',return_value=job/spec['v15']['package_code']),\
                 patch.object(runtime,'prepare_execution',return_value=execution),\
                 patch.object(runtime.subprocess,'Popen',return_value=process) as popen,patch.object(runtime.time,'sleep'),\
                 patch.object(runtime.contract,'check_guards') as guards:
                jobs.run_reserved(job)
            self.assertIn('experiments.story18_runner',popen.call_args.args[0]);self.assertNotIn('blender',popen.call_args.args[0])
            self.assertIn('--execute-approved-story18',popen.call_args.args[0]);self.assertGreaterEqual(guards.call_count,3)
            self.assertEqual(popen.call_args.kwargs['cwd'],execution)
            self.assertFalse(execution.is_relative_to(self.scene))
            self.assertEqual(jobs.read_document(job,'status.json')['state'],'awaiting_visual_review')
            self.assertTrue(jobs.get_job(self.scene.name,job.name)['video_available'])
        self.assertTrue(stub.sync.called)

    def test_external_execution_is_fresh_bound_and_byte_identical(self):
        with self.v15_stubs():job,spec,_=self.reserve()
        code=job/spec['v15']['package_code'];before=(code/'movie-control.json').read_bytes()
        with patch('experiments.story18_contract.validate') as validate:
            execution=runtime.prepare_execution(job,spec,code)
        self.assertTrue(execution.is_relative_to(self.root/'v15-executions'))
        self.assertFalse(execution.is_relative_to(self.scene))
        self.assertEqual((execution/'movie-control.json').read_bytes(),before)
        self.assertEqual((code/'movie-control.json').read_bytes(),before)
        validate.assert_called_once_with(contract.read_json(execution/'movie-control.json'),execution)
        receipt=contract.read_json(job/'v15_execution.json')
        self.assertEqual(receipt['snapshot_signature'],spec['signature'])
        self.assertEqual(receipt['workspace'],str(execution.parent))
        with self.assertRaises(FileExistsError):runtime.prepare_execution(job,spec,code)
        self.assertTrue(any(e.get('stage')=='prepare_external_execution' and e.get('event')=='success' for e in self.events()))
        self.assertTrue(any(e.get('stage')=='prepare_external_execution' and e.get('event')=='failure' for e in self.events()))

    def test_external_execution_rejects_overlap_before_copy_or_launch(self):
        with self.v15_stubs():job,spec,_=self.reserve()
        # Source scene at DATA_ROOT: no child output can satisfy separation.
        spec=deepcopy(spec);spec['inputs']['points']=str(self.root/'points.json')
        with patch.object(runtime.shutil,'copytree') as copy:
            with self.assertRaisesRegex(ValueError,'overlaps'):runtime.prepare_execution(job,spec,job/spec['v15']['package_code'])
        copy.assert_not_called();self.assertFalse((job/'v15_execution.json').exists())

    def test_external_execution_rejects_redirected_package_entry(self):
        with self.v15_stubs():job,spec,_=self.reserve()
        code=job/spec['v15']['package_code']
        with patch.object(Path,'is_symlink',return_value=True),patch.object(runtime.shutil,'copytree') as copy:
            with self.assertRaisesRegex(ValueError,'Redirected'):runtime.prepare_execution(job,spec,code)
        copy.assert_not_called()

    def test_external_execution_rejects_copy_corruption(self):
        with self.v15_stubs():job,spec,_=self.reserve()
        code=job/spec['v15']['package_code'];copytree=shutil.copytree
        def corrupt(source,target):
            copytree(source,target);(target/'movie-control.json').write_bytes(b'changed')
        with patch.object(runtime.shutil,'copytree',side_effect=corrupt):
            with self.assertRaisesRegex(ValueError,'copy differs'):runtime.prepare_execution(job,spec,code)

    def external_fixture(self):
        with self.v15_stubs():job,spec,_=self.reserve()
        out,records=self.engine_fixture(job,spec);code=job/spec['v15']['package_code']
        with patch('experiments.story18_contract.validate'):
            execution=runtime.prepare_execution(job,spec,code)
        external=execution.parent/'movie-output'/out.name
        external.parent.mkdir();shutil.move(str(out),str(external))
        return job,spec,code,execution,external,records

    def test_external_progress_copies_only_committed_verified_frames(self):
        job,spec,code,execution,external,records=self.external_fixture()
        (external/'frames.jsonl').write_text(json.dumps(records[0])+'\n'+json.dumps(records[1])[:20],encoding='utf-8')
        out=runtime.collect_execution(job,execution,code)
        self.assertTrue(out.is_relative_to(job))
        self.assertEqual(len(runtime.progress(job,spec,out)),1)
        self.assertTrue((out/'frames/frame_000001.png').is_file())
        self.assertFalse((out/'frames/frame_000002.png').exists())
        with patch.object(runtime.contract,'digest',wraps=contract.digest) as digest:
            self.assertEqual(runtime.collect_execution(job,execution,code),out)
            digest.assert_not_called()  # No rehashing every old PNG each poll.
        self.assertTrue(any(e.get('stage')=='collect_engine_evidence' and e.get('event')=='success' for e in self.events()))

    def test_external_collection_rejects_corrupt_frame_without_publishing_record(self):
        job,spec,code,execution,external,records=self.external_fixture()
        (external/'frames/frame_000001.png').write_bytes(b'corrupted')
        with self.assertRaisesRegex(ValueError,'frame changed'):runtime.collect_execution(job,execution,code)
        self.assertFalse((code.parent/'movie-output'/external.name/'frames.jsonl').exists())
        self.assertTrue(any(e.get('stage')=='collect_engine_evidence' and e.get('event')=='failure' for e in self.events()))

    def test_external_collection_rejects_record_rewind(self):
        job,spec,code,execution,external,records=self.external_fixture()
        runtime.collect_execution(job,execution,code)
        (external/'frames.jsonl').write_text('',encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'regressed'):runtime.collect_execution(job,execution,code)

    def test_external_final_collection_preserves_logs_and_original_video(self):
        job,spec,code,execution,external,records=self.external_fixture()
        (external/'blender.log').write_bytes(b'test only: no Blender process')
        before=(external/'room8_story18.mp4').read_bytes()
        out=runtime.collect_execution(job,execution,code,complete=True)
        with patch.object(runtime.contract,'check_guards'):
            runtime.finish(job,spec,out,2)
        self.assertEqual((job/'room8_story18.mp4').read_bytes(),before)
        self.assertEqual((external/'room8_story18.mp4').read_bytes(),before)
        self.assertEqual((out/'blender.log').read_bytes(),b'test only: no Blender process')
        self.assertEqual(jobs.read_document(job,'status.json')['state'],'awaiting_visual_review')

    def test_external_preparation_failure_never_starts_engine(self):
        with self.v15_stubs() as stub:
            job,spec,_=self.reserve();self.write(job/'api_launch.json',{'pid':os.getpid()})
            with patch('sys.stdin',io.StringIO('go\n')),patch.object(runtime,'package_code'),\
                 patch.object(runtime,'prepare_execution',side_effect=ValueError('unsafe workspace')),\
                 patch.object(runtime.contract,'check_guards'),patch.object(runtime.subprocess,'Popen') as process:
                with self.assertRaisesRegex(ValueError,'unsafe workspace'):jobs.run_reserved(job)
            process.assert_not_called()
        self.assertEqual(jobs.read_document(job,'api_failure.json')['phase'],'input_verification')

    def test_package_control_hash_and_source_binding_cannot_be_changed(self):
        with self.v15_stubs():
            job,spec,_=self.reserve();code=job/spec['v15']['package_code']
            with patch('experiments.story18_contract.validate'):
                self.assertEqual(runtime.package_code(job,spec),code)
                self.write(code/'movie-control.json',{'changed':True})
                with self.assertRaises(ValueError):runtime.package_code(job,spec)

    def test_progress_rejects_forged_clock_software_renderer_and_ignores_partial_line(self):
        with self.v15_stubs():
            job,spec,_=self.reserve();out,records=self.engine_fixture(job,spec)
            log=out/'frames.jsonl';log.write_text(json.dumps(records[0])+'\n'+json.dumps(records[1])[:15],encoding='utf-8')
            self.assertEqual(len(runtime.progress(job,spec,out)),1)
            bad=deepcopy(records[0]);bad['request']['seconds']=42
            log.write_text(json.dumps(bad)+'\n',encoding='utf-8')
            with self.assertRaises(ValueError):runtime.progress(job,spec,out)
            bad=deepcopy(records[0]);bad['renderer']['vendor']='software';bad['renderer']['renderer']='llvmpipe'
            log.write_text(json.dumps(bad)+'\n',encoding='utf-8')
            with self.assertRaises(RuntimeError):runtime.progress(job,spec,out)
