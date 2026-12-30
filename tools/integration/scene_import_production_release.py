"""Prepare pinned production release bundle; execution requires explicit approval."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import uuid
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage
from tools.integration.model_scene_build_review import remote_probe
from tools.integration.v15_backup_payload import ACTIVITY_PROBE
from tools.integration.scene_import_storage_bridge import program
from tools.integration.scene_import_candidate_trial import GATES

ROOT=Path(__file__).resolve().parents[2]
NAMES=('scene_import_production_host','scene_import_backup_adapter','scene_import_storage_bridge',
       'scene_import_storage_adapter','scene_import_migration_step','scene_import_release_guards',
       'scene_import_app_adapter','scene_import_runtime_adapter','scene_import_candidate_trial')


def sha(raw):return hashlib.sha256(raw).hexdigest()


def verify_staged_imports(sources):
    """Fresh isolated interpreter must import only staged files, not workspace."""
    with tempfile.TemporaryDirectory(prefix='scene-release-import-') as tmp:
        root=Path(tmp).resolve()
        for name,raw in sources.items():
            target=root/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
        code='import sys;sys.path.insert(0,'+repr(str(root))+');from tools.integration.scene_import_production_host import coordinate;print("isolated_import_ok")'
        reply=subprocess.run([sys.executable,'-I','-B','-c',code],cwd=root,capture_output=True,text=True,timeout=30)
        if reply.returncode or reply.stdout.strip()!='isolated_import_ok':
            raise ValueError('Staged import chain incomplete: '+reply.stderr[-2000:])


def prepare(bound, expected, trial, trial_sha, freeze=False):
    raw=Path(bound).read_bytes()
    if sha(raw)!=expected:raise ValueError('Bound inputs changed')
    cfg=json.loads(raw)
    receipt_raw=Path(trial).read_bytes()
    if sha(receipt_raw)!=trial_sha:raise ValueError('Trial receipt changed')
    receipt=json.loads(receipt_raw)
    if receipt.get('success') is not True or receipt.get('runtime_unchanged') is not True or receipt['image_id']!=cfg['candidate_image_id']:
        raise ValueError('Candidate receipt differs')
    if not receipt.get('api',{}).get('closed_api_verified'):raise ValueError('Closed candidate API not verified')
    sources={}
    for name in NAMES:sources['tools/integration/'+name+'.py']=(ROOT/'tools/integration'/f'{name}.py').read_bytes()
    for name in ('tools/__init__.py','tools/integration/__init__.py','backend/__init__.py','backend/paths.py',
                 'render_engine/__init__.py','render_engine/paths.py','render_engine/jobs/__init__.py','render_engine/jobs/operation_logging.py'):
        sources[name]=(ROOT/name).read_bytes()
    verify_staged_imports(sources)
    checks=[{'method':'GET','path':'/api/vendor-cloud/v2/options','status':200,'json':True,
             'equals':{'schema_version':2,'read_enabled':False,'import_enabled':False,'processing_registration_enabled':False}},
            {'method':'GET','path':'/api/vendor-cloud/v2/imports','status':403,'json':True},
            {'method':'GET','path':'/api/room-jobs/sources','status':200,'json':True}]
    for job in ('20261105T040552Z_91f5fb7d','20261213T144225Z_06ab5751'):
        base='/api/room-jobs/'+job
        query='?scene_code=KK-EEz16cmU14&room_id=Room8'
        checks.extend([{'method':'GET','path':base+'/report'+query,'status':200,'json':True},
                       {'method':'HEAD','path':base+'/video'+query,'status':200},
                       {'method':'GET','path':base+'/video'+query,'status':206,'range':'bytes=0-0'}])
    sql=(ROOT/'backend/database/migrations/002_scene_imports.sql').read_bytes()
    override='services:\n  app-server:\n    image: '+cfg['candidate_image']+'\n    environment:\n'
    override+='      SCAN_IMPORT_BUCKET: burnscape-scan-imports\n'
    override+=''.join('      '+key+': "0"\n' for key in GATES)
    cfg.update(scope='production_backup_storage_app_only_release',request_id=uuid.uuid4().hex,
               migration_base64=base64.b64encode(sql).decode(),migration_sha256=sha(sql),
               storage_program_sha256=sha(program().encode()),probe=remote_probe(),activity_probe=ACTIVITY_PROBE,
               override_text=override,override_sha256=sha(override.encode()),
               http_program=(ROOT/'tools/integration/scene_import_http_acceptance.py').read_text(encoding='utf-8'),
               http_checks=checks,candidate_receipt_sha256=trial_sha,execution_approved=False,
               production_execution_ready=freeze)
    cfg['remote_directory']='/home/zhaojy/burnroom-prod/scene-import-release-'+cfg['request_id']
    cfg['files']={name:base64.b64encode(data).decode() for name,data in sources.items()}
    cfg['files_sha256']={name:sha(data) for name,data in sources.items()}
    cfg['local_executor_sha256']=sha(Path(__file__).read_bytes())
    folder=ROOT/'release/out/scene-import-release'/('production-review-'+uuid.uuid4().hex[:12]);folder.mkdir()
    with bind_context(sink=JsonlSink(folder/'operations')),stage('scene.import.release','prepare_unified_release_bundle'):
        path=folder/'plan.json';path.write_text(json.dumps(cfg,indent=2),encoding='utf-8')
        return {'plan':str(path),'sha256':sha(path.read_bytes()),'production_execution_ready':freeze,
                'execution_approved':False,'reason':'explicit_production_approval_required' if freeze else 'whole_host_fault_tests_and_final_scope_review_required'}


BOOTSTRAP=r'''
import sys,json,base64,hashlib,os
from pathlib import Path
cfg=json.load(sys.stdin)
if cfg.get('scope')!='production_backup_storage_app_only_release' or cfg.get('production_execution_ready') is not True:raise ValueError('Release not ready')
root=Path(cfg['remote_directory'])
if root.parent!=Path('/home/zhaojy/burnroom-prod') or root.name!='scene-import-release-'+cfg['request_id']:raise ValueError('Release directory differs')
payload={}
for name,encoded in cfg['files'].items():
 if Path(name).is_absolute() or '..' in Path(name).parts:raise ValueError('Unsafe source')
 raw=base64.b64decode(encoded,validate=True)
 if hashlib.sha256(raw).hexdigest()!=cfg['files_sha256'][name]:raise ValueError('Source changed')
 payload[name]=raw
os.umask(0o077);root.mkdir(exist_ok=False)
for name,raw in payload.items():
 path=root/'code'/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
sys.path.insert(0,str(root/'code'))
try:
 from tools.integration.scene_import_production_host import coordinate
 result=coordinate(cfg,root,authorized=True)
except Exception as exc:
 result={'success':False,'error_type':type(exc).__name__,'reconciliation_required':True}
 (root/'bootstrap-failure.json').write_text(json.dumps(result))
print(json.dumps({'remote_directory':str(root),**result}),flush=True)
if not result.get('success'):raise SystemExit(2)
'''


def execute(path,expected,paused=False):
    raw=Path(path).read_bytes()
    if not paused or sha(raw)!=expected:raise ValueError('Paused submissions and pinned plan required')
    cfg=json.loads(raw)
    if cfg.get('production_execution_ready') is not True:raise ValueError('Plan explicitly not executable')
    if cfg.get('local_executor_sha256')!=sha(Path(__file__).read_bytes()):raise ValueError('Executor changed')
    with (Path(path).parent/'execution-requested.json').open('x',encoding='utf-8') as marker:
        json.dump({'plan_sha256':expected},marker)
    with bind_context(sink=JsonlSink(Path(path).parent/'operations')),stage('scene.import.release','approved_unified_release'):
        reply=subprocess.run(['ssh','-p','7777','-o','ConnectTimeout=10','-o','ServerAliveInterval=15',
            'zhaojy@172.25.76.201','python3 -c '+shlex.quote(BOOTSTRAP)],input=raw.decode('utf-8'),stdout=subprocess.PIPE,text=True,timeout=1800)
        (Path(path).parent/'stdout.log').write_text(reply.stdout,encoding='utf-8')
        if reply.returncode:raise RuntimeError('Release stopped; reconcile preserved evidence; no retry')
        result=json.loads(reply.stdout)
        (Path(path).parent/'receipt.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bound',type=Path);p.add_argument('--bound-sha');p.add_argument('--trial',type=Path);p.add_argument('--trial-sha')
    p.add_argument('--freeze-for-review',action='store_true',help='Freeze executable material for human review; does not execute or approve')
    p.add_argument('--execute-approved-release',action='store_true');p.add_argument('--submissions-paused',action='store_true')
    p.add_argument('--plan',type=Path);p.add_argument('--plan-sha')
    a=p.parse_args()
    if a.execute_approved_release:
        if not a.plan or not a.plan_sha:p.error('Pinned plan required')
        value=execute(a.plan,a.plan_sha,a.submissions_paused)
    else:
        if not all((a.bound,a.bound_sha,a.trial,a.trial_sha)):p.error('Pinned input and candidate evidence required')
        value=prepare(a.bound,a.bound_sha,a.trial,a.trial_sha,a.freeze_for_review)
    print(json.dumps(value,indent=2),flush=True)
