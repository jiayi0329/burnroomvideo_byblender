"""Pinned seven-Compose window review for a separately approved independent job.

Never creates an idempotency key or POSTs a task. Default is local plan only.
"""
import argparse,hashlib,json,shlex,subprocess,uuid
from pathlib import Path
from render_engine.jobs.operation_logging import bind_context,current_context,JsonlSink,stage
from tools.integration import room8_v15_pending_review as pending
from tools.integration import room8_v15_patch_deploy as deployed
from tools.integration.room8_v15_window import override
from tools.integration.v15_window_payload import HOST

ROOT=Path(__file__).resolve().parents[2];BASE=ROOT/'release/out/v15-release-review'
MISSING=BASE/'missing-key-result-a1f9f156be9e4b5ea1aca148ccfd5c5f/review.json'
MISSING_SHA='15fdb3b0b38885b3b3d60798c60d4107f4f49bf1a4e821572051a3a2db817bab'

def sha(raw):return hashlib.sha256(raw).hexdigest()

def configuration(mode='enable',receipt=None,receipt_sha=None):
    if mode not in ('enable','close'):raise ValueError('Invalid window mode')
    raw=MISSING.read_bytes()
    if sha(raw)!=MISSING_SHA:raise ValueError('Missing-key audit evidence changed')
    decision=json.loads(raw)
    if (decision.get('old_key_available') is not False or decision.get('old_key_binding_proven') is not False
            or decision.get('old_key_replay_allowed') is not False or decision.get('new_key_generated') is not False
            or decision.get('task_submitted') is not False or decision.get('gpu_authorized') is not False):
        raise ValueError('Independent task requires explicit missing-key review')
    current=pending.configuration();previous=deployed.configuration()
    runtime=current['runtime'];paths=runtime['compose_files'].split(',');hashes=current['compose_sha256']
    if len(paths)!=7 or runtime['image_id']!=deployed.IMAGE_ID or set(paths)!=set(hashes):
        raise ValueError('Current patched seven-Compose runtime required')
    if mode=='close':
        if not receipt or not receipt_sha:raise ValueError('Actual enable receipt and SHA required')
        path=Path(receipt).resolve()
        if not path.is_relative_to(BASE.resolve()) or sha(path.read_bytes())!=receipt_sha:raise ValueError('Window receipt differs')
        value=json.loads(path.read_text(encoding='utf-8'))
        if (value.get('mode')!='enable' or value.get('window_configured') is not True
                or value.get('render_enabled') is not True or value.get('gpu_task_submitted') is not False
                or value.get('database_modified') is not False or value.get('base_compose_files')!=paths
                or value.get('base_compose_sha256')!=hashes):raise ValueError('Enabled window proof differs')
        actual=value['actual_runtime'];actual_paths=actual['compose_files'].split(',')
        if any(actual.get(k)!=v for k,v in runtime.items() if k!='compose_files') or len(actual_paths)!=8 or actual_paths[:-1]!=paths:
            raise ValueError('Unexpected window runtime')
        extra=actual_paths[-1]
        if not extra.startswith('/home/zhaojy/burnroom-prod/v15-window-') or not extra.endswith('/enable.yml'):
            raise ValueError('Unexpected active override')
        expected={**hashes,extra:sha(override(runtime['image'],True).encode())}
        if value.get('compose_sha256')!=expected:raise ValueError('Active override bytes differ')
        runtime=actual;hashes=expected
    source={k:decision['next_task_draft'][k] for k in ('scene_code','room_id','asset_version','layout_version_id')}
    return {'approval':'approved_environment_window_only','mode':mode,'runtime':runtime,
        'base_compose_files':paths,'compose_sha256':hashes,'files':current['files'],
        'source_sha256':previous['manifest']['source_sha256'],'source':source,'activity_probe':current['activity_probe'],
        'overrides':{'enable.yml':override(runtime['image'],True),'close.yml':override(runtime['image'],False)}}

def descriptor(cfg):
    local_files=['frontend/local/submission-reservation.ts','frontend/local/readonly-proxy.ts',
        'frontend/src/features/jobs/TestSubmissionPanel.tsx','frontend/src/features/jobs/submission.ts']
    return {'scope':'environment_window_only_independent_task_requires_separate_gpu_approval',
        'mode':cfg['mode'],'configuration_sha256':sha(json.dumps(cfg,sort_keys=True).encode()),
        'executor_sha256':sha(Path(__file__).read_bytes()),'payload_sha256':sha(HOST.encode()),
        'missing_key_audit_sha256':MISSING_SHA,
        'local_submission_source_sha256':{name:sha((ROOT/name).read_bytes()) for name in local_files},
        'key_generated':False,'job_submitted':False}

def execute(cfg,plan):
    out=BASE/('new-task-window-execution-'+uuid.uuid4().hex);out.mkdir(parents=True,exist_ok=False)
    with (plan.parent/'execution-requested.json').open('x',encoding='utf-8') as stream:
        json.dump({'output':str(out),'approved_plan_sha256':sha(plan.read_bytes())},stream,indent=2)
    cfg={**cfg,'request_id':uuid.uuid4().hex,'trace_id':current_context().get('trace_id') or 'v15-new-window-'+uuid.uuid4().hex}
    (out/'request.json').write_text(json.dumps(cfg,indent=2),encoding='utf-8')
    with stage('room.v15.new_window','approved_window_environment'):
        try:
            reply=subprocess.run(['ssh','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-p','7777',
                'zhaojy@172.25.76.201','python3 -B -c '+shlex.quote(HOST)],input=json.dumps(cfg),
                text=True,encoding='utf-8',stdout=subprocess.PIPE,timeout=600)
            result=json.loads(reply.stdout)
        except (ValueError,OSError,subprocess.TimeoutExpired) as exc:
            (out/'outcome-unknown.json').write_text(json.dumps({'outcome':'unknown','exception_type':type(exc).__name__,'retry':False}),encoding='utf-8')
            raise RuntimeError('Window result unknown; inspect '+str(out)+'; no retry') from None
        path=out/'window-receipt.json';path.write_text(json.dumps(result,indent=2),encoding='utf-8')
        valid=(result.get('window_configured') is True and result.get('mode')==cfg['mode']
            and result.get('trace_id')==cfg['trace_id'] and result.get('gpu_task_submitted') is False
            and result.get('database_modified') is False and result.get('render_enabled') is (cfg['mode']=='enable')
            and result.get('rollback_to_closed') is False and result.get('base_compose_files')==cfg['base_compose_files'])
        expected_paths=cfg['base_compose_files']+['/home/zhaojy/burnroom-prod/v15-window-'+cfg['request_id']+'/'+cfg['mode']+'.yml']
        expected_hashes={p:cfg['compose_sha256'][p] for p in cfg['base_compose_files']}
        expected_hashes[expected_paths[-1]]=sha(cfg['overrides'][cfg['mode']+'.yml'].encode())
        actual=result.get('actual_runtime',{})
        valid=valid and all(actual.get(k)==v for k,v in cfg['runtime'].items() if k!='compose_files')
        valid=valid and actual.get('compose_files')==','.join(expected_paths) and result.get('compose_sha256')==expected_hashes
        valid=valid and result.get('base_compose_sha256')=={p:cfg['compose_sha256'][p] for p in cfg['base_compose_files']}
        if reply.returncode or not valid:
            raise RuntimeError('Window stopped; inspect '+str(path)+'; no retry')
    return {'report':str(path),'receipt_sha256':sha(path.read_bytes()),**result}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--mode',choices=('enable','close'),default='enable')
    parser.add_argument('--window-receipt',type=Path);parser.add_argument('--receipt-sha')
    parser.add_argument('--execute-approved-window',action='store_true');parser.add_argument('--submissions-paused',action='store_true')
    parser.add_argument('--plan',type=Path);parser.add_argument('--plan-sha');args=parser.parse_args(argv)
    if args.execute_approved_window and not(args.submissions_paused and args.plan and args.plan_sha):
        parser.error('Approved plan and paused submissions required; no SSH started')
    with bind_context(trace_id='v15-new-window-'+uuid.uuid4().hex,sink=JsonlSink(ROOT/'data/logs/v15-new-window')):
        with stage('room.v15.new_window','prepare_or_validate'):
            cfg=configuration(args.mode,args.window_receipt,args.receipt_sha);desc=descriptor(cfg)
            if args.execute_approved_window:
                plan=args.plan.resolve()
                if not plan.is_relative_to(BASE.resolve()) or sha(plan.read_bytes())!=args.plan_sha or json.loads(plan.read_text(encoding='utf-8'))!=desc:
                    raise ValueError('Approved new-task window plan changed')
            else:
                out=BASE/('new-task-window-review-'+uuid.uuid4().hex);out.mkdir(parents=True,exist_ok=False)
                plan=out/'plan.json';plan.write_text(json.dumps(desc,indent=2),encoding='utf-8')
        if args.execute_approved_window:result=execute(cfg,plan)
        else:result={'mode':'review_only','plan':str(plan),'plan_sha256':sha(plan.read_bytes()),'gpu_task_submitted':False,'key_generated':False}
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True);return result

if __name__=='__main__':main()
