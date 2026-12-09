"""Read-only report contracts. Real ASGI + temp evidence, no live services.

Synthetic video/PNG headers test validation projections, not media quality,
Blender, FFmpeg, or actual GPU execution. No review-write API is introduced.
"""
import json,os
from copy import deepcopy
from unittest.mock import patch
from tests.backend.test_room_jobs import JobsFixture
from tests.backend import test_room_v15_jobs as v15_fixtures
from backend.services import room_job_service as jobs,room_v15_service as v15,room_v15_runtime as runtime,room_job_report as report
from render_engine.jobs import room_animation_job as contract


class JobReports(JobsFixture):
    v15_stubs=v15_fixtures.V15Jobs.v15_stubs
    reserve=v15_fixtures.V15Jobs.reserve
    engine_fixture=v15_fixtures.V15Jobs.engine_fixture

    def setUp(self):
        super().setUp()
        self.v15={**self.payload,'style_preset':'v15','preset':'story18','camera_mode':'storyboard','baseline_id':v15.BASELINE}
        self.private=self.root/'private';self.private.mkdir()

    def endpoint(self,job):return f'/api/room-jobs/{job.name}/report?scene_code={self.scene.name}'

    def completed(self):
        job,spec,result=self.reserve();out,rows=self.engine_fixture(job,spec)
        self.write(out/'resource-summary.json',{'samples':10,'rss_max_bytes':1024,'cpu_seconds_max':.5,
            'gpu_used_mb_max':300,'sampled_not_instantaneous_peaks':True,'secret':'not-public'})
        runtime.finish(job,spec,out,7.5)
        return job,spec

    def test_old_r3_report_requires_no_db_gpu_or_new_evidence_and_is_readonly(self):
        before={p:p.read_bytes() for p in self.job.rglob('*') if p.is_file()}
        with patch.object(jobs.repository,'connect',side_effect=AssertionError('DB forbidden')),\
             patch.object(jobs.subprocess,'Popen') as process:
            response=self.client.get(self.endpoint(self.job),headers={'X-Trace-ID':'report-get-trace'})
        self.assertEqual(response.status_code,200,response.text);r=response.json()
        self.assertEqual(r['configuration']['style_preset'],'r3');self.assertEqual(r['runtime']['completed_frames'],576)
        self.assertEqual(r['technical']['status'],'passed');self.assertEqual(r['human_review']['status'],'not_recorded')
        self.assertEqual(r['trace']['submission'],{});self.assertEqual(r['trace']['report_request']['trace_id'],'report-get-trace')
        self.assertEqual(r['trace']['report_request']['request_id'],response.headers['x-request-id'])
        self.assertFalse(r['operations']['available']);self.assertEqual(r['resources']['status'],'not_recorded')
        self.assertEqual({p:p.read_bytes() for p in self.job.rglob('*') if p.is_file()},before);process.assert_not_called()

    def test_v15_created_report_no_fake_success_trace_or_visual_approval(self):
        with self.v15_stubs() as stub:
            job,spec,result=self.reserve();request=jobs.read_document(job,'api_request.json')
            response=self.client.get(self.endpoint(job),headers={'X-Trace-ID':'report-poll-trace'})
        self.assertEqual(response.status_code,200);r=response.json()
        self.assertEqual(r['runtime']['completed_frames'],0);self.assertEqual(r['technical']['status'],'not_completed')
        self.assertEqual(r['technical']['checks']['frame_sequence'],'not_recorded');self.assertEqual(r['video']['status'],'pending')
        self.assertEqual(r['trace']['submission'],{'trace_id':'v15-api-test','request_id':request['request_id']})
        self.assertNotEqual(r['trace']['submission']['request_id'],r['trace']['report_request']['request_id'])
        self.assertEqual(r['human_review']['status'],'not_recorded');self.assertIsNone(r['failure']);stub.popen.assert_called_once()

    def test_v15_completed_report_returns_only_config_checks_resources_and_verified_video(self):
        with self.v15_stubs():
            job,spec=self.completed();response=self.client.get(self.endpoint(job))
        self.assertEqual(response.status_code,200,response.text);r=response.json()
        self.assertEqual(r['configuration']['baseline_id'],v15.BASELINE);self.assertEqual(r['configuration']['configuration_sha256'],spec['signature'])
        self.assertEqual((r['runtime']['phase'],r['runtime']['completed_frames'],r['runtime']['elapsed_seconds']),('result_ready',432,7.5))
        self.assertTrue(all(x=='passed' for x in r['technical']['checks'].values()))
        self.assertEqual(r['resources']['gpu_used_mb_max'],300);self.assertTrue(r['resources']['sampled_not_instantaneous_peaks'])
        self.assertNotIn('secret',response.text);self.assertEqual(r['video']['status'],'verified')
        self.assertEqual(r['human_review']['status'],'not_recorded')
        for private in (str(self.root),'/app/data','api_launcher.log','guards','package_code'):
            self.assertNotIn(private,response.text)

    def test_read_report_after_video_tamper_is_informative_but_video_route_still_refuses(self):
        with self.v15_stubs():
            job,spec=self.completed();(job/'room8_story18.mp4').write_bytes(b'tampered')
            response=self.client.get(self.endpoint(job));r=response.json()
            video=self.client.get(f'/api/room-jobs/{job.name}/video?scene_code={self.scene.name}')
        self.assertEqual(response.status_code,200);self.assertEqual(video.status_code,409)
        self.assertEqual(r['video']['status'],'invalid');self.assertIsNone(r['video']['url'])
        self.assertEqual(r['technical']['checks']['video_bytes'],'failed');self.assertEqual(r['technical']['status'],'not_completed')

    def test_missing_video_does_not_rewrite_history_or_invent_success(self):
        (self.job/'fire_final.mp4').unlink()
        response=self.client.get(self.endpoint(self.job));self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()['video']['error_code'],'video_evidence_missing')
        self.assertEqual(jobs.read_document(self.job,'status.json')['state'],'awaiting_visual_review')

    def test_failed_task_shows_allowlisted_chinese_error_phase_and_never_raw_exception(self):
        with self.v15_stubs():
            job,spec,result=self.reserve()
            self.write(job/'status.json',{'state':'failed','phase':'result_verification'})
            self.write(job/'api_failure.json',{'error_code':'v15_result_invalid','error_type':'ValueError','phase':'result_verification',
                'message':'secret-password /private/path https://signed?token=secret','job_id':job.name})
            response=self.client.get(self.endpoint(job))
        self.assertEqual(response.status_code,200);r=response.json()
        self.assertEqual(r['failure']['code'],'v15_result_invalid');self.assertEqual(r['failure']['code_source'],'recorded')
        self.assertEqual(r['runtime']['phase'],'result_verification');self.assertIn('校验',r['failure']['message'])
        for raw in ('secret-password','/private/path','signed?token'):self.assertNotIn(raw,response.text)

    def test_old_failure_without_fields_is_marked_as_fallback_not_as_recorded_code(self):
        self.write(self.job/'status.json',{'state':'failed','raw_error':'secret'})
        response=self.client.get(self.endpoint(self.job));self.assertEqual(response.status_code,200)
        failure=response.json()['failure'];self.assertEqual(failure['code_source'],'terminal_state_fallback')
        self.assertNotIn('error_type',failure);self.assertNotIn('secret',response.text)

    def review_record(self,job,spec,status='approved'):
        return {'schema_version':1,'job_id':job.name,'snapshot_signature':spec['signature'],
            'video_sha256':jobs.read_document(job,'video_receipt.json')['sha256'],'status':status,
            'reviewer':'private-name-not-returned','reviewed_at':'2026-12-09T12:00:00+08:00','notes':'secret reviewer notes'}

    def test_human_file_approval_and_rejection_are_bound_to_this_video_not_authorization(self):
        with self.v15_stubs() as stub:
            job,spec=self.completed()
            for state in ('approved','rejected'):
                self.write(job/'visual_review.json',self.review_record(job,spec,state))
                response=self.client.get(self.endpoint(job));review=response.json()['human_review']
                self.assertEqual(review['status'],state);self.assertFalse(review['identity_authenticated'])
                self.assertEqual(response.json()['technical']['status'],'passed')
                self.assertNotIn('private-name-not-returned',response.text);self.assertNotIn('secret reviewer notes',response.text)
        stub.popen.assert_called_once()

    def test_wrong_review_job_video_or_naive_date_is_not_accepted(self):
        with self.v15_stubs():
            job,spec=self.completed();original=self.review_record(job,spec)
            for changes in ({'job_id':'other-job'},{'video_sha256':'0'*64},{'snapshot_signature':'0'*64},{'reviewed_at':'2026-12-09T12:00:00'}):
                self.write(job/'visual_review.json',{**original,**changes})
                self.assertEqual(self.client.get(self.endpoint(job)).json()['human_review']['status'],'invalid_record')

    def test_legacy_approval_and_baseline_user_confirmation_do_not_approve_v15(self):
        with self.v15_stubs():
            job,spec=self.completed();self.write(job/'approval.json',{'approved':True,'reviewer':'secret'})
            result=self.client.get(self.endpoint(job)).json()
        self.assertEqual(result['human_review']['status'],'unverified_record');self.assertFalse(result['human_review']['identity_authenticated'])

    def test_operation_summary_filters_other_jobs_credentials_fields_and_enforces_limit(self):
        with self.v15_stubs():
            job,spec,result=self.reserve();folder=job/'operations';folder.mkdir();events=[]
            for i in range(60):events.append({'ts':f'2026-12-09T12:00:{i:02d}+00:00','operation':'room.api.v15','stage':'engine_frames',
                'event':'progress','job_id':job.name,'scene_code':self.scene.name,'trace_id':'original-runtime-trace',
                'completed_outputs':i,'message':'secret-password','Authorization':'Bearer secret','path':'/private/path'})
            events.append({**events[0],'job_id':'another-job','trace_id':'never-returned'})
            (folder/'events.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in events),encoding='utf-8')
            response=self.client.get(self.endpoint(job));ops=response.json()['operations']
        self.assertTrue(ops['available']);self.assertTrue(ops['truncated']);self.assertEqual(len(ops['events']),40)
        self.assertEqual(ops['events'][-1]['completed_outputs'],59)
        for private in ('secret-password','Authorization','Bearer','/private/path','never-returned'):self.assertNotIn(private,response.text)

    def test_unsafe_ids_unknown_job_or_cross_scene_rejected_without_connections(self):
        with patch.object(jobs.repository,'connect',side_effect=AssertionError('DB forbidden')):
            self.assertEqual(self.client.get('/api/room-jobs/missing/report?scene_code=synthetic-scene').status_code,404)
            self.assertEqual(self.client.get('/api/room-jobs/job-1/report?scene_code=../escape').status_code,422)
            self.assertEqual(self.client.get('/api/room-jobs/job-1/report?scene_code=synthetic-scene&room_id=Room9').status_code,422)
            self.assertEqual(self.client.post(self.endpoint(self.job),json={'approved':True}).status_code,405)

    def test_report_validation_and_submission_signature_mismatch_fail_closed(self):
        with self.v15_stubs():
            job,spec=self.completed();v=jobs.read_document(job,'validation_report.json')
            self.write(job/'validation_report.json',{**v,'snapshot_signature':'0'*64})
            self.assertEqual(self.client.get(self.endpoint(job)).status_code,409)
            self.write(job/'validation_report.json',v)
            r=jobs.read_document(job,'api_request.json');r['snapshot_signature']='0'*64;self.write(job/'api_request.json',r)
            self.assertEqual(self.client.get(self.endpoint(job)).status_code,409)

    def test_report_read_logs_have_real_context_and_do_not_log_private_documents(self):
        response=self.client.get(self.endpoint(self.job),headers={'X-Trace-ID':'report-log-check'})
        self.assertEqual(response.status_code,200)
        events=[e for e in self.events() if e.get('operation')=='room.api.report']
        self.assertTrue(any(e.get('event')=='success' and e.get('job_id')==self.job.name and e.get('trace_id')=='report-log-check' and 'duration_ms' in e for e in events))
        self.assertNotIn(str(self.root),json.dumps(events))

    def test_snapshot_changed_during_read_is_rejected(self):
        original=jobs.get_job
        def concurrent_writer(*args,**kwargs):
            value=original(*args,**kwargs)
            file=self.job/'config_snapshot.json';file.write_bytes(file.read_bytes()+b'\n')
            return value
        with patch.object(jobs,'get_job',side_effect=concurrent_writer):response=self.client.get(self.endpoint(self.job))
        self.assertEqual(response.status_code,409)

    def test_resource_unknown_invalid_or_boolean_values_are_not_fabricated(self):
        for value in (None,{},'secret',{'samples':True,'rss_max_bytes':-1,'gpu_used_mb_max':float('nan')}):
            self.assertEqual(report.resource_summary(value),{'status':'not_recorded'})
        self.assertEqual(report.resource_summary({'samples':3,'untrusted':'/private'})['samples'],3)
        self.assertNotIn('untrusted',report.resource_summary({'samples':3,'untrusted':'/private'}))

    def test_recorded_post_layout_id_is_used_and_missing_legacy_id_not_guessed(self):
        self.assertNotIn('layout_version_id',self.client.get(self.endpoint(self.job)).json()['identity'])
        with self.v15_stubs():
            job,spec,_=self.reserve();r=self.client.get(self.endpoint(job)).json()
        self.assertEqual(r['identity']['layout_version_id'],1)

    def test_v15_runtime_policy_failure_has_scoped_events_and_exact_failure_phase(self):
        import io
        with self.v15_stubs():
            job,spec,_=self.reserve();self.write(job/'api_launch.json',{'pid':os.getpid()})
            with patch('sys.stdin',io.StringIO('go\n')),patch.object(v15,'capability',return_value={'enabled':False}):
                with self.assertRaises(runtime.V15Failure):jobs.run_reserved(job)
            result=self.client.get(self.endpoint(job)).json()
        self.assertEqual((result['failure']['code'],result['failure']['phase']),('v15_policy_withdrawn','parent_handoff'))
        self.assertTrue(result['operations']['available'])
        self.assertTrue(any(e['event']=='failure' for e in result['operations']['events']))

    def test_legacy_camera_check_report_does_not_require_a_video(self):
        spec=contract.build_spec(self.inputs,'camera_check','test',camera_mode='overview')
        self.write(self.job/'config_snapshot.json',spec)
        self.write(self.job/'render_manifest.json',{'signature':spec['signature'],'technical_complete':True,
            'worker_complete':True,'guarded_files_unchanged':True,'frames':[{'frame':43,'kind':'camera_check','camera':'overview'}]})
        result=self.client.get(self.endpoint(self.job)).json()
        self.assertEqual(result['technical']['status'],'passed');self.assertEqual(result['video']['status'],'not_applicable')
        self.assertEqual(result['technical']['checks']['full_decode_receipt'],'not_applicable')
        self.assertEqual(result['runtime']['completed_frames'],1)

    def test_malformed_operation_fields_are_skipped_instead_of_breaking_report(self):
        with self.v15_stubs():
            job,spec,_=self.reserve();folder=job/'operations';folder.mkdir()
            events=[{'job_id':job.name,'scene_code':self.scene.name,'operation':'room.api.v15','stage':['not-a-label'],'event':{}}]
            (folder/'events.jsonl').write_text(json.dumps(events[0])+'\nnot-json\n',encoding='utf-8')
            response=self.client.get(self.endpoint(job))
        self.assertEqual(response.status_code,200);self.assertFalse(response.json()['operations']['available'])
