"""Independent approved movie launcher. Linux only; no database or API writes."""
import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

from experiments.shortfilm_contract import LIMITS,read,sha,validate,verify_frames,verify_video
from experiments.run_visual import prepare
from render_engine.jobs.room_animation_job import check_guards,fingerprint
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage,child_environment
from render_engine.jobs.run_room_animation import gpu_lock,busy_processes,gpu_sample

ROOT=Path(__file__).resolve().parents[1]


def terminate(process):
    if process.poll() is not None:return
    os.killpg(process.pid,signal.SIGTERM)
    try:process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=10)


def process_usage(group):
    rss=0;ticks=0
    for p in Path('/proc').glob('[0-9]*/stat'):
        try:
            fields=p.read_text().rsplit(')',1)[1].split()
            if int(fields[2])!=group:continue
            ticks+=int(fields[11])+int(fields[12])
            rss+=max(0,int(fields[21]))*os.sysconf('SC_PAGE_SIZE')
        except (OSError,ValueError,IndexError):continue
    return {'rss_bytes':rss,'cpu_seconds':ticks/os.sysconf('SC_CLK_TCK')}


def resource_violation(sample,elapsed,limits=LIMITS):
    if elapsed>=limits['timeout_s']:return 'Movie hard timeout'
    if sample['rss_bytes']>limits['rss_bytes']:return 'RSS budget exceeded'
    if sample['output_bytes']>limits['output_bytes']:return 'Output size budget exceeded'
    if sample['free_bytes']<limits['min_free_bytes']:return 'Low disk space'
    if not sample['gpu'].get('available'):return 'GPU metrics unavailable'
    if any(g['memory_used_mb']>limits['gpu_used_mb'] for g in sample['gpu']['gpus']):return 'GPU memory budget exceeded'
    if any(g['temperature_c']>=90 for g in sample['gpu']['gpus']):return 'GPU temperature safety stop'
    return None


def supervise(process,out,started):
    """Sample this process group only; never terminate another user's process."""
    samples=[];previous_count=-1
    try:
        while process.poll() is None:
            usage=process_usage(process.pid)
            sample={**usage,'elapsed_s':time.monotonic()-started,
                    'gpu':gpu_sample(),'free_bytes':shutil.disk_usage(out).free,
                    'output_bytes':sum(p.stat().st_size for p in out.rglob('*') if p.is_file())}
            samples.append(sample)
            with (out/'resource-metrics.jsonl').open('a',encoding='utf-8') as log:
                log.write(json.dumps(sample)+'\n')
            reason=resource_violation(sample,time.monotonic()-started)
            if reason:raise RuntimeError(reason)
            count=len(list((out/'frames').glob('*.png')))
            if count!=previous_count:
                print('[shortfilm] frames='+str(count)+'/288',file=sys.stderr,flush=True);previous_count=count
            time.sleep(1)
        if process.returncode:raise RuntimeError('Blender worker failed; no automatic retry')
    except BaseException:
        terminate(process);raise
    finally:
        (out/'resource-summary.json').write_text(json.dumps({'sampled_not_instantaneous_peaks':True,
            'samples':len(samples),'rss_max_bytes':max((s['rss_bytes'] for s in samples),default=0),
            'cpu_seconds_max':max((s['cpu_seconds'] for s in samples),default=0),
            'gpu_used_mb_max':max((g['memory_used_mb'] for s in samples for g in s['gpu'].get('gpus',[])),default=0)},indent=2),encoding='utf-8')


def tool(command,log,started):
    remaining=LIMITS['timeout_s']-(time.monotonic()-started)
    if remaining<=0:raise RuntimeError('Movie hard timeout')
    with Path(log).open('xb') as stream:
        subprocess.run(command,stdout=stream,stderr=subprocess.STDOUT,check=True,timeout=min(remaining,300))


def execute(args):
    control=read(args.control);schedule=validate(control,ROOT)
    if args.control.resolve()!=ROOT/'movie-control.json':raise ValueError('Unexpected control file')
    for name in ('blender','ffmpeg','ffprobe'):
        if not shutil.which(name):raise RuntimeError('Executable missing: '+name)
    asset=Path(control['asset']);points=Path(control['points'])
    output_root=args.output_root.resolve()
    if output_root!=ROOT.parent/'movie-output':raise ValueError('Isolated movie output required')
    if shutil.disk_usage(ROOT).free<5*1024**3:raise RuntimeError('At least 5GiB free space required')
    with (ROOT.parent/'movie-execution-requested.json').open('x',encoding='utf-8') as marker:
        json.dump({'scope':control['scope'],'trace_id':control['trace_id']},marker)
    started=time.monotonic()
    with bind_context(trace_id=control['trace_id'],sink=JsonlSink(ROOT.parent/'operations')),stage('room.shortfilm','full_movie'):
        out,snapshot=prepare(ROOT/'approved-first3.json',asset.parent/'candidate.json',asset,points,
                             output_root,v1_job=ROOT/'v1-evidence')
        with gpu_lock(Path(snapshot['data_root'])) as fd:
            occupancy=busy_processes()
            if not all(v.get('available') for v in occupancy.values()):raise RuntimeError('GPU conflict evidence unavailable')
            initial=gpu_sample()
            if not initial['available']:raise RuntimeError('GPU metrics unavailable')
            if min(g['memory_total_mb']-g['memory_used_mb'] for g in initial['gpus'])<4096:
                raise RuntimeError('Insufficient GPU free memory')
            if any(g['temperature_c']>=85 for g in initial['gpus']):
                raise RuntimeError('GPU already too hot; do not start')
            guards={str(ROOT/name):expected for name,expected in control['files'].items()}
            guards[str(args.control.resolve())]=sha(args.control)
            snapshot['guards'].update(guards)
            snapshot.pop('signature');snapshot['signature']=fingerprint(snapshot)
            (out/'snapshot.json').write_text(json.dumps(snapshot,indent=2),encoding='utf-8')
            check_guards({'guards':snapshot['guards']})
            env=dict(os.environ);env.update(child_environment());env['ROOM_ANIMATION_LOCK_FD']=str(fd)
            env.update(OMP_NUM_THREADS='4',OPENBLAS_NUM_THREADS='4',PYTHONDONTWRITEBYTECODE='1')
            command=['blender','--background','--factory-startup','--disable-autoexec','--threads','4',
                     '--python-exit-code','1','--python',str(ROOT/'experiments/blender_shortfilm_worker.py'),
                     '--','--snapshot',str(out/'snapshot.json'),'--control',str(args.control)]
            (out/'launch.json').write_text(json.dumps({'command':command,'occupancy':occupancy,'gpu_before':initial,
                'limits':LIMITS,'cache_kind':'procedural_absolute_time_no_bake'},indent=2),encoding='utf-8')
            with stage('room.shortfilm','guarded_blender_process'),(out/'blender.log').open('xb') as log:
                process=subprocess.Popen(command,cwd=ROOT,env=env,pass_fds=(fd,),stdout=log,
                                         stderr=subprocess.STDOUT,start_new_session=True)
                supervise(process,out,started)
            manifest=read(out/'render-manifest.json')
            if not manifest.get('worker_complete') or manifest['signature']!=snapshot['signature']:
                raise ValueError('Worker manifest incomplete or unrelated')
            verify_frames(out,manifest['frames'],schedule,control['cameras'])
            check_guards({'guards':snapshot['guards']})
            with stage('room.shortfilm','encode_mp4'):
                tool(['ffmpeg','-n','-framerate','24','-start_number','1','-i',str(out/'frames/frame_%06d.png'),
                      '-frames:v','288','-c:v','libx264','-threads','4','-crf','18','-pix_fmt','yuv420p',
                      '-movflags','+faststart',str(out/'room8_shortfilm.mp4')],out/'ffmpeg.log',started)
            with stage('room.shortfilm','probe_and_decode'):
                tool(['ffprobe','-v','error','-count_frames','-show_streams','-show_format','-of','json',
                      str(out/'room8_shortfilm.mp4')],out/'ffprobe.json',started)
                info=verify_video(read(out/'ffprobe.json'))
                tool(['ffmpeg','-v','error','-xerror','-threads','4','-i',str(out/'room8_shortfilm.mp4'),
                      '-map','0:v:0','-f','null','-'],out/'decode.log',started)
            check_guards({'guards':snapshot['guards']})
            receipt={**info,'scope':control['scope'],'rendered':True,'full_decode_passed':True,
                     'visual_approved':False,'inputs_unchanged':True,'file':'room8_shortfilm.mp4',
                     'sha256':sha(out/'room8_shortfilm.mp4'),'bytes':(out/'room8_shortfilm.mp4').stat().st_size,
                     'total_elapsed_s':time.monotonic()-started,'config_sha256':sha(args.control)}
            (out/'video-receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
            return out


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--control',type=Path,required=True)
    parser.add_argument('--output-root',type=Path,required=True)
    parser.add_argument('--execute-approved-shortfilm',action='store_true')
    args=parser.parse_args()
    if not args.execute_approved_shortfilm:parser.error('Explicit movie confirmation required')
    def interrupted(signum,frame):
        raise RuntimeError('Movie launcher interrupted; stop without retry')
    signal.signal(signal.SIGTERM,interrupted)
    out=execute(args)
    print(json.dumps({'output':str(out),'rendered':True}),flush=True)


if __name__=='__main__':main()
