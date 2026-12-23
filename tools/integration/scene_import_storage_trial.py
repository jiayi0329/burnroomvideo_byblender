"""Disposable database/object-store integration checks. No vendor or worker calls."""
import hashlib
import io
import json
import os
from pathlib import Path
import sys


def main():
    root=Path('/review');config=json.loads((root/'trial.json').read_text(encoding='utf-8'))
    if not Path('/.dockerenv').is_file() or os.getenv('SCENE_IMPORT_ISOLATED_TRIAL')!='1':raise RuntimeError('Disposable trial required')
    if os.getenv('PGHOST')!='postgres' or os.getenv('PGDATABASE')!='burnscape_trial' or os.getenv('MINIO_ENDPOINT')!='minio:9000':
        raise ValueError('Independent storage endpoints required')
    if list(Path('/dev').glob('nvidia*')):raise ValueError('No GPU devices permitted')
    for name,expected in config['source_sha256'].items():
        path=root/'source'/name
        if path.resolve()!=path or hashlib.sha256(path.read_bytes()).hexdigest()!=expected:raise ValueError('Trial source changed')
    sys.path.insert(0,str(root/'source'))
    from backend.adapters.postgres.database import connect,migrate
    from backend.adapters.postgres import scene_import_repository as repo
    from backend.adapters.minio.s3_io import get_minio_client
    from backend.adapters.minio.scan_objects import ensure_object,object_key
    from backend.services import model_assets as assets,room_job_service as jobs
    from backend.api.scene_imports import router
    from backend.services.request_logging import OperationLoggingMiddleware
    from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    jobs.DATA_ROOT=Path('/work/data');jobs.DATA_ROOT.mkdir()
    with bind_context(trace_id=config['trace_id'],sink=JsonlSink('/work/operations')),stage('scene.import.trial','real_isolated_storage'):
        migrate()
        with connect(admin=True) as conn:
            rows=conn.execute('SELECT version,sha256 FROM schema_migrations ORDER BY version').fetchall()
            if {row['version']:row['sha256'] for row in rows}!=config['migration_sha256']:raise ValueError('Trial migrations differ')
        client=get_minio_client();bucket=os.environ['SCAN_IMPORT_BUCKET']
        if client.bucket_exists(bucket):raise ValueError('Fresh trial bucket required')
        client.make_bucket(bucket)
        app=FastAPI();app.add_middleware(OperationLoggingMiddleware);app.include_router(router)
        http=TestClient(app);base='/api/vendor-cloud/v2'
        def submit(key,scene='SYNTHETIC-TRIAL'):
            return http.post(base+'/imports',json={'scene_code':scene,'confirmed':True},headers={'Idempotency-Key':key})
        first=submit('trial-original-key-123456')
        if first.status_code!=202:raise ValueError('Trial API reservation failed')
        import_id=first.json()['import_id']
        if submit('trial-original-key-123456').json()['import_id']!=import_id:raise ValueError('Idempotency differs')
        if submit('trial-original-key-123456','OTHER').status_code!=409:raise ValueError('Key conflict accepted')
        alias='trial-alias-key-123456'
        if submit(alias).json()['import_id']!=import_id:raise ValueError('Duplicate source created')
        recovered=http.get(base+'/submissions/'+hashlib.sha256(alias.encode()).hexdigest())
        if recovered.status_code!=200 or recovered.json()['import_id']!=import_id:raise ValueError('Alias recovery failed')
        with connect() as conn:job=repo.claim(conn)
        if job['import_id']!=import_id:raise ValueError('Unexpected trial lease')
        token=job['worker_token'];work=Path('/work/fixture');work.mkdir()
        inventory,summary=assets.validate_zip(root/'synthetic.zip',work)
        manifest=work/'files/manifest.json';manifest.write_text(json.dumps({'files':inventory,'summary':summary}),encoding='utf-8')
        mh=digest(manifest);inventory.append({'path':'manifest.json','sha256':mh,'size_bytes':manifest.stat().st_size})
        with connect() as conn:repo.progress(conn,import_id,token,'persisting',len(inventory),len(inventory))
        files=[]
        for entry in inventory:
            name=entry['path'];path=work/'files'/name
            role='manifest' if name=='manifest.json' else 'points' if name=='points.json' else 'model' if name.endswith('.obj') else 'material' if name.endswith('.mtl') else 'texture'
            origin='system_generated' if role=='manifest' else 'vendor_api_generated' if role=='points' else 'vendor_download'
            stored=ensure_object(client,bucket,import_id,name,path,entry['sha256'],entry['size_bytes'])
            with connect() as conn:repo.record_file(conn,import_id,token,name,role,origin,entry['size_bytes'],entry['sha256'],'completed','passed','verified',bucket)
            files.append({**stored,'relative_path':name,'local_relative_path':'scan_imports/'+import_id+'/'+name,'role':role,'origin':origin,'download_status':'completed','validation_status':'passed'})
        # Deliberate failure trigger in THIS disposable database proves rollback.
        with connect(admin=True) as conn:
            conn.execute("CREATE FUNCTION trial_reject_asset() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'trial rejection'; END $$")
            conn.execute('CREATE TRIGGER trial_reject BEFORE INSERT ON assets FOR EACH ROW EXECUTE FUNCTION trial_reject_asset()')
        try:
            with connect() as conn:repo.publish(conn,import_id,token,files,mh,summary)
        except Exception as exc:
            if getattr(exc,'sqlstate',None)!='P0001':raise
        else:raise ValueError('Rollback test did not fail')
        with connect() as conn:
            if conn.execute('SELECT count(*) AS n FROM scan_model_versions').fetchone()['n']!=0:raise ValueError('Partial version published')
            if repo.read(conn,import_id)['state']!='running':raise ValueError('Failed transaction marked complete')
        with connect(admin=True) as conn:conn.execute('DROP TRIGGER trial_reject ON assets');conn.execute('DROP FUNCTION trial_reject_asset()')
        with connect() as conn:repo.publish(conn,import_id,token,files,mh,summary)
        final=http.get(base+'/imports/'+import_id)
        if final.status_code!=200 or final.json()['state']!='completed' or len(final.json()['files'])!=len(files):raise ValueError('Final API evidence missing')
        if any(k in final.json() for k in ('worker_token','idempotency_key_hash','request_hash')):raise ValueError('Internal keys exposed')
        # Existing wrong object must be rejected, never overwritten.
        wrong_id='import-'+'f'*32;key=object_key(wrong_id,'scan.obj')
        client.put_object(bucket,key,io.BytesIO(b'wrong'),length=5)
        original=work/'files/scan.obj'
        try:ensure_object(client,bucket,wrong_id,'scan.obj',original,digest(original),original.stat().st_size)
        except ValueError:pass
        else:raise ValueError('Mismatched object accepted')
        for n in range(6):
            if submit('history-key-123456-'+str(n),'HISTORY-'+str(n)).status_code!=202:raise ValueError('History fixture failed')
        history=http.get(base+'/imports').json()['imports']
        if len(history)!=5 or history[0]['scene_code']!='HISTORY-5':raise ValueError('Recent five differs')
        result={'trial_complete':True,'migrations_verified':True,'object_readback_verified':True,
            'rollback_verified':True,'idempotency_and_alias_verified':True,'recent_five_verified':True,
            'application_role_verified':True,'source_files':len(files),'vendor_contacted':False,
            'worker_executed':False,'gpu_used':False,'production_modified':False}
        Path('/work/storage-trial.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        print(json.dumps(result),flush=True)


if __name__=='__main__':main()
