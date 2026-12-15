"""Prepare CPU trial review or read-only runtime inspection. Cannot execute trials."""
from __future__ import annotations
import argparse
import ast
import gzip
import hashlib
import io
import json
from pathlib import Path
import shlex
import struct
import subprocess
import tarfile
import uuid
import zlib

from backend.paths import PACKAGE_FILES
from render_engine.paths import CODE_FILES
from render_engine.geometry.room_source_io import read_obj
from render_engine.geometry.room_clip_geometry import clip_mesh
from render_engine.jobs.operation_logging import bind_context, JsonlSink, stage, current_context
from experiments.story18_package import verify_sources

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT/'release/out/model-scene-build-review'
DRIVER = 'tools/integration/model_scene_build_trial.py'


def digest(raw): return hashlib.sha256(raw).hexdigest()


def texture():
    def chunk(name, data): return struct.pack('>I',len(data))+name+data+struct.pack('>I',zlib.crc32(name+data)&0xffffffff)
    pixels=b''.join(b'\0'+b''.join(bytes(((220,80,40),(40,160,220))[(x//4+y//4)%2]) for x in range(16)) for y in range(16))
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',16,16,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(pixels))+chunk(b'IEND',b'')


def fixture():
    import zipfile
    vertices=[(0,0,0),(4,0,0),(4,3,0),(0,3,0),(0,0,2.5),(4,0,2.5),(4,3,2.5),(0,3,2.5)]
    quads=[(1,2,3,4),(4,3,7,8),(1,4,8,5),(2,6,7,3)]
    lines=['mtllib scan.mtl',*[f'v {x} {y} {z}' for x,y,z in vertices],
           'vt 0 0','vt 1 0','vt 1 1','vt 0 1','usemtl synthetic_scan']
    for a,b,c,d in quads:
        lines.extend((f'f {a}/1 {b}/2 {c}/3',f'f {a}/1 {c}/3 {d}/4'))
    files={'scan.obj':('\n'.join(lines)+'\n').encode(),
           'scan.mtl':b'newmtl synthetic_scan\nKd 1 1 1\nmap_Kd checker.png\n', 'checker.png':texture(),
           'points.json':json.dumps({'points':[{'id':'CPU-SEED-A','position':[1,1,1.6]},
               {'id':'CPU-BOUNDARY-B','position':[4,1.5,1.6]},{'id':'CPU-OUTSIDE-C','position':[5,5,1.6]}]},separators=(',',':')).encode()}
    output=io.BytesIO()
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for name,raw in sorted(files.items()):
            info=zipfile.ZipInfo(name,date_time=(2026,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(info,raw)
    return output.getvalue(),files


def prepare(output_root=BASE):
    folder=Path(output_root)/('review-'+uuid.uuid4().hex);folder.mkdir(parents=True)
    with bind_context(sink=JsonlSink(folder/'operations')),stage('model.build.review','prepare_only'):
        frozen=verify_sources(ROOT)
        names=set(p for p in PACKAGE_FILES if p.endswith('.py'))|set(CODE_FILES)|{DRIVER,'configs/processing/model_scene_build_v1.json'}
        names.update(p.relative_to(ROOT).as_posix() for p in (ROOT/'render_engine/controlled_v15').glob('*.py'))
        payload={}
        for name in sorted(names):
            raw=(ROOT/name).read_bytes()
            if name.endswith('.py'):ast.parse(raw.decode('utf-8-sig'),feature_version=(3,10))
            payload['code/'+name]=raw
        raw_zip,members=fixture();payload['synthetic-scan.zip']=raw_zip
        source=folder/'source-check';source.mkdir()
        for name,raw in members.items():(source/name).write_bytes(raw)
        polygon=[[0,0],[4,0],[4,3],[0,3]]
        clipped=clip_mesh(read_obj(source/'scan.obj'),polygon)
        manifest={'schema_version':1,'review_id':uuid.uuid4().hex,
                  'scope':'one_synthetic_cpu_build_no_render','synthetic_fixture':True,
                  'files':{name:digest(raw) for name,raw in payload.items()},'source_triangles':8,
                  'expected_clipped_triangles':clipped['triangle_count'],
                  'spatial_configuration':{'coordinate_basis':'raw_obj_xy','units':'metres','confirmed':True,'polygon':polygon},
                  'context_configuration':{'confirmed':True,'height_basis':'engineering_assumption','floor_z_m':0,'roof_z_m':2.5,
                                           'boundary_tolerance_m':.02,'ignition_point_id':'CPU-SEED-A'},
                  'budget':json.loads((ROOT/'configs/processing/model_scene_build_v1.json').read_text(encoding='utf-8')),
                  'container_policy':{'runtime':'runc','network':'none','read_only_root':True,'cpus':4,
                      'memory_bytes':8*1024**3,'swap_disabled':True,'pids_limit':256,'ports':[],
                      'gpu_devices':False,'production_data_mount':False,'share_original_lock_only':True},
                  'frozen_files_verified':len(frozen['source_files']),'trace_id':current_context()['trace_id'],
                  'runtime_bound':False,'execution_approved':False,'blender_started':False}
        review_raw=json.dumps(manifest,sort_keys=True,indent=2).encode();payload['review.json']=review_raw
        archive=io.BytesIO()
        with tarfile.open(fileobj=archive,mode='w') as stream:
            for name,raw in sorted(payload.items()):
                info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o444;stream.addfile(info,io.BytesIO(raw))
        package=gzip.compress(archive.getvalue(),mtime=0)
        (folder/'trial-package.tar.gz').write_bytes(package);(folder/'review.json').write_bytes(review_raw)
        result={'directory':str(folder),'review_sha256':digest(review_raw),'package_sha256':digest(package),
                'package_bytes':len(package),'files':len(payload),'runtime_bound':False,'execution_approved':False,
                'blender_started':False,'source_triangles':8,'expected_clipped_triangles':clipped['triangle_count']}
        (folder/'preparation.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        (folder/'审核单.md').write_text('# 小型CPU构建审核（待绑定实时服务器）\n\n'
            '仅一个合成测试箱：原始8三角形、16×16棋盘纹理、3个测试点；不使用Room8。\n\n'
            '复用现有镜像ID启动临时runc容器，不构建镜像、不切换生产服务；无网络、端口、GPU设备，根目录只读。'
            '挂载只读代码、全新测试数据及原互斥锁单文件，不挂载生产模型或数据库。'
            '独立ASGI接口完成登记/空间核验/一次CPU任务；仅BLEND、GLB和报告，不渲染。\n\n'
            '最多4线程、8GiB地址空间/容器内存、Blender600秒；完整测试720秒停止，外层容器需强制总超时保护。'
            '任务目录2GiB采样上限，不自动清理或重试。\n\n'
            '先只读核验当前镜像、Compose、挂载、锁、活动任务和GPU；当前尚未绑定实时信息，不能批准执行。'
            '之后需审核实际容器命令、代码/资产/配置SHA和新输出绝对路径，再批准一次真实CPU构建。\n',encoding='utf-8')
        return result


def remote_probe():
    """Python source executed over SSH; strictly read-only Docker/host/container queries."""
    return r'''
import json,os,stat,subprocess,hashlib,textwrap
from pathlib import Path
stage='docker_ps'
def run(args):return subprocess.run(args,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=30).stdout
try:
 ids=run(['docker','ps','-q','--filter','label=com.docker.compose.service=app-server']).split()
 if len(ids)!=1:raise ValueError('app_count')
 stage='docker_inspect';record=json.loads(run(['docker','inspect',ids[0]]))[0]
 labels=record['Config'].get('Labels') or {}
 mounts=[{k:m[k] for k in ('Type','Source','Destination','RW')} for m in record['Mounts'] if m['Destination']=='/app/data']
 if len(mounts)!=1 or mounts[0]['Type']!='bind':raise ValueError('data_mount')
 source=Path(mounts[0]['Source']);lock=source/'.room_animation_gpu.lock'
 stage='host_mount_and_lock'
 if source.resolve()!=source or not source.is_dir() or lock.resolve()!=lock or not stat.S_ISREG(lock.stat().st_mode):raise ValueError('mount_or_lock')
 compose=labels.get('com.docker.compose.project.config_files','').split(',')
 if not compose or any(not p.startswith('/') for p in compose):raise ValueError('compose')
 hashes={p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in compose}
 stage='container_readonly_probe'
 code="""
import json,sys,shutil,subprocess,hashlib,os,importlib.util
from pathlib import Path
probe_stage='read_task_status'
active=0;invalid=0
for path in Path('/app/data').glob('*/rooms/*/render_jobs/*/status.json'):
 try:active+=json.loads(path.read_text()).get('state') in ('created','preparing','rendering','encoding')
 except (ValueError,OSError,TypeError):invalid+=1
for path in Path('/app/data').glob('*/render_status.json'):
 try:active+=json.loads(path.read_text()).get('status')=='running'
 except (ValueError,OSError,TypeError):invalid+=1
probe_stage='blender_version'
blender=subprocess.run(['blender','--version'],capture_output=True,text=True,timeout=15,check=True).stdout.splitlines()[0]
probe_stage='read_blender_processes'
processes=[]
for p in Path('/proc').glob('[0-9]*/comm'):
 try:
  if p.read_text().strip().lower().startswith('blender'):processes.append(int(p.parent.name))
 except OSError:pass
probe_stage='gpu_compute_query'
gpu=subprocess.run(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=10)
gpu_pids=[int(p.strip()) for p in gpu.stdout.splitlines() if p.strip().isdigit()]
probe_stage='gpu_graphics_query'
pmon=subprocess.run(['nvidia-smi','pmon','-c','1'],capture_output=True,text=True,timeout=10)
for line in pmon.stdout.splitlines():
 fields=line.split()
 if len(fields)>2 and fields[0].isdigit() and fields[1].isdigit() and any(k in fields[2] for k in ('C','G')):gpu_pids.append(int(fields[1]))
gpu_pids=sorted(set(gpu_pids))
probe_stage='memory_and_disk'
memory={}
for line in Path('/proc/meminfo').read_text().splitlines():
 if line.startswith('MemAvailable:'):memory['available_bytes']=int(line.split()[1])*1024
probe_stage='launcher_fingerprint'
print(json.dumps({'python':sys.version.split()[0],'blender':blender,'active_tasks':active,'invalid_status_files':invalid,
 'blender_pids':processes,'gpu_pids':gpu_pids,'gpu_query_ok':gpu.returncode==0 and pmon.returncode==0,'memory':memory,
 'httpx_available':importlib.util.find_spec('httpx') is not None,'free_bytes':shutil.disk_usage('/app/data').free,
 'lock_writable_in_container':os.access('/app/data/.room_animation_gpu.lock',os.W_OK),
 'original_launcher_sha256':hashlib.sha256(Path('/app/render_engine/jobs/run_room_animation.py').read_bytes()).hexdigest()}))
"""
 wrapper="import json,sys\nprobe_stage='python_bootstrap'\ntry:\n"+textwrap.indent(code,' ')+"\nexcept Exception as exc:\n print(json.dumps({'probe_failed_stage':probe_stage,'exception_type':type(exc).__name__,'command_exit_code':getattr(exc,'returncode',None),'errno':getattr(exc,'errno',None)}));sys.exit(2)\n"
 probe=subprocess.run(['docker','exec',ids[0],'/usr/bin/python3','-B','-c',wrapper],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=75)
 if probe.returncode:
  try:detail=json.loads(probe.stdout)
  except ValueError:detail={'probe_failed_stage':'container_python_start','exception_type':'ContainerCommandFailed'}
  detail.update(readonly=True,failed_stage=stage,container_exit_code=probe.returncode,remote_files_written=False,render_started=False)
  print(json.dumps(detail));raise SystemExit(1)
 detail=json.loads(probe.stdout)
 stage='docker_runtimes';runtimes=json.loads(run(['docker','info','--format','{{json .Runtimes}}']))
 result={'readonly':True,'remote_files_written':False,'blender_started':False,'render_started':False,
 'actual_runtime':{'image':record['Config']['Image'],'image_id':record['Image'],'compose_files':compose,
 'working_dir':labels.get('com.docker.compose.project.working_dir'),'project':labels.get('com.docker.compose.project')},
 'compose_sha256':hashes,'app_data_mount':mounts[0],'lock':{'uid':lock.stat().st_uid,'gid':lock.stat().st_gid,
 'mode':oct(stat.S_IMODE(lock.stat().st_mode)),'inode':lock.stat().st_ino,'device':lock.stat().st_dev},
 'runc_available':'runc' in runtimes,**detail}
 print(json.dumps(result))
except Exception as exc:
 print(json.dumps({'readonly':True,'failed_stage':stage,'exception_type':type(exc).__name__,'command_exit_code':getattr(exc,'returncode',None),'errno':getattr(exc,'errno',None),'remote_files_written':False,'render_started':False}));raise SystemExit(1)
'''


def inspect_runtime(review_path, expected_sha):
    path=Path(review_path);raw=path.read_bytes()
    if digest(raw)!=expected_sha:raise ValueError('Review SHA mismatch; no SSH')
    folder=path.parent/('inspect-'+uuid.uuid4().hex);folder.mkdir()
    with bind_context(sink=JsonlSink(folder/'operations')),stage('model.build.review','readonly_remote_inspection'):
        command=['ssh','-p','7777','-o','ConnectTimeout=10','-o','ServerAliveInterval=15','-o','ServerAliveCountMax=2',
                 'zhaojy@172.25.76.201','python3 -c '+shlex.quote(remote_probe())]
        reply=subprocess.run(command,stdout=subprocess.PIPE,text=True,timeout=180)
        try:result=json.loads(reply.stdout)
        except ValueError:raise RuntimeError('SSH inspection output invalid; no retry') from None
        (folder/'runtime.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        if reply.returncode:
            safe={k:result[k] for k in ('failed_stage','probe_failed_stage','exception_type','command_exit_code','container_exit_code','errno') if k in result}
            raise RuntimeError('Read-only inspection stopped: '+json.dumps(safe)+'; see '+str(folder)+'; no retry')
        blockers=[]
        for name in ('active_tasks','invalid_status_files'):
            if result.get(name)!=0:blockers.append(name)
        for name in ('blender_pids','gpu_pids'):
            if result.get(name):blockers.append(name)
        for name in ('gpu_query_ok','runc_available','httpx_available','lock_writable_in_container'):
            if result.get(name) is not True:blockers.append(name)
        if not result.get('blender','').startswith('Blender 4.2.'):blockers.append('blender_version')
        if result.get('original_launcher_sha256')!=digest((ROOT/'render_engine/jobs/run_room_animation.py').read_bytes()):blockers.append('launcher_source')
        if result.get('free_bytes',0)<6*1024**3:blockers.append('disk_space')
        if result.get('memory',{}).get('available_bytes',0)<10*1024**3:blockers.append('available_memory')
        binding={'review_sha256':expected_sha,'runtime_report_sha256':digest((folder/'runtime.json').read_bytes()),
                 'blockers':blockers,'execution_approved':False,'blender_started':False,'report':str(folder/'runtime.json')}
        (folder/'binding.json').write_text(json.dumps(binding,indent=2),encoding='utf-8')
        return binding


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inspect-runtime',action='store_true')
    parser.add_argument('--review',type=Path);parser.add_argument('--review-sha')
    args=parser.parse_args()
    if args.inspect_runtime:
        if not args.review or not args.review_sha:parser.error('Review path and SHA required')
        result=inspect_runtime(args.review,args.review_sha)
    else:result=prepare()
    print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':main()
