"""No-listener CPU API acceptance inside a disposable, no-network container."""
import hashlib
import json
import os
from pathlib import Path
import sys


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def run(config, review_root, data_root, install_root=Path('/app')):
    from fastapi.testclient import TestClient
    from backend.api.main import app
    from backend.services import room_job_service
    from experiments.story18_package import verify_sources
    from backend.services.room_v15_service import runtime_source_root
    from render_engine.jobs.operation_logging import bind_context, stage

    gates = config['gates']
    if any(os.getenv(name) == '1' for name in gates):
        raise ValueError('Image gates must start closed')
    for name, sha in config['installation'].items():
        if digest((install_root/name).read_bytes()) != sha:
            raise ValueError('Installed candidate SHA differs')
    frozen = verify_sources(runtime_source_root())
    for name, sha in config['fixtures'].items():
        if digest((review_root/name).read_bytes()) != sha:
            raise ValueError('Fixture SHA differs')
    existing = review_root/'existing'
    room_job_service.DATA_ROOT = existing
    client = TestClient(app)
    api = '/api/model-assets'
    asset = config['existing_asset']
    job = config['existing_job']
    observations = []

    def request(method, path, expected=200, **kwargs):
        response = client.request(method,path,headers={'X-Trace-ID':config['trace_id'],**kwargs.pop('headers',{})},**kwargs)
        if response.status_code != expected:
            raise ValueError('Trial HTTP status differs: '+str(response.status_code))
        if not response.headers.get('x-request-id') or not response.headers.get('x-trace-id'):
            raise ValueError('Request context missing')
        observations.append({'method':method,'status':response.status_code,'request_id':response.headers['x-request-id']})
        return response

    with bind_context(trace_id=config['trace_id']),stage('model.asset.release_trial','actual_candidate_api'):
        options = request('GET',api+'/options').json()
        if options['upload_enabled'] or options['delete_enabled'] or options['scene_build']['submission_enabled']:
            raise ValueError('Closed image API gate differs')
        request('GET',api)
        request('GET',api+'/'+asset)
        jobs = request('GET',api+'/'+asset+'/scene-builds').json()['jobs']
        if not any(j['job_id']==job and j['technical_complete'] for j in jobs):
            raise ValueError('Existing real build missing')
        base = api+'/'+asset+'/scene-builds/'+job
        result = request('GET',base+'/report').json()
        for item in result['outputs']:
            content = request('GET',base+'/files/'+item['file']).content
            if len(content)!=item['size_bytes'] or digest(content)!=item['sha256']:
                raise ValueError('Downloaded output SHA differs')
        if request('HEAD',base+'/files/scene.glb').content:
            raise ValueError('HEAD must not carry file bytes')
        # Closed gates reject a valid reservation without starting anything.
        zip_bytes = (review_root/'synthetic.zip').read_bytes()
        reservation={'filename':'isolated.zip','kind':'scan_zip','size_bytes':len(zip_bytes),'sha256':digest(zip_bytes)}
        request('POST',api,expected=403,json=reservation,headers={'Idempotency-Key':'isolated-closed-upload-key'})
        # Exercise file registry only in a fresh private directory, not production.
        temporary = data_root/'temporary-assets'
        temporary.mkdir()
        room_job_service.DATA_ROOT = temporary
        os.environ['MODEL_ASSET_UPLOAD_ENABLED']='1'
        os.environ['MODEL_ASSET_DELETE_ENABLED']='1'
        os.environ['MODEL_SPATIAL_PROCESS_ENABLED']='1'
        try:
            key='isolated-scan-upload-key'
            uploaded=request('POST',api,expected=201,json=reservation,headers={'Idempotency-Key':key}).json()
            request('POST',api,expected=201,json=reservation,headers={'Idempotency-Key':key})
            scan=uploaded['asset_id']
            request('PUT',api+'/'+scan+'/content',content=zip_bytes)
            request('GET',api+'/'+scan+'/spatial-points')
            spatial=request('POST',api+'/'+scan+'/spatial-versions',expected=201,
                            headers={'Idempotency-Key':'isolated-spatial-version-key'},json=config['spatial']).json()
            request('GET',api+'/'+scan+'/spatial-versions/'+spatial['version'])
            request('POST',api+'/'+scan+'/scene-builds',expected=403,
                    headers={'Idempotency-Key':'isolated-closed-cpu-build-key'},
                    json={'mode':'static_scan','confirmed':True,'units':'metres','units_confirmed':True})
            glb = (review_root/config['glb_fixture']).read_bytes()
            preview=request('POST',api,expected=201,headers={'Idempotency-Key':'isolated-glb-upload-key'},
                            json={'filename':'preview.glb','kind':'preview_glb','size_bytes':len(glb),'sha256':digest(glb)}).json()['asset_id']
            record=request('PUT',api+'/'+preview+'/content',content=glb).json()
            if record['status']!='preview_only':raise ValueError('GLB preview policy changed')
            request('GET',api+'/'+preview+'/scene-builds',expected=409)
            if request('GET',api+'/'+preview+'/content').content!=glb:raise ValueError('GLB bytes changed')
            request('DELETE',api+'/'+preview,json={'confirm_delete':True})
        finally:
            for name in gates:os.environ[name]='0'
        if list(temporary.rglob('scene.blend')) or list(temporary.rglob('*.mp4')):
            raise ValueError('Unexpected new build/render output')
        if digest((review_root/'existing'/config['record_file']).read_bytes()) != config['fixtures']['existing/'+config['record_file']]:
            raise ValueError('Read-only real record changed')
        return {'cpu_trial_complete':True,'main_application_imported':True,'real_outputs_verified':len(result['outputs']),
                'frozen_source_files':len(frozen['source_files']),'requests':observations,
                'isolated_synthetic_upload_tested':True,'blender_build_started':False,
                'gpu_used':False,'database_accessed':False,'production_modified':False}


def main():
    if not Path('/.dockerenv').is_file() or list(Path('/dev').glob('nvidia*')):
        raise ValueError('Disposable no-GPU container required')
    # Group-only output access for the SSH account; no world-readable data.
    os.umask(0o007)
    config=json.loads(Path(sys.argv[1]).read_text())
    result=run(config,Path('/review'),Path('/trial-data'))
    Path('/trial-data/trial-receipt.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result),flush=True)


if __name__=='__main__':main()
