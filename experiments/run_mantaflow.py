"""Independent planner/CPU builder and separately gated limited bake/render."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import uuid

from experiments.mantaflow_plan import check_cache, digest, file_sha, plan
from render_engine.paths import CODE_FILES
from render_engine.jobs.operation_logging import JsonlSink, bind_context, child_environment, stage
from render_engine.jobs.room_animation_job import check_guards

ROOT=Path(__file__).resolve().parents[1]
SOURCES=tuple(CODE_FILES)+('experiments/__init__.py','experiments/continuous_field.py','experiments/visual_state.py',
    'experiments/mantaflow_plan.py','experiments/blender_mantaflow.py','experiments/run_mantaflow.py',
    'experiments/mantaflow_worker.py')


def write_new(path,value):
    with Path(path).open('x',encoding='utf-8') as stream:json.dump(value,stream,ensure_ascii=False,indent=2,allow_nan=False)


def prepare(config_path,output_root,data_root):
    config_path=Path(config_path).resolve(strict=True); config=json.loads(config_path.read_text(encoding='utf-8'))
    report=plan(config); data_root=Path(data_root).resolve(); output_root=Path(output_root).resolve()
    if not (output_root.is_relative_to(ROOT/'release/out') or output_root.is_relative_to(data_root/'experiments')):
        raise ValueError('Output must be under release/out or DATA_ROOT/experiments')
    guards={str(ROOT/name):file_sha(ROOT/name) for name in SOURCES};guards[str(config_path)]=file_sha(config_path)
    run=output_root/('mf-'+uuid.uuid4().hex);run.mkdir(parents=True,exist_ok=False)
    snapshot={'config':config,'config_path':str(config_path),'guards':guards,'data_root':str(data_root),
              'output':str(run),'binding':digest({'config':config,'guards':guards,'blender_target':'4.2'}),
              'trace_id':run.name,'plan':report}
    snapshot['signature']=digest(snapshot);write_new(run/'snapshot.json',snapshot);write_new(run/'plan.json',report)
    return run,snapshot


def load_snapshot(path):
    path=Path(path).resolve(strict=True);s=json.loads(path.read_text(encoding='utf-8'));unsigned=dict(s);signature=unsigned.pop('signature')
    if digest(unsigned)!=signature or path.parent!=Path(s['output']).resolve():raise ValueError('Snapshot signature/output differs')
    plan(s['config']);check_guards({'guards':s['guards']})
    if json.loads(Path(s['config_path']).read_text(encoding='utf-8'))!=s['config']:raise ValueError('Config changed')
    return s


def authorize(snapshot,action,approved_sha,confirm,snapshot_path):
    if action=='build':return
    key='simulation_authorized' if action=='bake' else 'render_authorized'
    if snapshot['config'][key] is not True or not confirm or approved_sha!=file_sha(snapshot_path):
        raise ValueError('Separate approval needs enabled private config, exact snapshot SHA and explicit confirmation')


def process_usage(group):
    """Linux process-group RSS sample; not an exact peak measurement."""
    rss=0
    for directory in Path('/proc').glob('[0-9]*'):
        try:
            if os.getpgid(int(directory.name))!=group:continue
            row=(directory/'statm').read_text().split();rss+=int(row[1])*os.sysconf('SC_PAGE_SIZE')
        except (ProcessLookupError,PermissionError,FileNotFoundError):continue
    return rss


def cache_bytes(run):
    return sum(p.stat().st_size for p in (run/'cache').rglob('*') if p.is_file())


def execute(snapshot_path,action,blender,approved_sha=None,confirm=False):
    with bind_context(trace_id=Path(snapshot_path).parent.name,sink=JsonlSink(Path(snapshot_path).parent/'operations')),stage('room.mantaflow.prototype','execute_'+action):
        return _execute(snapshot_path,action,blender,approved_sha,confirm)


def _execute(snapshot_path,action,blender,approved_sha=None,confirm=False):
    s=load_snapshot(snapshot_path);authorize(s,action,approved_sha,confirm,snapshot_path)
    if sys.platform!='linux':raise RuntimeError('Blender execution requires reviewed Linux environment; plan is cross-platform')
    run=Path(s['output']);config=s['config'];budget=config['budget'];data_root=Path(s['data_root'])
    if not data_root.is_dir():raise ValueError('Existing shared lock/data root required')
    if shutil.disk_usage(run).free<budget['minimum_free_disk_mb']*1024**2:raise RuntimeError('Insufficient disk budget')
    if action!='build':
        receipt=json.loads((run/'build-receipt.json').read_text());
        if receipt['binding']!=s['binding'] or file_sha(run/'prototype.blend')!=receipt['blend_sha256']:raise ValueError('Built scene changed')
    if action=='render':check_cache(run,s['binding'])
    if action=='bake' and (run/'cache').exists():raise ValueError('Refuse old or partial cache; use a new experiment')
    from render_engine.jobs.run_room_animation import gpu_lock,busy_processes,gpu_sample
    with bind_context(trace_id=s['trace_id'],sink=JsonlSink(run/'operations')),stage('room.mantaflow.prototype',action):
        with gpu_lock(data_root) as fd:
            checks=busy_processes()
            if not all(v.get('available') for v in checks.values()):raise RuntimeError('Resource conflict evidence unavailable')
            write_new(run/(action+'-requested.json'),{'binding':s['binding'],'action':action})
            env=dict(os.environ);env.update(child_environment());env['ROOM_ANIMATION_LOCK_FD']=str(fd)
            env['OMP_NUM_THREADS']=str(config['simulation']['threads'])
            command=[blender,'--background','--factory-startup','--disable-autoexec','--threads',str(config['simulation']['threads']),
                     '--python-exit-code','1','--python',str(ROOT/'experiments/mantaflow_worker.py'),'--','--snapshot',str(Path(snapshot_path).resolve()),'--action',action]
            start=time.monotonic();reason=None;measurements=[]
            with (run/(action+'-blender.log')).open('xb') as log:
                process=subprocess.Popen(command,env=env,pass_fds=(fd,),stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
                try:
                    while process.poll() is None:
                        rss=process_usage(process.pid);used=cache_bytes(run);elapsed=time.monotonic()-start
                        sample={'elapsed_s':elapsed,'process_group_rss_bytes':rss,'cache_bytes':used}
                        if action=='render':
                            sample['gpu']=gpu_sample()
                            if not sample['gpu'].get('available'):reason='gpu_metrics_unavailable'
                            elif any(g['temperature_c']>=90 for g in sample['gpu']['gpus']):reason='gpu_temperature_limit'
                        measurements.append(sample)
                        if elapsed>budget[action+'_timeout_s']:reason='wall_time_limit'
                        if rss>budget['process_rss_limit_mb']*1024**2:reason='rss_limit'
                        if used>budget['cache_limit_mb']*1024**2:reason='cache_limit'
                        if reason:raise RuntimeError(reason)
                        time.sleep(.5)
                    if process.returncode:raise RuntimeError('Blender failed; inspect isolated log; no automatic retry')
                    check_guards({'guards':s['guards']})
                finally:
                    if process.poll() is None:
                        os.killpg(process.pid,signal.SIGTERM)
                        try:process.wait(timeout=5)
                        except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
                    write_new(run/(action+'-resources.json'),{'samples':measurements,'elapsed_s':time.monotonic()-start,'limit_stop':reason,
                        'exit_code':process.returncode,'sampling_interval_s':.5,'peak_memory_is_sampled':True})
    return run


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--action',choices=['plan','build','bake','render'],default='plan')
    parser.add_argument('--config',type=Path,default=ROOT/'configs/experiments/mantaflow_prototype_v01.json')
    parser.add_argument('--output-root',type=Path,default=ROOT/'release/out/mantaflow-prototype')
    parser.add_argument('--data-root',type=Path,default=ROOT/'data')
    parser.add_argument('--snapshot',type=Path);parser.add_argument('--blender',default='blender')
    parser.add_argument('--approved-snapshot-sha');parser.add_argument('--confirm-experiment',action='store_true')
    args=parser.parse_args(argv)
    if args.action=='plan':
        with bind_context(trace_id='mf-plan-'+uuid.uuid4().hex,sink=JsonlSink(ROOT/'release/out/mantaflow-plan-operations')),stage('room.mantaflow.prototype','prepare_snapshot'):
            run,s=prepare(args.config,args.output_root,args.data_root)
        print(json.dumps({'output':str(run),'snapshot_sha256':file_sha(run/'snapshot.json'),**s['plan']}),flush=True)
    else:
        if not args.snapshot:parser.error('--snapshot required for execution')
        run=execute(args.snapshot,args.action,args.blender,args.approved_snapshot_sha,args.confirm_experiment)
        print(json.dumps({'output':str(run),'completed_action':args.action,'visual_approved':False}),flush=True)
    return 0


if __name__=='__main__':raise SystemExit(main())
