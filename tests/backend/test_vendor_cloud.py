"""Offline vendor/ASGI checks: synthetic source bytes, no live credentials/network."""
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from contextlib import nullcontext
from unittest.mock import patch
from urllib.parse import urlsplit
import zipfile

from fastapi.testclient import TestClient
from backend.api.main import app
from backend.services import vendor_cloud as cloud, model_assets as assets, room_job_service
from render_engine.jobs import operation_logging as log
from tests.backend.test_model_assets import bundle


class Response:
    def __init__(self, raw, status=200):
        self.raw=raw; self.status_code=status; self.headers={'Content-Length':str(len(raw))}
    def iter_content(self, size): yield self.raw
    def __enter__(self): return self
    def __exit__(self,*args): pass


class VendorCloudTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        for name,value in [('DATA_ROOT',self.root)]:
            p=patch.object(room_job_service,name,value);p.start();self.addCleanup(p.stop)
        env={'DK_APPKEY':'offline-test-secret','DK_CLOUD_READ_ENABLED':'1','DK_CLOUD_IMPORT_ENABLED':'1',
             'DK_DOWNLOAD_HOSTS':'files.vendor.example','MODEL_ASSET_UPLOAD_ENABLED':'1'}
        p=patch.dict(os.environ,env);p.start();self.addCleanup(p.stop)
        p=patch.object(cloud,'import_guard',return_value=nullcontext());p.start();self.addCleanup(p.stop)
        p=patch.object(cloud,'runtime_available',return_value=True);p.start();self.addCleanup(p.stop)
        with zipfile.ZipFile(io.BytesIO(bundle())) as archive:
            self.files={n:archive.read(n) for n in archive.namelist()}
        self.posts=[];self.gets=[]
        outer=self
        class Session:
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def post(self,url,**kwargs):
                outer.posts.append((url,kwargs))
                if url.endswith('/getSceneList'): data={'list':[{'sceneCode':'NEW-SCAN','sceneName':'new scan'}]}
                elif url.endswith('/getSceneObj'): data=['https://files.vendor.example/'+n+'?signature=private' for n in outer.files if n!='points.json']
                else:data=json.loads(outer.files['points.json'])
                return Response(json.dumps({'code':0,'success':True,'data':data}).encode())
            def get(self,url,**kwargs):
                outer.gets.append((url,kwargs))
                return Response(outer.files[urlsplit(url).path[1:]])
        p=patch.object(cloud,'new_session',side_effect=Session);p.start();self.addCleanup(p.stop)
        p=patch.object(cloud.socket,'getaddrinfo',return_value=[(2,1,6,'',('8.8.8.8',443))]);p.start();self.addCleanup(p.stop)
        self.client=TestClient(app)

    def submit(self,key='offline-import-key-0001',code='NEW-SCAN'):
        return self.client.post('/api/vendor-cloud/imports',headers={'Idempotency-Key':key},json={'scene_code':code,'confirmed':True})

    def test_list_and_preview_are_readonly_and_do_not_return_links_or_credentials(self):
        rows=self.client.get('/api/vendor-cloud/scenes/page/1')
        self.assertEqual(rows.status_code,200)
        result=self.client.get('/api/vendor-cloud/scenes/NEW-SCAN')
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(result.json()['point_count'],1)
        self.assertEqual(result.json()['download_hosts'],['files.vendor.example'])
        self.assertNotIn('signature',result.text);self.assertNotIn('offline-test-secret',result.text)
        self.assertFalse((self.root/'uploaded_assets').exists());self.assertFalse(self.gets)

    def test_import_uses_independent_registry_and_same_key_does_not_redownload(self):
        r=self.submit();self.assertEqual(r.status_code,200,r.text)
        receipt=r.json();self.assertEqual(receipt['outcome'],'completed')
        record=assets.read(receipt['asset_id'])
        self.assertEqual(record['status'],'awaiting_spatial_configuration')
        self.assertEqual(record['cloud_source']['scene_code'],'NEW-SCAN')
        self.assertIsNone(record['summary']['room_boundary']);self.assertIsNone(record['summary']['ignition_point'])
        self.assertFalse(record['render_enabled']);self.assertFalse(record['postgres_registered'])
        self.assertEqual((assets.directory(receipt['asset_id'])/'files/mesh.obj').read_bytes(),self.files['mesh.obj'])
        self.assertEqual(len(self.gets),3)
        self.assertTrue(all('headers' not in kw for _,kw in self.gets))
        self.assertTrue(all(kw['allow_redirects'] is False for _,kw in self.gets+self.posts))
        again=self.submit();self.assertEqual(again.json(),receipt);self.assertEqual(len(self.gets),3)
        recovered=self.client.get('/api/vendor-cloud/imports/'+receipt['import_id'])
        self.assertEqual(recovered.json(),receipt)
        self.assertTrue(recovered.headers.get('x-request-id'))
        self.assertEqual(self.submit(code='OTHER').status_code,409)

    def test_disabled_gate_never_calls_vendor(self):
        for name in ('DK_CLOUD_READ_ENABLED','DK_CLOUD_IMPORT_ENABLED','MODEL_ASSET_UPLOAD_ENABLED'):
            with patch.dict(os.environ,{name:'0'}):
                self.assertEqual(self.submit().status_code,403)
        self.assertFalse(self.posts);self.assertFalse(self.gets)

    def test_failed_import_preserves_receipt_and_blocks_retry(self):
        with patch.object(cloud,'source_files',side_effect=assets.AssetError(422,'vendor_scan_inputs_incomplete')):
            first=self.submit();second=self.submit()
        self.assertEqual(first.status_code,422);self.assertEqual(second.status_code,409)
        folder=next((self.root/'vendor_imports').iterdir())
        receipt=self.client.get('/api/vendor-cloud/imports/'+folder.name).json()
        self.assertEqual(receipt['outcome'],'failed');self.assertFalse(receipt['automatic_retry'])
        self.assertFalse(self.posts)

    def test_unconfirmed_outcome_does_not_start_again(self):
        import hashlib
        ident='import-'+hashlib.sha256(b'offline-import-key-0001').hexdigest()[:32]
        path=cloud.request_directory(ident);path.mkdir(parents=True)
        (path/'request.json').write_text(json.dumps({'scene_code':'NEW-SCAN'}))
        self.assertEqual(self.submit().status_code,409)
        self.assertEqual(cloud.read_import(ident)['outcome'],'unconfirmed')
        self.assertFalse(self.posts)

    def test_rejects_credentials_traversal_http_private_dns_and_unapproved_hosts(self):
        for url in ('http://files.vendor.example/mesh.obj','https://evil.example/mesh.obj',
                    'https://user:pass@files.vendor.example/mesh.obj','https://files.vendor.example/%2e%2e%2fmesh.obj'):
            with self.subTest(url=url), self.assertRaises((assets.AssetError,ValueError)):cloud.download_name(url,True)
        with patch.object(cloud.socket,'getaddrinfo',return_value=[(2,1,6,'',('127.0.0.1',443))]):
            with self.assertRaises(assets.AssetError):cloud.download_name('https://files.vendor.example/mesh.obj',True)

    def test_download_redirect_and_size_limits_stop(self):
        for response in (Response(b'',302),Response(b'x'*10)):
            with self.assertRaises(assets.AssetError):cloud.bounded(response,5,float('inf'))

    def test_unsupported_runtime_keeps_import_disabled_but_read_queries_available(self):
        with patch.object(cloud,'runtime_available',return_value=False):
            options=cloud.options()
            self.assertFalse(options['import_enabled']);self.assertTrue(options['read_enabled'])
            self.assertEqual(self.submit().status_code,403)
        self.assertFalse(self.posts)

    def test_bad_material_reference_is_not_registered_as_ready(self):
        self.files['mesh.mtl']=b'newmtl scan\nmap_Kd missing.png\n'
        r=self.submit();self.assertEqual(r.status_code,422)
        record=assets.listing()['assets'][0]
        self.assertEqual(record['status'],'validation_failed')

    def test_unsupported_point_schema_fails_before_asset_creation(self):
        self.files['points.json']=b'{"point":[{"datasetLocation":[0,0,0]}]}'
        self.assertEqual(self.submit().status_code,422)
        self.assertFalse((self.root/'uploaded_assets').exists());self.assertFalse(self.gets)

    def test_bound_source_metadata_changes_stop_before_download(self):
        path=self.root/'candidate';path.mkdir()
        expected={'scene_code':'NEW-SCAN','files':['mesh.obj','mesh.mtl','texture.png'],
                  'point_count':3,'point_schema':'scanner_pose_device_v1','download_hosts':['files.vendor.example']}
        with self.assertRaises(assets.AssetError):cloud.fetch_scan_bundle('NEW-SCAN',path,expected)
        self.assertFalse(self.gets)

    def test_vendor_rejection_has_safe_endpoint_code_without_message_or_credentials(self):
        raw=json.dumps({'code':403,'success':False,'message':'授权失败 offline-test-secret https://secret.example/?token=hidden'}).encode()
        with patch.object(cloud,'new_session') as factory:
            factory.return_value.__enter__.return_value.post.return_value=Response(raw)
            with self.assertRaises(cloud.VendorResponseError) as raised:
                cloud.vendor_json('/scene/getSceneObj',{'sceneCode':'NEW-SCAN'})
        data=raised.exception.diagnostic
        self.assertEqual(data['endpoint'],'/scene/getSceneObj');self.assertEqual(data['vendor_code'],403)
        self.assertEqual(data['http_status'],200);self.assertEqual(data['category_hint'],'authorization_or_permission')
        self.assertNotIn('offline-test-secret',json.dumps(data));self.assertNotIn('secret.example',json.dumps(data))

    def test_success_failure_logs_and_no_sensitive_values(self):
        events=[]
        def capture(event,**fields):events.append({**log.current_context(),**fields,'event':event})
        with patch.object(log,'emit',side_effect=capture),log.bind_context(trace_id='vendor-test-trace',request_id='vendor-test-request'):
            cloud.scenes()
            with self.assertRaises(assets.AssetError):cloud.scenes(0)
        terminal=[e for e in events if e.get('stage')=='list_scenes' and e['event'] in ('success','failure')]
        self.assertEqual([e['event'] for e in terminal],['success','failure'])
        self.assertTrue(all(e['trace_id']=='vendor-test-trace' and e['request_id']=='vendor-test-request' for e in terminal))
        self.assertNotIn('offline-test-secret',json.dumps(events));self.assertNotIn('signature=private',json.dumps(events))


if __name__=='__main__':unittest.main()
