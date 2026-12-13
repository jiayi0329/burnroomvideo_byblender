"""One explicitly approved eight-Compose backup; no build, switch or render."""
import argparse,base64,json,re,shlex,subprocess,uuid
from pathlib import Path
from render_engine.jobs.operation_logging import bind_context,current_context,JsonlSink,stage
from tools.integration import room8_v15_execution_review as review
from tools.integration.room8_v15_patch_backup import validate_receipt as validate_original_receipt
from tools.integration.room8_v15_patch_materials import BACKUP_PREFIX,FAILED_JOBS
from tools.integration.v15_backup_payload import HOST as BACKUP_HOST
from tools.integration.room8_v15_backup import HELPER_SHA

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'release/out/v15-release-review'
BUNDLE=BASE/'execution-fix-review-cf54e68c90604d21baa7277e150c415a'
REVIEW_SHA='5d7f0fc5c9950ac007d2a633860bec8417c7c27cf24e068994801b2aa51b8114'
sha=review.sha

def configuration():
    raw=(BUNDLE/'closed-bound-review.json').read_bytes()
    if sha(raw)!=REVIEW_SHA:raise ValueError('Approved backup review changed')
    bound=json.loads(raw)
    if (bound.get('scope')!='closed_window_bound_backup_review_only' or bound.get('protected_files_minimum')!=29
            or any(bound.get(k) is not False for k in ('backup_executed','cpu_trial_executed','deployed','gpu_used'))):
        raise ValueError('Backup approval scope differs')
    if sha(Path(review.__file__).read_bytes())!=bound['generator_sha256']:raise ValueError('Review generator changed')
    for name,h in bound['files_sha256'].items():
        path=BUNDLE/name
        if path.resolve()!=path or not path.is_relative_to(BUNDLE) or sha(path.read_bytes())!=h:
            raise ValueError('Reviewed backup material changed')
    initial=BUNDLE/'review.json'
    if sha(initial.read_bytes())!=bound['initial_review_sha256']:raise ValueError('Initial candidate review changed')
    if sha((BUNDLE/'candidate.tar.gz').read_bytes())!=bound['candidate_sha256']:raise ValueError('Candidate package changed')
    cfg=review.configuration();closed=Path(bound['closed_receipt'])
    if not closed.resolve().is_relative_to(BASE.resolve()) or sha(closed.read_bytes())!=bound['closed_receipt_sha256']:
        raise ValueError('Closed window receipt changed')
    runtime,hashes=review.validate_closed(cfg,json.loads(closed.read_text(encoding='utf-8')))
    inspection=BASE/'execution-fix-inspect-9f457f78d9f74bddb935649cabc2446f/runtime.json'
    if sha(inspection.read_bytes())!=bound['inspection_sha256']:raise ValueError('Failed task evidence changed')
    observed=json.loads(inspection.read_text(encoding='utf-8'));files=dict(cfg['files'])
    failed=observed['failed_job_sha256']
    if set(failed)!={'status.json','config_snapshot.json','api_failure.json','v15_engine.log'}:raise ValueError('Incomplete failed evidence')
    for name,h in failed.items():
        if not re.fullmatch('[a-f0-9]{64}',h):raise ValueError('Invalid evidence SHA')
        files['KK-EEz16cmU14/rooms/Room8/render_jobs/'+review.FAILED_JOB+'/'+name]=h
    request=json.loads((BUNDLE/'backup-request.review.json').read_text(encoding='utf-8'))
    if (request['expected_runtime']!=runtime or request['compose_sha256']!=hashes
            or bound['expected_runtime']!=runtime or bound['compose_sha256']!=hashes
            or request['files']!=files or request['failed_jobs']!=list(FAILED_JOBS)
            or request['activity_probe']!=cfg['activity_probe'] or request['python']!='/usr/bin/python3'
            or request['backup_helper_sha256']!=HELPER_SHA
            or sha(base64.b64decode(request['backup_helper']))!=HELPER_SHA):
        raise ValueError('Backup request differs from approved scope')
    host=(BUNDLE/'backup-host.review.py').read_text(encoding='utf-8')
    expected=BACKUP_PREFIX+'\nexec(compile('+repr(BACKUP_HOST)+",'reviewed_backup','exec'),{})\n"
    if host!=expected:raise ValueError('Maintained backup payload changed')
    compile(host,'approved-eight-compose-backup','exec')
    return request,host

def validate_receipt(value,cfg):
    validate_original_receipt(value)
    if value['protected_files']<29 or value.get('trace_id')!=cfg['trace_id']:
        raise ValueError('Backup count or trace differs; no retry')
    for i,name in enumerate(cfg['expected_runtime']['compose_files'].split(','),1):
        if value['sha256'].get(f'compose-{i}.yml')!=cfg['compose_sha256'][name]:
            raise ValueError('Actual eight-Compose backup differs; no retry')

def execute(cfg,host):
    request_id=uuid.uuid4().hex;out=BASE/('execution-fix-backup-'+request_id);out.mkdir(parents=True,exist_ok=False)
    with (BUNDLE/'backup-execution-requested.json').open('x',encoding='utf-8') as stream:
        json.dump({'request_id':request_id,'report_directory':str(out),'review_sha256':REVIEW_SHA,
            'executor_sha256':sha(Path(__file__).read_bytes())},stream,indent=2)
    cfg={**cfg,'trace_id':current_context().get('trace_id') or 'v15-execution-backup-'+request_id}
    (out/'request.json').write_text(json.dumps(cfg,indent=2),encoding='utf-8')
    with stage('room.v15.execution_backup','approved_backup_ssh'):
        try:
            reply=subprocess.run(['ssh','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-p','7777',
                'zhaojy@172.25.76.201','python3 -B -c '+shlex.quote(host)],input=json.dumps(cfg),
                text=True,encoding='utf-8',stdout=subprocess.PIPE,timeout=1800)
            result=json.loads(reply.stdout)
        except (OSError,ValueError,subprocess.TimeoutExpired) as exc:
            (out/'outcome-unknown.json').write_text(json.dumps({'outcome':'unknown','exception_type':type(exc).__name__,'retry':False}),encoding='utf-8')
            raise RuntimeError('Backup outcome unknown; inspect '+str(out)+'; no automatic retry') from None
        path=out/'backup-receipt.json';path.write_text(json.dumps(result,indent=2),encoding='utf-8')
        if reply.returncode:
            safe={k:result[k] for k in ('failed_stage','exception_type','command_exit_code') if k in result}
            raise RuntimeError('Backup stopped '+json.dumps(safe)+'; inspect '+str(path)+'; no retry')
        validate_receipt(result,cfg)
    return {'report':str(path),'receipt_sha256':sha(path.read_bytes()),**result}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-approved-backup',action='store_true');parser.add_argument('--submissions-paused',action='store_true')
    args=parser.parse_args(argv)
    if args.execute_approved_backup and not args.submissions_paused:parser.error('Paused submissions confirmation required; no SSH started')
    with bind_context(trace_id='v15-execution-backup-'+uuid.uuid4().hex,sink=JsonlSink(ROOT/'data/logs/v15-execution-backup')):
        with stage('room.v15.execution_backup','validate_materials'):cfg,host=configuration()
        result=(execute(cfg,host) if args.execute_approved_backup else
            {'mode':'review_only','review_sha256':REVIEW_SHA,'compose_files':len(cfg['compose_sha256']),
             'backup_executed':False,'deployed':False,'gpu_used':False})
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True);return result

if __name__=='__main__':main()
