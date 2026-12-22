"""Prepare a pinned isolated CPU trial; execution requires explicit approval flag."""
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
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage
from tools.integration.controlled_v15_review import ROOT


def digest(raw):return hashlib.sha256(raw).hexdigest()


def prepare(draft):
    draft=Path(draft).resolve();plan=json.loads(draft.read_text(encoding='utf-8'))
    if plan['execution_approved'] is not False or len(plan['protected_inputs'])!=14:
        raise ValueError('Expected unapproved bound input draft')
    from experiments.story18_package import verify_sources,source_bytes
    baseline=verify_sources(ROOT)
    files={'source/'+name:source_bytes(ROOT/name,entry) for name,entry in baseline['source_files'].items()}
    name='configs/experiments/room8_v15_baseline.json';files['source/'+name]=(ROOT/name).read_bytes()
    for name in ('__init__.py','contract.py','materials.py','runner.py','worker.py','effects.py','cpu_probe.py'):
        files['adapter/'+name]=(ROOT/'render_engine/controlled_v15'/name).read_bytes()
    files['driver.py']=(ROOT/'tools/integration/controlled_v15_cpu_driver.py').read_bytes()
    from tools.integration.room8_v15_release import PRIVATE_ROOT
    from tools.integration.model_scene_build_review import remote_probe
    matches=[]
    for runtime_path in draft.parent.parent.rglob('runtime.json'):
        evidence=json.loads(runtime_path.read_text(encoding='utf-8'))
        if evidence.get('actual_runtime')==plan['runtime'] and evidence.get('readonly') is True:
            matches.append((runtime_path,evidence))
    if len(matches)!=1:raise ValueError('Exactly one matching runtime evidence required')
    runtime_path,evidence=matches[0]
    folder=ROOT/'release/out/controlled-cpu-trials'/('review-'+uuid.uuid4().hex[:12])
    folder.mkdir(parents=True,exist_ok=False)
    with bind_context(sink=JsonlSink(folder/'operations')),stage('room.controls.cpu','prepare_execution_review'):
        # Preserve exact request-bound paths, never infer a new scene or seed.
        asset=next(x['path'].rsplit('/',1)[0] for x in plan['protected_inputs'] if x['path'].endswith('/room.blend'))
        points=next(x['path'] for x in plan['protected_inputs'] if x['path'].endswith('/points.json'))
        plan.update(private_root=PRIVATE_ROOT,asset=asset,points=points,trace_id='controls-cpu-'+uuid.uuid4().hex,
                    source_sha256={n:digest(raw) for n,raw in files.items()},
                    resource_policy={'cpus':4,'memory':'8g','memory_swap':'8g','pids_limit':256,
                                     'network':'none','runtime':'runc','rootfs_readonly':True,'output_limit_bytes':1024**3,
                                     'total_timeout_seconds':780},
                    execution_approved=False,blockers=['explicit_execution_approval_required'])
        plan['runtime_report_sha256']=digest(runtime_path.read_bytes())
        plan['compose_sha256']=evidence['compose_sha256']
        plan['probe_sha256']=digest(files['adapter/cpu_probe.py'])
        raw=json.dumps(plan,sort_keys=True,indent=2).encode();files['plan.json']=raw
        buffer=io.BytesIO()
        with tarfile.open(fileobj=buffer,mode='w:gz') as archive:
            for name,data in sorted(files.items()):
                info=tarfile.TarInfo(name);info.size=len(data);info.mode=0o644
                archive.addfile(info,io.BytesIO(data))
        (folder/'bundle.tar.gz').write_bytes(buffer.getvalue())
        (folder/'plan.json').write_bytes(raw)
        execution={'plan_sha256':digest(raw),'bundle_sha256':digest(buffer.getvalue()),'runtime_probe':remote_probe(),
                   'host_executor_sha256':digest(HOST.encode())}
        (folder/'execution.json').write_text(json.dumps(execution,indent=2),encoding='utf-8')
        return {'plan':str(folder/'plan.json'),'plan_sha256':digest(raw),
                'execution_sha256':digest((folder/'execution.json').read_bytes()),'execution_ready':True,
                'execution_approved':False,'blender_started':False}


HOST = r'''
import base64,contextlib,hashlib,io,json,os,subprocess,sys,tarfile,tempfile,time
from pathlib import Path
payload=json.load(sys.stdin)
def sha(b):return hashlib.sha256(b).hexdigest()
bundle=base64.b64decode(payload['bundle']);plan=json.loads(payload['plan'])
if sha(bundle)!=payload['bundle_sha256'] or sha(payload['plan'].encode())!=payload['plan_sha256']:raise ValueError('payload_sha')
stream=io.StringIO()
with contextlib.redirect_stdout(stream):exec(compile(payload['runtime_probe'],'readonly-runtime','exec'),{})
runtime=json.loads(stream.getvalue())
if runtime['actual_runtime']!=plan['runtime']:raise ValueError('runtime_changed')
if runtime['compose_sha256']!=plan['compose_sha256']:raise ValueError('compose_changed')
if runtime['active_tasks'] or runtime['invalid_status_files'] or runtime['blender_pids'] or runtime['gpu_pids']:raise ValueError('runtime_busy')
if not runtime['gpu_query_ok'] or not runtime['runc_available'] or runtime['memory']['available_bytes']<10*1024**3:raise ValueError('resource_probe')
root=Path(tempfile.mkdtemp(prefix='controlled-v15-cpu-'));review=root/'review';review.mkdir(mode=0o755)
work=root/'work';work.mkdir();work.chmod(0o777)
with tarfile.open(fileobj=io.BytesIO(bundle),mode='r:gz') as archive:
 for member in archive:
  target=review/member.name
  if not member.isfile() or not target.resolve().is_relative_to(review) or member.size>16*1024**2:raise ValueError('unsafe_archive')
  target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(archive.extractfile(member).read());target.chmod(0o644)
for name,expected in plan['source_sha256'].items():
 if sha((review/name).read_bytes())!=expected:raise ValueError('source_changed')
if sha((review/'plan.json').read_bytes())!=payload['plan_sha256']:raise ValueError('plan_changed')
data=runtime['app_data_mount']['Source'];lock=Path(data)/'.room_animation_gpu.lock'
name='controlled-v15-cpu-'+os.urandom(8).hex()
command=['docker','run','--name',name,'--runtime','runc','--network','none','--user','0:0','--read-only',
 '--cpus','4','--memory','8g','--memory-swap','8g','--pids-limit','256','--security-opt','no-new-privileges',
 '--cap-drop','ALL','--cap-add','DAC_OVERRIDE','--tmpfs','/tmp:rw,nosuid,size=128m',
 '--mount','type=bind,source='+str(review)+',target=/review,readonly',
 '--mount','type=bind,source='+str(work)+',target=/work',
 '--mount','type=bind,source='+data+',target=/app/data,readonly',
 '--mount','type=bind,source='+str(lock)+',target=/app/data/.room_animation_gpu.lock',
 '-e','NVIDIA_VISIBLE_DEVICES=void','-e','CUDA_VISIBLE_DEVICES=',
 '-e','ROOM_JOB_RENDER_ENABLED=0','-e','ROOM_JOB_V15_ENABLED=0','-e','ROOM_JOB_V15_CONTROLLED_ENABLED=0',
 '-e','PYTHONDONTWRITEBYTECODE=1','-e','CONTROLLED_CPU_APPROVAL_SHA='+payload['plan_sha256'],
 '--entrypoint','/usr/bin/python3',plan['runtime']['image_id'],'-B','/review/driver.py']
started=time.monotonic();process=None
try:
 with (root/'container.log').open('xb') as log:
  process=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT)
  process.wait(timeout=780)
 if process.returncode:raise RuntimeError('isolated_cpu_container_failed')
 result=json.loads((work/'receipt.json').read_text())
 if not result.get('cpu_trial_complete'):raise ValueError('cpu_receipt_incomplete')
 stream=io.StringIO()
 with contextlib.redirect_stdout(stream):exec(compile(payload['runtime_probe'],'readonly-after','exec'),{})
 after=json.loads(stream.getvalue())
 if after['actual_runtime']!=plan['runtime'] or after['compose_sha256']!=plan['compose_sha256']:raise ValueError('production_changed')
 print(json.dumps({**result,'remote_directory':str(root),'total_elapsed_seconds':time.monotonic()-started,
       'plan_sha256':payload['plan_sha256']}),flush=True)
except BaseException as exc:
 print(json.dumps({'cpu_trial_complete':False,'remote_directory':str(root),'error_type':type(exc).__name__,
       'render_started':False,'plan_sha256':payload['plan_sha256']}),flush=True)
 raise
finally:
 subprocess.run(['docker','kill',name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=20)
 subprocess.run(['docker','rm',name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=20)
 if process is not None and process.poll() is None:process.kill();process.wait(timeout=10)
'''


def execute(plan_path, expected, execution_sha):
    path=Path(plan_path).resolve();raw=path.read_bytes()
    if digest(raw)!=expected:raise ValueError('Plan changed; no SSH')
    execution_path=path.parent/'execution.json'
    if digest(execution_path.read_bytes())!=execution_sha:raise ValueError('Executor binding changed; no SSH')
    meta=json.loads(execution_path.read_text(encoding='utf-8'))
    if meta['host_executor_sha256']!=digest(HOST.encode()):raise ValueError('Host executor changed; no SSH')
    bundle=(path.parent/'bundle.tar.gz').read_bytes()
    if digest(bundle)!=meta['bundle_sha256'] or meta['plan_sha256']!=expected:raise ValueError('Bundle changed; no SSH')
    payload={**meta,'plan':raw.decode(),'bundle':base64.b64encode(bundle).decode()}
    with bind_context(sink=JsonlSink(path.parent/'operations')),stage('room.controls.cpu','approved_isolated_execution'):
        with (path.parent/'execution-requested.json').open('x',encoding='utf-8') as marker:
            json.dump({'plan_sha256':expected,'scope':'cpu_only_no_render'},marker)
        reply=subprocess.run(['ssh','-p','7777','-o','ConnectTimeout=10','-o','ServerAliveInterval=15',
            '-o','ServerAliveCountMax=2','zhaojy@172.25.76.201','python3 -c '+shlex.quote(HOST)],
            input=json.dumps(payload),stdout=subprocess.PIPE,text=True,timeout=900)
        (path.parent/'execution-stdout.log').write_text(reply.stdout,encoding='utf-8')
        if reply.returncode:raise RuntimeError('CPU trial stopped; preserve evidence, no retry')
        result=json.loads(reply.stdout)
        (path.parent/'cpu-receipt.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--draft',type=Path)
    parser.add_argument('--execute-approved-cpu',action='store_true')
    parser.add_argument('--plan',type=Path);parser.add_argument('--plan-sha');parser.add_argument('--execution-sha')
    args=parser.parse_args()
    if args.execute_approved_cpu:
        if not all((args.plan,args.plan_sha,args.execution_sha)):parser.error('Pinned plan and executor required')
        result=execute(args.plan,args.plan_sha,args.execution_sha)
    else:
        if not args.draft:parser.error('Bound draft required')
        result=prepare(args.draft)
    print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':main()
