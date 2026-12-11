"""Read-only old-key audit and blocked V15 draft on the deployed seven-Compose app."""
import argparse,base64,hashlib,json,re,shlex,subprocess,uuid
from pathlib import Path
from urllib.request import Request,urlopen
from render_engine.jobs.operation_logging import bind_context,current_context,JsonlSink,stage
from tools.integration import room8_v15_patch_deploy as deployed
from tools.integration import room8_v15_patch_trial as trial

ROOT=Path(__file__).resolve().parents[2];BASE=ROOT/'release/out/v15-release-review'
DEPLOY=BASE/'launch-fix-deployment-7c562cd1f1b84a9490957bd11e13bd36/deployment-receipt.json'
DEPLOY_SHA='6d12c5f5b7d572db56c64118920198e2537bc09b5a7d9c9cbc763c214ff1ce6b'

def sha(raw):return hashlib.sha256(raw).hexdigest()

def validate_record(value):
    if isinstance(value,dict) and value.get('record_state','valid')!='valid':
        raise ValueError('Browser diagnostic contains no verified old key; preserve data and locate the original browser/origin')
    if (not isinstance(value,dict) or value.get('scope')!='room8_pending_submission_readonly'
            or value.get('schema_version')!=1 or value.get('changes_storage') is not False
            or value.get('creates_or_retries_task') is not False or 'key' in value
            or not re.fullmatch(r'[a-f0-9]{64}',value.get('key_sha256',''))):
        raise ValueError('Only the read-only SHA export is accepted; never provide a raw key')
    allowed={'schema_version','scope','key_sha256','payload','job_id','submission_trace_id','request_id','trace_id','creates_or_retries_task','changes_storage','record_state','browser_origin'}
    if set(value)-allowed:raise ValueError('Unexpected diagnostic fields')
    p=value.get('payload',{})
    fixed={'room_id':'Room8','style_preset':'v15','preset':'story18','camera_mode':'storyboard',
        'baseline_id':'room8-v15-18s-movie03','confirm_render':True}
    if (not isinstance(p,dict) or set(p)!=set(fixed)|{'scene_code','asset_version','layout_version_id'}
            or any(p.get(k)!=v for k,v in fixed.items()) or p.get('confirm_render') is not True
            or type(p.get('layout_version_id')) is not int or p['layout_version_id']<1
            or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,95}',p.get(k,'')) for k in ('scene_code','asset_version'))):
        raise ValueError('Export must retain the original fixed V15 payload')
    # FastAPI's V15 model_dump includes its optional null R3 approval field.
    canonical={**p,'approval_job_id':None}
    return {'key_sha256':value['key_sha256'],'payload':p,
        'request_fingerprint':sha(json.dumps(canonical,sort_keys=True,separators=(',',':')).encode())}

def configuration():
    raw=DEPLOY.read_bytes()
    if sha(raw)!=DEPLOY_SHA:raise ValueError('Successful deployment receipt changed')
    r=json.loads(raw);old=deployed.configuration()
    if not deployed.successful_receipt(r,old):raise ValueError('Successful app update required')
    expected=old['manifest']['runtime']['compose_files']+',/home/zhaojy/burnroom-prod/v15-patch-update-1335fb7faf5e4c368701f1e9d2d52087/app-image.override.review.yml'
    if r['compose_files']!=expected:raise ValueError('Seven-Compose runtime differs')
    runtime={**old['manifest']['runtime'],'image':r['image'],'image_id':r['image_id'],'compose_files':r['compose_files']}
    return {'runtime':runtime,'compose_sha256':{**old['manifest']['compose_sha256'],expected.split(',')[-1]:sha(old['override'].encode())},
        'files':old['manifest']['evidence_hashes'],'activity_probe':trial.configuration()['activity_probe']}

def service():
    def get(path):
        trace=current_context().get('trace_id')
        request=Request('http://127.0.0.1:5173'+path,headers={'X-Trace-ID':trace} if trace else {})
        with urlopen(request,timeout=15) as reply:return json.load(reply)
    local=get('/local-service/status');options=get('/api/room-jobs/options')
    if local.get('read_only') is not True or options.get('render_enabled') is not False or options['profiles']['v15']['enabled'] is not False:
        raise ValueError('Keep all submission gates closed during old-key audit')
    source=next(v for v in get('/api/room-jobs/sources')['sources'] if v['room_id']=='Room8')
    return {k:source[k] for k in ('scene_code','room_id','asset_version','layout_version_id')}

HOST=r'''
import base64,hashlib,json,re,subprocess,sys
from pathlib import Path
cfg=json.load(sys.stdin);phase='runtime_identity'
def query(args):return subprocess.check_output(args,text=True,stderr=subprocess.PIPE,timeout=30).strip()
try:
 ids=query(['docker','ps','--filter','label=com.docker.compose.service=app-server','--filter','label=com.docker.compose.project='+cfg['runtime']['project'],'--format','{{.ID}}']).splitlines()
 if len(ids)!=1:raise ValueError('app_count')
 labels,image,image_id=query(['docker','inspect','--format','{{json .Config.Labels}}|{{.Config.Image}}|{{.Image}}',ids[0]]).split('|',2)
 labels=json.loads(labels)
 actual={'image':image,'image_id':image_id,'compose_files':labels['com.docker.compose.project.config_files'],'project':labels['com.docker.compose.project'],'working_dir':labels['com.docker.compose.project.working_dir']}
 if actual!=cfg['runtime']:raise ValueError('runtime_changed')
 for p,h in cfg['compose_sha256'].items():
  if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h:raise ValueError('compose_changed')
 phase='protected_inputs_and_idle'
 encoded=base64.b64encode(json.dumps(cfg['files']).encode()).decode()
 activity=json.loads(query(['docker','exec',ids[0],'/usr/bin/python3','-B','-c',cfg['activity_probe'],encoded]))
 a=activity['activity']
 if a['active_tasks'] or a['invalid_status_files'] or a['render_processes']:raise ValueError('not_idle')
 phase='key_index_readonly'
 source="""
import base64,json,re,sys
from pathlib import Path
v=json.loads(base64.b64decode(sys.argv[1]));root=Path('/app/data');key=v['key_sha256'];scene=v['payload']['scene_code']
if not re.fullmatch('[a-f0-9]{64}',key) or not re.fullmatch('[A-Za-z0-9_-]{1,96}',scene):raise ValueError('invalid_identity')
def read(p):
 if p.resolve(strict=True)!=p or not p.is_file() or p.stat().st_size>1048576:raise ValueError('unsafe_record')
 return json.loads(p.read_text())
index=root/'.room_job_requests'/(key+'.json');exists=index.exists() or index.is_symlink()
result={'key_sha256':key,'index_exists':exists,'binding':'missing','records':[]}
if exists:
 record=read(index)
 result['request_matches']=record.get('request_fingerprint')==v['request_fingerprint']
 result['binding']='matched' if result['request_matches'] and record.get('scene_code')==scene else 'mismatch'
 job=record.get('job_id')
 if not isinstance(job,str) or not re.fullmatch('[A-Za-z0-9_-]{1,96}',job):raise ValueError('invalid_job_id')
 result['bound_job_id']=job
for job in ('20261210T113540Z_6d208a7e','20261210T113542Z_5d16e44c'):
 directory=root/scene/'rooms/Room8/render_jobs'/job
 state=read(directory/'status.json');failure=read(directory/'api_failure.json')
 def safe(value):return value if isinstance(value,str) and re.fullmatch('[A-Za-z0-9_-]{1,96}',value) else 'redacted'
 result['records'].append({'job_id':job,'state':safe(state.get('state')),'error_type':safe(failure.get('error_type')),'phase':safe(failure.get('phase')),'api_request_exists':(directory/'api_request.json').exists(),'api_launch_exists':(directory/'api_launch.json').exists()})
print(json.dumps(result))
"""
 encoded=base64.b64encode(json.dumps(cfg['record']).encode()).decode()
 result=json.loads(query(['docker','exec',ids[0],'/usr/bin/python3','-B','-c',source,encoded]))
 print(json.dumps({'readonly':True,'runtime_verified':True,'key_audit':result,'remote_files_written':False,'render_started':False}),flush=True)
except Exception as exc:
 print(json.dumps({'readonly':True,'failed_stage':phase,'exception_type':type(exc).__name__,'remote_files_written':False,'render_started':False}),flush=True);sys.exit(2)
'''

def prepare(record=None,inspect=False):
    cfg=configuration();source=service()
    if record:
        if Path(record).stat().st_size>1048576:raise ValueError('Diagnostic file too large')
        checked=validate_record(json.loads(Path(record).read_text(encoding='utf-8-sig')))
        if checked['payload']!={**source,'style_preset':'v15','preset':'story18','camera_mode':'storyboard','baseline_id':'room8-v15-18s-movie03','confirm_render':True}:
            raise ValueError('Old payload differs from current source; do not replace it')
        cfg['record']=checked
    elif inspect:raise ValueError('Original browser export required; no SSH started')
    out=BASE/('pending-key-review-'+uuid.uuid4().hex);out.mkdir(parents=True,exist_ok=False)
    report={'scope':'readonly_pending_audit_and_blocked_task_draft','runtime':cfg['runtime'],'compose_sha256':cfg['compose_sha256'],
        'source':source,'old_key_record_available':bool(record),'key_audit_complete':False,
        'submission_enabled':False,'gpu_authorized':False,'task_draft':{**source,'style_preset':'v15',
        'preset':'story18','camera_mode':'storyboard','baseline_id':'room8-v15-18s-movie03','confirm_render':False},
        'blocking_reasons':['actual_old_key_index_audit_required','separate_window_and_one_gpu_task_approval_required'],
        'archived_experiment_is_not_api_job':True}
    if inspect:
        with stage('room.v15.pending_review','ssh_readonly_key_index'):
            reply=subprocess.run(['ssh','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-p','7777','zhaojy@172.25.76.201',
                'python3 -B -c '+shlex.quote(HOST)],input=json.dumps(cfg),text=True,encoding='utf-8',stdout=subprocess.PIPE,timeout=150)
            result=json.loads(reply.stdout)
            (out/'key-audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
            if reply.returncode or result.get('runtime_verified') is not True:raise RuntimeError('Read-only key audit failed; inspect '+str(out)+'; no retry')
            report.update(key_audit_complete=True,key_audit=result['key_audit'])
            report['blocking_reasons']=['separate_window_and_one_gpu_task_approval_required']
            if result['key_audit']['binding']!='matched':report['blocking_reasons'].append('old_key_not_bound_to_a_verifiable_task_do_not_replay')
    (out/'review.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return {'report':str(out/'review.json'),**report}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--record',type=Path)
    parser.add_argument('--inspect-key',action='store_true');args=parser.parse_args(argv)
    if args.inspect_key and not args.record:parser.error('Original browser export required; no SSH started')
    with bind_context(trace_id='v15-pending-'+uuid.uuid4().hex,sink=JsonlSink(ROOT/'data/logs/v15-pending-review')):
        with stage('room.v15.pending_review','prepare_or_readonly'):result=prepare(args.record,args.inspect_key)
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
    return result

if __name__=='__main__':main()
