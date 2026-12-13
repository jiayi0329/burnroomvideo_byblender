"""Nine-Compose V15 browser task review and separately approved window actions.

No task POST, idempotency key generation, browser launch or GPU render here.
"""
import argparse,json,re,shlex,subprocess,uuid,urllib.request
from pathlib import Path
from render_engine.jobs.operation_logging import bind_context,current_context,JsonlSink,stage
from tools.integration import room8_v15_execution_deploy as deployed
from tools.integration.room8_v15_window import override
from tools.integration.v15_window_payload import HOST as ORIGINAL_HOST

ROOT=Path(__file__).resolve().parents[2];BASE=ROOT/'release/out/v15-release-review'
DEPLOY=BASE/'execution-fix-deployment-fbcc170acd0b4c049ef17907b85f2914/deployment-receipt.json'
DEPLOY_SHA='29a296e2cde21c6edca83e74d2d9005cc6f5c40bc69530a2ef522c076c2499a4'
sha=deployed.sha
_BEFORE=" if cfg['mode']=='enable':\n  note('gpu_idle_check')"
if ORIGINAL_HOST.count(_BEFORE)!=1:raise ValueError('Original window protocol changed')
HOST=ORIGINAL_HOST.replace(_BEFORE," if cfg['mode']=='enable':\n  note('output_storage_headroom')\n  require(__import__('shutil').disk_usage('/data/zhaojy/burnroom-data/app-data').free>=12*1024**3)\n  note('gpu_idle_check')")
LOCAL_FILES=['frontend/local/submission-reservation.ts','frontend/local/readonly-proxy.ts',
    'frontend/src/features/jobs/TestSubmissionPanel.tsx','frontend/src/features/jobs/submission.ts']

def base_configuration():
    previous=deployed.configuration()
    if sha(DEPLOY.read_bytes())!=DEPLOY_SHA:raise ValueError('Deployed output-fix receipt changed')
    value=json.loads(DEPLOY.read_text(encoding='utf-8'))
    if not deployed.successful_receipt(value,previous):raise ValueError('Successful closed deployment required')
    request=json.loads((DEPLOY.parent/'request.json').read_text(encoding='utf-8'))
    if any(request.get(k)!=v for k,v in previous.items()) or request['trace_id']!=value['trace_id']:
        raise ValueError('Deployment request differs')
    extra='/home/zhaojy/burnroom-prod/v15-patch-update-'+request['request_id']+'/app-image.override.review.yml'
    runtime={**previous['manifest']['runtime'],'image':value['image'],'image_id':value['image_id'],'compose_files':value['compose_files']}
    paths=runtime['compose_files'].split(',')
    if len(paths)!=9 or paths!=previous['manifest']['runtime']['compose_files'].split(',')+[extra]:
        raise ValueError('Actual closed nine-Compose runtime required')
    return {'runtime':runtime,'compose_sha256':{**previous['manifest']['compose_sha256'],extra:sha(previous['override'].encode())},
        'files':previous['manifest']['evidence_hashes'],'source_sha256':previous['manifest']['source_sha256'],
        'activity_probe':previous['activity_probe']}

def read(path):
    if path not in ('/local-service/status','/api/room-jobs/options','/api/room-jobs/sources') and not re.fullmatch(
            r'/api/room-jobs\?scene_code=[A-Za-z0-9_-]{1,96}&limit=100',path):raise ValueError('Read route rejected')
    with stage('room.v15.browser_task','read_closed_service'):
        request=urllib.request.Request('http://127.0.0.1:5173'+path,headers={'X-Trace-ID':current_context()['trace_id']},method='GET')
        with urllib.request.urlopen(request,timeout=15) as reply:return json.load(reply)

def prepare_task():
    base=base_configuration();local=read('/local-service/status');options=read('/api/room-jobs/options')
    if local.get('read_only') is not True or local.get('v15_submit_enabled') is not False:
        raise ValueError('Keep local submission closed during review')
    profile=options.get('profiles',{}).get('v15',{})
    expected={'baseline_id':'room8-v15-18s-movie03','preset':'story18','camera_mode':'storyboard',
        'duration_seconds':18,'fps':24,'resolution':[1280,720],'frame_count':432,'cut_seconds':5,
        'custom_parameters_enabled':False,'requires_confirmation':True,'requires_idempotency_key':True,'code_available':True}
    if options.get('render_enabled') is not False or profile.get('enabled') is not False or any(profile.get(k)!=v for k,v in expected.items()):
        raise ValueError('Expected closed fixed V15 contract')
    source=next(s for s in read('/api/room-jobs/sources')['sources'] if s['room_id']=='Room8')
    source={k:source[k] for k in ('scene_code','room_id','asset_version','layout_version_id')}
    validate_source(source)
    jobs=read('/api/room-jobs?scene_code='+source['scene_code']+'&limit=100')['jobs']
    if any(j.get('runtime_state') in ('created','preparing','rendering','encoding') for j in jobs):raise ValueError('Active task; stop review')
    reservations=[]
    for path in sorted((ROOT/'data/v15-submission-reservations').glob('*.json')):
        if path.is_symlink() or path.stat().st_size>4096:raise ValueError('Unsafe old reservation')
        value=json.loads(path.read_text(encoding='utf-8'))
        if set(value)!={'review','key_sha256','payload_sha256'} or not all(re.fullmatch('[a-f0-9]{64}',str(v)) for v in value.values()):
            raise ValueError('Old reservation malformed; preserve and review')
        reservations.append({'file':path.name,'sha256':sha(path.read_bytes()),**value})
    out=BASE/('browser-v15-task-review-'+uuid.uuid4().hex);out.mkdir(parents=True,exist_ok=False)
    baseline=json.loads((ROOT/'configs/experiments/room8_v15_baseline.json').read_text(encoding='utf-8'))
    task={'scope':'one_independent_browser_v15_task_after_explicit_approval','deployment_receipt_sha256':DEPLOY_SHA,
        'source':source,'submission_draft':{**source,'style_preset':'v15','preset':'story18','camera_mode':'storyboard',
            'baseline_id':expected['baseline_id'],'confirm_render':False},'fixed_profile':expected,'limits':baseline['limits'],
        'historical_elapsed_seconds':4696.622229332104,'output_storage_headroom_bytes':12*1024**3,
        'browser_profile':str(ROOT/'data/browser-profiles'/out.name),'browser_origin':'http://127.0.0.1:5173',
        'old_reservations_preserved':reservations,'old_key_replay_allowed':False,'old_server_key_binding_verified':False,
        'historical_failed_jobs':[{'job_id':j['job_id'],'error_code':j.get('error_code'),'completed_frames':j.get('completed_frames')}
            for j in jobs if j.get('style_preset')=='v15' and j.get('runtime_state')=='failed'],
        'new_key_generated':False,'post_performed':False,'activation_approved':False,'gpu_authorized':False,
        'submission_protection':'one_key_per_local_review; backend original idempotency and GPU lock; not a global API quota',
        'other_clients_must_pause':True,'trace_id':current_context().get('trace_id')}
    path=out/'task-review.json';path.write_text(json.dumps(task,indent=2),encoding='utf-8')
    return path,sha(path.read_bytes()),task,base

def validate_source(source):
    if (set(source)!={'scene_code','room_id','asset_version','layout_version_id'} or source['room_id']!='Room8'
            or type(source['layout_version_id']) is not int or source['layout_version_id']<1
            or any(not isinstance(source[k],str) or not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,95}',source[k]) for k in ('scene_code','asset_version'))):
        raise ValueError('Registered Room8 identity required')

def configuration(task,mode='enable',receipt=None,receipt_sha=None):
    if mode not in ('enable','close'):raise ValueError('Invalid window mode')
    base=base_configuration();validate_source(task['source'])
    if task.get('deployment_receipt_sha256')!=DEPLOY_SHA or task.get('post_performed') is not False or task.get('new_key_generated') is not False:
        raise ValueError('Task review provenance differs')
    runtime=base['runtime'];paths=runtime['compose_files'].split(',');hashes=base['compose_sha256']
    if mode=='close':
        path=Path(receipt).resolve() if receipt else None
        if path is None or not path.is_relative_to(BASE.resolve()) or sha(path.read_bytes())!=receipt_sha:
            raise ValueError('Actual enable receipt SHA required')
        value=json.loads(path.read_text(encoding='utf-8'));actual=value.get('actual_runtime',{})
        names=actual.get('compose_files','').split(',')
        if (value.get('mode')!='enable' or value.get('window_configured') is not True or value.get('render_enabled') is not True
                or value.get('gpu_task_submitted') is not False or value.get('database_modified') is not False
                or value.get('base_compose_files')!=paths or value.get('base_compose_sha256')!=hashes
                or len(names)!=10 or names[:-1]!=paths or any(actual.get(k)!=v for k,v in runtime.items() if k!='compose_files')
                or not re.fullmatch('/home/zhaojy/burnroom-prod/v15-window-[a-f0-9]{32}/enable.yml',names[-1])):
            raise ValueError('Actual ten-Compose enable proof differs')
        expected={**hashes,names[-1]:sha(override(runtime['image'],True).encode())}
        if value.get('compose_sha256')!=expected:raise ValueError('Enabled override changed')
        runtime=actual;hashes=expected
    return {**base,'approval':'approved_environment_window_only','mode':mode,'runtime':runtime,'compose_sha256':hashes,
        'base_compose_files':paths,'source':task['source'],
        'overrides':{'enable.yml':override(runtime['image'],True),'close.yml':override(runtime['image'],False)}}

def descriptor(cfg,task_sha):
    return {'scope':'environment_window_only; GPU task requires explicit separate scope approval',
        'mode':cfg['mode'],'task_review_sha256':task_sha,'configuration_sha256':sha(json.dumps(cfg,sort_keys=True).encode()),
        'executor_sha256':sha(Path(__file__).read_bytes()),'host_sha256':sha(HOST.encode()),
        'local_submission_source_sha256':{n:sha((ROOT/n).read_bytes()) for n in LOCAL_FILES},
        'new_key_generated':False,'task_submitted':False}

def execute(cfg,plan):
    out=BASE/('browser-v15-window-execution-'+uuid.uuid4().hex);out.mkdir(parents=True,exist_ok=False)
    with (plan.parent/('execution-requested-'+cfg['mode']+'.json')).open('x',encoding='utf-8') as stream:
        json.dump({'output':str(out),'plan_sha256':sha(plan.read_bytes())},stream)
    cfg={**cfg,'request_id':uuid.uuid4().hex,'trace_id':current_context().get('trace_id')}
    (out/'request.json').write_text(json.dumps(cfg,indent=2),encoding='utf-8')
    with stage('room.v15.browser_task','approved_environment_window'):
        try:
            reply=subprocess.run(['ssh','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-p','7777','zhaojy@172.25.76.201',
                'python3 -B -c '+shlex.quote(HOST)],input=json.dumps(cfg),text=True,encoding='utf-8',stdout=subprocess.PIPE,timeout=600)
            result=json.loads(reply.stdout)
        except (ValueError,OSError,subprocess.TimeoutExpired) as exc:
            (out/'outcome-unknown.json').write_text(json.dumps({'exception_type':type(exc).__name__,'retry':False}),encoding='utf-8')
            raise RuntimeError('Window outcome unknown; no retry') from None
        path=out/'window-receipt.json';path.write_text(json.dumps(result,indent=2),encoding='utf-8')
        expected_paths=cfg['base_compose_files']+['/home/zhaojy/burnroom-prod/v15-window-'+cfg['request_id']+'/'+cfg['mode']+'.yml']
        expected_hashes={p:cfg['compose_sha256'][p] for p in cfg['base_compose_files']}
        expected_hashes[expected_paths[-1]]=sha(cfg['overrides'][cfg['mode']+'.yml'].encode())
        actual=result.get('actual_runtime',{})
        if (reply.returncode or result.get('window_configured') is not True or result.get('mode')!=cfg['mode']
                or result.get('render_enabled') is not (cfg['mode']=='enable') or result.get('trace_id')!=cfg['trace_id']
                or any(result.get(k) is not False for k in ('gpu_task_submitted','database_modified','rollback_to_closed'))
                or result.get('base_compose_files')!=cfg['base_compose_files'] or result.get('compose_sha256')!=expected_hashes
                or result.get('base_compose_sha256')!={p:cfg['compose_sha256'][p] for p in cfg['base_compose_files']}
                or any(actual.get(k)!=v for k,v in cfg['runtime'].items() if k!='compose_files')
                or actual.get('compose_files')!=','.join(expected_paths)):
            raise RuntimeError('Window stopped; inspect '+str(path)+'; no retry')
    return {'report':str(path),'receipt_sha256':sha(path.read_bytes()),**result}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode',choices=('enable','close'),default='enable')
    parser.add_argument('--review',type=Path);parser.add_argument('--review-sha')
    parser.add_argument('--window-receipt',type=Path);parser.add_argument('--receipt-sha')
    parser.add_argument('--execute-approved-window',action='store_true');parser.add_argument('--submissions-paused',action='store_true')
    parser.add_argument('--plan',type=Path);parser.add_argument('--plan-sha');args=parser.parse_args(argv)
    if bool(args.review)!=bool(args.review_sha) or (args.mode=='close' and not(args.review and args.window_receipt and args.receipt_sha)):
        parser.error('Pinned task review and actual enable proof required for close')
    if args.execute_approved_window and not(args.review and args.plan and args.plan_sha and args.submissions_paused):
        parser.error('Explicit approved plan and paused submissions required; no SSH started')
    with bind_context(trace_id='v15-browser-task-'+uuid.uuid4().hex,sink=JsonlSink(ROOT/'data/logs/v15-browser-task')):
        with stage('room.v15.browser_task','prepare_or_validate'):
            if args.review:
                path=args.review.resolve()
                if not path.is_relative_to(BASE.resolve()) or sha(path.read_bytes())!=args.review_sha:raise ValueError('Task review changed')
                task=json.loads(path.read_text(encoding='utf-8'));task_sha=args.review_sha
            else:path,task_sha,task,_=prepare_task()
            cfg=configuration(task,args.mode,args.window_receipt,args.receipt_sha);desc=descriptor(cfg,task_sha)
            if args.execute_approved_window:
                plan=args.plan.resolve()
                if not plan.is_relative_to(BASE.resolve()) or sha(plan.read_bytes())!=args.plan_sha or json.loads(plan.read_text(encoding='utf-8'))!=desc:
                    raise ValueError('Window plan changed; no SSH started')
            else:
                plan=path.parent/('window-'+args.mode+'-plan-'+uuid.uuid4().hex+'.json')
                plan.write_text(json.dumps(desc,indent=2),encoding='utf-8')
        result=(execute(cfg,plan) if args.execute_approved_window else {'mode':'review_only','review':str(path),
            'review_sha256':task_sha,'plan':str(plan),'plan_sha256':sha(plan.read_bytes()),'window_action_executed':False,
            'new_key_generated':False,'task_submitted':False,'gpu_used':False})
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True);return result

if __name__=='__main__':main()
