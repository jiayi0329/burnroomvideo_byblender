"""Final plan for one app-server image switch and guarded application rollback.

Default is local review only. No build, GPU task or database restore action.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import uuid

from render_engine.jobs.operation_logging import bind_context,current_context,JsonlSink,stage
from tools.integration import room8_v15_patch_trial as trial
from tools.integration import room8_v15_patch_materials as materials
from tools.integration.v15_patch_deploy_payload import HOST

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'release/out/v15-release-review'
CPU=BASE/'launch-fix-cpu-execution-64743e5e154048d6b4f03a48a7a0829e/cpu-trial-receipt.json'
CPU_SHA='8af1a8a1ce1389a5f555f9ecc70248dfe56cdd8c97853351557d1c8839de8ed6'
IMAGE_ID='sha256:f9c73846f83f44759b2b9ada0a5c27ee6b17771208ceff18fa415710d58676ad'

def sha(raw):return hashlib.sha256(raw).hexdigest()

def remote_cpu_content(receipt):
    # The pinned Linux writer saves the receipt BEFORE adding remote_receipt
    # to its SSH response. Keep local CRLF and remote LF representations pinned
    # separately; never rewrite a historical receipt or normalize remote bytes.
    return {k:v for k,v in receipt.items() if k!='remote_receipt'}

def verify_cpu(receipt,cfg):
    if (not all(receipt.get(k) is True for k in ('cpu_trial_complete','runtime_unchanged','inputs_unchanged'))
            or not all(receipt.get(k) is False for k in ('gpu_used','deployed','production_rebuilt','database_modified','render_started'))
            or receipt.get('candidate_image_id')!=IMAGE_ID or receipt.get('candidate_image')!=cfg['image']
            or receipt.get('candidate_sha256')!=cfg['candidate_sha256']
            or receipt.get('backup_receipt_sha256')!=trial.BACKUP_SHA
            or receipt.get('remote_backup_receipt_sha256')!=cfg['remote_backup_receipt_sha256']):
        raise ValueError('CPU trial receipt differs from approved inputs')
    t=receipt.get('trial',{})
    if (not all(t.get(k) is True for k in ('cpu_trial_complete','nested_scene_guard_verified','real_package_validate_passed'))
            or t.get('installation_files_verified')!=172 or t.get('protected_inputs')!=14 or t.get('frozen_source_files')!=75
            or t.get('schedule_frames')!=432
            or not all(t.get(k) is False for k in ('gpu_used','render_started','database_accessed','production_code_replaced'))):
        raise ValueError('CPU real-input package validation incomplete')

def configuration():
    cfg=trial.configuration()
    raw=CPU.read_bytes()
    if sha(raw)!=CPU_SHA:raise ValueError('Pinned successful CPU receipt changed')
    cpu=json.loads(raw);verify_cpu(cpu,cfg)
    request=json.loads((CPU.parent/'request.json').read_text(encoding='utf-8'))
    if any(request.get(k)!=v for k,v in cfg.items()) or request['trace_id']!=cpu['trace_id']:
        raise ValueError('CPU request configuration changed')
    remote=Path(cpu['remote_receipt'])
    expected='/home/zhaojy/burnroom-prod/v15-launch-fix-trial-'+request['request_id']+'/cpu-trial-receipt.json'
    if str(remote).replace('\\','/')!=expected:raise ValueError('CPU remote receipt path differs')
    closed,old,manifest,_=materials.configuration()
    paths=closed['actual_runtime']['compose_files'].split(',')
    if len(paths)!=6 or not paths[-1].endswith('/close.yml'):raise ValueError('Actual six closed Compose files required')
    override=('services:\n  app-server:\n    image: '+cpu['candidate_image']+'\n    environment:\n'
        '      ROOM_JOB_RENDER_ENABLED: "0"\n      ROOM_JOB_V15_ENABLED: "0"\n      ROOM_JOB_V15_INPUT_ROOT: ""\n')
    content=remote_cpu_content(cpu)
    return {'scope':'app_server_patch_only_and_guarded_rollback','manifest':{
        'runtime':closed['actual_runtime'],'compose_sha256':closed['compose_sha256'],
        'evidence_hashes':cfg['files'],'source_sha256':cfg['installation'],
        'old_source_sha256':old['manifest']['source_sha256'],'image':cpu['candidate_image'],'image_id':IMAGE_ID,
        'base_image_id':cfg['runtime']['image_id'],'base_image_tag':cfg['backup']['rollback_image'],
        'backup_directory':cfg['backup']['backup_directory'],'backup_receipt':cfg['backup']},
        'python':'/usr/bin/python3','activity_probe':cfg['activity_probe'],'override':override,
        'cpu_receipt_sha256':CPU_SHA,'backup_receipt_sha256':trial.BACKUP_SHA,
        'remote_backup_receipt_sha256':cfg['remote_backup_receipt_sha256'],
        'remote_cpu_receipt':expected,'remote_cpu_content':content,
        'remote_cpu_receipt_sha256':sha(json.dumps(content,indent=2).encode('utf-8'))}

def descriptor(cfg):
    return {'scope':cfg['scope'],'configuration_sha256':sha(json.dumps(cfg,sort_keys=True).encode()),
        'executor_sha256':sha(Path(__file__).read_bytes()),'payload_sha256':sha(HOST.encode()),
        'cpu_receipt_sha256':CPU_SHA,'backup_receipt_sha256':trial.BACKUP_SHA,
        'candidate_image_id':IMAGE_ID,'gpu_authorized':False,'database_restore_authorized':False,
        'rollback_scope':'application_only_if_guarded'}

def successful_receipt(result,cfg):
    return (all(result.get(k) is True for k in ('deployed','deployment_approved','production_endpoint_verified','inputs_unchanged'))
        and all(result.get(k) is False for k in ('rollback_performed','render_enabled','gpu_used','database_modified','gpu_tasks_authorized','public_deployment_authorized'))
        and result.get('image')==cfg['manifest']['image'] and result.get('image_id')==IMAGE_ID
        and result.get('source_sha256')==cfg['manifest']['source_sha256']
        and result.get('cpu_receipt_sha256')==CPU_SHA and result.get('backup_receipt_sha256')==trial.BACKUP_SHA)

def execute(cfg,plan):
    out=BASE/('launch-fix-deployment-'+uuid.uuid4().hex);out.mkdir(parents=True,exist_ok=False)
    with (plan.parent/'execution-requested.json').open('x',encoding='utf-8') as stream:
        json.dump({'report_directory':str(out),'plan_sha256':sha(plan.read_bytes())},stream,indent=2)
    cfg={**cfg,'request_id':uuid.uuid4().hex,'trace_id':current_context().get('trace_id') or 'v15-patch-update-'+uuid.uuid4().hex}
    (out/'request.json').write_text(json.dumps(cfg,indent=2),encoding='utf-8')
    with stage('room.v15.patch_deploy','approved_application_update'):
        try:
            reply=subprocess.run(['ssh','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-p','7777',
                'zhaojy@172.25.76.201','python3 -B -c '+shlex.quote(HOST)],input=json.dumps(cfg),
                text=True,encoding='utf-8',stdout=subprocess.PIPE,timeout=900)
            result=json.loads(reply.stdout)
        except (subprocess.TimeoutExpired,OSError,ValueError) as exc:
            (out/'outcome-unknown.json').write_text(json.dumps({'outcome':'unknown','exception_type':type(exc).__name__,'retry':False}),encoding='utf-8')
            raise RuntimeError('Application update outcome unknown; inspect '+str(out)+'; no retry') from None
        path=out/'deployment-receipt.json';path.write_text(json.dumps(result,indent=2),encoding='utf-8')
        if reply.returncode or result.get('trace_id')!=cfg['trace_id'] or not successful_receipt(result,cfg):
            safe={k:result[k] for k in ('failed_stage','exception_type','transition_attempted','rollback_performed','rollback_verified','rollback_requires_review') if k in result}
            raise RuntimeError('Application update stopped: '+json.dumps(safe)+'; inspect '+str(path)+'; no retry')
    return {'report':str(path),'receipt_sha256':sha(path.read_bytes()),**result}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-approved-app-update',action='store_true')
    parser.add_argument('--submissions-paused',action='store_true')
    parser.add_argument('--plan',type=Path);parser.add_argument('--plan-sha')
    args=parser.parse_args(argv)
    if args.execute_approved_app_update and not(args.submissions_paused and args.plan and args.plan_sha):
        parser.error('Approved plan and paused submissions required; no SSH started')
    with bind_context(trace_id='v15-patch-deploy-'+uuid.uuid4().hex,sink=JsonlSink(ROOT/'data/logs/v15-patch-deploy')):
        with stage('room.v15.patch_deploy','validate_or_prepare'):
            cfg=configuration();desc=descriptor(cfg)
            if args.execute_approved_app_update:
                plan=args.plan.resolve()
                if not plan.is_relative_to(BASE.resolve()) or sha(plan.read_bytes())!=args.plan_sha or json.loads(plan.read_text(encoding='utf-8'))!=desc:
                    raise ValueError('Approved deployment plan changed; no SSH started')
            else:
                folder=BASE/('launch-fix-deploy-review-'+uuid.uuid4().hex);folder.mkdir(parents=True,exist_ok=False)
                plan=folder/'plan.json';plan.write_text(json.dumps(desc,indent=2),encoding='utf-8')
                (folder/'app-image.override.review.yml').write_text(cfg['override'],encoding='utf-8')
        if args.execute_approved_app_update:result=execute(cfg,plan)
        else:result={'mode':'review_only','plan':str(plan),'plan_sha256':sha(plan.read_bytes()),
            'candidate_image_id':IMAGE_ID,'backup_bound':True,'cpu_trial_bound':True,'deployed':False,'gpu_used':False}
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
    return result

if __name__=='__main__':main()
