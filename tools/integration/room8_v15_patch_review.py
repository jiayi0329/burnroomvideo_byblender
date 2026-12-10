"""Prepare a one-file V15 patch; optional read-only SSH inspection, no deployment."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import shlex
import subprocess
import tarfile
import uuid

from render_engine.jobs.operation_logging import bind_context, JsonlSink, stage
from tools.integration.room8_v15_deploy import configuration
from tools.integration.v15_backup_payload import ACTIVITY_PROBE

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT/'release/out/v15-release-review'
CLOSED = BASE/'window-execution-1ba592b282474d108269c3aca1c239b9/window-receipt.json'
CLOSED_SHA = '445076cfb379b670f8d73a8f04ad589c523caaa392e8823861dec146a85d5cc5'
MODULE = 'backend/services/room_v15_service.py'
BASE_IMAGE_ID = 'sha256:9d276a88e00844438dee5c6143963b13d48ab0eb10242680d720d45164102de0'

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def closed_runtime(receipt):
    if (receipt.get('mode') != 'close' or receipt.get('window_configured') is not True
            or receipt.get('render_enabled') is not False or receipt.get('gpu_task_submitted') is not False
            or receipt.get('database_modified') is not False):
        raise ValueError('Verified closed window required')
    runtime = receipt['actual_runtime']
    paths = runtime['compose_files'].split(',')
    if (runtime['image'] != 'burnroom-app:v15-web-359bb469cd08' or runtime['image_id'] != BASE_IMAGE_ID
            or len(paths) != 6 or paths[:-1] != receipt['base_compose_files']
            or not paths[-1].endswith('/close.yml') or set(paths) != set(receipt['compose_sha256'])):
        raise ValueError('Closed runtime identity differs')
    return runtime

def archive_bytes(files):
    """Deterministic regular-file archive; no filesystem extraction or symlinks."""
    tar = io.BytesIO()
    with tarfile.open(fileobj=tar, mode='w') as out:
        for name, raw in sorted(files.items()):
            if name.startswith('/') or '..' in Path(name).parts:
                raise ValueError('Unsafe archive path')
            entry = tarfile.TarInfo(name);entry.size = len(raw);entry.mode = 0o644
            out.addfile(entry, io.BytesIO(raw))
    return gzip.compress(tar.getvalue(), mtime=0)

def candidate(source, receipt, expected_sources):
    runtime = closed_runtime(receipt)
    compile(source, MODULE, 'exec')  # CPU syntax only, no imports/side effects.
    if MODULE not in expected_sources or digest(source) == expected_sources[MODULE]:
        raise ValueError('Expected one changed installed module')
    sha = digest(source)
    image = 'burnroom-app:v15-launch-fix-'+sha[:12]
    dockerfile = ('FROM '+runtime['image']+'\nCOPY install/'+MODULE+' /app/'+MODULE+'\n'
        'ENV ROOM_JOB_RENDER_ENABLED=0 ROOM_JOB_V15_ENABLED=0 ROOM_JOB_V15_INPUT_ROOT=""\n').encode()
    manifest = {'scope': 'one_backend_file_closed_gates', 'image': image,
        'expected_base_runtime': runtime, 'compose_sha256': receipt['compose_sha256'],
        'changed_files': {MODULE: {'before': expected_sources[MODULE], 'after': sha}},
        'expected_installation_sha256': {**expected_sources, MODULE: sha},
        'dockerfile_sha256': digest(dockerfile), 'deployment_approved': False,
        'render_authorized': False, 'backup_complete_for_patch': False,
        'fresh_runtime_inspected': False}
    files = {'Dockerfile.review': dockerfile, 'install/'+MODULE: source,
        'patch-manifest.json': json.dumps(manifest, sort_keys=True, indent=2).encode()}
    return manifest, archive_bytes(files)

def evidence():
    raw = CLOSED.read_bytes()
    if digest(raw) != CLOSED_SHA:
        raise ValueError('Close receipt changed')
    receipt = json.loads(raw);closed_runtime(receipt)
    return receipt, configuration()

def prepare():
    from experiments.story18_package import verify_sources
    receipt, previous = evidence()
    verify_sources(ROOT)  # No frozen source or historical fingerprint changes.
    frozen = json.loads((ROOT/'configs/experiments/room8_v15_baseline.json').read_text(encoding='utf-8'))
    if MODULE in frozen['source_files']:
        raise ValueError('Patch must not replace frozen visual source')
    source = (ROOT/MODULE).read_bytes().replace(b'\r\n', b'\n')
    manifest, raw = candidate(source, receipt, previous['manifest']['source_sha256'])
    out = BASE/('launch-fix-review-'+uuid.uuid4().hex);out.mkdir(parents=True, exist_ok=False)
    (out/'candidate.tar.gz').write_bytes(raw)
    manifest.update(candidate_sha256=digest(raw), close_receipt_sha256=CLOSED_SHA)
    (out/'review.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return {'review': str(out/'review.json'), 'candidate': str(out/'candidate.tar.gz'),
        'candidate_sha256': digest(raw), 'image': manifest['image'], 'changed_files': manifest['changed_files'],
        'deployment_approved': False, 'render_started': False}

READONLY_HOST = r'''
import base64,hashlib,json,subprocess,sys
cfg=json.load(sys.stdin)
def query(args):return subprocess.check_output(args,text=True,stderr=subprocess.PIPE,timeout=30).strip()
check_stage='app_container'
safe_detail={}
try:
 ids=query(['docker','ps','--filter','label=com.docker.compose.service=app-server','--filter','label=com.docker.compose.project='+cfg['runtime']['project'],'--format','{{.ID}}']).splitlines()
 if len(ids)!=1:raise ValueError('app_count')
 check_stage='runtime_identity'
 labels,image,image_id=query(['docker','inspect','--format','{{json .Config.Labels}}|{{.Config.Image}}|{{.Image}}',ids[0]]).split('|',2)
 labels=json.loads(labels)
 runtime={'image':image,'image_id':image_id,'compose_files':labels['com.docker.compose.project.config_files'],'project':labels['com.docker.compose.project'],'working_dir':labels['com.docker.compose.project.working_dir']}
 if runtime!=cfg['runtime']:
  safe_detail['mismatch_fields']=[k for k in runtime if runtime.get(k)!=cfg['runtime'].get(k)]
  raise ValueError('runtime_changed')
 check_stage='compose_hashes'
 hashes={}
 for path,expected in cfg['compose_sha256'].items():
  with open(path,'rb') as source:hashes[path]=hashlib.sha256(source.read()).hexdigest()
  if hashes[path]!=expected:raise ValueError('compose_changed')
 check_stage='container_activity_and_inputs'
 # Existing ACTIVITY_PROBE reads a base64 mapping from argv[1], not stdin.
 encoded=base64.b64encode(json.dumps(cfg['files']).encode()).decode()
 # Use the same absolute interpreter as the successfully executed window
 # maintenance payload. The container does not promise a `python` alias.
 probe=subprocess.run(['docker','exec',ids[0],'/usr/bin/python3','-B','-c',cfg['activity_probe'],encoded],text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=90)
 if probe.returncode:
  safe_detail['command_exit_code']=probe.returncode
  if probe.returncode==127:safe_detail['probe_error_code']='container_command_not_found'
  try:
   failure=json.loads(probe.stdout)
   if failure.get('error_code') in ('unsafe_evidence_path','evidence_changed','evidence_read_failed'):
    safe_detail['probe_error_code']=failure['error_code']
  except (ValueError,TypeError,AttributeError):pass
  raise ValueError('activity_probe_failed')
 activity=json.loads(probe.stdout)
 check_stage='idle_gate'
 if activity['activity']['active_tasks'] or activity['activity']['invalid_status_files'] or activity['activity']['render_processes']:raise ValueError('not_idle')
 print(json.dumps({'readonly':True,'runtime_verified':True,'compose_verified':True,'activity':activity['activity'],'verified_inputs':len(activity['evidence_hashes']),'data_free_bytes':activity['free_bytes'],'remote_files_written':False,'render_started':False}),flush=True)
except Exception as exc:
 code=str(exc) if isinstance(exc,ValueError) and str(exc) in ('app_count','runtime_changed','compose_changed','activity_probe_failed','not_idle') else 'readonly_probe_failed'
 print(json.dumps({'readonly':True,'inspection_failed':True,'error_code':code,'failed_stage':check_stage,'exception_type':type(exc).__name__,'remote_files_written':False,'render_started':False,**safe_detail}),flush=True)
 sys.exit(2)
'''

def inspect_runtime():
    receipt, previous = evidence()
    cfg = {'runtime': receipt['actual_runtime'], 'compose_sha256': receipt['compose_sha256'],
        'files': previous['manifest']['evidence_hashes'], 'activity_probe': ACTIVITY_PROBE}
    reply = subprocess.run(['ssh','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-p','7777',
        'zhaojy@172.25.76.201','python3 -B -c '+shlex.quote(READONLY_HOST)],input=json.dumps(cfg),
        text=True,encoding='utf-8',stdout=subprocess.PIPE,timeout=150)
    out=BASE/('launch-fix-inspect-'+uuid.uuid4().hex);out.mkdir(parents=True,exist_ok=False)
    result=json.loads(reply.stdout)
    (out/'runtime.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    if reply.returncode or not result.get('runtime_verified'):
        safe={k:result[k] for k in ('error_code','failed_stage','exception_type','command_exit_code','probe_error_code','mismatch_fields') if k in result}
        raise RuntimeError('Read-only inspection failed: '+json.dumps(safe)+'; inspect '+str(out)+'; no retry')
    return {'report':str(out/'runtime.json'),**result}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inspect-runtime',action='store_true')
    args=parser.parse_args(argv)
    with bind_context(trace_id='v15-launch-fix-'+uuid.uuid4().hex,sink=JsonlSink(ROOT/'data/logs/v15-launch-fix')):
        with stage('room.v15.launch_fix','inspect_readonly' if args.inspect_runtime else 'prepare_patch'):
            result=inspect_runtime() if args.inspect_runtime else prepare()
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
    return result

if __name__=='__main__':main()
