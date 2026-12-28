"""One combined final READ ONLY inventory; no writes/build/switch remotely."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import uuid
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage
from tools.integration.model_scene_build_review import remote_probe
from tools.integration.v15_backup_payload import ACTIVITY_PROBE

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'release/out/scene-import-release'


def prepare():
    receipt_path=BASE/'candidate-983d2f33997b/image-trial-871577d7c172/receipt.json'
    raw=receipt_path.read_bytes();receipt=json.loads(raw)
    if receipt.get('success') is not True or receipt.get('runtime_unchanged') is not True:raise ValueError('Candidate not verified')
    old=ROOT/'release/out/v15-release-review/execution-fix-review-cf54e68c90604d21baa7277e150c415a/backup-request.review.json'
    protected=json.loads(old.read_text(encoding='utf-8'))['files']
    initial=BASE/'review-3288abcd24af/inspect-67abbd38fd13/runtime-storage.json'
    runtime=json.loads(initial.read_text(encoding='utf-8'))['runtime']
    cfg={'scope':'final_readonly_release_inventory','candidate_image':receipt['candidate_image'],
         'candidate_image_id':receipt['image_id'],'candidate_receipt_sha256':hashlib.sha256(raw).hexdigest(),
         'expected_runtime':runtime['actual_runtime'],'compose_sha256':runtime['compose_sha256'],
         'protected_inputs':protected,'probe':remote_probe(),'activity_probe':ACTIVITY_PROBE}
    folder=BASE/('final-inventory-'+uuid.uuid4().hex[:12]);folder.mkdir()
    path=folder/'request.json';path.write_text(json.dumps(cfg,indent=2),encoding='utf-8')
    return {'request':str(path),'request_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'readonly':True}


HOST=r'''
import contextlib,io,json,subprocess,sys,base64
cfg=json.load(sys.stdin)
stream=io.StringIO()
with contextlib.redirect_stdout(stream):exec(cfg['probe'],{})
runtime=json.loads(stream.getvalue())
if runtime['actual_runtime']!=cfg['expected_runtime'] or runtime['compose_sha256']!=cfg['compose_sha256']:raise ValueError('Runtime changed')
if runtime['active_tasks'] or runtime['invalid_status_files'] or runtime['blender_pids'] or runtime['gpu_pids']:raise ValueError('Resource busy')
def query(args):return subprocess.check_output(args,text=True,stderr=subprocess.PIPE,timeout=90).strip()
if query(['docker','image','inspect','--format','{{.Id}}',cfg['candidate_image']])!=cfg['candidate_image_id']:raise ValueError('Candidate changed')
project=runtime['actual_runtime']['project']
ids=query(['docker','ps','-q','--filter','label=com.docker.compose.service=app-server','--filter','label=com.docker.compose.project='+project]).split()
if len(ids)!=1:raise ValueError('App count')
encoded=base64.b64encode(json.dumps(cfg['protected_inputs']).encode()).decode()
protected=json.loads(query(['docker','exec',ids[0],'/usr/bin/python3','-B','-c',cfg['activity_probe'],encoded]))
pg=query(['docker','ps','-q','--filter','label=com.docker.compose.service=postgres','--filter','label=com.docker.compose.project='+project]).split()
if len(pg)!=1:raise ValueError('Postgres count')
# No environment dump. Check only fixed non-secret backup assumptions.
query(['docker','exec',pg[0],'/bin/sh','-c','test "$POSTGRES_DB" = burnroom && test "${POSTGRES_USER:-postgres}" = postgres'])
print(json.dumps({'runtime':runtime,'protected':protected,'postgres_container_id':pg[0],
 'pg_dump_version':query(['docker','exec',pg[0],'pg_dump','--version']),
 'candidate_image_id':cfg['candidate_image_id'],'readonly':True,'remote_files_written':False}))
'''


def execute(path,expected):
    path=Path(path);raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('Request changed')
    cfg=json.loads(raw)
    if cfg.get('scope')!='final_readonly_release_inventory':raise ValueError('Scope differs')
    with bind_context(sink=JsonlSink(path.parent/'operations')),stage('scene.import.release','final_readonly_inventory'):
        reply=subprocess.run(['ssh','-p','7777','-o','ConnectTimeout=10','zhaojy@172.25.76.201','python3 -c '+shlex.quote(HOST)],
                             input=json.dumps(cfg),stdout=subprocess.PIPE,text=True,timeout=180)
        (path.parent/'stdout.log').write_text(reply.stdout,encoding='utf-8')
        if reply.returncode:raise RuntimeError('Read-only inventory stopped; no retry')
        result=json.loads(reply.stdout);target=path.parent/'inventory.json'
        target.write_text(json.dumps(result,indent=2),encoding='utf-8')
        return {'report':str(target),'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'readonly':True,'remote_files_written':False}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--inspect-runtime',action='store_true');p.add_argument('--request',type=Path);p.add_argument('--request-sha')
    a=p.parse_args()
    if a.inspect_runtime:
        if not a.request or not a.request_sha:p.error('Pinned request required')
        result=execute(a.request,a.request_sha)
    else:result=prepare()
    print(json.dumps(result,indent=2),flush=True)
