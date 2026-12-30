"""Prepare/execute reviewed app-only options repair. No migrations or bucket calls."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import uuid
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage
from tools.integration.scene_import_production_release import BOOTSTRAP
from tools.integration.model_scene_build_review import remote_probe
from tools.integration.scene_import_candidate_trial import GATES

ROOT=Path(__file__).resolve().parents[2]
BOOT=BOOTSTRAP.replace('production_backup_storage_app_only_release','options_patch_app_only').replace(
    'tools.integration.scene_import_production_host','tools.integration.scene_options_patch_host')
def sha(raw):return hashlib.sha256(raw).hexdigest()


def prepare():
    root=ROOT/'release/out/scene-import-release/options-patch-498fcd85ee77'
    review_raw=(root/'review.json').read_bytes();review=json.loads(review_raw)
    if sha(review_raw)!='cddbe92ad1ac454c6dcb9dc6dbd8896400fe4d569a9a052771499ae00310417d':raise ValueError('Patch review changed')
    trial_raw=(root/'image-trial-c72374dd7a78/receipt.json').read_bytes();trial=json.loads(trial_raw)
    if sha(trial_raw)!='00f5bdc70b5c225b92bf667bdb77de38c16d0b777c0debc7854711c23cfd9a50' or trial.get('success') is not True or not trial.get('runtime_unchanged'):
        raise ValueError('Verified candidate trial required')
    names=['tools/__init__.py','tools/integration/__init__.py','render_engine/__init__.py','render_engine/paths.py',
           'render_engine/jobs/__init__.py','render_engine/jobs/operation_logging.py']
    names += ['tools/integration/'+n+'.py' for n in ('scene_options_patch_host','scene_import_app_adapter',
               'scene_import_runtime_adapter','scene_import_release_guards','scene_import_candidate_trial')]
    files={n:(ROOT/n).read_bytes() for n in names}
    # Verify the actual staged entry point in a fresh isolated Python process.
    import tempfile,sys
    with tempfile.TemporaryDirectory() as tmp:
        local=Path(tmp).resolve()
        for n,raw in files.items():
            p=local/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
        subprocess.run([sys.executable,'-I','-B','-c','import sys;sys.path.insert(0,'+repr(str(local))+');from tools.integration.scene_options_patch_host import coordinate'],check=True,capture_output=True,timeout=30)
    previous=json.loads((ROOT/'release/out/scene-import-release/production-review-4986153f728f/plan.json').read_text(encoding='utf-8'))
    checks=list(previous['http_checks'])
    checks.append({'method':'GET','path':'/api/room-jobs/options','status':200,'json':True,'equals':{'render_enabled':False}})
    override='services:\n  app-server:\n    image: '+trial['candidate_image']+'\n    environment:\n'+''.join('      '+k+': "0"\n' for k in GATES)
    request_id=uuid.uuid4().hex
    cfg={'scope':'options_patch_app_only','request_id':request_id,'remote_directory':'/home/zhaojy/burnroom-prod/scene-import-release-'+request_id,
         'expected_runtime':review['expected_runtime'],'compose_sha256':review['compose_sha256'],
         'expected_lock':previous['expected_lock'],'candidate_image':trial['candidate_image'],'candidate_image_id':trial['image_id'],
         'probe':remote_probe(),'override_text':override,'override_sha256':sha(override.encode()),
         'http_program':previous['http_program'],'http_checks':checks,
         'files':{n:base64.b64encode(raw).decode() for n,raw in files.items()},'files_sha256':{n:sha(raw) for n,raw in files.items()},
         'local_executor_sha256':sha(Path(__file__).read_bytes()),'production_execution_ready':True,'execution_approved':False,
         'database_changes':False,'bucket_changes':False,'render_authorized':False}
    folder=root/('deploy-review-'+uuid.uuid4().hex[:12]);folder.mkdir()
    with bind_context(sink=JsonlSink(folder/'operations')),stage('scene.options.patch','prepare_app_only_review'):
        path=folder/'plan.json';path.write_text(json.dumps(cfg,indent=2),encoding='utf-8')
        return {'plan':str(path),'plan_sha256':sha(path.read_bytes()),'execution_approved':False}


def execute(path,expected,paused=False):
    path=Path(path);raw=path.read_bytes()
    if not paused or sha(raw)!=expected:raise ValueError('Paused submissions and pinned plan required')
    cfg=json.loads(raw)
    if cfg.get('scope')!='options_patch_app_only' or cfg['local_executor_sha256']!=sha(Path(__file__).read_bytes()):raise ValueError('Scope or executor changed')
    with (path.parent/'execution-requested.json').open('x',encoding='utf-8') as marker:json.dump({'plan_sha256':expected},marker)
    with bind_context(sink=JsonlSink(path.parent/'operations')),stage('scene.options.patch','approved_app_update'):
        reply=subprocess.run(['ssh','-p','7777','-o','ConnectTimeout=10','-o','ServerAliveInterval=15','zhaojy@172.25.76.201',
            'python3 -c '+shlex.quote(BOOT)],input=raw.decode('utf-8'),stdout=subprocess.PIPE,text=True,timeout=900)
        (path.parent/'stdout.log').write_text(reply.stdout,encoding='utf-8')
        if reply.returncode:raise RuntimeError('App patch stopped; reconcile receipt and rollback; no retry')
        value=json.loads(reply.stdout);(path.parent/'receipt.json').write_text(json.dumps(value,indent=2),encoding='utf-8');return value


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute-approved-app-update',action='store_true')
    p.add_argument('--submissions-paused',action='store_true');p.add_argument('--plan',type=Path);p.add_argument('--plan-sha')
    a=p.parse_args()
    if a.execute_approved_app_update:
        if not a.plan or not a.plan_sha:p.error('Pinned plan required')
        result=execute(a.plan,a.plan_sha,a.submissions_paused)
    else:result=prepare()
    print(json.dumps(result,indent=2),flush=True)
