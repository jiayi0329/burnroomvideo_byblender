"""Offline storage boundaries; no PostgreSQL or MinIO service is contacted."""
from contextlib import nullcontext
import hashlib
import io
from pathlib import Path
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import MagicMock,patch
from minio.error import S3Error
from backend.adapters.minio.scan_objects import ensure_object,object_key,verify
from backend.adapters.postgres import scene_import_repository as repo

IMPORT='import-'+'a'*32


def missing():return S3Error('NoSuchKey','missing','object','request','host',None)


class Objects(unittest.TestCase):
    def source(self,raw=b'model'):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        path=Path(tmp.name).resolve()/'mesh.obj';path.write_bytes(raw)
        return path,hashlib.sha256(raw).hexdigest()

    def client(self,raw=b'model'):
        client=MagicMock();client.bucket_exists.return_value=True;client.get_bucket_policy.return_value=''
        client.stat_object.return_value=NS(size=len(raw),version_id=None)
        stream=MagicMock(wraps=io.BytesIO(raw));stream.release_conn=MagicMock();client.get_object.return_value=stream
        return client,stream

    def test_no_overwrite_identical_object(self):
        path,h=self.source();client,stream=self.client()
        value=ensure_object(client,'private',IMPORT,'mesh.obj',path,h,5)
        self.assertEqual(value['storage_status'],'verified');client.put_object.assert_not_called()
        stream.release_conn.assert_called_once();client.make_bucket.assert_not_called()

    def test_upload_then_verify_actual_stream(self):
        path,h=self.source();client,_=self.client()
        client.stat_object.side_effect=[missing(),NS(size=5,version_id=None)]
        ensure_object(client,'private',IMPORT,'mesh.obj',path,h,5)
        self.assertEqual(client.put_object.call_count,1)

    def test_remote_sha_mismatch_rejected_and_response_closed(self):
        client,stream=self.client(b'wrong')
        with self.assertRaisesRegex(ValueError,'SHA differs'):verify(client,'private','key',5,hashlib.sha256(b'model').hexdigest())
        stream.close.assert_called_once();stream.release_conn.assert_called_once()

    def test_source_change_policy_or_missing_bucket_fail_closed(self):
        path,h=self.source();client,_=self.client()
        with self.assertRaisesRegex(ValueError,'Source bytes'):ensure_object(client,'private',IMPORT,'mesh.obj',path,'0'*64,5)
        client.get_bucket_policy.return_value='public-policy'
        with self.assertRaisesRegex(ValueError,'public policy'):ensure_object(client,'private',IMPORT,'mesh.obj',path,h,5)
        client.bucket_exists.return_value=False
        with self.assertRaisesRegex(ValueError,'provisioned'):ensure_object(client,'private',IMPORT,'mesh.obj',path,h,5)
        client.put_object.assert_not_called()

    def test_paths_rejected(self):
        for name in ('../model','/model','a\\b','a//b','a/./b','https:secret'):
            with self.assertRaises(ValueError):object_key(IMPORT,name)


class Repository(unittest.TestCase):
    def conn(self):
        conn=MagicMock();conn.transaction.side_effect=lambda:nullcontext()
        return conn

    def test_same_key_reuses_and_different_payload_rejected(self):
        conn=self.conn();conn.execute.return_value.fetchone.return_value={'scene_code':'SCENE','request_hash':'b'*64,'import_id':IMPORT}
        self.assertTrue(repo.reserve(conn,'SCENE','name','a'*64,'b'*64)['reused'])
        with self.assertRaisesRegex(ValueError,'payload conflict'):repo.reserve(conn,'SCENE','name','a'*64,'c'*64)
        self.assertFalse(any('INSERT' in call.args[0] for call in conn.execute.call_args_list))

    def test_recent_limit_is_bound_and_parameterized(self):
        conn=self.conn();repo.recent(conn)
        self.assertEqual(conn.execute.call_args.args[1],(5,))
        for n in (0,6,True,'5'):
            with self.assertRaises(ValueError):repo.recent(conn,n)

    def test_duplicate_scene_records_submission_alias_for_lost_response(self):
        conn=self.conn()
        original={'import_id':IMPORT,'scene_code':'SCENE','state':'completed'}
        responses=iter([NS(),NS(fetchone=lambda:None),NS(),NS(fetchone=lambda:original),NS()])
        conn.execute.side_effect=lambda *args:next(responses)
        result=repo.reserve(conn,'SCENE','name','a'*64,'b'*64)
        self.assertTrue(result['reused'])
        self.assertIn('INSERT INTO scene_import_submissions',conn.execute.call_args.args[0])
        self.assertEqual(conn.execute.call_args.args[1],('a'*64,'b'*64,IMPORT))

    def test_recovery_hash_must_be_valid_before_query(self):
        conn=self.conn()
        with self.assertRaises(ValueError):repo.by_key(conn,'not-a-hash')
        conn.execute.assert_not_called()

    def test_read_omits_internal_keys(self):
        conn=self.conn();conn.execute.return_value.fetchone.return_value={'import_id':IMPORT,'worker_token':'secret','idempotency_key_hash':'secret'}
        value=repo.read(conn,IMPORT)
        self.assertNotIn('worker_token',value);self.assertNotIn('idempotency_key_hash',value)

    def test_progress_never_regresses_and_needs_lease(self):
        conn=self.conn();conn.execute.return_value.fetchone.return_value={'phase':'validating','completed_files':4,'downloaded_bytes':10}
        with self.assertRaisesRegex(ValueError,'backwards'):repo.progress(conn,IMPORT,'token','downloading',4,4,10,10)
        conn.execute.return_value.fetchone.return_value=None
        with self.assertRaisesRegex(ValueError,'lease'):repo.progress(conn,IMPORT,'token','persisting',4,4,10,10)

    def test_missing_or_unverified_files_never_start_transaction(self):
        conn=self.conn()
        with self.assertRaisesRegex(ValueError,'Unique files'):repo.publish(conn,IMPORT,'token',[],'a'*64,{})
        conn.transaction.assert_not_called()

    def test_failure_codes_and_file_progress_are_strict(self):
        conn=self.conn()
        with self.assertRaises(ValueError):repo.fail(conn,IMPORT,'token','https://secret')
        with self.assertRaises(ValueError):repo.record_file(conn,IMPORT,'token','mesh.obj','model','vendor_download',storage_status='verified')
        conn.transaction.assert_not_called()

    def test_lease_claim_and_expiration_do_not_restart(self):
        conn=self.conn();repo.claim(conn)
        self.assertIn('SKIP LOCKED',conn.execute.call_args.args[0])
        repo.interrupt_expired(conn)
        self.assertIn("state='interrupted'",conn.execute.call_args.args[0])
        self.assertNotIn("state='queued'",conn.execute.call_args.args[0])

    def test_failed_publication_exits_transaction_without_completion(self):
        conn=self.conn();context=MagicMock();conn.transaction.side_effect=None;conn.transaction.return_value=context
        files=[]
        for role in ('model','material','texture','points','manifest'):
            name=role+'.bin'
            files.append(dict(relative_path=name,role=role,origin='vendor_download',size_bytes=1,sha256='a'*64,
                local_relative_path='imports/'+IMPORT+'/'+name,bucket='private',object_key=object_key(IMPORT,name),
                download_status='completed',validation_status='passed',storage_status='verified'))
        def sql(query,params=()):
            if 'worker_token=%s' in query:return NS(fetchone=lambda:{'phase':'persisting','scene_code':'SCENE','scene_name':'name'})
            if 'SELECT * FROM scene_import_files' in query:return NS(fetchall=lambda:files)
            if 'INSERT INTO scenes' in query:return NS(fetchone=lambda:{'id':1})
            if 'INSERT INTO assets' in query:raise RuntimeError('simulated transaction failure')
            return NS()
        conn.execute.side_effect=sql
        with self.assertRaisesRegex(RuntimeError,'transaction failure'):repo.publish(conn,IMPORT,'token',files,'a'*64,{})
        self.assertIs(context.__exit__.call_args.args[0],RuntimeError)
        self.assertFalse(any("state='completed'" in call.args[0] for call in conn.execute.call_args_list))

    def test_storage_operation_logs_do_not_contain_paths_or_credentials(self):
        from render_engine.jobs import operation_logging as log
        captured=[]
        with patch.object(log,'emit',side_effect=lambda event,**fields:captured.append({**log.current_context(),**fields,'event':event})),log.bind_context(trace_id='storage-test'):
            with self.assertRaises(ValueError):ensure_object(MagicMock(),'private','bad','../secret',Path('/not-used'),'0'*64,1)
        terminal=[event for event in captured if event['event']=='failure']
        self.assertEqual(len(terminal),1);self.assertEqual(terminal[0]['trace_id'],'storage-test')
        self.assertNotIn('secret',str(terminal));self.assertIn('duration_ms',terminal[0])
