"""Review one output-adapter candidate build and frozen-planner CPU trial.

Default is local preparation only. No production switch or GPU task action.
"""
import argparse,base64,json,shlex,subprocess,uuid
from pathlib import Path
from render_engine.jobs.operation_logging import bind_context,current_context,JsonlSink,stage
from tools.integration import room8_v15_execution_backup as backup,room8_v15_execution_review as review
from tools.integration.v15_patch_trial_payload import HOST as ORIGINAL_HOST

ROOT=Path(__file__).resolve().parents[2];BASE=ROOT/'release/out/v15-release-review'
BACKUP=BASE/'execution-fix-backup-2b88f11f0f074c478a0de5f0386d9a6f/backup-receipt.json'
BACKUP_SHA='8b4fdfa41da48457f2d3161ced5519d3534bc2d962e3373d1889a8299bbcc161'
sha=review.sha

def host_source():
    # Explicit substitutions of the previously exercised maintenance protocol.
    # Its original lock, backup, image, timeout and production guards remain.
    source=ORIGINAL_HOST
    if source.count('backend/services/room_v15_service.py')!=5:raise ValueError('Original host structure changed')
    source=source.replace('backend/services/room_v15_service.py',review.MODULE)
    replacements={
      "require(manifest['expected_base_runtime']==cfg['runtime'] and manifest['compose_sha256']==cfg['compose_sha256'])":
      "require(manifest['base_image_id']==cfg['runtime']['image_id'] and manifest['scope']=='one_runtime_adapter_closed_gates')",
      "manifest['expected_installation_sha256']":"manifest['installation']",
      "require(hashlib.sha256(payload['Dockerfile.review']).hexdigest()==manifest['dockerfile_sha256'])":
      "require(manifest['deployment_approved'] is False and manifest['render_authorized'] is False and manifest['frozen_visual_sources_changed'] is False)",
      "('cpu_trial_complete','nested_scene_guard_verified','real_package_validate_passed')":
      "('cpu_trial_complete','cpu_prepare_passed','original_scene_guard_verified','source_guards_verified')",
      "require(result.get('installation_files_verified')==len(cfg['installation']) and result.get('protected_inputs')==len(cfg['files']) and result.get('frozen_source_files')==75 and result.get('schedule_frames')==432)":
      "require(result.get('installation_files_verified')==len(cfg['installation']) and result.get('frozen_source_files')==75)"}
    for before,after in replacements.items():
        if source.count(before)!=1:raise ValueError('Original CPU guard changed')
        source=source.replace(before,after)
    compile(source,'output-adapter-cpu-host','exec');return source

HOST=host_source()

def configuration():
    request,_=backup.configuration()
    raw=BACKUP.read_bytes()
    if sha(raw)!=BACKUP_SHA:raise ValueError('New backup receipt changed')
    value=json.loads(raw);backup.validate_receipt(value,{**request,'trace_id':value['trace_id']})
    saved=json.loads((BACKUP.parent/'request.json').read_text(encoding='utf-8'))
    if any(saved.get(k)!=v for k,v in request.items() if k!='trace_id') or saved['trace_id']!=value['trace_id']:
        raise ValueError('Backup request differs from approved materials')
    candidate=backup.BUNDLE/'candidate.tar.gz';raw_candidate=candidate.read_bytes()
    bound=json.loads((backup.BUNDLE/'closed-bound-review.json').read_text(encoding='utf-8'))
    if sha(raw_candidate)!=bound['candidate_sha256']:raise ValueError('Candidate archive changed')
    before=review.configuration();manifest,expected=review.candidate(before,(ROOT/review.MODULE).read_bytes().replace(b'\r\n',b'\n'))
    if raw_candidate!=expected:raise ValueError('Local candidate source differs')
    params={'installation':manifest['installation'],'files':request['files'],
        'private_root':review.PRIVATE_ROOT,'trace_id':value['trace_id']}
    return {'scope':'candidate_build_cpu_trial_only','runtime':request['expected_runtime'],
        'compose_sha256':request['compose_sha256'],'files':request['files'],'activity_probe':request['activity_probe'],
        'data_mount':'/data/zhaojy/burnroom-data/app-data','installation':manifest['installation'],
        'image':manifest['image'],'candidate':base64.b64encode(raw_candidate).decode(),
        'candidate_sha256':sha(raw_candidate),'backup':value,'backup_receipt_sha256':BACKUP_SHA,
        'remote_backup_receipt_sha256':sha(json.dumps(value,indent=2).encode()),
        'cpu_command':review.cpu_command(manifest['image'],params)}

def descriptor(cfg):
    return {'scope':'candidate_build_cpu_trial_only','configuration_sha256':sha(json.dumps(cfg,sort_keys=True).encode()),
        'executor_sha256':sha(Path(__file__).read_bytes()),'host_sha256':sha(HOST.encode()),
        'backup_receipt_sha256':BACKUP_SHA,'remote_backup_receipt_sha256':cfg['remote_backup_receipt_sha256'],
        'candidate_sha256':cfg['candidate_sha256'],'candidate_image':cfg['image'],
        'cpu_budget':{'cpus':2,'memory_gib':4,'tmpfs_mib':512,'timeout_seconds':180},
        'build_timeout_seconds':300,'production_switch_authorized':False,'gpu_authorized':False}

def execute(cfg,plan):
    out=BASE/('execution-fix-cpu-execution-'+uuid.uuid4().hex);out.mkdir(parents=True,exist_ok=False)
    with (plan.parent/'execution-requested.json').open('x',encoding='utf-8') as stream:
        json.dump({'output':str(out),'plan_sha256':sha(plan.read_bytes())},stream)
    cfg={**cfg,'request_id':uuid.uuid4().hex,'trace_id':current_context().get('trace_id')}
    (out/'request.json').write_text(json.dumps(cfg,indent=2),encoding='utf-8')
    with stage('room.v15.execution_trial','approved_cpu_trial_ssh'):
        try:
            reply=subprocess.run(['ssh','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-p','7777',
                'zhaojy@172.25.76.201','python3 -B -c '+shlex.quote(HOST)],input=json.dumps(cfg),text=True,
                encoding='utf-8',stdout=subprocess.PIPE,timeout=900)
            result=json.loads(reply.stdout)
        except (ValueError,OSError,subprocess.TimeoutExpired) as exc:
            (out/'outcome-unknown.json').write_text(json.dumps({'exception_type':type(exc).__name__,'retry':False}),encoding='utf-8')
            raise RuntimeError('CPU trial outcome unknown; no retry') from None
        path=out/'cpu-trial-receipt.json';path.write_text(json.dumps(result,indent=2),encoding='utf-8')
        if (reply.returncode or not all(result.get(k) is True for k in ('cpu_trial_complete','runtime_unchanged','inputs_unchanged'))
                or any(result.get(k) is not False for k in ('gpu_used','deployed','production_rebuilt','database_modified','render_started'))
                or result.get('backup_receipt_sha256')!=BACKUP_SHA or result.get('candidate_sha256')!=cfg['candidate_sha256']
                or result.get('remote_backup_receipt_sha256')!=cfg['remote_backup_receipt_sha256']
                or result.get('trace_id')!=cfg['trace_id'] or result.get('candidate_image')!=cfg['image']
                or not str(result.get('candidate_image_id','')).startswith('sha256:')):
            raise RuntimeError('CPU trial failed; inspect '+str(path)+'; no retry')
    return {'report':str(path),'receipt_sha256':sha(path.read_bytes()),**result}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-approved-cpu-trial',action='store_true');parser.add_argument('--submissions-paused',action='store_true')
    parser.add_argument('--plan',type=Path);parser.add_argument('--plan-sha');args=parser.parse_args(argv)
    if args.execute_approved_cpu_trial and not(args.submissions_paused and args.plan and args.plan_sha):
        parser.error('Approved plan and paused submissions required; no SSH started')
    with bind_context(trace_id='v15-execution-cpu-'+uuid.uuid4().hex,sink=JsonlSink(ROOT/'data/logs/v15-execution-trial')):
        with stage('room.v15.execution_trial','validate_or_prepare'):
            cfg=configuration();desc=descriptor(cfg)
            if args.execute_approved_cpu_trial:
                plan=args.plan.resolve()
                if not plan.is_relative_to(BASE.resolve()) or sha(plan.read_bytes())!=args.plan_sha or json.loads(plan.read_text(encoding='utf-8'))!=desc:
                    raise ValueError('CPU trial plan changed; no SSH started')
            else:
                out=BASE/('execution-fix-cpu-review-'+uuid.uuid4().hex);out.mkdir(parents=True,exist_ok=False)
                plan=out/'plan.json';plan.write_text(json.dumps(desc,indent=2),encoding='utf-8')
        result=(execute(cfg,plan) if args.execute_approved_cpu_trial else {'mode':'review_only','plan':str(plan),
            'plan_sha256':sha(plan.read_bytes()),'backup_bound':True,'cpu_trial_executed':False,'deployed':False,'gpu_used':False})
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True);return result

if __name__=='__main__':main()
