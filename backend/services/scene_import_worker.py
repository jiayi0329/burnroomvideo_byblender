"""One explicitly claimed import. No renderer or database migrations."""
import hashlib
import json
import os
from pathlib import Path
import threading
import time
from backend.adapters.postgres.database import connect
from backend.adapters.postgres import scene_import_repository as repo
from backend.adapters.minio.scan_objects import ensure_object
from backend.adapters.minio.s3_io import get_minio_client
from backend.services import vendor_cloud as cloud,model_assets as assets
from backend.services.scene_import_service import options
from render_engine.jobs.operation_logging import bind_context,stage,traced


@traced('scene.import.worker','run_claimed')
def run_claimed(job):
    if not options()['import_enabled']:raise RuntimeError('V2 import disabled')
    import_id=job['import_id'];token=job['worker_token'];code=cloud.scene_code(job['scene_code'])
    if not cloud.IMPORT.fullmatch(import_id):raise ValueError('Invalid import ID')
    bucket=os.environ['SCAN_IMPORT_BUCKET']
    stop=threading.Event();lost=threading.Event()
    def heartbeat():
        with bind_context(job_id=import_id,trace_id=job.get('trace_id')):
            while not stop.wait(10):
                try:
                    with connect() as conn:repo.heartbeat(conn,import_id,token)
                except Exception:lost.set();return
    thread=threading.Thread(target=heartbeat,daemon=True);thread.start()
    progress={'completed_files':0,'total_files':None,'downloaded_bytes':0,'total_download_bytes':None,'current_file':None}
    last=[0.,0,None,None]
    def update(phase,values=None,force=True):
        if lost.is_set():raise RuntimeError('Worker lease lost')
        if values:progress.update(values)
        now=time.monotonic()
        signature=(progress['current_file'],progress['completed_files'])
        if not force and now-last[0]<1 and progress['downloaded_bytes']-last[1]<1024**2 and signature==tuple(last[2:]):return
        with connect() as conn:repo.progress(conn,import_id,token,phase,**progress)
        last[:]=[now,progress['downloaded_bytes'],*signature]
    try:
        with bind_context(job_id=import_id,trace_id=job.get('trace_id')),cloud.import_guard():
            from backend.services.room_job_service import DATA_ROOT
            root=Path(DATA_ROOT).resolve();workspace=root/code/'scan_imports'/import_id
            if workspace.resolve()!=workspace or not workspace.is_relative_to(root):raise ValueError('Unsafe workspace')
            workspace.mkdir(parents=True,exist_ok=False)
            with stage('scene.import.worker','download'):
                update('resolving')
                # Include the generated manifest in the stable overall file count.
                def on_download(event):
                    update('downloading',{**event,'total_files':event['total_files']+1},False)
                bundle,_=cloud.fetch_scan_bundle(code,workspace,progress=on_download)
            with stage('scene.import.worker','validate'):
                update('validating',{'current_file':None})
                inventory,summary=assets.validate_zip(bundle,workspace)
            manifest={'schema_version':1,'scene_code':code,'import_id':import_id,'files':inventory,
                      'validation':summary,'spatial_approved':False,'render_enabled':False}
            manifest_path=workspace/'files/manifest.json'
            manifest_path.write_text(json.dumps(manifest,sort_keys=True,indent=2),encoding='utf-8')
            manifest_sha=hashlib.sha256(manifest_path.read_bytes()).hexdigest()
            inventory.append({'path':'manifest.json','size_bytes':manifest_path.stat().st_size,'sha256':manifest_sha})
            client=get_minio_client();files=[]
            update('persisting',{'total_files':len(inventory)})
            with stage('scene.import.worker','persist_verified_objects'):
                for entry in inventory:
                    name=entry['path'];path=workspace/'files'/name
                    role=('manifest' if name=='manifest.json' else 'points' if name=='points.json' else
                          'model' if name.lower().endswith('.obj') else 'material' if name.lower().endswith('.mtl') else 'texture')
                    origin='system_generated' if role=='manifest' else 'vendor_api_generated' if role=='points' else 'vendor_download'
                    update('persisting',{'current_file':name})
                    with connect() as conn:repo.record_file(conn,import_id,token,name,role,origin,entry['size_bytes'],entry['sha256'],'completed','passed')
                    stored=ensure_object(client,bucket,import_id,name,path,entry['sha256'],entry['size_bytes'])
                    with connect() as conn:repo.record_file(conn,import_id,token,name,role,origin,entry['size_bytes'],entry['sha256'],'completed','passed','verified',bucket)
                    files.append({**stored,'relative_path':name,'role':role,'origin':origin,
                                  'download_status':'completed','validation_status':'passed',
                                  'local_relative_path':path.relative_to(root/code).as_posix()})
                update('persisting',{'completed_files':len(files),'current_file':None})
                with connect() as conn:result=repo.publish(conn,import_id,token,files,manifest_sha,summary)
                return result
    except Exception:
        try:
            with connect() as conn:repo.fail(conn,import_id,token,'scene_import_execution_failed')
        except Exception:pass  # Lease owner may have changed; never overwrite another worker.
        raise RuntimeError('Scene import failed; preserve original task, no automatic retry') from None
    finally:
        stop.set();thread.join(timeout=12)
