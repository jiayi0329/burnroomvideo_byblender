"""Final reviewed app-only switch to the actually CPU-validated output adapter.

Default prepares a local plan. GPU tasks and database restores are not actions.
"""
import argparse,json,shlex,subprocess,uuid
from pathlib import Path
from render_engine.jobs.operation_logging import bind_context,current_context,JsonlSink,stage
from tools.integration import room8_v15_execution_trial as trial,room8_v15_execution_review as review
from tools.integration.v15_patch_deploy_payload import HOST

ROOT=Path(__file__).resolve().parents[2];BASE=ROOT/'release/out/v15-release-review'
CPU=BASE/'execution-fix-cpu-execution-8768a6419a314a4a860e0dad14f36105/cpu-trial-receipt.json'
CPU_SHA='4e0cfb4a9e30276dad23d5b4283a812c6e84f05403f6cc38c7cc7ac4c73fe9e0'
IMAGE_ID='sha256:029a04c9b486eff245a411aecff9355a98c119e6a446e874d7fe40fb465e9ee1'
sha=review.sha

def verify_cpu(value,cfg):
    if (not all(value.get(k) is True for k in ('cpu_trial_complete','runtime_unchanged','inputs_unchanged'))
            or any(value.get(k) is not False for k in ('gpu_used','deployed','production_rebuilt','database_modified','render_started'))
            or value.get('candidate_image_id')!=IMAGE_ID or value.get('candidate_image')!=cfg['image']
            or value.get('candidate_sha256')!=cfg['candidate_sha256']
            or value.get('backup_receipt_sha256')!=trial.BACKUP_SHA
            or value.get('remote_backup_receipt_sha256')!=cfg['remote_backup_receipt_sha256']):
        raise ValueError('CPU receipt binding differs')
    t=value.get('trial',{})
    if (not all(t.get(k) is True for k in ('cpu_trial_complete','cpu_prepare_passed','original_scene_guard_verified','source_guards_verified'))
            or t.get('installation_files_verified')!=172 or t.get('frozen_source_files')!=75
            or any(t.get(k) is not False for k in ('gpu_used','render_started','database_accessed','production_code_replaced'))):
        raise ValueError('Real frozen CPU preparation incomplete')

def remote_cpu_content(value):return {k:v for k,v in value.items() if k!='remote_receipt'}

def configuration():
    cfg=trial.configuration()
    raw=CPU.read_bytes()
    if sha(raw)!=CPU_SHA:raise ValueError('Successful CPU receipt changed')
    cpu=json.loads(raw);verify_cpu(cpu,cfg)
    request=json.loads((CPU.parent/'request.json').read_text(encoding='utf-8'))
    if any(request.get(k)!=v for k,v in cfg.items()) or request['trace_id']!=cpu['trace_id']:
        raise ValueError('CPU request binding differs')
    expected='/home/zhaojy/burnroom-prod/v15-launch-fix-trial-'+request['request_id']+'/cpu-trial-receipt.json'
    if cpu.get('remote_receipt')!=expected:raise ValueError('Remote CPU receipt path differs')
    paths=cfg['runtime']['compose_files'].split(',')
    if len(paths)!=8 or not paths[-1].endswith('/close.yml') or set(paths)!=set(cfg['compose_sha256']):
        raise ValueError('Actual closed eight-Compose runtime required')
    before=review.configuration()['installation'];content=remote_cpu_content(cpu)
    return {'scope':'app_server_patch_only_and_guarded_rollback','manifest':{
        'runtime':cfg['runtime'],'compose_sha256':cfg['compose_sha256'],'evidence_hashes':cfg['files'],
        'source_sha256':cfg['installation'],'old_source_sha256':before,'image':cpu['candidate_image'],'image_id':IMAGE_ID,
        'base_image_id':cfg['runtime']['image_id'],'base_image_tag':cfg['backup']['rollback_image'],
        'backup_directory':cfg['backup']['backup_directory'],'backup_receipt':cfg['backup']},
        'python':'/usr/bin/python3','activity_probe':cfg['activity_probe'],
        'override':review.override(cpu['candidate_image'],False),
        'cpu_receipt_sha256':CPU_SHA,'backup_receipt_sha256':trial.BACKUP_SHA,
        'remote_backup_receipt_sha256':cfg['remote_backup_receipt_sha256'],
        'remote_cpu_receipt':expected,'remote_cpu_content':content,
        'remote_cpu_receipt_sha256':sha(json.dumps(content,indent=2).encode())}

def descriptor(cfg):
    return {'scope':cfg['scope'],'configuration_sha256':sha(json.dumps(cfg,sort_keys=True).encode()),
        'executor_sha256':sha(Path(__file__).read_bytes()),'payload_sha256':sha(HOST.encode()),
        'cpu_receipt_sha256':CPU_SHA,'backup_receipt_sha256':trial.BACKUP_SHA,'candidate_image_id':IMAGE_ID,
        'gpu_authorized':False,'database_restore_authorized':False,'rollback_scope':'application_only_if_guarded'}

def successful_receipt(value,cfg):
    return (all(value.get(k) is True for k in ('deployed','deployment_approved','production_endpoint_verified','inputs_unchanged'))
        and all(value.get(k) is False for k in ('rollback_performed','render_enabled','gpu_used','database_modified','gpu_tasks_authorized','public_deployment_authorized'))
        and value.get('image')==cfg['manifest']['image'] and value.get('image_id')==IMAGE_ID
        and value.get('source_sha256')==cfg['manifest']['source_sha256']
        and value.get('cpu_receipt_sha256')==CPU_SHA and value.get('backup_receipt_sha256')==trial.BACKUP_SHA)

def execute(cfg,plan):
    out=BASE/('execution-fix-deployment-'+uuid.uuid4().hex);out.mkdir(parents=True,exist_ok=False)
    with (plan.parent/'execution-requested.json').open('x',encoding='utf-8') as stream:
        json.dump({'output':str(out),'plan_sha256':sha(plan.read_bytes())},stream,indent=2)
    cfg={**cfg,'request_id':uuid.uuid4().hex,'trace_id':current_context().get('trace_id')}
    (out/'request.json').write_text(json.dumps(cfg,indent=2),encoding='utf-8')
    with stage('room.v15.execution_deploy','approved_application_update'):
        try:
            reply=subprocess.run(['ssh','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-p','7777',
                'zhaojy@172.25.76.201','python3 -B -c '+shlex.quote(HOST)],input=json.dumps(cfg),
                text=True,encoding='utf-8',stdout=subprocess.PIPE,timeout=900)
            result=json.loads(reply.stdout)
        except (OSError,ValueError,subprocess.TimeoutExpired) as exc:
            (out/'outcome-unknown.json').write_text(json.dumps({'exception_type':type(exc).__name__,'retry':False}),encoding='utf-8')
            raise RuntimeError('Application update outcome unknown; inspect '+str(out)+'; no retry') from None
        path=out/'deployment-receipt.json';path.write_text(json.dumps(result,indent=2),encoding='utf-8')
        expected_compose=cfg['manifest']['runtime']['compose_files']+',/home/zhaojy/burnroom-prod/v15-patch-update-'+cfg['request_id']+'/app-image.override.review.yml'
        if (reply.returncode or result.get('trace_id')!=cfg['trace_id'] or not successful_receipt(result,cfg)
                or result.get('compose_files')!=expected_compose):
            safe={k:result[k] for k in ('failed_stage','exception_type','rollback_performed','rollback_verified','rollback_requires_review') if k in result}
            raise RuntimeError('Application update stopped '+json.dumps(safe)+'; inspect '+str(path)+'; no retry')
    return {'report':str(path),'receipt_sha256':sha(path.read_bytes()),**result}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-approved-app-update',action='store_true');parser.add_argument('--submissions-paused',action='store_true')
    parser.add_argument('--plan',type=Path);parser.add_argument('--plan-sha');args=parser.parse_args(argv)
    if args.execute_approved_app_update and not(args.submissions_paused and args.plan and args.plan_sha):
        parser.error('Approved plan and paused submissions required; no SSH started')
    with bind_context(trace_id='v15-execution-deploy-'+uuid.uuid4().hex,sink=JsonlSink(ROOT/'data/logs/v15-execution-deploy')):
        with stage('room.v15.execution_deploy','validate_or_prepare'):
            cfg=configuration();desc=descriptor(cfg)
            if args.execute_approved_app_update:
                plan=args.plan.resolve()
                if not plan.is_relative_to(BASE.resolve()) or sha(plan.read_bytes())!=args.plan_sha or json.loads(plan.read_text(encoding='utf-8'))!=desc:
                    raise ValueError('Approved app update plan changed; no SSH started')
            else:
                folder=BASE/('execution-fix-deploy-review-'+uuid.uuid4().hex);folder.mkdir(parents=True,exist_ok=False)
                plan=folder/'plan.json';plan.write_text(json.dumps(desc,indent=2),encoding='utf-8')
                (folder/'app-image.override.review.yml').write_text(cfg['override'],encoding='utf-8')
        result=(execute(cfg,plan) if args.execute_approved_app_update else {'mode':'review_only','plan':str(plan),
            'plan_sha256':sha(plan.read_bytes()),'candidate_image_id':IMAGE_ID,'backup_bound':True,'cpu_trial_bound':True,
            'deployed':False,'gpu_used':False})
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True);return result

if __name__=='__main__':main()
