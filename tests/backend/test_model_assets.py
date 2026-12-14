"""Real ASGI/file upload checks on tiny synthetic assets; no live service/GPU/DB."""
import base64,hashlib,io,json,os,struct,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.api.main import app
from backend.services import model_assets,room_job_service

def glb(external=False):
    data={'asset':{'version':'2.0'},'meshes':[{'primitives':[{'attributes':{'POSITION':0}}]}],
        'buffers':[{'byteLength':36}], 'bufferViews':[{'buffer':0,'byteOffset':0,'byteLength':36}],
        'accessors':[{'bufferView':0,'componentType':5126,'count':3,'type':'VEC3','min':[0,0,0],'max':[1,1,0]}],
        'nodes':[{'mesh':0}],'scenes':[{'nodes':[0]}],'scene':0}
    if external:data['buffers'][0]['uri']='http://invalid.example/file'
    raw=json.dumps(data,separators=(',',':')).encode();raw+=b' '*((-len(raw))%4)
    binary=struct.pack('<9f',0,0,0,1,0,0,0,1,0)
    payload=struct.pack('<II',len(raw),0x4e4f534a)+raw+struct.pack('<II',len(binary),0x004e4942)+binary
    return struct.pack('<4sII',b'glTF',2,len(payload)+12)+payload

def bundle(extra=None):
    output=io.BytesIO()
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr('mesh.obj','mtllib mesh.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nvt 0 0\nvt 1 0\nvt 0 1\nusemtl scan\nf 1/1 2/2 3/3\n')
        z.writestr('mesh.mtl','newmtl scan\nmap_Kd texture.png\n')
        z.writestr('texture.png',base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aGioAAAAASUVORK5CYII='))
        z.writestr('points.json',json.dumps({'points':[{'id':'new-point','position':[0,0,0]}]}))
        if extra:
            for name,data in extra.items():z.writestr(name,data)
    return output.getvalue()

class ModelAssets(unittest.TestCase):
    def setUp(self):
        self.temporary=tempfile.TemporaryDirectory();self.addCleanup(self.temporary.cleanup)
        self.root=Path(self.temporary.name).resolve()
        p=patch.object(room_job_service,'DATA_ROOT',self.root);p.start();self.addCleanup(p.stop)
        p=patch.dict(os.environ,{'MODEL_ASSET_UPLOAD_ENABLED':'1','MODEL_ASSET_DELETE_ENABLED':'1'});p.start();self.addCleanup(p.stop)
        self.client=TestClient(app)

    def reserve(self,data,kind='preview_glb',key='synthetic-upload-key-001',sha=None):
        return self.client.post('/api/model-assets',headers={'Idempotency-Key':key},json={'kind':kind,'filename':'asset.glb' if kind=='preview_glb' else 'scan.zip','size_bytes':len(data),'sha256':sha or hashlib.sha256(data).hexdigest()})

    def upload(self,data,kind='preview_glb',**kwargs):
        reserved=self.reserve(data,kind,**kwargs);self.assertEqual(reserved.status_code,201,reserved.text)
        asset_id=reserved.json()['asset_id']
        return asset_id,self.client.put(f'/api/model-assets/{asset_id}/content',content=data)

    def test_glb_persistent_preview_and_delete_are_not_render_inputs(self):
        data=glb();asset_id,response=self.upload(data)
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()['status'],'preview_only')
        self.assertEqual(response.json()['last_request_id'],response.headers['x-request-id'])
        self.assertFalse(response.json()['render_enabled']);self.assertFalse(response.json()['processing_enabled'])
        self.assertFalse(response.json()['postgres_registered'])
        content=self.client.get(f'/api/model-assets/{asset_id}/content')
        self.assertEqual(content.content,data);self.assertEqual(content.headers['x-asset-sha256'],hashlib.sha256(data).hexdigest())
        self.assertEqual(self.client.get('/api/model-assets').json()['assets'][0]['asset_id'],asset_id)
        for value in (False,1):self.assertEqual(self.client.request('DELETE',f'/api/model-assets/{asset_id}',json={'confirm_delete':value}).status_code,422)
        removed=self.client.request('DELETE',f'/api/model-assets/{asset_id}',json={'confirm_delete':True})
        self.assertEqual(removed.status_code,200);self.assertEqual(self.client.get('/api/model-assets').json()['assets'],[])
        self.assertEqual(self.client.get(f'/api/model-assets/{asset_id}/content').status_code,409)
        self.assertTrue((model_assets.directory(asset_id)/'original.bin').is_file())

    def test_zip_validates_actual_geometry_uv_material_texture_without_room8_defaults(self):
        asset_id,response=self.upload(bundle(),'scan_zip')
        self.assertEqual(response.status_code,200,response.text)
        record=response.json();self.assertEqual(record['status'],'awaiting_spatial_configuration')
        self.assertIsNone(record['summary']['room_boundary']);self.assertIsNone(record['summary']['ignition_point'])
        self.assertEqual(record['summary']['vertices'],3);self.assertEqual(len(record['files']),4)
        self.assertIn(b'mtllib',self.client.get(f'/api/model-assets/{asset_id}/files/mesh.obj').content)
        self.assertEqual(self.client.get(f'/api/model-assets/{asset_id}/files/record.json').status_code,404)

    def test_rejects_external_glb_resources_and_retains_failed_record(self):
        asset_id,response=self.upload(glb(True))
        self.assertEqual(response.status_code,422)
        record=self.client.get(f'/api/model-assets/{asset_id}').json()
        self.assertEqual(record['status'],'validation_failed');self.assertNotIn('invalid.example',response.text)
        self.assertEqual(self.client.get(f'/api/model-assets/{asset_id}/content').status_code,409)

    def test_nonfinite_glb_buffer_positions_are_rejected(self):
        data=bytearray(glb());struct.pack_into('<f',data,len(data)-36,float('nan'))
        _,response=self.upload(bytes(data))
        self.assertEqual(response.status_code,422)

    def test_invalid_normals_and_multiple_mtl_libraries_are_not_marked_ready(self):
        with zipfile.ZipFile(io.BytesIO(bundle())) as archive:files={name:archive.read(name) for name in archive.namelist()}
        for i,modified in enumerate((
            {**files,'mesh.obj':files['mesh.obj']+b'vn NaN 0 1\n'},
            {**files,'mesh.obj':files['mesh.obj'].replace(b'mtllib mesh.mtl',b'mtllib mesh.mtl second.mtl'),'second.mtl':b'newmtl other\n'},
        )):
            out=io.BytesIO()
            with zipfile.ZipFile(out,'w') as archive:
                for name,data in modified.items():archive.writestr(name,data)
            _,response=self.upload(out.getvalue(),'scan_zip',key=f'format-validation-key-{i:04}')
            self.assertEqual(response.status_code,422)

    def test_archive_path_and_script_entries_never_extract_outside_new_asset(self):
        for index,name in enumerate(('../escape.obj','/escape.obj','C:/escape.obj','code.py','mesh.OBJ')):
            with self.subTest(name=name):
                _,response=self.upload(bundle({name:'no'}),'scan_zip',key=f'synthetic-upload-key-{index:04}')
                self.assertEqual(response.status_code,422)
        self.assertFalse((self.root/'escape.obj').exists())

    def test_sha_size_and_duplicate_upload_protection(self):
        data=glb();asset_id,response=self.upload(data,sha='0'*64)
        self.assertEqual(response.status_code,422)
        self.assertEqual(self.client.put(f'/api/model-assets/{asset_id}/content',content=data).status_code,409)
        self.assertEqual(self.reserve(data,sha='0'*64).json()['asset_id'],asset_id)
        self.assertEqual(self.reserve(data).status_code,409)

    def test_flags_and_non_uploaded_ids(self):
        with patch.dict(os.environ,{'MODEL_ASSET_UPLOAD_ENABLED':'0'}):self.assertEqual(self.reserve(glb()).status_code,403)
        self.assertEqual(self.client.get('/api/model-assets/Room8').status_code,404)
        self.assertEqual(self.client.request('DELETE','/api/model-assets/Room8',json={'confirm_delete':True}).status_code,404)
        self.assertFalse((self.root/'uploaded_assets').exists())

    def test_upload_and_delete_cannot_race_or_overwrite_an_existing_attempt(self):
        record=self.reserve(glb()).json();asset_id=record['asset_id']
        model_assets.begin_upload(asset_id)
        self.assertEqual(self.client.request('DELETE',f'/api/model-assets/{asset_id}',json={'confirm_delete':True}).status_code,409)
        self.assertEqual(self.client.put(f'/api/model-assets/{asset_id}/content',content=glb()).status_code,409)
        self.assertEqual(model_assets.read(asset_id)['status'],'uploading')

    def test_incomplete_registration_does_not_hide_other_records(self):
        record=self.reserve(glb()).json();incomplete='asset-'+'f'*32
        model_assets.directory(incomplete).mkdir()
        response=self.client.get('/api/model-assets')
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()['incomplete_asset_ids'],[incomplete])
        self.assertEqual(response.json()['assets'][0]['asset_id'],record['asset_id'])

    def test_upload_does_not_call_gpu_launcher_or_database(self):
        from backend.adapters.postgres import room_job_repository
        with patch.object(room_job_service,'submit') as submit,patch.object(room_job_repository,'create_summary') as database:
            _,response=self.upload(bundle(),'scan_zip')
        self.assertEqual(response.status_code,200);submit.assert_not_called();database.assert_not_called()

    def test_success_failure_operations_have_trace_request_duration_without_file_contents(self):
        from render_engine.jobs import operation_logging as log
        captured=[]
        def emit(event,**fields):captured.append({**log.current_context(),**fields,'event':event})
        with patch.object(log,'emit',side_effect=emit):
            self.upload(glb(),key='logging-valid-key-0001')
            self.upload(glb(True),key='logging-invalid-key-0001')
        checked=[e for e in captured if e.get('stage')=='validate_received_file' and e['event'] in ('success','failure')]
        self.assertEqual([e['event'] for e in checked],['success','failure'])
        for event in checked:
            self.assertTrue(event['trace_id']);self.assertTrue(event['request_id']);self.assertGreaterEqual(event['duration_ms'],0)
            self.assertNotIn('filename',event);self.assertNotIn('payload',event)
