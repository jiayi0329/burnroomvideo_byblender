"""Pinned isolated PostgreSQL/MinIO trial. Prepare by default, never auto-execute."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import shlex
import subprocess
import tarfile
import uuid
from backend.paths import BASELINE_MIGRATION_SHA256
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage
from tools.integration.scene_import_release_review import ROOT,remote_probe


def sha(raw):return hashlib.sha256(raw).hexdigest()


def checked(path,expected):
    path=Path(path).resolve()
    if sha(path.read_bytes())!=expected:raise ValueError('Evidence SHA changed')
    return json.loads(path.read_text(encoding='utf-8'))


def prepare(review_path,review_sha,runtime_path,runtime_sha,admin_path,admin_sha):
    review=checked(review_path,review_sha);runtime=checked(runtime_path,runtime_sha);admin=checked(admin_path,admin_sha)
    if review.get('scope')!='scene_import_v2_source_review_only':raise ValueError('Wrong source scope')
    migrations=admin['migration_inventory']['migrations']
    if migrations!=[{'version':'001_rooms.sql','sha256':BASELINE_MIGRATION_SHA256}]:raise ValueError('Unexpected production migration history')
    images=admin['local_test_images']
    pg={row['ID'] for row in images if row['Repository']=='postgres' and row['Tag']=='16'}
    minio={row['ID'] for row in images if row['Repository'].rsplit('/',1)[-1]=='minio'}
    if len(pg)!=1 or len(minio)!=1:raise ValueError('Unique local test image IDs required')
    storage=runtime['storage'];actual=runtime['runtime']
    if any(storage['gates_enabled'].values()) or storage['existing_import_tables']:raise ValueError('Closed original runtime required')
    bundle=(Path(review_path).parent/'sources.tar.gz').read_bytes()
    if sha(bundle)!=review['bundle_sha256']:raise ValueError('Source archive changed')
    from tools.integration.model_scene_build_review import fixture
    synthetic,_=fixture()
    files={}
    with tarfile.open(fileobj=io.BytesIO(bundle),mode='r:gz') as archive:
        for item in archive:
            if item.isfile():files[item.name]=archive.extractfile(item).read()
    files['synthetic.zip']=synthetic
    files['trial.py']=(ROOT/'tools/integration/scene_import_storage_trial.py').read_bytes()
    plan={'scope':'one_isolated_postgres_minio_api_trial_no_vendor_no_worker',
          'source_review_sha256':review_sha,'runtime_report_sha256':runtime_sha,'admin_report_sha256':admin_sha,
          'expected_runtime':actual['actual_runtime'],'compose_sha256':actual['compose_sha256'],
          'expected_mount':actual['app_data_mount'],'expected_lock':actual['lock'],
          'app_image_id':actual['actual_runtime']['image_id'],'postgres_image_id':next(iter(pg)),'minio_image_id':next(iter(minio)),
          'source_sha256':review['source_sha256'],'migration_sha256':{name.rsplit('/',1)[-1]:value for name,value in review['source_sha256'].items() if name.endswith('.sql')},
          'trace_id':'storage-trial-'+uuid.uuid4().hex,'execution_approved':False,
          'limits':{'total_cpus':4,'total_memory_gib':8,'timeout_seconds':900,'output_bytes':1024**3},
          'network_internal':True,'published_ports':False,'production_mounts':False,'vendor_contacted':False,'gpu_used':False}
    trial={'source_sha256':review['source_sha256'],'migration_sha256':plan['migration_sha256'],'trace_id':plan['trace_id']}
    files['trial.json']=json.dumps(trial,indent=2).encode()
    plan['files']={name:sha(raw) for name,raw in files.items()}
    plan['host_executor_sha256']=sha(HOST.encode())
    plan['local_executor_sha256']=sha(Path(__file__).read_bytes())
    plan['runtime_probe_sha256']=sha(remote_probe().encode())
    folder=ROOT/'release/out/scene-storage-trials'/('review-'+uuid.uuid4().hex[:12]);folder.mkdir(parents=True)
    with bind_context(sink=JsonlSink(folder/'operations')),stage('scene.import.trial','prepare_review'):
        buffer=io.BytesIO()
        with tarfile.open(fileobj=buffer,mode='w:gz') as archive:
            for name,raw in sorted(files.items()):
                item=tarfile.TarInfo(name);item.size=len(raw);item.mode=0o644;archive.addfile(item,io.BytesIO(raw))
        (folder/'bundle.tar.gz').write_bytes(buffer.getvalue());plan['bundle_sha256']=sha(buffer.getvalue())
        target=folder/'plan.json';target.write_text(json.dumps(plan,indent=2),encoding='utf-8')
        return {'plan':str(target),'plan_sha256':sha(target.read_bytes()),'execution_approved':False,'containers_started':False}


HOST=r'''
import base64,contextlib,fcntl,hashlib,io,json,os,secrets,subprocess,sys,tarfile,tempfile,time
from pathlib import Path
cfg=json.load(sys.stdin);plan_raw=base64.b64decode(cfg['plan_bytes']);plan=json.loads(plan_raw);deadline=time.monotonic()+900
def sha(raw):return hashlib.sha256(raw).hexdigest()
if sha(plan_raw)!=cfg['plan_sha256']:raise ValueError('Plan changed')
if sha(cfg['runtime_probe'].encode())!=plan['runtime_probe_sha256']:raise ValueError('Runtime probe changed')
s=io.StringIO()
with contextlib.redirect_stdout(s):exec(cfg['runtime_probe'],{})
runtime=json.loads(s.getvalue())
if runtime['actual_runtime']!=plan['expected_runtime'] or runtime['compose_sha256']!=plan['compose_sha256']:raise ValueError('Production runtime changed')
if runtime['app_data_mount']!=plan['expected_mount'] or runtime['lock']!=plan['expected_lock']:raise ValueError('Original mount or lock changed')
if runtime['active_tasks'] or runtime['invalid_status_files'] or runtime['blender_pids'] or runtime['gpu_pids']:raise ValueError('Resource conflict')
ids=subprocess.run(['docker','ps','-q','--filter','label=com.docker.compose.service=app-server'],capture_output=True,text=True,check=True,timeout=20).stdout.split()
if len(ids)!=1:raise ValueError('App count changed')
gate_code="import json,os;print(json.dumps({k:os.getenv(k)=='1' for k in ('DK_CLOUD_V2_ENABLED','DK_CLOUD_IMPORT_ENABLED','MODEL_ASSET_UPLOAD_ENABLED','MODEL_ASSET_DELETE_ENABLED','MODEL_SPATIAL_PROCESS_ENABLED','MODEL_SCENE_BUILD_ENABLED','ROOM_JOB_RENDER_ENABLED','ROOM_JOB_V15_ENABLED','ROOM_JOB_V15_CONTROLLED_ENABLED')}))"
gates=json.loads(subprocess.run(['docker','exec',ids[0],'/usr/bin/python3','-B','-c',gate_code],capture_output=True,text=True,check=True,timeout=20).stdout)
if any(gates.values()):raise ValueError('Production gates must remain closed')
if not runtime['runc_available'] or not runtime['gpu_query_ok'] or runtime['memory']['available_bytes']<10*1024**3 or runtime['free_bytes']<3*1024**3:raise ValueError('Insufficient resources')
for key in ('app_image_id','postgres_image_id','minio_image_id'):
 image=subprocess.run(['docker','image','inspect','--format','{{.Id}}',plan[key]],capture_output=True,text=True,check=True,timeout=20).stdout.strip()
 if image!=plan[key]:raise ValueError('Local image differs')
lock=Path(runtime['app_data_mount']['Source'])/'.room_animation_gpu.lock'
handle=lock.open('rb');fcntl.flock(handle.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
root=Path(tempfile.mkdtemp(prefix='scene-storage-trial-'));os.chmod(root,0o700)
review=root/'review';review.mkdir(mode=0o755)
bundle=base64.b64decode(cfg['bundle'])
if sha(bundle)!=plan['bundle_sha256']:raise ValueError('Bundle differs')
with tarfile.open(fileobj=io.BytesIO(bundle),mode='r:gz') as archive:
 for item in archive:
  target=review/item.name
  if not item.isfile() or not target.resolve().is_relative_to(review) or item.size>16*1024**2:raise ValueError('Unsafe archive')
  target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(archive.extractfile(item).read());target.chmod(0o644)
for name,expected in plan['files'].items():
 if sha((review/name).read_bytes())!=expected:raise ValueError('Trial file differs')
work=root/'work';work.mkdir();work.chmod(0o777)
for name in ('postgres-data','minio-data'):
 (root/name).mkdir();(root/name).chmod(0o777)
envfile=root/'private-trial.env'
values={'POSTGRES_PASSWORD':secrets.token_urlsafe(24),'PGPASSWORD':secrets.token_urlsafe(24),
 'PGHOST':'postgres','PGPORT':'5432','PGDATABASE':'burnscape_trial','POSTGRES_DB':'burnscape_trial','PGUSER':'trial_app',
 'MINIO_ENDPOINT':'minio:9000','MINIO_ROOT_USER':'trial_admin','MINIO_ROOT_PASSWORD':secrets.token_urlsafe(24),
 'SCAN_IMPORT_BUCKET':'burnscape-scan-imports-trial','DK_APPKEY':'synthetic-not-a-real-vendor-credential',
 'DK_DOWNLOAD_HOSTS':'offline.invalid','DK_CLOUD_READ_ENABLED':'1','DK_CLOUD_IMPORT_ENABLED':'1','DK_CLOUD_V2_ENABLED':'1',
 'MODEL_ASSET_UPLOAD_ENABLED':'1','SCENE_IMPORT_ISOLATED_TRIAL':'1','OPERATION_LOG_ROOT':'/work/operations',
 'ROOM_JOB_RENDER_ENABLED':'0','ROOM_JOB_V15_ENABLED':'0','ROOM_JOB_V15_CONTROLLED_ENABLED':'0',
 'NVIDIA_VISIBLE_DEVICES':'void','PYTHONDONTWRITEBYTECODE':'1'}
envfile.write_text(''.join(k+'='+v+'\n' for k,v in values.items()));envfile.chmod(0o600)
tag='scan-trial-'+secrets.token_hex(8);names=[];network=None;process=None;result=None;failure=None;cleanup_errors=[]
def run(args,timeout=30):
 return subprocess.run(args,check=True,capture_output=True,text=True,timeout=min(timeout,max(1,deadline-time.monotonic()))).stdout.strip()
def start(suffix,image,args,memory,cpus,mounts=(),alias=None):
 name=tag+'-'+suffix
 command=['docker','create','--name',name,'--label','burnscape.storage-trial='+tag,'--runtime','runc','--network',tag,
  '--env-file',str(envfile),'--memory',memory,'--memory-swap',memory,'--cpus',str(cpus),'--pids-limit','256','--security-opt','no-new-privileges']
 if alias:command+=['--network-alias',alias]
 command+=list(mounts)+[image]+args
 ident=run(command);names.append((name,ident));run(['docker','start',name]);return name
try:
 network=run(['docker','network','create','--internal','--label','burnscape.storage-trial='+tag,tag])
 pg=start('pg',plan['postgres_image_id'],[],'2g',1,('--mount','type=bind,source='+str(root/'postgres-data')+',target=/var/lib/postgresql/data'),alias='postgres')
 mi=start('minio',plan['minio_image_id'],['server','/data'],'2g',1,('--mount','type=bind,source='+str(root/'minio-data')+',target=/data'),alias='minio')
 while True:
  if time.monotonic()>deadline:raise TimeoutError('Storage startup deadline')
  try:
   run(['docker','exec',pg,'pg_isready','-h','127.0.0.1','-U','postgres','-d','burnscape_trial'])
   # App image is inspected but not started until both storage services are ready.
   break
  except subprocess.CalledProcessError:time.sleep(1)
 appname=tag+'-app'
 cmd=['docker','create','--name',appname,'--label','burnscape.storage-trial='+tag,'--runtime','runc','--network',tag,
  '--env-file',str(envfile),'--memory','4g','--memory-swap','4g','--cpus','2','--pids-limit','256','--read-only',
  '--security-opt','no-new-privileges','--cap-drop','ALL','--cap-add','DAC_OVERRIDE','--tmpfs','/tmp:rw,nosuid,size=128m',
  '--tmpfs','/app/data:rw,nosuid,size=16m','--mount','type=bind,source='+str(review)+',target=/review,readonly',
  '--mount','type=bind,source='+str(work)+',target=/work','--entrypoint','/usr/bin/python3',plan['app_image_id'],
  '-B','-c','import time,urllib.request\nfor i in range(60):\n try:urllib.request.urlopen("http://minio:9000/minio/health/ready",timeout=3).read();break\n except Exception:time.sleep(1)\nelse:raise RuntimeError("isolated MinIO not ready")\nexec(compile(open("/review/trial.py").read(),"/review/trial.py","exec"),{"__name__":"__main__"})']
 ident=run(cmd);names.append((appname,ident))
 with (root/'app.log').open('xb') as log:
  process=subprocess.Popen(['docker','start','-a',appname],stdout=log,stderr=subprocess.STDOUT)
  while process.poll() is None:
   if time.monotonic()>deadline:raise TimeoutError('Trial deadline')
   if sum(p.stat().st_size for p in root.rglob('*') if p.is_file())>plan['limits']['output_bytes']:raise RuntimeError('Trial disk budget')
   time.sleep(1)
  if process.returncode:raise RuntimeError('Isolated storage trial failed')
 result=json.loads((work/'storage-trial.json').read_text())
 if not result.get('trial_complete'):raise ValueError('Incomplete trial receipt')
 s=io.StringIO()
 with contextlib.redirect_stdout(s):exec(cfg['runtime_probe'],{})
 after=json.loads(s.getvalue())
 if after['actual_runtime']!=plan['expected_runtime'] or after['compose_sha256']!=plan['compose_sha256']:raise ValueError('Production runtime changed')
 result.update(remote_directory=str(root),production_runtime_unchanged=True,plan_sha256=cfg['plan_sha256'])
except BaseException as exc:
 failure=type(exc).__name__
 result={'trial_complete':False,'remote_directory':str(root),'error_type':failure,'plan_sha256':cfg['plan_sha256']}
finally:
 for name,ident in reversed(names):
  try:
   owned=json.loads(subprocess.run(['docker','inspect',name],capture_output=True,text=True,check=True,timeout=15).stdout)[0]
   if owned['Id']!=ident or (owned['Config'].get('Labels') or {}).get('burnscape.storage-trial')!=tag:raise ValueError('Cleanup ownership differs')
   with (root/(name+'.log')).open('wb') as log:subprocess.run(['docker','logs',name],stdout=log,stderr=subprocess.STDOUT,timeout=20)
   subprocess.run(['docker','rm','-f',name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=30)
  except Exception as exc:cleanup_errors.append(type(exc).__name__)
 if network:
  reply=subprocess.run(['docker','network','rm',network],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=20)
  if reply.returncode:cleanup_errors.append('NetworkRemovalFailed')
 if process is not None and process.poll() is None:process.kill();process.wait(timeout=10)
 handle.close()
result['cleanup_complete']=not cleanup_errors
result['cleanup_errors']=cleanup_errors
print(json.dumps(result),flush=True)
if failure or cleanup_errors:raise SystemExit(2)
'''


def execute(path,expected):
    path=Path(path).resolve();plan_raw=path.read_bytes()
    if sha(plan_raw)!=expected:raise ValueError('Evidence SHA changed')
    plan=json.loads(plan_raw)
    if plan.get('scope')!='one_isolated_postgres_minio_api_trial_no_vendor_no_worker' or plan['host_executor_sha256']!=sha(HOST.encode()):raise ValueError('Trial scope or executor changed')
    if plan['local_executor_sha256']!=sha(Path(__file__).read_bytes()) or plan['runtime_probe_sha256']!=sha(remote_probe().encode()):raise ValueError('Executor or probe source changed')
    raw=(path.parent/'bundle.tar.gz').read_bytes()
    if sha(raw)!=plan['bundle_sha256']:raise ValueError('Bundle changed')
    with bind_context(sink=JsonlSink(path.parent/'operations')),stage('scene.import.trial','approved_isolated_execution'):
        with (path.parent/'execution-requested.json').open('x',encoding='utf-8') as stream:json.dump({'plan_sha256':expected},stream)
        payload={'plan_bytes':base64.b64encode(plan_raw).decode(),'plan_sha256':expected,'bundle':base64.b64encode(raw).decode(),'runtime_probe':remote_probe()}
        reply=subprocess.run(['ssh','-p','7777','-o','ConnectTimeout=10','-o','ServerAliveInterval=15','-o','ServerAliveCountMax=2',
            'zhaojy@172.25.76.201','python3 -c '+shlex.quote(HOST)],input=json.dumps(payload),stdout=subprocess.PIPE,text=True,timeout=1050)
        (path.parent/'stdout.log').write_text(reply.stdout,encoding='utf-8')
        if reply.returncode:raise RuntimeError('Storage trial stopped; preserve evidence; no retry')
        result=json.loads(reply.stdout);(path.parent/'receipt.json').write_text(json.dumps(result,indent=2),encoding='utf-8');return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--review',type=Path);parser.add_argument('--review-sha');parser.add_argument('--runtime',type=Path);parser.add_argument('--runtime-sha')
    parser.add_argument('--admin',type=Path);parser.add_argument('--admin-sha')
    parser.add_argument('--execute-approved-storage-trial',action='store_true');parser.add_argument('--plan',type=Path);parser.add_argument('--plan-sha')
    args=parser.parse_args()
    if args.execute_approved_storage_trial:
        if not args.plan or not args.plan_sha:parser.error('Pinned trial plan required')
        result=execute(args.plan,args.plan_sha)
    else:
        if not all((args.review,args.review_sha,args.runtime,args.runtime_sha,args.admin,args.admin_sha)):parser.error('All evidence bindings required')
        result=prepare(args.review,args.review_sha,args.runtime,args.runtime_sha,args.admin,args.admin_sha)
    print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':main()
