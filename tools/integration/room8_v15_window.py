"""Review/execute an explicitly approved environment window; never POST a job."""
import argparse,base64,hashlib,json,shlex,subprocess,uuid
from pathlib import Path
from tools.integration.v15_window_payload import HOST
from tools.integration.v15_backup_payload import ACTIVITY_PROBE
from tools.integration.room8_v15_deploy import configuration,successful_receipt
from tools.integration.room8_v15_release import PRIVATE_ROOT
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage,current_context

ROOT=Path(__file__).resolve().parents[2];BASE=ROOT/'release/out/v15-release-review'
DEPLOY=BASE/'app-update-8f574d9fab8e44f8a3fc0d5a71741695/deployment-receipt.json'
TASK=BASE/'task-review-ef28e64d5dd849caab7abcf1261dc83a/task-review.json'
TASK_SHA='fc21f1e5e7d9d2386e3bb13b0dcb82a6ed8d19096335325ad6d76a889e5f9214'
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def signature(value):return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()
def override(image,enabled):
    return ('services:\n  app-server:\n    image: '+image+'\n    environment:\n'
        '      ROOM_JOB_RENDER_ENABLED: "'+('1' if enabled else '0')+'"\n'
        '      ROOM_JOB_V15_ENABLED: "'+('1' if enabled else '0')+'"\n'
        '      ROOM_JOB_V15_INPUT_ROOT: "'+(PRIVATE_ROOT if enabled else '')+'"\n')

def config(mode='enable',window_receipt=None,receipt_sha=None):
    if mode not in ('enable','close'):raise ValueError('Window mode invalid')
    if sha(TASK)!=TASK_SHA:raise ValueError('Task review changed')
    task=json.loads(TASK.read_text(encoding='utf-8'));deployed=json.loads(DEPLOY.read_text(encoding='utf-8'))
    original=configuration()
    if not successful_receipt(deployed,original):raise ValueError('Deployment proof differs')
    runtime={**original['manifest']['runtime'],'image':deployed['image'],'image_id':deployed['image_id'],'compose_files':deployed['compose_files']}
    paths=runtime['compose_files'].split(',')
    if len(paths)!=5:raise ValueError('Five deployed Compose files required')
    candidate=json.loads((BASE/'backup-bound-dafc70db338a46aaae321d9c8ab68594/binding.json').read_text(encoding='utf-8'))
    root=Path(candidate['candidate_tar']).parent
    hashes={**original['manifest']['compose_sha256'],paths[-1]:sha(root/'app-image.override.review.yml')}
    if mode=='close':
        if not window_receipt or not receipt_sha:raise ValueError('Enable receipt and hash required before close')
        path=Path(window_receipt).resolve()
        if not path.is_relative_to(BASE.resolve()) or sha(path)!=receipt_sha:raise ValueError('Window receipt path/hash differs')
        r=json.loads(path.read_text(encoding='utf-8'))
        if not r.get('window_configured') or r.get('mode')!='enable' or not r.get('render_enabled'):raise ValueError('Enable window proof required')
        if any(r['actual_runtime'].get(k)!=v for k,v in runtime.items() if k!='compose_files') or r['base_compose_files']!=paths:
            raise ValueError('Window belongs to another runtime')
        actual_paths=r['actual_runtime']['compose_files'].split(',')
        if len(actual_paths)!=6 or actual_paths[:-1]!=paths or not actual_paths[-1].startswith('/home/zhaojy/burnroom-prod/v15-window-') or not actual_paths[-1].endswith('/enable.yml'):
            raise ValueError('Unexpected active window Compose')
        if r.get('base_compose_sha256')!=hashes or any(r['compose_sha256'].get(p)!=h for p,h in hashes.items()):
            raise ValueError('Base Compose binding changed')
        if r['compose_sha256'].get(actual_paths[-1])!=hashlib.sha256(override(runtime['image'],True).encode()).hexdigest():
            raise ValueError('Enabled override differs')
        runtime=r['actual_runtime'];hashes=r['compose_sha256']
    source={k:task['submission_draft'][k] for k in ('scene_code','room_id','asset_version','layout_version_id')}
    return {'approval':'approved_environment_window_only','mode':mode,'runtime':runtime,
        'compose_sha256':hashes,'base_compose_files':paths,'files':original['manifest']['evidence_hashes'],
        'source_sha256':original['manifest']['source_sha256'],'source':source,'activity_probe':ACTIVITY_PROBE,
        'overrides':{'enable.yml':override(runtime['image'],True),'close.yml':override(runtime['image'],False)}}

def descriptor(cfg):
    return {'mode':cfg['mode'],'task_review_sha256':TASK_SHA,'configuration_sha256':signature(cfg),
        'executor_sha256':sha(Path(__file__)),'payload_sha256':hashlib.sha256(HOST.encode()).hexdigest(),
        'scope':'app_environment_only_no_job_submission','job_submission_performed':False}

def execute(cfg):
    cfg={**cfg,'request_id':uuid.uuid4().hex,'trace_id':current_context().get('trace_id') or 'v15-window-'+uuid.uuid4().hex}
    out=BASE/('window-execution-'+cfg['request_id']);out.mkdir(parents=True,exist_ok=False)
    (out/'request.json').write_text(json.dumps({'descriptor':descriptor({k:v for k,v in cfg.items() if k not in ('request_id','trace_id')}),'trace_id':cfg['trace_id']},indent=2),encoding='utf-8')
    with bind_context(trace_id=cfg['trace_id'],sink=JsonlSink(ROOT/'data/logs/v15-window')),stage('room.v15.window',cfg['mode']):
        try:
            reply=subprocess.run(['ssh','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-p','7777',
                'zhaojy@172.25.76.201','python3 -B -c '+shlex.quote(HOST)],input=json.dumps(cfg),text=True,encoding='utf-8',stdout=subprocess.PIPE,timeout=600)
            result=json.loads(reply.stdout)
        except (ValueError,subprocess.TimeoutExpired):
            (out/'outcome-unknown.json').write_text('{"retry":false,"outcome":"unknown"}',encoding='utf-8')
            raise RuntimeError('Window outcome unknown; inspect remote, never retry blindly') from None
        receipt=out/'window-receipt.json';receipt.write_text(json.dumps(result,indent=2),encoding='utf-8')
        if reply.returncode or result.get('window_configured') is not True or result.get('gpu_task_submitted') is not False or result.get('database_modified') is not False:
            raise RuntimeError('Window change failed; inspect '+str(receipt)+'; no retry')
    return {'report':str(receipt),'receipt_sha256':sha(receipt),**result}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--mode',choices=('enable','close'),default='enable')
    p.add_argument('--execute-approved-window',action='store_true');p.add_argument('--submissions-paused',action='store_true')
    p.add_argument('--window-receipt',type=Path);p.add_argument('--receipt-sha');p.add_argument('--plan',type=Path);p.add_argument('--plan-sha')
    a=p.parse_args(argv)
    if a.execute_approved_window and not(a.submissions_paused and a.plan and a.plan_sha):p.error('Explicit approval, paused submissions and plan required; no SSH started')
    with bind_context(trace_id='v15-window-'+uuid.uuid4().hex,sink=JsonlSink(ROOT/'data/logs/v15-window')),stage('room.v15.window','prepare_or_validate_plan'):
        cfg=config(a.mode,a.window_receipt,a.receipt_sha);d=descriptor(cfg)
        if a.execute_approved_window:
            plan=a.plan.resolve()
            if not plan.is_relative_to(BASE.resolve()) or sha(plan)!=a.plan_sha or json.loads(plan.read_text(encoding='utf-8'))!=d:raise ValueError('Approved window plan changed')
            result=execute(cfg)
        else:
            out=BASE/('window-review-'+uuid.uuid4().hex);out.mkdir(parents=True,exist_ok=False)
            plan=out/'plan.json';plan.write_text(json.dumps(d,indent=2),encoding='utf-8')
            result={'mode':'review_only','plan':str(plan),'plan_sha256':sha(plan),'activation_approved':False,'gpu_task_submitted':False}
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True);return result

if __name__=='__main__':main()
