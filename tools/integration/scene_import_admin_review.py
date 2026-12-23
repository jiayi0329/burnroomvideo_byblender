"""Prepare or explicitly execute an administrator READ ONLY schema inventory.

Does not grant privileges, create buckets, migrate, build or deploy.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import uuid
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage
from tools.integration.model_scene_build_review import remote_probe

SQL='SELECT version,sha256 FROM schema_migrations ORDER BY version'


def sha(raw):return hashlib.sha256(raw).hexdigest()


def prepare(report,expected):
    path=Path(report).resolve()
    if sha(path.read_bytes())!=expected:raise ValueError('Runtime report changed')
    result=json.loads(path.read_text(encoding='utf-8'));storage=result['storage'];runtime=result['runtime']
    if not storage.get('database_connected') or any(storage['gates_enabled'].values()):raise ValueError('Read-only baseline required')
    if storage.get('migration_inventory_error')!='InsufficientPrivilege':raise ValueError('Expected migration read permission blocker')
    folder=path.parent/('admin-read-review-'+uuid.uuid4().hex[:12]);folder.mkdir()
    with bind_context(sink=JsonlSink(folder/'operations')),stage('scene.import.release','prepare_admin_readonly_review'):
        request={'scope':'admin_readonly_migration_inventory_and_local_image_list',
            'runtime_report_sha256':expected,'actual_runtime':runtime['actual_runtime'],
            'compose_sha256':runtime['compose_sha256'],'sql':SQL,
            'transaction_mode':'READ ONLY','uses_existing_admin_connection':True,
            'grants_changed':False,'bucket_created':False,'execution_approved':False}
        target=folder/'request.json';target.write_text(json.dumps(request,indent=2),encoding='utf-8')
        return {'request':str(target),'request_sha256':sha(target.read_bytes()),'execution_approved':False}


def source(request):
    encoded=base64.b64encode(json.dumps(request).encode()).decode()
    inner="""
import json
from backend.adapters.postgres.database import connect
try:
 with connect(admin=True) as conn:
  conn.execute('SET TRANSACTION READ ONLY')
  rows=[dict(row) for row in conn.execute(SQL).fetchall()]
 print(json.dumps({'migrations':rows,'admin_readonly':True,'grants_changed':False}))
except Exception as exc:
 print(json.dumps({'error_type':type(exc).__name__,'admin_readonly':True,'grants_changed':False}));raise SystemExit(2)
"""
    probe='SQL='+repr(SQL)+'\n'+inner
    return ('import base64,contextlib,io,json,subprocess\n'
        'cfg=json.loads(base64.b64decode('+repr(encoded)+'))\n'
        's=io.StringIO()\nwith contextlib.redirect_stdout(s):exec('+repr(remote_probe())+',{})\n'
        'runtime=json.loads(s.getvalue())\n'
        "if runtime['actual_runtime']!=cfg['actual_runtime'] or runtime['compose_sha256']!=cfg['compose_sha256']:raise ValueError('runtime_changed')\n"
        "if runtime['active_tasks'] or runtime['invalid_status_files'] or runtime['blender_pids'] or runtime['gpu_pids']:raise ValueError('resource_busy')\n"
        "ids=subprocess.run(['docker','ps','-q','--filter','label=com.docker.compose.service=app-server'],capture_output=True,text=True,check=True).stdout.split()\n"
        "if len(ids)!=1:raise ValueError('app_count')\n"
        "reply=subprocess.run(['docker','exec',ids[0],'/usr/bin/python3','-B','-c',"+repr(probe)+"],capture_output=True,text=True,timeout=60)\n"
        "if reply.returncode:raise RuntimeError('admin_readonly_probe_failed')\n"
        "images=subprocess.run(['docker','image','ls','--no-trunc','--format','{{json .}}'],capture_output=True,text=True,check=True,timeout=30)\n"
        "rows=[json.loads(line) for line in images.stdout.splitlines() if line.strip()]\n"
        "rows=[{k:row[k] for k in ('Repository','Tag','ID')} for row in rows if row['Repository'].rsplit('/',1)[-1] in ('postgres','minio')]\n"
        "print(json.dumps({'migration_inventory':json.loads(reply.stdout),'local_test_images':rows,'readonly':True,'remote_files_written':False,'bucket_created':False}))\n")


def execute(request_path,expected):
    path=Path(request_path).resolve()
    if sha(path.read_bytes())!=expected:raise ValueError('Request SHA mismatch; no SSH')
    cfg=json.loads(path.read_text(encoding='utf-8'))
    if cfg.get('scope')!='admin_readonly_migration_inventory_and_local_image_list' or cfg.get('sql')!=SQL or cfg.get('transaction_mode')!='READ ONLY':raise ValueError('Read-only scope mismatch')
    folder=path.parent/('inspection-'+uuid.uuid4().hex[:12]);folder.mkdir()
    with bind_context(sink=JsonlSink(folder/'operations')),stage('scene.import.release','approved_admin_readonly_inventory'):
        reply=subprocess.run(['ssh','-p','7777','-o','ConnectTimeout=10','-o','ServerAliveInterval=15','-o','ServerAliveCountMax=2',
            'zhaojy@172.25.76.201','python3 -c '+shlex.quote(source(cfg))],stdout=subprocess.PIPE,text=True,timeout=180)
        (folder/'stdout.log').write_text(reply.stdout,encoding='utf-8')
        if reply.returncode:raise RuntimeError('Admin read-only inspection stopped; no retry')
        result=json.loads(reply.stdout);target=folder/'inventory.json'
        target.write_text(json.dumps(result,indent=2),encoding='utf-8')
        return {'report':str(target),'report_sha256':sha(target.read_bytes()),'readonly':True,'remote_files_written':False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',type=Path);parser.add_argument('--report-sha')
    parser.add_argument('--execute-approved-admin-readonly',action='store_true')
    parser.add_argument('--request',type=Path);parser.add_argument('--request-sha')
    args=parser.parse_args()
    if args.execute_approved_admin_readonly:
        if not args.request or not args.request_sha:parser.error('Pinned read-only request required')
        result=execute(args.request,args.request_sha)
    else:
        if not args.report or not args.report_sha:parser.error('Runtime report binding required')
        result=prepare(args.report,args.report_sha)
    print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':main()
