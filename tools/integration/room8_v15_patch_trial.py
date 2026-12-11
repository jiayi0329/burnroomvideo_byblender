"""Review/execute one approved candidate CPU build/trial; no production switch."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import uuid

from render_engine.jobs.operation_logging import bind_context, current_context, JsonlSink, stage
from tools.integration import room8_v15_patch_backup as backup
from tools.integration import room8_v15_patch_materials as materials
from tools.integration.v15_patch_trial_payload import HOST

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'release/out/v15-release-review'
BACKUP=BASE/'launch-fix-backup-32c38198800f47b1af9870d666b7fef1/backup-receipt.json'
BACKUP_SHA='f3514fce341c1c04988f26aa98661d1e8ee09526cd106158f298f8ced67af2a8'

def sha(raw):return hashlib.sha256(raw).hexdigest()

def remote_receipt_digest(receipt):
    # The pinned backup host writes json.dumps(result, indent=2) on Linux.
    # Windows' local write_text copy has CRLF and retains its OWN pinned SHA.
    # Bind the two byte representations separately; do not normalize remote
    # reads or accept either digest interchangeably.
    return sha(json.dumps(receipt,indent=2).encode('utf-8'))

def configuration():
    approved,_=backup.configuration()  # Validate all original material hashes.
    raw=BACKUP.read_bytes()
    if sha(raw)!=BACKUP_SHA:raise ValueError('New backup receipt changed')
    receipt=json.loads(raw);backup.validate_receipt(receipt)
    request=json.loads((BACKUP.parent/'request.json').read_text(encoding='utf-8'))
    if (request['expected_runtime']!=approved['expected_runtime'] or request['compose_sha256']!=approved['compose_sha256']
            or request['files']!=approved['files'] or request['trace_id']!=receipt['trace_id']):
        raise ValueError('Backup does not bind current materials')
    if any(receipt['sha256'][f'compose-{i}.yml']!=approved['compose_sha256'][name]
            for i,name in enumerate(approved['expected_runtime']['compose_files'].split(','),1)):
        raise ValueError('New six-Compose backup changed')
    closed,old,manifest,_=materials.configuration()
    command=json.loads((backup.BUNDLE/'cpu-trial-command.review.json').read_text(encoding='utf-8'))
    args=command['arguments'];params=json.loads(base64.b64decode(args[-1]))
    expected={'installation':manifest['expected_installation_sha256'],'files':approved['files'],
        'private_root':materials.PRIVATE_ROOT,'trace_id':approved['trace_id']}
    if params!=expected or command['timeout_seconds']!=180 or args!=materials.cpu_commands(
            manifest['image'],'/data/zhaojy/burnroom-data/app-data',expected):
        raise ValueError('Reviewed isolated CPU command differs')
    return {'scope':'candidate_build_cpu_trial_only','runtime':closed['actual_runtime'],
        'compose_sha256':closed['compose_sha256'],'files':approved['files'],'activity_probe':approved['activity_probe'],
        'data_mount':'/data/zhaojy/burnroom-data/app-data','installation':manifest['expected_installation_sha256'],
        'image':manifest['image'],'candidate':base64.b64encode(materials.CANDIDATE.read_bytes()).decode(),
        'candidate_sha256':materials.CANDIDATE_SHA,'backup':receipt,'backup_receipt_sha256':BACKUP_SHA,
        'remote_backup_receipt_sha256':remote_receipt_digest(receipt),
        'cpu_command':args}

def descriptor(cfg):
    return {'scope':'candidate_build_cpu_trial_only','configuration_sha256':sha(json.dumps(cfg,sort_keys=True).encode()),
        'executor_sha256':sha(Path(__file__).read_bytes()),'host_sha256':sha(HOST.encode()),
        'backup_receipt_sha256':BACKUP_SHA,'candidate_sha256':cfg['candidate_sha256'],
        'production_switch_authorized':False,'gpu_authorized':False}

def execute(cfg,plan):
    out=BASE/('launch-fix-cpu-execution-'+uuid.uuid4().hex);out.mkdir(parents=True,exist_ok=False)
    with (plan.parent/'execution-requested.json').open('x',encoding='utf-8') as stream:
        json.dump({'output':str(out),'approved_plan_sha256':sha(plan.read_bytes())},stream,indent=2)
    cfg={**cfg,'request_id':uuid.uuid4().hex,'trace_id':current_context().get('trace_id') or 'v15-cpu-'+uuid.uuid4().hex}
    (out/'request.json').write_text(json.dumps(cfg,indent=2),encoding='utf-8')
    with stage('room.v15.patch_trial','approved_cpu_trial_ssh'):
        try:
            reply=subprocess.run(['ssh','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-p','7777',
                'zhaojy@172.25.76.201','python3 -B -c '+shlex.quote(HOST)],input=json.dumps(cfg),
                text=True,encoding='utf-8',stdout=subprocess.PIPE,timeout=900)
            result=json.loads(reply.stdout)
        except (subprocess.TimeoutExpired,OSError,ValueError) as exc:
            (out/'outcome-unknown.json').write_text(json.dumps({'outcome':'unknown','exception_type':type(exc).__name__,'retry':False}),encoding='utf-8')
            raise RuntimeError('CPU trial outcome unknown; inspect '+str(out)+'; no retry') from None
        path=out/'cpu-trial-receipt.json';path.write_text(json.dumps(result,indent=2),encoding='utf-8')
        if (reply.returncode or result.get('cpu_trial_complete') is not True or result.get('runtime_unchanged') is not True
                or result.get('inputs_unchanged') is not True or result.get('trace_id')!=cfg['trace_id']
                or result.get('backup_receipt_sha256')!=BACKUP_SHA or result.get('candidate_sha256')!=cfg['candidate_sha256']
                or result.get('remote_backup_receipt_sha256')!=cfg['remote_backup_receipt_sha256']
                or result.get('candidate_image')!=cfg['image'] or not str(result.get('candidate_image_id','')).startswith('sha256:')
                or any(result.get(k) is not False for k in ('gpu_used','deployed','production_rebuilt','database_modified','render_started'))):
            safe={k:result[k] for k in ('failed_stage','exception_type','command_exit_code','cpu_trial_complete') if k in result}
            raise RuntimeError('CPU trial failed: '+json.dumps(safe)+'; inspect '+str(path)+'; no retry')
    return {'report':str(path),'receipt_sha256':sha(path.read_bytes()),**result}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-approved-cpu-trial',action='store_true')
    parser.add_argument('--submissions-paused',action='store_true')
    parser.add_argument('--plan',type=Path);parser.add_argument('--plan-sha')
    args=parser.parse_args(argv)
    if args.execute_approved_cpu_trial and not(args.submissions_paused and args.plan and args.plan_sha):
        parser.error('Explicit approved plan and paused submissions required; no SSH started')
    with bind_context(trace_id='v15-cpu-review-'+uuid.uuid4().hex,sink=JsonlSink(ROOT/'data/logs/v15-patch-trial')):
        with stage('room.v15.patch_trial','validate_or_prepare'):
            cfg=configuration();desc=descriptor(cfg)
            if args.execute_approved_cpu_trial:
                plan=args.plan.resolve()
                if not plan.is_relative_to(BASE.resolve()) or sha(plan.read_bytes())!=args.plan_sha or json.loads(plan.read_text(encoding='utf-8'))!=desc:
                    raise ValueError('CPU trial plan changed; no SSH started')
            else:
                folder=BASE/('launch-fix-cpu-review-'+uuid.uuid4().hex);folder.mkdir(parents=True,exist_ok=False)
                plan=folder/'plan.json';plan.write_text(json.dumps(desc,indent=2),encoding='utf-8')
        if args.execute_approved_cpu_trial:result=execute(cfg,plan)
        else:result={'mode':'review_only','plan':str(plan),'plan_sha256':sha(plan.read_bytes()),
            'backup_bound':True,'cpu_trial_executed':False,'deployed':False,'gpu_used':False}
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
    return result

if __name__=='__main__':main()
