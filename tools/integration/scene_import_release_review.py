"""Prepare a source-only review; optional explicit remote read-only inspection."""
import argparse
import ast
import hashlib
import io
import json
from pathlib import Path
import shlex
import subprocess
import tarfile
import uuid
from backend.paths import PACKAGE_FILES,BASELINE_MIGRATION_SHA256
from experiments.story18_package import verify_sources
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage
from tools.integration.model_scene_build_review import remote_probe

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'release/out/scene-import-release'
BUCKET='burnscape-scan-imports'
GATES=('DK_CLOUD_V2_ENABLED','DK_CLOUD_IMPORT_ENABLED','MODEL_ASSET_UPLOAD_ENABLED',
       'MODEL_ASSET_DELETE_ENABLED','MODEL_SPATIAL_PROCESS_ENABLED','MODEL_SCENE_BUILD_ENABLED',
       'ROOM_JOB_RENDER_ENABLED','ROOM_JOB_V15_ENABLED','ROOM_JOB_V15_CONTROLLED_ENABLED')


def sha(raw):return hashlib.sha256(raw).hexdigest()


def baseline_bytes():
    name='backend/database/migrations/001_rooms.sql';raw=(ROOT/name).read_bytes()
    if sha(raw)==BASELINE_MIGRATION_SHA256:return raw,'working_tree_verified'
    reply=subprocess.run(['git','show','HEAD:'+name],cwd=ROOT,capture_output=True,check=True)
    if sha(reply.stdout)!=BASELINE_MIGRATION_SHA256:raise ValueError('Canonical baseline SQL unavailable')
    return reply.stdout,'exact_verified_git_blob_no_worktree_rewrite'


def prepare(output_root=BASE):
    folder=Path(output_root)/('review-'+uuid.uuid4().hex[:12]);folder.mkdir(parents=True,exist_ok=False)
    with bind_context(sink=JsonlSink(folder/'operations')),stage('scene.import.release','prepare_review_only'):
        frozen=verify_sources(ROOT)
        sql,provenance=baseline_bytes()
        files={name:(sql if name.endswith('/001_rooms.sql') else (ROOT/name).read_bytes()) for name in PACKAGE_FILES}
        files['deploy/scripts/build.ps1']=(ROOT/'deploy/scripts/build.ps1').read_bytes()
        if not files['deploy/scripts/build.ps1'].startswith(b'\xef\xbb\xbf'):raise ValueError('PowerShell UTF8 BOM required')
        for directory in ('frontend/src','frontend/local'):
            for path in (ROOT/directory).rglob('*'):
                if path.is_file() and path.suffix in ('.ts','.tsx','.css') and '.test.' not in path.name:
                    files[path.relative_to(ROOT).as_posix()]=path.read_bytes()
        for name in ('frontend/package.json','frontend/package-lock.json','frontend/vite.config.ts','frontend/index.html'):
            files[name]=(ROOT/name).read_bytes()
        for name,raw in files.items():
            if name.endswith('.py'):ast.parse(raw.decode('utf-8-sig'),feature_version=(3,10))
        build=files['deploy/scripts/build.ps1'].decode('utf-8-sig')
        for name in ('scene_imports','scene_import_service','scene_import_worker','scene_import_repository','scan_objects','run_scene_import','002_scene_imports.sql'):
            if name not in build:raise ValueError('Canonical packager missing '+name)
        buffer=io.BytesIO()
        with tarfile.open(fileobj=buffer,mode='w:gz') as archive:
            for name,raw in sorted(files.items()):
                info=tarfile.TarInfo('source/'+name);info.size=len(raw);info.mode=0o644
                archive.addfile(info,io.BytesIO(raw))
        (folder/'sources.tar.gz').write_bytes(buffer.getvalue())
        review={'schema_version':1,'scope':'scene_import_v2_source_review_only','source_sha256':{n:sha(raw) for n,raw in files.items()},
            'bundle_sha256':sha(buffer.getvalue()),'baseline_sql_source':provenance,'baseline_sql_sha256':sha(sql),
            'frozen_visual_files_verified':len(frozen['source_files']),'proposed_private_bucket':BUCKET,
            'required_closed_gates':GATES,'runtime_bound':False,'backup_complete':False,'isolated_trial_complete':False,
            'migration_approved':False,'deployment_approved':False,'import_approved':False,
            'blockers':['fresh_runtime_storage_schema_inventory_required','fresh_backup_required',
                        'isolated_postgres_minio_trial_required','explicit_migration_and_deployment_review_required',
                        'single_real_import_review_required'],
            'migration_tables':['scene_import_jobs','scene_import_submissions','scan_model_versions','scene_import_files'],
            'rollback_policy':'close_v2_gates_stop_worker_and_revert_app_only_preserve_new_tables_and_objects',
            'public_deployment':False,'gpu_used':False}
        path=folder/'review.json';path.write_text(json.dumps(review,indent=2),encoding='utf-8')
        return {'review':str(path),'review_sha256':sha(path.read_bytes()),'source_files':len(files),
                'runtime_bound':False,'execution_approved':False,'remote_files_written':False}


def storage_probe():
    return r'''
import json,os,hashlib
from pathlib import Path
from backend.adapters.postgres.database import connect
from backend.adapters.minio.s3_io import get_minio_client
from minio.error import S3Error
result={'gates_enabled':{name:os.getenv(name)=='1' for name in GATES},'proposed_bucket':BUCKET,
 'configured_bucket_matches':os.getenv('SCAN_IMPORT_BUCKET')==BUCKET,'readonly':True,'remote_files_written':False}
try:
 with connect() as conn:
  conn.execute('SET TRANSACTION READ ONLY')
  tables=conn.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'").fetchall()
  result['database_connected']=True
  result['existing_import_tables']=sorted(row['tablename'] for row in tables if row['tablename'] in TABLES)
  # Lack of grants is reported; do not escalate to admin credentials automatically.
  try:
   with conn.transaction():result['migrations']=[dict(row) for row in conn.execute('SELECT version,sha256 FROM schema_migrations ORDER BY version').fetchall()]
  except Exception as exc:result['migration_inventory_error']=type(exc).__name__
except Exception as exc:result.update(database_connected=False,database_error=type(exc).__name__)
try:
 client=get_minio_client();exists=client.bucket_exists(BUCKET)
 result['minio_connected']=True;result['bucket_exists']=exists
 if exists:
  try:result['bucket_has_policy']=bool(client.get_bucket_policy(BUCKET))
  except S3Error as exc:
   if exc.code!='NoSuchBucketPolicy':raise
   result['bucket_has_policy']=False
except Exception as exc:result.update(minio_connected=False,minio_error=type(exc).__name__)
path=Path('/app/backend/database/migrations/002_scene_imports.sql')
result['installed_002_sha256']=hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
print(json.dumps(result))
'''


def inspection_source():
    inner='GATES='+repr(GATES)+'\nBUCKET='+repr(BUCKET)+'\nTABLES='+repr(['scene_import_jobs','scene_import_submissions','scan_model_versions','scene_import_files'])+'\n'+storage_probe()
    return ('import contextlib,io,json,subprocess\ns=io.StringIO()\n'
        'with contextlib.redirect_stdout(s):exec('+repr(remote_probe())+',{})\n'
        'runtime=json.loads(s.getvalue())\n'
        "ids=subprocess.run(['docker','ps','-q','--filter','label=com.docker.compose.service=app-server'],capture_output=True,text=True,check=True).stdout.split()\n"
        "if len(ids)!=1:raise ValueError('app_count')\n"
        "reply=subprocess.run(['docker','exec',ids[0],'/usr/bin/python3','-B','-c',"+repr(inner)+"],capture_output=True,text=True,timeout=60)\n"
        "if reply.returncode:raise RuntimeError('readonly_storage_probe_failed')\n"
        "print(json.dumps({'runtime':runtime,'storage':json.loads(reply.stdout),'readonly':True,'remote_files_written':False}))\n")


def inspect(path,expected):
    path=Path(path).resolve()
    if sha(path.read_bytes())!=expected:raise ValueError('Review SHA changed; no SSH')
    review=json.loads(path.read_text(encoding='utf-8'))
    if review.get('scope')!='scene_import_v2_source_review_only':raise ValueError('Wrong scope')
    if sha((path.parent/'sources.tar.gz').read_bytes())!=review['bundle_sha256']:raise ValueError('Bundle changed; no SSH')
    folder=path.parent/('inspect-'+uuid.uuid4().hex[:12]);folder.mkdir()
    with bind_context(sink=JsonlSink(folder/'operations')),stage('scene.import.release','readonly_runtime_storage_inventory'):
        reply=subprocess.run(['ssh','-p','7777','-o','ConnectTimeout=10','-o','ServerAliveInterval=15','-o','ServerAliveCountMax=2',
            'zhaojy@172.25.76.201','python3 -c '+shlex.quote(inspection_source())],stdout=subprocess.PIPE,text=True,timeout=180)
        (folder/'stdout.log').write_text(reply.stdout,encoding='utf-8')
        if reply.returncode:raise RuntimeError('Read-only inspection stopped; preserve '+str(folder)+'; no retry')
        result=json.loads(reply.stdout);runtime=result['runtime'];storage=result['storage']
        blockers=[]
        if runtime['active_tasks'] or runtime['invalid_status_files'] or runtime['gpu_pids'] or runtime['blender_pids']:blockers.append('resource_busy_or_invalid')
        if any(storage['gates_enabled'].values()):blockers.append('write_gates_not_closed')
        for key in ('database_connected','minio_connected'):
            if not storage.get(key):blockers.append(key)
        if storage.get('migration_inventory_error'):blockers.append('migration_inventory_read_permission_required')
        if not storage.get('bucket_exists'):blockers.append('private_bucket_provision_review_required')
        if storage.get('bucket_has_policy'):blockers.append('bucket_policy_review_required')
        if storage.get('existing_import_tables'):blockers.append('existing_import_schema_requires_comparison')
        result['blockers']=blockers
        target=folder/'runtime-storage.json';target.write_text(json.dumps(result,indent=2),encoding='utf-8')
        return {'report':str(target),'report_sha256':sha(target.read_bytes()),'blockers':blockers,
                'readonly':True,'remote_files_written':False,'execution_approved':False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inspect-runtime',action='store_true');parser.add_argument('--review',type=Path);parser.add_argument('--review-sha')
    args=parser.parse_args()
    if args.inspect_runtime:
        if not args.review or not args.review_sha:parser.error('Pinned review required')
        result=inspect(args.review,args.review_sha)
    else:result=prepare()
    print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':main()
