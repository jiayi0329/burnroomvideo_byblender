"""Inside a disposable no-GPU container only; separately approved CPU probe."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time


def bind_package_guards(snapshot,control,root):
    """Mirror the frozen runner's package guards BEFORE re-signing CPU snapshot."""
    from render_engine.jobs.room_animation_job import fingerprint,check_guards
    root=Path(root).resolve()
    for name,expected in control['files'].items():
        path=(root/name).resolve()
        if not path.is_relative_to(root) or hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
            raise ValueError('CPU package guard input differs')
        old=snapshot['guards'].get(str(path))
        if old is not None and old!=expected:raise ValueError('Conflicting CPU guard')
        snapshot['guards'][str(path)]=expected
    snapshot.pop('signature')
    snapshot['signature']=fingerprint(snapshot)
    check_guards(snapshot)
    return snapshot


def main():
    plan=json.loads(Path('/review/plan.json').read_text(encoding='utf-8'))
    if os.getenv('CONTROLLED_CPU_APPROVAL_SHA')!=hashlib.sha256(Path('/review/plan.json').read_bytes()).hexdigest():
        raise ValueError('CPU plan approval missing')
    if not Path('/.dockerenv').is_file() or list(Path('/dev').glob('nvidia*')) or os.getenv('NVIDIA_VISIBLE_DEVICES')!='void':
        raise ValueError('Isolated no-GPU container required')
    if Path('/work/started.json').exists():raise ValueError('Refuse reused workspace')
    Path('/work/started.json').write_text('{}',encoding='utf-8')
    sys.path.insert(0,'/review/source')
    from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage,child_environment
    from render_engine.jobs.run_room_animation import gpu_lock
    from experiments.story18_package import prepare
    def protect():
        for entry in plan['protected_inputs']:
            p=Path(entry['path'])
            if p.resolve(strict=True)!=p or hashlib.sha256(p.read_bytes()).hexdigest()!=entry['sha256']:
                raise ValueError('Protected input changed')
    with bind_context(trace_id=plan['trace_id'],sink=JsonlSink('/work/operations')),stage('room.controls.cpu','isolated_cpu_trial'):
        protect()
        # The original lock inode is a separate writable mount; all scene inputs remain read-only.
        with gpu_lock(Path('/app/data')) as fd:
            for path in Path('/app/data').glob('*/rooms/*/render_jobs/*/status.json'):
                if json.loads(path.read_text())['state'] in ('created','preparing','rendering','encoding'):
                    raise ValueError('Project task active')
            for path in Path('/app/data').glob('*/render_status.json'):
                if json.loads(path.read_text()).get('status')=='running':raise ValueError('Legacy project task active')
            bundle=prepare('/review/source',plan['private_root'],'/work/packages',plan['asset'],plan['points'])
            code=Path(bundle['code_root'])
            shutil.copytree('/review/adapter',code/'controlled_v15')
            # Fresh interpreter ensures frozen planner imports resolve to the copied package.
            source="""
import json
from pathlib import Path
from experiments.story18_prepare import prepare
import sys
sys.path.insert(0,'/review')
from driver import bind_package_guards
root=Path.cwd();control=json.loads((root/'movie-control.json').read_text(encoding='utf-8'));asset=Path(control['asset'])
out,snapshot=prepare(root/'approved-first3.json',asset.parent/'candidate.json',asset,Path(control['points']),root.parent/'cpu-output',v1_job=root/'v1-evidence')
snapshot=bind_package_guards(snapshot,control,root)
(out/'snapshot.json').write_text(json.dumps(snapshot,indent=2),encoding='utf-8')
print(json.dumps({'snapshot':str(out/'snapshot.json')}),flush=True)
"""
            env=dict(os.environ,PYTHONPATH=str(code),PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='4',OPENBLAS_NUM_THREADS='4')
            env.update(child_environment());env['ROOM_ANIMATION_LOCK_FD']=str(fd)
            prepared=subprocess.run([sys.executable,'-B','-c',source],cwd=code,env=env,capture_output=True,text=True,check=True,timeout=120)
            snapshot=json.loads(prepared.stdout)['snapshot']
            probe={k:plan[k] for k in ('cases','sample_seconds')}
            probe.update(scope='controlled_v15_isolated_cpu_trial',execution_approved=True,render_frames=0,gpu_devices_exposed=False)
            review=Path('/work/probe-review.json');review.write_text(json.dumps(probe,indent=2),encoding='utf-8')
            command=['blender','--background','--factory-startup','--disable-autoexec','--threads','4','--python-exit-code','1',
                '--python',str(code/'controlled_v15/cpu_probe.py'),'--','--snapshot',snapshot,
                '--control',str(code/'movie-control.json'),'--review',str(review),
                '--review-sha',hashlib.sha256(review.read_bytes()).hexdigest(),'--output','/work/results']
            started=time.monotonic()
            with Path('/work/blender.log').open('xb') as log:
                process=subprocess.Popen(command,cwd=code,env=env,pass_fds=(fd,),stdout=log,stderr=subprocess.STDOUT)
                try:
                    while process.poll() is None:
                        if time.monotonic()-started>plan['limits']['timeout_seconds']:raise TimeoutError('Blender CPU deadline')
                        size=sum(p.stat().st_size for p in Path('/work').rglob('*') if p.is_file())
                        if size>1024**3:raise RuntimeError('CPU workspace exceeds 1GiB')
                        time.sleep(1)
                    if process.returncode:raise RuntimeError('Blender CPU probe failed; no retry')
                finally:
                    if process.poll() is None:process.kill();process.wait(timeout=15)
            protect()
            if list(Path('/work').rglob('*.png')) or list(Path('/work').rglob('*.mp4')):raise ValueError('Unexpected rendered output')
            result={'cpu_trial_complete':True,'elapsed_seconds':time.monotonic()-started,'gpu_used':False,
                'render_started':False,'database_modified':False,'production_modified':False,'visual_approved':False}
            Path('/work/receipt.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
            print(json.dumps(result),flush=True)


if __name__=='__main__':main()
