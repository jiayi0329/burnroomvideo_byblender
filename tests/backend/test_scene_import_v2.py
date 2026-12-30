"""Offline API and worker orchestration; no remote API/storage/process is used."""
from contextlib import nullcontext
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch,MagicMock
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.api.scene_imports import router
from backend.services import scene_import_service as service,scene_import_worker as worker
from backend.adapters.minio.scan_objects import object_key

ID='import-'+'a'*32


class API(unittest.TestCase):
    def test_v2_import_does_not_require_legacy_upload_gate(self):
        env={'DK_CLOUD_V2_ENABLED':'1','DK_CLOUD_IMPORT_ENABLED':'1','SCAN_IMPORT_BUCKET':'private-scans','MODEL_ASSET_UPLOAD_ENABLED':'0'}
        capabilities={'read_enabled':True,'download_hosts_configured':True,'runtime_available':True,
                      'credential_configured':True,'import_enabled':False}
        with patch.dict(os.environ,env),patch.object(service.cloud,'options',return_value=capabilities):
            self.assertTrue(service.options()['import_enabled'])
            for key in ('read_enabled','download_hosts_configured','runtime_available'):
                with patch.object(service.cloud,'options',return_value={**capabilities,key:False}):
                    self.assertFalse(service.options()['import_enabled'])

    def setUp(self):
        app=FastAPI();app.include_router(router);self.client=TestClient(app)

    def test_submit_is_202_and_does_not_download(self):
        with patch.object(service,'submit',return_value={'import_id':ID,'state':'queued'}) as submit,patch.object(worker.cloud,'fetch_scan_bundle') as fetch:
            response=self.client.post('/api/vendor-cloud/v2/imports',json={'scene_code':'TEST','confirmed':True},headers={'Idempotency-Key':'a'*32})
        self.assertEqual(response.status_code,202);fetch.assert_not_called();submit.assert_called_once()

    def test_strict_payload_and_limit(self):
        with patch.object(service,'submit') as submit:
            for body in ({'scene_code':'TEST','confirmed':'true'},{'scene_code':'TEST','confirmed':True,'authorization':'secret'}):
                self.assertEqual(self.client.post('/api/vendor-cloud/v2/imports',json=body,headers={'Idempotency-Key':'a'*32}).status_code,422)
            submit.assert_not_called()
        self.assertEqual(self.client.get('/api/vendor-cloud/v2/imports?limit=6').status_code,422)

    def test_storage_error_is_sanitized(self):
        with patch.object(service,'read',side_effect=RuntimeError('password=secret')):
            response=self.client.get('/api/vendor-cloud/v2/imports/'+ID)
        self.assertEqual(response.status_code,503);self.assertNotIn('secret',response.text)

    def test_reads_do_not_restart_worker(self):
        with patch.object(service,'read',return_value={'import_id':ID,'state':'interrupted'}),patch.object(worker,'run_claimed') as run:
            self.assertEqual(self.client.get('/api/vendor-cloud/v2/imports/'+ID).status_code,200)
            run.assert_not_called()

    def test_lost_submission_response_recovers_readonly_by_hash(self):
        with patch.object(service,'recover',return_value={'import_id':ID,'state':'queued'}) as recover,patch.object(service,'submit') as submit:
            response=self.client.get('/api/vendor-cloud/v2/submissions/'+'a'*64)
        self.assertEqual(response.status_code,200)
        recover.assert_called_once_with('a'*64);submit.assert_not_called()

    def test_default_closed(self):
        with patch.dict(os.environ,{'DK_CLOUD_V2_ENABLED':'0'}),patch.object(service,'connect') as conn:
            response=self.client.get('/api/vendor-cloud/v2/imports')
        self.assertEqual(response.status_code,403);conn.assert_not_called()


class Worker(unittest.TestCase):
    def run_fixture(self,fail_upload=False):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();events=[]
            def fetch(code,workspace,progress):
                progress({'current_file':'mesh.obj','completed_files':0,'total_files':4,'downloaded_bytes':0})
                progress({'current_file':'mesh.obj','completed_files':4,'total_files':4,'downloaded_bytes':20})
                return workspace/'scan.zip',[]
            def validate(bundle,workspace):
                folder=workspace/'files';folder.mkdir();inventory=[]
                for name in ('mesh.obj','mesh.mtl','texture.jpg','points.json'):
                    raw=b'source';(folder/name).write_bytes(raw)
                    inventory.append({'path':name,'size_bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
                return inventory,{'faces':56,'coordinate_system':'not_assigned'}
            def upload(client,bucket,import_id,name,path,h,size):
                if fail_upload:raise RuntimeError('private URL not for logs')
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),h)
                return {'bucket':bucket,'object_key':object_key(import_id,name),'sha256':h,'size_bytes':size,'storage_status':'verified'}
            with patch.dict(os.environ,{'SCAN_IMPORT_BUCKET':'private-scans'}),patch.object(worker,'options',return_value={'import_enabled':True}),\
                patch('backend.services.room_job_service.DATA_ROOT',root),patch.object(worker,'connect',side_effect=lambda:nullcontext(NS())),\
                patch.object(worker.cloud,'import_guard',return_value=nullcontext()),patch.object(worker.cloud,'fetch_scan_bundle',side_effect=fetch),\
                patch.object(worker.assets,'validate_zip',side_effect=validate),patch.object(worker,'get_minio_client',return_value=NS()),\
                patch.object(worker,'ensure_object',side_effect=upload),patch.object(worker.repo,'record_file') as record,\
                patch.object(worker.repo,'progress',side_effect=lambda conn,i,t,phase,**values:events.append((phase,dict(values)))),\
                patch.object(worker.repo,'publish',return_value={'state':'completed','import_id':ID}) as publish,patch.object(worker.repo,'fail') as fail:
                job={'import_id':ID,'worker_token':'token','scene_code':'SCENE','trace_id':'worker-test'}
                if fail_upload:
                    with self.assertRaisesRegex(RuntimeError,'no automatic retry'):worker.run_claimed(job)
                    publish.assert_not_called();fail.assert_called_once()
                else:
                    self.assertEqual(worker.run_claimed(job)['state'],'completed')
                    files=publish.call_args.args[3]
                    self.assertEqual(len(files),5)
                    self.assertEqual(next(f for f in files if f['role']=='points')['origin'],'vendor_api_generated')
                    self.assertEqual(events[-1][1]['completed_files'],5)
                    self.assertTrue(all(value['total_files']==5 for phase,value in events if phase=='downloading'))
                    self.assertTrue(any(phase=='downloading' and value['current_file']=='mesh.obj' for phase,value in events))
                    self.assertEqual(record.call_count,10);fail.assert_not_called()

    def test_success_publishes_only_verified_files(self):self.run_fixture()
    def test_upload_failure_never_publishes_completed(self):self.run_fixture(True)

    def test_worker_disabled_never_claims_or_downloads(self):
        with patch.object(worker,'options',return_value={'import_enabled':False}),patch.object(worker.cloud,'fetch_scan_bundle') as fetch:
            with self.assertRaises(RuntimeError):worker.run_claimed({})
            fetch.assert_not_called()

    def test_submission_logs_do_not_contain_raw_key(self):
        from render_engine.jobs import operation_logging as log
        captured=[]
        with patch.object(log,'emit',side_effect=lambda event,**fields:captured.append({**log.current_context(),**fields,'event':event})),\
             log.bind_context(trace_id='submit-test'),patch.object(service,'options',return_value={'import_enabled':True}),\
             patch.object(service,'connect',side_effect=lambda:nullcontext(NS())),\
             patch.object(service.repository,'reserve',return_value={'import_id':ID,'scene_code':'SCENE','state':'queued'}):
            service.submit('SCENE','PRIVATE_KEY_123456789',True)
        self.assertNotIn('PRIVATE_KEY',str(captured));self.assertTrue(any(e['event']=='success' for e in captured))

    def test_bounded_download_reports_actual_received_bytes(self):
        response=NS(status_code=200,headers={},iter_content=lambda size:iter([b'abc',b'de']))
        events=[]
        result=worker.cloud.bounded(response,10,time.monotonic()+10,events.append)
        self.assertEqual(result,b'abcde');self.assertEqual(events,[3,5])
