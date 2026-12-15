"""Bind CPU trial approval material; execution requires an explicit pinned plan."""
from __future__ import annotations
import argparse
import base64
from contextlib import redirect_stdout
import hashlib
import inspect
import io
import json
from pathlib import Path, PurePosixPath
import shlex
import subprocess
import tarfile
import uuid

from tools.integration import model_scene_build_review as review
from render_engine.jobs.operation_logging import bind_context, JsonlSink, stage


def docker_args(plan):
    root=plan['remote_directory'];lock=plan['runtime']['app_data_mount']['Source']+'/.room_animation_gpu.lock'
    return ['docker','create','--pull','never','--user','0:0','--name',plan['container_name'],'--label','burnscape.cpu_trial='+plan['trial_id'],
        '--runtime','runc','--network','none','--read-only','--cpus','4','--memory','8g','--memory-swap','8g',
        '--pids-limit','256','--cap-drop','ALL','--security-opt','no-new-privileges','--init',
        '--tmpfs','/tmp:rw,nosuid,size=268435456','--workdir','/work/code',
        '--mount','type=bind,src='+root+'/package,dst=/work,readonly',
        '--mount','type=bind,src='+root+'/data,dst=/app/data',
        '--mount','type=bind,src='+lock+',dst=/app/data/.room_animation_gpu.lock',
        '--env','NVIDIA_VISIBLE_DEVICES=void','--env','NVIDIA_DRIVER_CAPABILITIES=',
        '--env','CUDA_VISIBLE_DEVICES=','--env','HOME=/tmp','--env','XDG_CACHE_HOME=/tmp/cache',
        '--env','BLENDER_USER_CONFIG=/tmp/blender-config','--env','PYTHONPATH=/work/code',
        '--env','PYTHONDONTWRITEBYTECODE=1','--env','OPERATION_LOG_ROOT=/app/data/logs/operations',
        '--env','MODEL_ASSET_UPLOAD_ENABLED=1','--env','MODEL_SPATIAL_PROCESS_ENABLED=1',
        '--env','MODEL_SCENE_BUILD_ENABLED=1','--env','ROOM_JOB_RENDER_ENABLED=0',
        '--env','ROOM_JOB_V15_ENABLED=0','--env','ROOM_JOB_V15_CONTROLLED_ENABLED=0',
        '--entrypoint','/usr/bin/python3',plan['runtime']['actual_runtime']['image_id'],
        '-B','/work/code/'+plan.get('driver','tools/integration/model_scene_build_trial.py'),
        '--execute-approved-isolated-cpu','--review-sha',plan['review_sha256']]


def host_code():
    return inspect.getsource(docker_args)+'\nPROBE='+repr(review.remote_probe())+'\n'+r'''
import base64,contextlib,hashlib,io,json,os,subprocess,tarfile,time
from pathlib import Path,PurePosixPath
stage='fresh_readonly_preflight';container=None;root=None
def run(args,**kwargs):return subprocess.run(args,check=True,stderr=subprocess.PIPE,timeout=30,**kwargs)
def probe():
 stream=io.StringIO()
 with contextlib.redirect_stdout(stream):exec(compile(PROBE,'readonly-probe','exec'),{})
 return json.loads(stream.getvalue())
def same_runtime(actual):
 for key in ('actual_runtime','compose_sha256','app_data_mount','lock','original_launcher_sha256'):
  if actual[key]!=cfg['runtime'][key]:raise ValueError('runtime_changed')
try:
 actual=probe();same_runtime(actual)
 if actual['active_tasks'] or actual['invalid_status_files'] or actual['gpu_pids'] or actual['blender_pids']:raise ValueError('resources_busy')
 if not all(actual[k] for k in ('gpu_query_ok','runc_available','httpx_available','lock_writable_in_container')):raise ValueError('resource_probe_failed')
 if actual['free_bytes']<6*1024**3 or actual['memory']['available_bytes']<10*1024**3:raise ValueError('resources_insufficient')
 package=base64.b64decode(package_b64,validate=True)
 if hashlib.sha256(package).hexdigest()!=cfg['package_sha256']:raise ValueError('package_changed')
 parent=Path(actual['app_data_mount']['Source']).parent
 intended=parent/'isolated-cpu-builds'/cfg['trial_id'];root=Path(cfg['remote_directory'])
 if root!=intended or root.resolve()!=root or parent.resolve()!=parent or len(cfg['trial_id'])!=32:raise ValueError('unsafe_new_directory')
 if docker_args(cfg)!=cfg['docker_create_argv']:raise ValueError('container_command_changed')
 stage='create_independent_trial_directory';root.mkdir(parents=True,exist_ok=False,mode=0o700)
 (root/'package').mkdir();(root/'data').mkdir()
 # Only this fresh data directory permits UID 0 writes with all capabilities dropped.
 # The enclosing host trial directory stays 0700; production permissions are unchanged.
 (root/'data').chmod(0o777)
 stage='verify_and_stage_reviewed_package'
 with tarfile.open(fileobj=io.BytesIO(package),mode='r:gz') as archive:
  members=archive.getmembers();expected=set(cfg['package_files'])|{'review.json'}
  if len(members)!=len(expected) or {m.name for m in members}!=expected:raise ValueError('archive_inventory')
  for item in members:
   relative=PurePosixPath(item.name)
   if not item.isfile() or relative.is_absolute() or '..' in relative.parts:raise ValueError('unsafe_archive')
   raw=archive.extractfile(item).read();sha=cfg['review_sha256'] if item.name=='review.json' else cfg['package_files'][item.name]
   if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError('archive_hash')
   output=root/'package'/item.name;output.parent.mkdir(parents=True,exist_ok=True)
   with output.open('xb') as stream:stream.write(raw)
 stage='create_isolated_cpu_container'
 container=run(docker_args(cfg),stdout=subprocess.PIPE,text=True).stdout.strip()
 if len(container)!=64 or any(c not in '0123456789abcdef' for c in container):raise ValueError('container_identity')
 created=json.loads(run(['docker','inspect',container],stdout=subprocess.PIPE,text=True).stdout)[0]
 policy=created['HostConfig']
 if created['Config']['Labels'].get('burnscape.cpu_trial')!=cfg['trial_id'] or created['Image']!=cfg['runtime']['actual_runtime']['image_id']:raise ValueError('container_identity')
 if policy['NetworkMode']!='none' or not policy['ReadonlyRootfs'] or policy.get('DeviceRequests') or policy.get('Devices'):raise ValueError('container_isolation')
 if policy['Memory']!=8*1024**3 or policy['MemorySwap']!=8*1024**3 or policy['NanoCpus']!=4000000000 or policy['PidsLimit']!=256:raise ValueError('container_budget')
 stage='one_cpu_trial';started=time.monotonic()
 with (root/'container.log').open('xb') as log:
  process=subprocess.Popen(['docker','start','--attach',container],stdout=log,stderr=subprocess.STDOUT)
  while process.poll() is None:
   if time.monotonic()-started>780:
    run(['docker','kill',container],stdout=subprocess.PIPE);process.wait(timeout=30);raise TimeoutError('trial_deadline')
   time.sleep(1)
 exit_code=process.returncode
 stage='collect_isolated_evidence'
 with (root/'evidence.tar').open('xb') as target:
  copier=subprocess.Popen(['docker','cp',container+':/app/data/.','-'],stdout=target,stderr=subprocess.PIPE)
  copy_start=time.monotonic()
  while copier.poll() is None:
   if time.monotonic()-copy_start>45 or target.tell()>64*1024**2:
    copier.kill();copier.wait(timeout=5);raise ValueError('evidence_budget')
   time.sleep(.1)
  if copier.returncode or target.tell()>64*1024**2:raise ValueError('evidence_copy_failed')
 stage='verify_production_unchanged';after=probe();same_runtime(after)
 stage='read_real_trial_receipt';receipt=None
 with tarfile.open(root/'evidence.tar','r:') as archive:
  for item in archive.getmembers():
   if PurePosixPath(item.name).name=='trial-receipt.json' and item.isfile():receipt=json.load(archive.extractfile(item))
 if exit_code or not receipt or receipt.get('technical_complete') is not True:raise ValueError('trial_failed_preserve_logs')
 stage='remove_only_completed_trial_container';run(['docker','rm',container],stdout=subprocess.PIPE)
 data=(root/'evidence.tar').read_bytes()
 result={'scope':cfg['scope'],'technical_complete':True,'receipt':receipt,'remote_directory':str(root),
  'evidence_sha256':hashlib.sha256(data).hexdigest(),'evidence_base64':base64.b64encode(data).decode(),
  'production_runtime_unchanged':True,'gpu_render_used':False,'deployed':False,'container_removed':True}
 print(json.dumps(result))
except BaseException as exc:
 if container:
  try:
   running=run(['docker','inspect','--format','{{.State.Running}}',container],stdout=subprocess.PIPE,text=True).stdout.strip()
   if running=='true':run(['docker','kill',container],stdout=subprocess.PIPE)
  except Exception:pass
 print(json.dumps({'technical_complete':False,'failed_stage':stage,'exception_type':type(exc).__name__,
  'container_id':container,'remote_directory':str(root) if root else None,'gpu_render_used':False,'deployed':False}))
 raise SystemExit(1)
'''


def prepare(review_path, runtime_path):
    review_path, runtime_path=Path(review_path).resolve(),Path(runtime_path).resolve()
    raw=review_path.read_bytes();manifest=json.loads(raw);runtime=json.loads(runtime_path.read_text(encoding='utf-8'))
    binding=json.loads((runtime_path.parent/'binding.json').read_text(encoding='utf-8'))
    if binding['review_sha256']!=review.digest(raw) or binding['runtime_report_sha256']!=review.digest(runtime_path.read_bytes()) or binding['blockers']:
        raise ValueError('Verified runtime binding required')
    package=review_path.parent/'trial-package.tar.gz'
    preparation=json.loads((review_path.parent/'preparation.json').read_text())
    if review.digest(package.read_bytes())!=preparation['package_sha256']:raise ValueError('Package changed')
    trial_id=uuid.uuid4().hex;folder=review_path.parent/('execution-review-'+trial_id);folder.mkdir()
    with bind_context(sink=JsonlSink(folder/'operations')),stage('model.build.review','bind_final_execution_plan'):
        scope=manifest['scope'];driver=manifest.get('driver','tools/integration/model_scene_build_trial.py')
        if scope not in ('one_synthetic_cpu_build_no_render','one_real_static_scan_cpu_build_no_render') or driver not in ('tools/integration/model_scene_build_trial.py','tools/integration/model_static_trial.py'):raise ValueError('Unsupported trial scope')
        if (scope=='one_real_static_scan_cpu_build_no_render') != (driver=='tools/integration/model_static_trial.py'):raise ValueError('Scope/driver mismatch')
        plan={'schema_version':1,'scope':scope,'driver':driver,'trial_id':trial_id,
              'review_sha256':review.digest(raw),'package_sha256':preparation['package_sha256'],
              'package_path':str(package),'package_files':manifest['files'],'runtime':runtime,
              'runtime_report_sha256':binding['runtime_report_sha256'],
              'remote_directory':str(PurePosixPath(runtime['app_data_mount']['Source']).parent/'isolated-cpu-builds'/trial_id),
              'container_name':'burnscape-cpu-trial-'+trial_id,'execution_approved':False,
              'executor_sha256':review.digest(Path(__file__).read_bytes()),
              'review_tool_sha256':review.digest(Path(review.__file__).read_bytes()),
              'host_code_sha256':review.digest(host_code().encode())}
        plan['docker_create_argv']=docker_args(plan)
        raw_plan=json.dumps(plan,sort_keys=True,indent=2).encode();(folder/'plan.json').write_bytes(raw_plan)
        (folder/'审核单.md').write_text('# 一次隔离CPU构建最终审核\n\n'
            '实时预检无阻塞项；执行前仍重新核验。\n\n'
            '- 镜像ID：'+runtime['actual_runtime']['image_id']+'\n'
            '- 新输出目录：'+plan['remote_directory']+'\n'+
            ('- 输入：真实原始扫描副本，'+str(manifest['source_triangles'])+'三角形、'+str(manifest['point_count'])+'点，完整静态导入；不裁切，不设置火源/屋顶。须明确确认沿用历史米制、不缩放。\n' if scope=='one_real_static_scan_cpu_build_no_render' else '- 输入：8原始三角形/10裁切三角形合成测试箱、棋盘纹理、3个点；不使用Room8。\n')+
            '- 仅一个临时容器、一个CPU构建任务；4线程、8GiB内存、Blender600秒、外层780秒。\n'
            '- runc、无网络/端口/GPU设备、只读根和代码，全新数据目录。仅原互斥锁单文件按原机制共享读写。\n'
            '- 容器使用UID 0且移除全部capability；仅新测试data目录设可写权限，外层宿主目录0700；不改生产权限。\n'
            '- 产出一个BLEND、一个GLB、配置/日志/资源报告；最多64MiB证据下载。\n'
            '- 不构建镜像、不切换生产、不写数据库/MinIO、不渲染、不提交Git。\n'
            '- 成功只删除本次临时容器，保留新数据目录；失败停止并保留证据，不自动重试。\n\n'
            '批准范围需包含独立目录上传、创建/运行该临时容器、一次CPU构建、结果下载和本次容器清理。'
            '当前execution_approved=false；收到用户明确批准后才执行。\n',encoding='utf-8')
        return {'plan':str(folder/'plan.json'),'plan_sha256':review.digest(raw_plan),
                'review_file':str(folder/'审核单.md'),'execution_approved':False,'blender_started':False}


def execute(plan_path, expected_sha):
    path=Path(plan_path);raw=path.read_bytes()
    if review.digest(raw)!=expected_sha:raise ValueError('Plan SHA mismatch')
    plan=json.loads(raw)
    if plan['executor_sha256']!=review.digest(Path(__file__).read_bytes()) or plan['review_tool_sha256']!=review.digest(Path(review.__file__).read_bytes()) or plan['host_code_sha256']!=review.digest(host_code().encode()):
        raise ValueError('Approved executor changed')
    if docker_args(plan)!=plan['docker_create_argv']:raise ValueError('Container command changed')
    package=Path(plan['package_path']).read_bytes()
    if review.digest(package)!=plan['package_sha256']:raise ValueError('Package changed')
    with (path.parent/'execution-requested.json').open('x',encoding='utf-8') as stream:json.dump({'plan_sha256':expected_sha},stream)
    folder=path.parent/('execution-'+uuid.uuid4().hex);folder.mkdir()
    with bind_context(sink=JsonlSink(folder/'operations')),stage('model.build.trial','approved_isolated_execution'):
        loader="import json,sys;p=json.load(sys.stdin);exec(compile(p['code'],'cpu-trial-host','exec'),{'cfg':p['cfg'],'package_b64':p['package_b64']})"
        payload=json.dumps({'code':host_code(),'cfg':plan,'package_b64':base64.b64encode(package).decode()})
        reply=subprocess.run(['ssh','-p','7777','-o','ConnectTimeout=10','-o','ServerAliveInterval=15','-o','ServerAliveCountMax=2',
            'zhaojy@172.25.76.201','python3 -c '+shlex.quote(loader)],input=payload,stdout=subprocess.PIPE,text=True,timeout=1080)
        result=json.loads(reply.stdout);encoded=result.pop('evidence_base64',None)
        (folder/'execution-receipt.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        if encoded:
            evidence=base64.b64decode(encoded,validate=True)
            if len(evidence)>64*1024**2 or review.digest(evidence)!=result['evidence_sha256']:raise ValueError('Evidence changed')
            download=review.ROOT/'data/cpu'/uuid.uuid4().hex[:8]/'f';download.mkdir(parents=True)
            with tarfile.open(fileobj=io.BytesIO(evidence),mode='r:') as archive:
                for item in archive.getmembers():
                    rel=PurePosixPath(item.name)
                    if rel.is_absolute() or '..' in rel.parts or '\\' in item.name or ':' in item.name:raise ValueError('Unsafe evidence path')
                    target=download.joinpath(*rel.parts)
                    if item.isdir():target.mkdir(parents=True,exist_ok=True);continue
                    if not item.isfile():raise ValueError('Evidence links refused')
                    target.parent.mkdir(parents=True,exist_ok=True)
                    with target.open('xb') as stream:stream.write(archive.extractfile(item).read())
            result['local_download']=str(download)
        if reply.returncode or result.get('technical_complete') is not True:raise RuntimeError('CPU trial stopped; inspect '+str(folder)+'; no retry')
        return {**result,'report':str(folder/'execution-receipt.json')}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-approved-isolated-cpu',action='store_true')
    parser.add_argument('--plan',type=Path);parser.add_argument('--plan-sha')
    parser.add_argument('--review',type=Path);parser.add_argument('--runtime',type=Path)
    args=parser.parse_args()
    if args.execute_approved_isolated_cpu:
        if not args.plan or not args.plan_sha:parser.error('Plan and SHA required')
        result=execute(args.plan,args.plan_sha)
    else:
        if not args.review or not args.runtime:parser.error('Review and verified runtime required')
        result=prepare(args.review,args.runtime)
    print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':main()
