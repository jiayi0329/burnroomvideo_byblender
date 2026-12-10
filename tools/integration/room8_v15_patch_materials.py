"""Prepare pinned backup, CPU trial and deployment/rollback review materials.

No SSH execution in this module. Generated host payloads require separate
approval; actual application deployment is intentionally not an action here.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import uuid

from render_engine.jobs.operation_logging import bind_context, JsonlSink, stage
from tools.integration import room8_v15_patch_review as patch
from tools.integration.v15_backup_payload import HOST as BACKUP_HOST
from tools.integration.v15_patch_cpu import CPU_SOURCE
from tools.integration.room8_v15_backup import HELPER_SHA
from tools.integration.room8_v15_release import PRIVATE_ROOT

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'release/out/v15-release-review'
INSPECTION=BASE/'launch-fix-inspect-8d5e2a4b677f435da908c4deb3bf75ab/runtime.json'
INSPECTION_SHA='e88a559cfde087d8ffd2bde669fa2a9ce04eb107bf2349aa248674ec5dd36775'
CANDIDATE=BASE/'launch-fix-review-954722f2135f4287a9766b1c93e648a2/candidate.tar.gz'
CANDIDATE_SHA='76223ac74134ecf413f593e623ed7353a4e04b9a0de3c39dba380ab3b37f7760'
FAILED_JOBS=('20261210T113540Z_6d208a7e','20261210T113542Z_5d16e44c')

def sha(raw):return hashlib.sha256(raw).hexdigest()

def verify_inspection(value):
    a=value.get('activity',{})
    if (not all(value.get(k) is True for k in ('readonly','runtime_verified','compose_verified'))
            or value.get('remote_files_written') is not False or value.get('render_started') is not False
            or value.get('verified_inputs')!=14 or a.get('active_tasks')!=[]
            or a.get('invalid_status_files')!=0 or a.get('render_processes')!=0
            or type(a.get('status_files_checked')) is not int or a['status_files_checked']<1):
        raise ValueError('Successful idle read-only inspection required')

def compose_arguments(runtime,override):
    paths=runtime['compose_files'].split(',')
    if len(paths)!=6 or not paths[-1].endswith('/close.yml'):raise ValueError('Six closed Compose files required')
    args=['docker','compose','--project-directory',runtime['working_dir'],'-p',runtime['project']]
    for path in paths:args+=['-f',path]
    return args+['-f',override,'up','-d','--no-deps','--no-build','--force-recreate','--pull','never','app-server']

# Prefix discovers only hashes of selected failed-task evidence, then calls the
# original maintained backup payload. It does not modify historical records.
BACKUP_PREFIX=r'''
import base64,io,json,subprocess,sys
cfg=json.load(sys.stdin)
try:
 ids=subprocess.check_output(['docker','ps','--filter','label=com.docker.compose.service=app-server','--filter','label=com.docker.compose.project='+cfg['expected_runtime']['project'],'--format','{{.ID}}'],text=True,stderr=subprocess.PIPE,timeout=20).splitlines()
 if len(ids)!=1:raise ValueError('app_count')
 source="""
import base64,hashlib,json,sys
from pathlib import Path
jobs=json.loads(base64.b64decode(sys.argv[1]));root=Path('/app/data');files={}
for job in jobs:
 relative='KK-EEz16cmU14/rooms/Room8/render_jobs/'+job
 directory=root/relative
 state=json.loads((directory/'status.json').read_text())
 if state.get('state')!='failed':raise ValueError('failed_job_state_changed')
 for name in ('status.json','config_snapshot.json','api_failure.json'):
  p=directory/name
  if p.resolve(strict=True)!=p or not p.is_file() or p.stat().st_size>1048576:raise ValueError('invalid_failed_evidence')
  files[relative+'/'+name]=hashlib.sha256(p.read_bytes()).hexdigest()
print(json.dumps(files))
"""
 encoded=base64.b64encode(json.dumps(cfg['failed_jobs']).encode()).decode()
 result=subprocess.check_output(['docker','exec',ids[0],'/usr/bin/python3','-B','-c',source,encoded],text=True,stderr=subprocess.PIPE,timeout=30)
 files=json.loads(result)
 if len(files)!=6:raise ValueError('failed_evidence_count')
 cfg['files'].update(files)
except Exception as exc:
 print(json.dumps({'backup_complete':False,'failed_stage':'failed_task_evidence_readonly','exception_type':type(exc).__name__,'remote_files_written':False,'render_started':False}),flush=True)
 sys.exit(2)
sys.stdin=io.StringIO(json.dumps(cfg))
'''

def cpu_commands(image,data_mount,cfg):
    if data_mount!='/data/zhaojy/burnroom-data/app-data':raise ValueError('Unexpected persistent mount')
    encoded=base64.b64encode(json.dumps(cfg,sort_keys=True).encode()).decode()
    return ['docker','run','--rm','--network','none','--runtime','runc','--read-only',
        '--cpus','2','--memory','2g','--pids-limit','128','--tmpfs','/tmp:rw,nosuid,nodev,size=268435456',
        '--mount','type=bind,source='+data_mount+',target=/app/data,readonly',
        '-e','NVIDIA_VISIBLE_DEVICES=void','-e','PYTHONDONTWRITEBYTECODE=1','-e','OPERATION_LOG_ROOT=/tmp/operations',
        '-e','ROOM_JOB_RENDER_ENABLED=1','-e','ROOM_JOB_V15_ENABLED=1','-e','ROOM_JOB_V15_INPUT_ROOT='+PRIVATE_ROOT,
        '--entrypoint','/usr/bin/python3',image,'-B','-c',CPU_SOURCE,encoded]

def configuration():
    if sha(INSPECTION.read_bytes())!=INSPECTION_SHA:raise ValueError('Read-only report changed')
    verify_inspection(json.loads(INSPECTION.read_text(encoding='utf-8')))
    receipt,old=patch.evidence()
    source=(ROOT/patch.MODULE).read_bytes().replace(b'\r\n',b'\n')
    manifest,raw=patch.candidate(source,receipt,old['manifest']['source_sha256'])
    if sha(raw)!=CANDIDATE_SHA or CANDIDATE.read_bytes()!=raw:raise ValueError('Reviewed candidate changed')
    helper=(ROOT/'deploy/scripts/prepare_deploy.sh').read_bytes()
    if sha(helper)!=HELPER_SHA or b'\r' in helper:raise ValueError('Backup helper changed')
    return receipt,old,manifest,helper

def prepare():
    receipt,old,manifest,helper=configuration()
    out=BASE/('launch-fix-materials-'+uuid.uuid4().hex);out.mkdir(parents=True,exist_ok=False)
    trace='v15-launch-fix-preparation-'+uuid.uuid4().hex
    backup={'expected_runtime':receipt['actual_runtime'],'compose_sha256':receipt['compose_sha256'],
        'python':'/usr/bin/python3','files':old['manifest']['evidence_hashes'],
        'activity_probe':old['activity_probe'],'backup_helper':base64.b64encode(helper).decode(),
        'backup_helper_sha256':HELPER_SHA,'failed_jobs':list(FAILED_JOBS),'trace_id':trace}
    cpu={'installation':manifest['expected_installation_sha256'],'files':old['manifest']['evidence_hashes'],
        'private_root':PRIVATE_ROOT,'trace_id':trace}
    backup_source=BACKUP_PREFIX+'\nexec(compile('+repr(BACKUP_HOST)+",'reviewed_backup','exec'),{})\n"
    closed=lambda image:('services:\n  app-server:\n    image: '+image+'\n    environment:\n'
        '      ROOM_JOB_RENDER_ENABLED: "0"\n      ROOM_JOB_V15_ENABLED: "0"\n      ROOM_JOB_V15_INPUT_ROOT: ""\n')
    path='<NEW_REVIEWED_RELEASE_DIRECTORY>/app-image.override.yml'
    rollback='<NEW_VERIFIED_BACKUP_DIRECTORY>/rollback-image.override.yml'
    deployment={'executable':False,'reason':'new_backup_receipt_and_cpu_trial_receipt_required',
        'expected_runtime':receipt['actual_runtime'],'compose_sha256':receipt['compose_sha256'],
        'candidate':str(CANDIDATE),'candidate_sha256':CANDIDATE_SHA,
        'deploy_arguments_template':compose_arguments(receipt['actual_runtime'],path),
        'rollback_arguments_template':compose_arguments(receipt['actual_runtime'],rollback),
        'rollback_image_id':patch.BASE_IMAGE_ID,'rollback_scope':'application_only_no_database_restore',
        'required_gates':['fresh_runtime_compose_and_inputs','original_gpu_lock_same_inode',
            'no_active_tasks_or_render_processes','new_backup_sha_and_rollback_image_verified',
            'cpu_trial_receipt_and_172_installed_sources_verified','explicit_app_update_approval'],
        'on_failure':'before_switch_stop; after_switch_only_guarded_application_rollback; unknown_state_stop',
        'gpu_render_authorized':False}
    files={'backup-request.review.json':json.dumps(backup,indent=2).encode(),
        'backup-host.review.py':backup_source.encode(),'cpu-trial.review.py':CPU_SOURCE.encode(),
        'cpu-trial-command.review.json':json.dumps({'timeout_seconds':180,
            'arguments':cpu_commands(manifest['image'],'/data/zhaojy/burnroom-data/app-data',cpu)},indent=2).encode(),
        'build-command.review.json':json.dumps({'executable':False,'timeout_seconds':300,
            'preconditions':['new_backup_verified','base_tag_resolves_to_'+patch.BASE_IMAGE_ID,
                'candidate_tag_absent','original_gpu_lock_held','fresh_runtime_and_activity_verified',
                'approved_archive_regular_files_only_exact_three_entries'],
            'arguments_template':['docker','build','--pull=false','--network=none','-f',
                '<NEW_REVIEWED_RELEASE_DIRECTORY>/Dockerfile.review','-t',manifest['image'],
                '<NEW_REVIEWED_RELEASE_DIRECTORY>'],
            'after_build':['recheck_base_image_id','record_new_image_id','run_cpu_trial_no_gpu']},indent=2).encode(),
        'app-image.override.review.yml':closed(manifest['image']).encode(),
        'rollback-image.override.template.yml':closed('<VERIFIED_NEW_ROLLBACK_IMAGE>').encode(),
        'deployment.review.json':json.dumps(deployment,indent=2).encode()}
    hashes={name:sha(raw) for name,raw in files.items()}
    for name,raw in files.items():(out/name).write_bytes(raw)
    review={'scope':'prepare_only_no_remote_execution','candidate_sha256':CANDIDATE_SHA,
        'inspection_sha256':INSPECTION_SHA,'close_receipt_sha256':patch.CLOSED_SHA,
        'files_sha256':hashes,'generator_sha256':sha(Path(__file__).read_bytes()),
        'backup_executed':False,'cpu_trial_executed':False,'deployed':False,'gpu_used':False,
        'backup_selected_files_minimum':25,'backup_full_volume':False,'database_restore_tested':False,
        'backup_scope':'database_dump_current_application_six_compose_selected_v1_and_two_failed_tasks',
        'cpu_budget':{'cpus':2,'memory_gib':2,'tmpfs_mib':256,'timeout_seconds':180,'gpu':False},
        'build_budget':{'timeout_seconds':300,'network':False,'pull':False,'install':False}}
    target=out/'materials-review.json';target.write_text(json.dumps(review,indent=2),encoding='utf-8')
    return {'review':str(target),'review_sha256':sha(target.read_bytes()),**review}

def main(argv=None):
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    with bind_context(trace_id='v15-patch-materials-'+uuid.uuid4().hex,sink=JsonlSink(ROOT/'data/logs/v15-patch-materials')):
        with stage('room.v15.patch_materials','prepare_only'):result=prepare()
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
    return result

if __name__=='__main__':main()
