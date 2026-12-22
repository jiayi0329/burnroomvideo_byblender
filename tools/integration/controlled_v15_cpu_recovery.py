"""Read existing failed CPU logs only. Never executes or retries a trial."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shlex
import subprocess
import uuid
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage
from tools.integration.controlled_v15_review import ROOT


def remote_source(directory):
    path=PurePosixPath(directory)
    if path.parent!=PurePosixPath('/tmp') or not path.name.startswith('controlled-v15-cpu-') or '..' in path.parts:
        raise ValueError('Unexpected remote trial directory')
    return "from pathlib import Path\nimport json\nroot=Path("+repr(directory)+")\n"+r'''
if root.resolve(strict=True)!=root:raise ValueError('Trial directory redirected')
files={}
for name in ('container.log','work/blender.log','work/receipt.json','work/results/cpu-compatibility.json'):
 p=root/name
 if not p.exists():
  files[name]={'exists':False};continue
 if p.resolve()!=p or not p.is_file():raise ValueError('Log redirected')
 with p.open('rb') as stream:
  size=p.stat().st_size;stream.seek(max(0,size-131072));raw=stream.read(131072)
 files[name]={'exists':True,'bytes':size,'tail_truncated':size>len(raw),'text':raw.decode('utf-8',errors='replace')}
print(json.dumps({'remote_directory':str(root),'files':files,'readonly':True,'new_trial_started':False,'remote_files_written':False}),flush=True)
'''


def recover(plan_path,expected):
    plan=Path(plan_path).resolve()
    if hashlib.sha256(plan.read_bytes()).hexdigest()!=expected:raise ValueError('Plan SHA changed; no SSH')
    receipt=json.loads((plan.parent/'execution-stdout.log').read_text(encoding='utf-8'))
    if receipt.get('plan_sha256')!=expected or receipt.get('cpu_trial_complete') is not False:
        raise ValueError('Expected failed trial evidence')
    code=remote_source(receipt['remote_directory'])
    out=ROOT/'release/out/controlled-cpu-recovery'/uuid.uuid4().hex[:12]
    out.mkdir(parents=True,exist_ok=False)
    with bind_context(sink=JsonlSink(out/'operations')),stage('room.controls.cpu','readonly_failed_log_recovery'):
        reply=subprocess.run(['ssh','-p','7777','-o','ConnectTimeout=10','-o','ServerAliveInterval=15',
            '-o','ServerAliveCountMax=2','zhaojy@172.25.76.201','python3 -c '+shlex.quote(code)],
            stdout=subprocess.PIPE,text=True,timeout=90)
        (out/'stdout.log').write_text(reply.stdout,encoding='utf-8')
        if reply.returncode:raise RuntimeError('Read-only recovery failed; no retry')
        result=json.loads(reply.stdout)
        (out/'recovery.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        for name,entry in result['files'].items():
            if entry['exists']:(out/name.replace('/','-')).write_text(entry['text'],encoding='utf-8')
        return {'report':str(out/'recovery.json'),'readonly':True,'new_trial_started':False,
                'logs':[name for name,entry in result['files'].items() if entry['exists']]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',type=Path,required=True);parser.add_argument('--plan-sha',required=True)
    args=parser.parse_args()
    print(json.dumps(recover(args.plan,args.plan_sha),indent=2),flush=True)


if __name__=='__main__':main()
