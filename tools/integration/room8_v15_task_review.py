"""Prepare a fixed V15 browser-task review. GET only; no activation or rendering."""
import argparse,json,hashlib,re,uuid,urllib.request
from pathlib import Path
from tools.integration.room8_v15_release import PRIVATE_ROOT
from tools.integration.room8_v15_deploy import configuration,successful_receipt
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage,traced,current_context

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'release/out/v15-release-review'
DEPLOYMENT=BASE/'app-update-8f574d9fab8e44f8a3fc0d5a71741695/deployment-receipt.json'

@traced('room.v15.task_review','prepare_closed_review')
def prepare(source,options,local_status,output):
    if source.get('room_id')!='Room8' or type(source.get('layout_version_id')) is not int or source['layout_version_id']<1:
        raise ValueError('A registered Room8 source is required')
    if not all(isinstance(source.get(k),str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,95}',source[k]) for k in ('scene_code','asset_version')):
        raise ValueError('Source identifiers are invalid')
    profile=options.get('profiles',{}).get('v15',{})
    if (profile.get('baseline_id')!='room8-v15-18s-movie03' or profile.get('frame_count')!=432
        or profile.get('fps')!=24 or profile.get('resolution')!=[1280,720]
        or profile.get('duration_seconds')!=18 or profile.get('camera_mode')!='storyboard'
        or profile.get('preset')!='story18' or profile.get('code_available') is not True):
        raise ValueError('Deployed V15 profile differs')
    if options.get('render_enabled') is not False or profile.get('enabled') is not False or local_status.get('v15_submit_enabled') is not False:
        raise ValueError('Expected a closed preparation window; stop and review')
    deployment=json.loads(DEPLOYMENT.read_text(encoding='utf-8'))
    if not successful_receipt(deployment,configuration()):raise ValueError('Deployment evidence differs')
    manifest=json.loads((ROOT/'configs/experiments/room8_v15_baseline.json').read_text(encoding='utf-8'))
    output=Path(output).resolve()
    if not output.is_relative_to(BASE.resolve()):raise ValueError('Review output must stay under release/out/v15-release-review')
    target=output/('task-review-'+uuid.uuid4().hex);target.mkdir(parents=True,exist_ok=False)
    body={k:source[k] for k in ('scene_code','room_id','asset_version','layout_version_id')}
    body.update(style_preset='v15',preset='story18',camera_mode='storyboard',baseline_id=profile['baseline_id'],confirm_render=False)
    review={'scope':'one_new_browser_v15_task_after_separate_approval','submission_draft':body,
        'note':'Draft is intentionally unconfirmed. Browser confirmation builds the actual request.',
        'deployment_receipt_sha256':hashlib.sha256(DEPLOYMENT.read_bytes()).hexdigest(),
        'expected_image':deployment['image'],'expected_image_id':deployment['image_id'],
        'actual_compose_files':deployment['compose_files'],'private_input_root':PRIVATE_ROOT,
        'output':{'duration_seconds':18,'fps':24,'resolution':[1280,720],'frames':432,'samples':64,'cut_seconds':5},
        'limits':manifest['limits'],'historical_elapsed_seconds':4696.622229332104,
        'private_inputs_currently_configured':profile.get('private_inputs_configured'),
        'activation_approved':False,'gpu_authorized':False,'post_performed':False,
        'trace_id':current_context().get('trace_id'),
        'remaining':['fresh_runtime_inputs_and_gpu_preflight','review_environment_recreation_and_restore',
            'explicit_activation_and_single_gpu_task_approval','browser_confirm_submit_and_save_actual_job_id']}
    (target/'task-review.json').write_text(json.dumps(review,indent=2),encoding='utf-8')
    for name,enabled in (('activate.review.yml',True),('close.review.yml',False)):
        text='services:\n  app-server:\n    image: '+deployment['image']+'\n    environment:\n'
        text+='      ROOM_JOB_RENDER_ENABLED: "'+('1' if enabled else '0')+'"\n'
        text+='      ROOM_JOB_V15_ENABLED: "'+('1' if enabled else '0')+'"\n'
        text+='      ROOM_JOB_V15_INPUT_ROOT: "'+(PRIVATE_ROOT if enabled else '')+'"\n'
        (target/name).write_text(text,encoding='utf-8',newline='\n')
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in target.iterdir() if p.is_file()}
    (target/'files.sha256.json').write_text(json.dumps(hashes,indent=2),encoding='utf-8')
    return {'directory':str(target),'review_sha256':hashes['task-review.json'],'activation_approved':False,'gpu_authorized':False,'post_performed':False}

def read(path):
    if path not in ('/local-service/status','/api/room-jobs/options','/api/room-jobs/sources'):raise ValueError('Read-only route rejected')
    with stage('room.v15.task_review','read_current_contract'):
        request=urllib.request.Request('http://127.0.0.1:5173'+path,headers={'X-Trace-ID':current_context()['trace_id']},method='GET')
        with urllib.request.urlopen(request,timeout=15) as response:return json.load(response)

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.parse_args()
    with bind_context(trace_id='v15-task-review-'+uuid.uuid4().hex,sink=JsonlSink(ROOT/'data/logs/v15-task-review')):
        sources=read('/api/room-jobs/sources')['sources']
        source=next(s for s in sources if s['room_id']=='Room8')
        result=prepare(source,read('/api/room-jobs/options'),read('/local-service/status'),BASE)
        print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)

if __name__=='__main__':main()
