"""Prepare and execute strictly read-only Room8 input inventory; never run Blender."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import uuid

from render_engine.jobs.operation_logging import JsonlSink, bind_context, stage
from tools.integration.controlled_v15_review import ROOT


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def prepare(runtime, expected):
    runtime = Path(runtime).resolve()
    if sha(runtime) != expected:
        raise ValueError('Runtime evidence SHA mismatch')
    evidence = json.loads(runtime.read_text(encoding='utf-8'))
    if evidence.get('readonly') is not True or evidence.get('active_tasks') != 0 or evidence.get('invalid_status_files') != 0:
        raise ValueError('Runtime evidence unsafe')
    if evidence.get('gpu_pids') or evidence.get('blender_pids'):
        raise ValueError('Runtime busy')
    from experiments.story18_package import verify_sources
    from tools.integration.room8_v15_release import PRIVATE_ROOT
    baseline = verify_sources(ROOT)
    scene = '/app/data/KK-EEz16cmU14'
    asset = scene + '/rooms/Room8/20261102T025550Z-7f677509/asset'
    inputs = {PRIVATE_ROOT+'/'+name: value for name,value in baseline['private_inputs'].items()}
    inputs.update({(scene+'/points.json' if name=='points.json' else asset+'/'+name):value
                   for name,value in baseline['asset_binding'].items()})
    inputs[asset.rsplit('/',1)[0]+'/candidate.json'] = baseline['candidate_sha256']
    folder = runtime.parent / ('input-review-'+uuid.uuid4().hex)
    folder.mkdir()
    with bind_context(sink=JsonlSink(folder/'operations')), stage('room.controls.inputs','prepare_readonly_request'):
        request = {'scope':'controlled_v15_readonly_input_inventory',
                   'runtime_report_sha256':expected, 'actual_runtime':evidence['actual_runtime'],
                   'compose_sha256':evidence['compose_sha256'], 'inputs':inputs,
                   'private_root':PRIVATE_ROOT, 'asset':asset, 'points':scene+'/points.json',
                   'execution_approved':False,'render_started':False}
        path=folder/'request.json'
        path.write_text(json.dumps(request,indent=2),encoding='utf-8')
        return {'request':str(path),'request_sha256':sha(path),'input_count':len(inputs)}


def remote_source(request):
    # Only fixed commands and reads. No remote files, containers, builds or locks are created.
    encoded=base64.b64encode(json.dumps(request).encode()).decode()
    return "import base64,json,subprocess,hashlib\nfrom pathlib import Path\ncfg=json.loads(base64.b64decode("+repr(encoded)+"))\n" + r'''
def run(args):
 return subprocess.run(args,check=True,capture_output=True,text=True,timeout=60).stdout
ids=run(['docker','ps','--filter','label=com.docker.compose.service=app-server','--format','{{.ID}}']).split()
if len(ids)!=1:raise ValueError('app_count')
record=json.loads(run(['docker','inspect',ids[0]]))[0]
labels=record['Config'].get('Labels') or {}
actual={'image':record['Config']['Image'],'image_id':record['Image'],
 'compose_files':labels.get('com.docker.compose.project.config_files','').split(','),
 'working_dir':labels.get('com.docker.compose.project.working_dir'),'project':labels.get('com.docker.compose.project')}
if actual!=cfg['actual_runtime']:raise ValueError('runtime_changed')
for path,expected in cfg['compose_sha256'].items():
 if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=expected:raise ValueError('compose_changed')
code="""
import json,hashlib,sys
from pathlib import Path
cfg=json.loads(sys.argv[1]);verified=[]
for name,expected in cfg['inputs'].items():
 p=Path(name)
 if p.resolve(strict=True)!=p or not p.is_file():raise ValueError('input_redirected_or_missing')
 h=hashlib.sha256(p.read_bytes()).hexdigest()
 if h!=expected:raise ValueError('input_sha_mismatch: '+p.name)
 verified.append({'path':name,'sha256':h,'bytes':p.stat().st_size})
print(json.dumps({'verified_inputs':verified,'asset_inputs_verified':True,'blender_started':False,'remote_files_written':False}))
"""
result=json.loads(run(['docker','exec',ids[0],'/usr/bin/python3','-B','-c',code,json.dumps(cfg)]))
print(json.dumps({**result,'actual_runtime':actual,'readonly':True,'cpu_execution_ready':False}))
'''


def inspect(path, expected):
    path=Path(path).resolve()
    if sha(path)!=expected:raise ValueError('Request SHA mismatch; no SSH')
    request=json.loads(path.read_text(encoding='utf-8'))
    if request.get('scope')!='controlled_v15_readonly_input_inventory':raise ValueError('Wrong scope')
    folder=path.parent/('inspect-'+uuid.uuid4().hex);folder.mkdir()
    with bind_context(sink=JsonlSink(folder/'operations')),stage('room.controls.inputs','readonly_remote_inventory'):
        reply=subprocess.run(['ssh','-p','7777','-o','ConnectTimeout=10','-o','ServerAliveInterval=15',
            '-o','ServerAliveCountMax=2','zhaojy@172.25.76.201','python3 -c '+shlex.quote(remote_source(request))],
            capture_output=False,stdout=subprocess.PIPE,text=True,timeout=180)
        (folder/'stdout.log').write_text(reply.stdout,encoding='utf-8')
        if reply.returncode:raise RuntimeError('Read-only input inventory stopped; preserve '+str(folder)+'; no retry')
        result=json.loads(reply.stdout)
        target=folder/'inputs.json';target.write_text(json.dumps(result,indent=2),encoding='utf-8')
        return {'report':str(target),'report_sha256':sha(target),
                'asset_inputs_verified':result['asset_inputs_verified'],'verified_inputs':len(result['verified_inputs']),
                'blender_started':False,'remote_files_written':False,'cpu_execution_ready':False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime',type=Path);parser.add_argument('--runtime-sha')
    parser.add_argument('--inspect-inputs',action='store_true')
    parser.add_argument('--request',type=Path);parser.add_argument('--request-sha')
    args=parser.parse_args()
    if args.inspect_inputs:
        if not args.request or not args.request_sha:parser.error('Request and SHA required')
        result=inspect(args.request,args.request_sha)
    else:
        if not args.runtime or not args.runtime_sha:parser.error('Runtime report and SHA required')
        result=prepare(args.runtime,args.runtime_sha)
    print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':main()
