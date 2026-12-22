"""Explicit transaction-based source import repository; no connection on import."""
import json
import re
import uuid
from backend.adapters.minio.scan_objects import object_key
from render_engine.jobs.operation_logging import traced


def sha(value):
    if not isinstance(value,str) or not re.fullmatch(r'[a-f0-9]{64}',value):raise ValueError('SHA required')
    return value


@traced('scene.import.database','reserve')
def reserve(conn,scene_code,scene_name,key_hash,request_hash,trace_id=None):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,96}',scene_code):raise ValueError('Invalid scene code')
    sha(key_hash);sha(request_hash)
    with conn.transaction():
        conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',('scan-key:'+key_hash,))
        row=conn.execute('''SELECT j.*,s.request_hash AS submission_request_hash FROM scene_import_jobs j
            LEFT JOIN scene_import_submissions s ON s.import_id=j.import_id AND s.key_hash=%s
            WHERE j.idempotency_key_hash=%s OR s.key_hash=%s''',(key_hash,key_hash,key_hash)).fetchone()
        if row:
            if (row.get('submission_request_hash') or row['request_hash'])!=request_hash or row['scene_code']!=scene_code:raise ValueError('Idempotency payload conflict')
            return {**row,'reused':True}
        conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',('scan-scene:'+scene_code,))
        row=conn.execute("SELECT * FROM scene_import_jobs WHERE provider='4dkankan' AND scene_code=%s AND state IN ('queued','running','completed')",(scene_code,)).fetchone()
        if row:
            conn.execute('INSERT INTO scene_import_submissions(key_hash,request_hash,import_id) VALUES(%s,%s,%s)',(key_hash,request_hash,row['import_id']))
            return {**row,'reused':True}
        created=conn.execute('''INSERT INTO scene_import_jobs
            (import_id,provider,scene_code,scene_name,idempotency_key_hash,request_hash,trace_id)
            VALUES (%s,'4dkankan',%s,%s,%s,%s,%s) RETURNING *''',
            ('import-'+uuid.uuid4().hex,scene_code,scene_name,key_hash,request_hash,trace_id)).fetchone()
        conn.execute('INSERT INTO scene_import_submissions(key_hash,request_hash,import_id) VALUES(%s,%s,%s)',(key_hash,request_hash,created['import_id']))
        return created


@traced('scene.import.database','recent')
def recent(conn,limit=5):
    if isinstance(limit,bool) or not isinstance(limit,int) or not 1<=limit<=5:raise ValueError('Limit must be 1 to 5')
    return conn.execute('''SELECT import_id,scene_code,scene_name,state,phase,created_at,updated_at
        FROM scene_import_jobs ORDER BY created_at DESC,import_id DESC LIMIT %s''',(limit,)).fetchall()


@traced('scene.import.database','read')
def read(conn,import_id):
    object_key(import_id,'manifest.json')
    row=conn.execute('SELECT * FROM scene_import_jobs WHERE import_id=%s',(import_id,)).fetchone()
    if row is None:raise LookupError('Import not found')
    # Internal reservation/worker secrets never leave the repository read model.
    result={k:v for k,v in row.items() if k not in ('idempotency_key_hash','request_hash','worker_token','lease_until')}
    result['files']=conn.execute('SELECT relative_path,role,origin,size_bytes,sha256,download_status,validation_status,storage_status FROM scene_import_files WHERE import_id=%s ORDER BY relative_path',(import_id,)).fetchall()
    result['file_count_known']=result.get('total_files') is not None
    result['result']=conn.execute('SELECT version_id,manifest_sha256,spatial_status FROM scan_model_versions WHERE import_id=%s',(import_id,)).fetchone() if row.get('state')=='completed' else None
    return result


@traced('scene.import.database','recover_submission')
def by_key(conn,key_hash):
    sha(key_hash)
    row=conn.execute('''SELECT j.import_id FROM scene_import_jobs j LEFT JOIN scene_import_submissions s
        ON s.import_id=j.import_id AND s.key_hash=%s WHERE j.idempotency_key_hash=%s OR s.key_hash=%s''',(key_hash,key_hash,key_hash)).fetchone()
    if not row:raise LookupError('Submission not found')
    return read(conn,row['import_id'])


@traced('scene.import.database','claim')
def claim(conn):
    token=uuid.uuid4().hex
    with conn.transaction():
        return conn.execute('''UPDATE scene_import_jobs SET state='running',phase='resolving',worker_token=%s,
            lease_until=now()+interval '60 seconds',started_at=now(),updated_at=now(),revision=revision+1
            WHERE import_id=(SELECT import_id FROM scene_import_jobs WHERE state='queued'
            ORDER BY created_at,import_id FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING *''',(token,)).fetchone()


def owned(conn,import_id,token):
    object_key(import_id,'manifest.json')
    row=conn.execute("SELECT * FROM scene_import_jobs WHERE import_id=%s AND worker_token=%s AND state='running' AND lease_until>now() FOR UPDATE",(import_id,token)).fetchone()
    if not row:raise ValueError('Worker lease lost')
    return row


@traced('scene.import.database','heartbeat')
def heartbeat(conn,import_id,token):
    with conn.transaction():
        row=conn.execute("UPDATE scene_import_jobs SET lease_until=now()+interval '60 seconds' WHERE import_id=%s AND worker_token=%s AND state='running' AND lease_until>now() RETURNING import_id",(import_id,token)).fetchone()
        if not row:raise ValueError('Worker lease lost')


@traced('scene.import.database','record_file')
def record_file(conn,import_id,token,relative_path,role,origin,size_bytes=None,sha256=None,
                download_status='pending',validation_status='pending',storage_status='pending',bucket=None):
    key=object_key(import_id,relative_path)
    if role not in ('model','material','texture','points','manifest') or origin not in ('vendor_download','vendor_api_generated','system_generated'):
        raise ValueError('Invalid file role or origin')
    if download_status not in ('pending','running','completed','failed') or validation_status not in ('pending','passed','failed') or storage_status not in ('pending','verified','failed'):
        raise ValueError('Invalid file state')
    if size_bytes is not None and (isinstance(size_bytes,bool) or not isinstance(size_bytes,int) or size_bytes<0):raise ValueError('Invalid file size')
    if sha256 is not None:sha(sha256)
    if storage_status=='verified' and (not bucket or sha256 is None or size_bytes is None or validation_status!='passed' or download_status!='completed'):
        raise ValueError('Verified storage evidence required')
    with conn.transaction():
        owned(conn,import_id,token)
        old=conn.execute('SELECT * FROM scene_import_files WHERE import_id=%s AND relative_path=%s FOR UPDATE',(import_id,relative_path)).fetchone()
        if old and (old['role']!=role or old['origin']!=origin or (old['sha256'] and old['sha256']!=sha256)):
            raise ValueError('Existing file identity changed')
        if old and old['storage_status']=='verified':raise ValueError('Verified file is immutable')
        conn.execute('''INSERT INTO scene_import_files(import_id,relative_path,role,origin,size_bytes,sha256,
            download_status,validation_status,storage_status,bucket,object_key)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(import_id,relative_path) DO UPDATE SET size_bytes=EXCLUDED.size_bytes,sha256=EXCLUDED.sha256,
            download_status=EXCLUDED.download_status,validation_status=EXCLUDED.validation_status,
            storage_status=EXCLUDED.storage_status,bucket=EXCLUDED.bucket,object_key=EXCLUDED.object_key''',
            (import_id,relative_path,role,origin,size_bytes,sha256,download_status,validation_status,storage_status,bucket,key if bucket else None))


@traced('scene.import.database','fail')
def fail(conn,import_id,token,error_code):
    if not re.fullmatch(r'[a-z][a-z0-9_]{0,95}',error_code):raise ValueError('Safe error code required')
    with conn.transaction():
        owned(conn,import_id,token)
        conn.execute("UPDATE scene_import_jobs SET state='failed',error_code=%s,finished_at=now(),updated_at=now(),revision=revision+1,worker_token=NULL,lease_until=NULL WHERE import_id=%s",(error_code,import_id))


@traced('scene.import.database','progress')
def progress(conn,import_id,token,phase,completed_files=0,total_files=None,downloaded_bytes=0,total_download_bytes=None,current_file=None):
    phases=('resolving','downloading','validating','persisting')
    if phase not in phases:raise ValueError('Invalid phase')
    for value in (completed_files,downloaded_bytes):
        if isinstance(value,bool) or not isinstance(value,int) or value<0:raise ValueError('Invalid progress')
    for value,done in ((total_files,completed_files),(total_download_bytes,downloaded_bytes)):
        if value is not None and (isinstance(value,bool) or not isinstance(value,int) or value<done):raise ValueError('Invalid total')
    if current_file is not None:object_key(import_id,current_file)
    with conn.transaction():
        row=owned(conn,import_id,token)
        if phases.index(phase)<phases.index(row['phase']) or completed_files<row['completed_files'] or downloaded_bytes<row['downloaded_bytes']:
            raise ValueError('Progress cannot move backwards')
        return conn.execute('''UPDATE scene_import_jobs SET phase=%s,completed_files=%s,total_files=%s,
            downloaded_bytes=%s,total_download_bytes=%s,current_file=%s,revision=revision+1,
            updated_at=now(),lease_until=now()+interval '60 seconds' WHERE import_id=%s RETURNING *''',
            (phase,completed_files,total_files,downloaded_bytes,total_download_bytes,current_file,import_id)).fetchone()


@traced('scene.import.database','publish_completed')
def publish(conn,import_id,token,files,manifest_sha256,validation_summary):
    sha(manifest_sha256)
    if not files or len({f['relative_path'] for f in files})!=len(files):raise ValueError('Unique files required')
    roles={f['role'] for f in files}
    if not {'model','material','texture','points','manifest'}<=roles:raise ValueError('Required source files missing')
    for file in files:
        key=object_key(import_id,file['relative_path']);sha(file['sha256'])
        if file['role']=='manifest' and file['sha256']!=manifest_sha256:raise ValueError('Manifest SHA differs')
        if (file['storage_status']!='verified' or file['validation_status']!='passed'
            or file['download_status']!='completed' or file['object_key']!=key or not file['bucket']
            or isinstance(file['size_bytes'],bool) or not isinstance(file['size_bytes'],int) or file['size_bytes']<0):
            raise ValueError('Unverified source file')
        object_key(import_id,file['local_relative_path'])
    with conn.transaction():
        row=owned(conn,import_id,token)
        if row['phase']!='persisting':raise ValueError('Persistence phase required')
        existing=conn.execute('SELECT * FROM scene_import_files WHERE import_id=%s FOR UPDATE',(import_id,)).fetchall()
        if {file['relative_path'] for file in existing}!={file['relative_path'] for file in files}:
            raise ValueError('Final file set differs from tracked files')
        by_name={file['relative_path']:file for file in files}
        for entry in existing:
            expected=by_name[entry['relative_path']]
            if any(entry.get(key)!=expected[key] for key in ('role','origin','sha256','size_bytes','bucket','object_key','download_status','validation_status','storage_status')):
                raise ValueError('Final file evidence differs')
        scene=conn.execute('''INSERT INTO scenes(scene_code,name) VALUES(%s,%s)
            ON CONFLICT(scene_code) DO NOTHING RETURNING id''',(row['scene_code'],row['scene_name'])).fetchone()
        if not scene:scene=conn.execute('SELECT id FROM scenes WHERE scene_code=%s',(row['scene_code'],)).fetchone()
        version='scan-'+uuid.uuid4().hex
        conn.execute('''INSERT INTO scan_model_versions(version_id,scene_id,import_id,manifest_sha256,validation_summary)
            VALUES(%s,%s,%s,%s,%s::jsonb)''',(version,scene['id'],import_id,manifest_sha256,json.dumps(validation_summary)))
        for file in files:
            asset=conn.execute('''INSERT INTO assets(scene_id,kind,sha256,size_bytes,local_relative_path,bucket,object_key)
                VALUES(%s,%s,%s,%s,%s,%s,%s) RETURNING id''',(scene['id'],'scan_source_'+file['role'],file['sha256'],file['size_bytes'],file['local_relative_path'],file['bucket'],file['object_key'])).fetchone()
            conn.execute('''INSERT INTO scene_import_files(import_id,relative_path,role,origin,size_bytes,sha256,
                download_status,validation_status,storage_status,bucket,object_key,asset_id)
                VALUES(%s,%s,%s,%s,%s,%s,'completed','passed','verified',%s,%s,%s)
                ON CONFLICT(import_id,relative_path) DO UPDATE SET asset_id=EXCLUDED.asset_id,
                size_bytes=EXCLUDED.size_bytes,sha256=EXCLUDED.sha256,download_status='completed',
                validation_status='passed',storage_status='verified',bucket=EXCLUDED.bucket,object_key=EXCLUDED.object_key''',
                (import_id,file['relative_path'],file['role'],file['origin'],file['size_bytes'],file['sha256'],file['bucket'],file['object_key'],asset['id']))
        conn.execute("UPDATE scene_import_jobs SET state='completed',completed_files=%s,total_files=%s,current_file=NULL,finished_at=now(),updated_at=now(),revision=revision+1,worker_token=NULL,lease_until=NULL WHERE import_id=%s",(len(files),len(files),import_id))
        return {'import_id':import_id,'version_id':version,'state':'completed'}


@traced('scene.import.database','interrupt_expired')
def interrupt_expired(conn):
    with conn.transaction():
        return conn.execute("UPDATE scene_import_jobs SET state='interrupted',error_code='worker_lease_expired',finished_at=now(),updated_at=now(),revision=revision+1,worker_token=NULL,lease_until=NULL WHERE state='running' AND lease_until<now() RETURNING import_id").fetchall()
