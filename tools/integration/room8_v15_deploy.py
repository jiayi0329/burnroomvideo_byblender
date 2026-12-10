"""Pinned app-only deployment planner/executor. GPU execution is never allowed.

Default creates a local review plan. Actual execution requires a separately
approved plan SHA, explicit flag and paused-submission confirmation.
"""
import argparse,base64,hashlib,io,json,shlex,subprocess,tarfile,uuid
from pathlib import Path
from tools.integration.v15_deploy_payload import HOST
from tools.integration.v15_backup_payload import ACTIVITY_PROBE
from tools.integration.room8_v15_release import SMOKE
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'release/out/v15-release-review'
BINDING=BASE/'backup-bound-dafc70db338a46aaae321d9c8ab68594/binding.json'
PACKAGE_SHA='8f1d3bf3838c62f8050e8739abc7a635c5e0718f48778004047cbc3290c1c850'
BACKUP_SHA='198b547c61ad2064ebb6bf5408f9cc849ad9c9a5a1758efa5c1400668f0bb30a'
BINDING_SHA='ac7a22a858f1f9a698c770974a77c89577444ed02a6e5583d6bcc238de291451'
REQUEST_SHA='e0479c8fbc6f501602eaa0d2734ddf70084ca25ce180d8f7037c7b7acf4763f2'

RUNTIME_DIAGNOSE=r'''
import json,subprocess,sys
expected=json.load(sys.stdin)
def query(args):return subprocess.check_output(args,text=True,stderr=subprocess.PIPE,timeout=20).strip()
filters=['--filter','label=com.docker.compose.service=app-server','--filter','label=com.docker.compose.project='+expected['project'],'--format','{{.ID}}']
running=query(['docker','ps',*filters]).splitlines()
all_ids=query(['docker','ps','-a',*filters]).splitlines()
result={'readonly':True,'running_app_count':len(running),'all_app_count':len(all_ids),'deployed':False,'render_started':False}
ids=running if len(running)==1 else all_ids
if len(ids)==1:
 raw=query(['docker','inspect','--format','{{json .Config.Labels}}|{{.Config.Image}}|{{.Image}}|{{json .Mounts}}|{{json .State.Running}}',ids[0]])
 labels,image,image_id,mounts,state=raw.split('|',4);labels=json.loads(labels)
 actual={'image':image,'image_id':image_id,'compose_files':labels.get('com.docker.compose.project.config_files'),'working_dir':labels.get('com.docker.compose.project.working_dir'),'project':labels.get('com.docker.compose.project')}
 result.update(actual_runtime=actual,runtime_mismatch_fields=[k for k,v in expected.items() if actual.get(k)!=v],state_running=json.loads(state),state_running_raw=state,
 app_data_mounts=[{k:m.get(k) for k in ('Type','Source','Destination','RW')} for m in json.loads(mounts) if m.get('Destination')=='/app/data'])
print(json.dumps(result),flush=True)
'''

def diagnose_runtime(cfg):
    with stage('room.v15.deploy','runtime_metadata_readonly'):
        reply=subprocess.run(['ssh','-o','ConnectTimeout=10','-o','StrictHostKeyChecking=yes','-p','7777',
            'zhaojy@172.25.76.201','python3 -B -c '+shlex.quote(RUNTIME_DIAGNOSE)],
            input=json.dumps(cfg['manifest']['runtime']),stdout=subprocess.PIPE,text=True,encoding='utf-8',timeout=90)
        if reply.returncode:raise RuntimeError('Runtime metadata read failed; no retry')
        result=json.loads(reply.stdout)
        out=BASE/('runtime-diagnose-'+uuid.uuid4().hex);out.mkdir(parents=True,exist_ok=False)
        path=out/'runtime.json';path.write_text(json.dumps(result,indent=2),encoding='utf-8')
        return {'report':str(path),**result}

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def signature(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def validate_package(raw, files):
    if hashlib.sha256(raw).hexdigest()!=PACKAGE_SHA:raise ValueError('Pinned candidate tar differs')
    allowed={'Dockerfile.review','app-image.override.review.yml','rollback-image.override.review.yml','files.sha256.json','build-provenance.json',*('install/'+p for p in files)}
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as archive:
        members=archive.getmembers()
        if len(members)!=len(allowed) or {m.name for m in members}!=allowed or not all(m.isfile() for m in members):
            raise ValueError('Archive entries differ')
        payload={m.name:archive.extractfile(m).read() for m in members}
    if json.loads(payload['files.sha256.json'])!=files:raise ValueError('File manifest differs')
    if any(hashlib.sha256(payload['install/'+n]).hexdigest()!=h for n,h in files.items()):raise ValueError('Installation hash differs')
    return payload

def configuration():
    if sha(BINDING)!=BINDING_SHA:raise ValueError('Reviewed backup binding changed')
    b=json.loads(BINDING.read_text(encoding='utf-8'))
    receipt=Path(b['backup_receipt'])
    if sha(receipt)!=BACKUP_SHA or b['backup_receipt_sha256']!=BACKUP_SHA:raise ValueError('Backup receipt changed')
    r=json.loads(receipt.read_text(encoding='utf-8'))
    if not all(r[k] is True for k in ('backup_complete','database_dump_format_checked','running_image_unchanged','compose_unchanged','original_inputs_unchanged')):
        raise ValueError('Backup did not pass')
    if r['deployment_approved'] or r['gpu_used'] or r['production_rebuilt']:raise ValueError('Unexpected backup scope')
    if r['rollback_image']!=b['rollback_image'] or r['backup_directory']!=b['backup_directory']:raise ValueError('Backup binding differs')
    package=Path(b['candidate_tar']);c=json.loads((package.parent/'release-review.json').read_text(encoding='utf-8'))
    files=json.loads((package.parent/'files.sha256.json').read_text(encoding='utf-8'))
    raw=package.read_bytes();payload=validate_package(raw,files)
    runtime=b['actual_runtime'];names=runtime['compose_files'].split(',')
    if len(names)!=4 or set(names)!=set(b['compose_sha256']):raise ValueError('Four actual Compose files required')
    for i,name in enumerate(names,1):
        if r['sha256'][f'compose-{i}.yml']!=b['compose_sha256'][name]:raise ValueError('Compose backup differs')
    if c['expected_base_image_id']!=runtime['image_id']:raise ValueError('Base image differs')
    request_path=receipt.parent/'request.json'
    if sha(request_path)!=REQUEST_SHA or b['backup_request_sha256']!=REQUEST_SHA:raise ValueError('Backup request changed')
    request=json.loads(request_path.read_text(encoding='utf-8'))
    if request['expected_runtime']!=runtime or request['compose_sha256']!=b['compose_sha256']:raise ValueError('Runtime binding differs')
    m={'runtime':runtime,'compose_sha256':b['compose_sha256'],'evidence_hashes':request['files'],
       'backup_directory':b['backup_directory'],'backup_receipt':r,'source_sha256':files,
       'base_image_tag':r['rollback_image'],'from_image_tag':runtime['image'],'base_image_id':runtime['image_id'],
       'image':c['image'],'candidate_id':c['candidate_id'],
       'dockerfile_sha256':hashlib.sha256(payload['Dockerfile.review']).hexdigest()}
    return {'approval':'approved_app_only_and_controlled_rollback','manifest':m,
        'package':base64.b64encode(raw).decode(),'package_sha256':PACKAGE_SHA,'python':'/usr/bin/python3',
        'activity_probe':ACTIVITY_PROBE,'cpu_smoke':SMOKE}

def descriptor(cfg):
    return {'scope':'app_server_only_closed_render_gates_and_controlled_rollback',
        'package_sha256':cfg['package_sha256'],'backup_receipt_sha256':BACKUP_SHA,
        'binding_sha256':sha(BINDING),'manifest_sha256':signature(cfg['manifest']),
        'executor_sha256':sha(Path(__file__)),'remote_payload_sha256':hashlib.sha256(HOST.encode()).hexdigest(),
        'activity_probe_sha256':hashlib.sha256(ACTIVITY_PROBE.encode()).hexdigest(),
        'cpu_smoke_sha256':hashlib.sha256(SMOKE.encode()).hexdigest(),'gpu_authorized':False}

def successful_receipt(result,cfg):
    return (all(result.get(k) is True for k in ('deployed','production_endpoint_verified','inputs_unchanged'))
        and all(result.get(k) is False for k in ('gpu_used','database_modified','gpu_tasks_authorized',
            'public_deployment_authorized','rollback_performed'))
        and result.get('image')==cfg['manifest']['image']
        and result.get('source_sha256')==cfg['manifest']['source_sha256'])

def execute(cfg):
    run=BASE/('app-update-'+cfg['request_id']);run.mkdir(parents=True,exist_ok=False)
    (run/'request.json').write_text(json.dumps({'trace_id':cfg['trace_id'],'descriptor':descriptor(cfg),
        'runtime':cfg['manifest']['runtime'],'backup_directory':cfg['manifest']['backup_directory']},indent=2),encoding='utf-8')
    with stage('room.v15.deploy','approved_app_only_update'):
        try:
            reply=subprocess.run(['ssh','-o','ConnectTimeout=10','-o','StrictHostKeyChecking=yes','-p','7777',
                'zhaojy@172.25.76.201','python3 -B -c '+shlex.quote(HOST)],input=json.dumps(cfg),
                stdout=subprocess.PIPE,text=True,encoding='utf-8',timeout=1800)
            result=json.loads(reply.stdout)
        except (subprocess.TimeoutExpired,ValueError):
            (run/'outcome-unknown.json').write_text(json.dumps({'outcome':'unknown','trace_id':cfg['trace_id'],'automatic_retry':False}),encoding='utf-8')
            raise RuntimeError('Deployment outcome unknown; inspect remote receipt, never retry blindly') from None
        (run/'deployment-receipt.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        if reply.returncode or not successful_receipt(result,cfg):
            raise RuntimeError('App update failed; inspect '+str(run/'deployment-receipt.json')+' and rollback state; no retry')
    return {'report':str(run/'deployment-receipt.json'),**result}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-approved-app-update',action='store_true')
    parser.add_argument('--submissions-paused',action='store_true')
    parser.add_argument('--plan',type=Path)
    parser.add_argument('--plan-sha')
    parser.add_argument('--diagnose-runtime',action='store_true',help='Only inspect Docker runtime metadata; never deploy')
    args=parser.parse_args(argv)
    if args.diagnose_runtime and args.execute_approved_app_update:parser.error('Read-only diagnosis cannot deploy')
    if args.execute_approved_app_update and not (args.submissions_paused and args.plan and args.plan_sha):
        parser.error('Explicit approval, paused submissions and pinned plan required; no SSH started')
    cfg=configuration();review=descriptor(cfg)
    if args.diagnose_runtime:
        with bind_context(trace_id='v15-diagnose-'+uuid.uuid4().hex,sink=JsonlSink(ROOT/'data/logs/v15-deploy')):
            result=diagnose_runtime(cfg)
        print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
        return result
    if not args.execute_approved_app_update:
        out=BASE/('app-update-review-'+uuid.uuid4().hex);out.mkdir(parents=True,exist_ok=False)
        plan=out/'approval-plan.json';plan.write_text(json.dumps(review,indent=2),encoding='utf-8')
        result={'mode':'review_only','plan':str(plan),'plan_sha256':sha(plan),'deployment_approved':False,'gpu_authorized':False}
    else:
        plan=args.plan.resolve()
        if not plan.is_relative_to(BASE.resolve()) or sha(plan)!=args.plan_sha:raise ValueError('Approved plan path/hash differs')
        if json.loads(plan.read_text(encoding='utf-8'))!=review:raise ValueError('Execution inputs changed since review')
        cfg.update(request_id=uuid.uuid4().hex,trace_id='v15-deploy-'+uuid.uuid4().hex)
        with bind_context(trace_id=cfg['trace_id'],sink=JsonlSink(ROOT/'data/logs/v15-deploy')):
            result=execute(cfg)
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
    return result

if __name__=='__main__':main()
