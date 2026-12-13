"""Prepare a blocked external-output patch review; optional strictly read-only SSH.

No build, backup, application switch, task POST or GPU action is implemented.
Keep previously approved executors and their pinned receipts unchanged.
"""
import argparse,base64,hashlib,json,shlex,subprocess,uuid
from pathlib import Path
from render_engine.jobs.operation_logging import bind_context,current_context,JsonlSink,stage
from tools.integration import room8_v15_pending_review as pending,room8_v15_patch_deploy as deployed
from tools.integration.room8_v15_patch_review import archive_bytes
from tools.integration.room8_v15_window import override
from tools.integration.room8_v15_release import PRIVATE_ROOT
from tools.integration.v15_execution_cpu import CPU_SOURCE

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'release/out/v15-release-review'
MODULE='backend/services/room_v15_runtime.py'
ENABLE=BASE/'new-task-window-execution-6c4166abf5c240e4af3502547a291bc9/window-receipt.json'
ENABLE_SHA='4cea074197bad52de18ae205947853c6e8a2651f0dd30a2c167a9fe0a79e4921'
FAILED_JOB='20261211T085501Z_ade67a53'

def sha(raw):return hashlib.sha256(raw).hexdigest()

def configuration():
    base=pending.configuration();installation=deployed.configuration()['manifest']['source_sha256']
    if sha(ENABLE.read_bytes())!=ENABLE_SHA:raise ValueError('Enable receipt changed')
    enabled=json.loads(ENABLE.read_text(encoding='utf-8'))
    paths=base['runtime']['compose_files'].split(',')
    actual=enabled['actual_runtime'];extra=actual['compose_files'].split(',')[-1]
    expected={**base['compose_sha256'],extra:sha(override(actual['image'],True).encode())}
    if (enabled.get('mode')!='enable' or enabled.get('window_configured') is not True
            or enabled.get('render_enabled') is not True or enabled.get('base_compose_files')!=paths
            or actual['compose_files'].split(',')[:-1]!=paths or len(paths)!=7
            or any(actual[k]!=base['runtime'][k] for k in base['runtime'] if k!='compose_files')
            or enabled.get('compose_sha256')!=expected):raise ValueError('Window binding differs')
    return {**base,'installation':installation,'enabled_runtime':actual,'enabled_compose_sha256':expected,
        'enable_receipt_sha256':ENABLE_SHA,'private_root':PRIVATE_ROOT,'failed_job':FAILED_JOB}

def candidate(cfg,source):
    compile(source,MODULE,'exec')
    before=cfg['installation'][MODULE];after=sha(source)
    if before==after:raise ValueError('Expected changed runtime adapter')
    image='burnroom-app:v15-output-fix-'+after[:12]
    dockerfile=('FROM '+cfg['runtime']['image']+'\nCOPY install/'+MODULE+' /app/'+MODULE+'\n'
        'ENV ROOM_JOB_RENDER_ENABLED=0 ROOM_JOB_V15_ENABLED=0 ROOM_JOB_V15_INPUT_ROOT=""\n').encode()
    manifest={'scope':'one_runtime_adapter_closed_gates','image':image,'base_image_id':cfg['runtime']['image_id'],
        'changed_files':{MODULE:{'before':before,'after':after}},
        'installation':{**cfg['installation'],MODULE:after},'frozen_visual_sources_changed':False,
        'deployment_approved':False,'render_authorized':False}
    raw=archive_bytes({'Dockerfile.review':dockerfile,'install/'+MODULE:source,
        'patch-manifest.json':json.dumps(manifest,sort_keys=True,indent=2).encode()})
    return manifest,raw

def cpu_command(image,cfg):
    encoded=base64.b64encode(json.dumps(cfg,sort_keys=True).encode()).decode()
    return ['docker','run','--rm','--network','none','--runtime','runc','--read-only',
        '--cpus','2','--memory','4g','--pids-limit','128','--tmpfs','/tmp:rw,nosuid,nodev,size=536870912',
        '--mount','type=bind,source=/data/zhaojy/burnroom-data/app-data,target=/app/data,readonly',
        '-e','NVIDIA_VISIBLE_DEVICES=void','-e','PYTHONDONTWRITEBYTECODE=1',
        '-e','OPERATION_LOG_ROOT=/tmp/operations','-e','ROOM_JOB_RENDER_ENABLED=1','-e','ROOM_JOB_V15_ENABLED=1',
        '-e','ROOM_JOB_V15_INPUT_ROOT='+PRIVATE_ROOT,'--entrypoint','/usr/bin/python3',image,'-B','-c',CPU_SOURCE,encoded]

READONLY_HOST=r'''
import base64,hashlib,json,re,subprocess,sys
from pathlib import Path
cfg=json.load(sys.stdin);phase='runtime_identity'
def query(args):return subprocess.check_output(args,text=True,stderr=subprocess.PIPE,timeout=90).strip()
try:
 ids=query(['docker','ps','--filter','label=com.docker.compose.service=app-server','--filter','label=com.docker.compose.project='+cfg['runtime']['project'],'--format','{{.ID}}']).splitlines()
 if len(ids)!=1:raise ValueError('app_count')
 labels,image,image_id=query(['docker','inspect','--format','{{json .Config.Labels}}|{{.Config.Image}}|{{.Image}}',ids[0]]).split('|',2);labels=json.loads(labels)
 actual={'image':image,'image_id':image_id,'compose_files':labels['com.docker.compose.project.config_files'],'project':labels['com.docker.compose.project'],'working_dir':labels['com.docker.compose.project.working_dir']}
 if any(actual[k]!=cfg['runtime'][k] for k in actual if k!='compose_files'):raise ValueError('runtime_changed')
 paths=actual['compose_files'].split(',');base=cfg['runtime']['compose_files'].split(',')
 if paths==base:expected=cfg['compose_sha256'];window='closed_base'
 elif actual==cfg['enabled_runtime']:expected=cfg['enabled_compose_sha256'];window='enabled'
 elif (paths[:-1]==base and len(paths)==8 and re.fullmatch('/home/zhaojy/burnroom-prod/v15-window-[a-f0-9]{32}/close.yml',paths[-1])):
  expected={**cfg['compose_sha256'],paths[-1]:cfg['closed_override_sha256']};window='closed_override'
 else:raise ValueError('compose_identity_changed')
 phase='compose_hashes'
 if {p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in paths}!=expected:raise ValueError('compose_changed')
 phase='protected_inputs_and_activity'
 encoded=base64.b64encode(json.dumps(cfg['files']).encode()).decode()
 activity=json.loads(query(['docker','exec',ids[0],'/usr/bin/python3','-B','-c',cfg['activity_probe'],encoded]))
 a=activity['activity']
 if a['active_tasks'] or a['invalid_status_files'] or a['render_processes']:raise ValueError('not_idle')
 phase='installation_flags_and_failed_job'
 probe="""
import base64,hashlib,json,os,sys
from pathlib import Path
v=json.loads(base64.b64decode(sys.argv[1]));actual={}
for n,h in v['installation'].items():
 p=Path('/app')/n
 if p.resolve(strict=True)!=p or not p.is_file():raise ValueError('unsafe_installation')
 actual[n]=hashlib.sha256(p.read_bytes()).hexdigest()
if actual!=v['installation']:raise ValueError('installation_changed')
job=Path('/app/data/KK-EEz16cmU14/rooms/Room8/render_jobs')/v['failed_job'];hashes={}
for name in ('status.json','config_snapshot.json','api_failure.json','v15_engine.log'):
 p=job/name
 if p.resolve(strict=True)!=p or not p.is_file() or p.stat().st_size>1048576:raise ValueError('unsafe_failed_evidence')
 hashes[name]=hashlib.sha256(p.read_bytes()).hexdigest()
state=json.loads((job/'status.json').read_text())
if state.get('state')!='failed':raise ValueError('failed_job_changed')
print(json.dumps({'installation_files_verified':len(actual),'failed_job_state':'failed','failed_job_sha256':hashes,
 'render_enabled':os.getenv('ROOM_JOB_RENDER_ENABLED')=='1','v15_enabled':os.getenv('ROOM_JOB_V15_ENABLED')=='1',
 'private_root_matches':os.getenv('ROOM_JOB_V15_INPUT_ROOT','')==v['private_root'],
 'private_root_empty':not os.getenv('ROOM_JOB_V15_INPUT_ROOT','')}))
"""
 info=json.loads(query(['docker','exec',ids[0],'/usr/bin/python3','-B','-c',probe,base64.b64encode(json.dumps(cfg).encode()).decode()]))
 closed=not info['render_enabled'] and not info['v15_enabled'] and info['private_root_empty']
 if window.startswith('closed') and not closed:raise ValueError('closed_flags_differ')
 if window=='enabled' and not (info['render_enabled'] and info['v15_enabled'] and info['private_root_matches']):raise ValueError('enabled_flags_differ')
 print(json.dumps({'readonly':True,'runtime_verified':True,'compose_verified':True,'actual_runtime':actual,
  'compose_sha256':expected,'window_state':window,'submission_gates_closed':closed,'activity':a,
  'data_free_bytes':activity['free_bytes'],**info,'remote_files_written':False,'render_started':False}),flush=True)
except Exception as exc:
 print(json.dumps({'readonly':True,'inspection_failed':True,'failed_stage':phase,'exception_type':type(exc).__name__,
  'remote_files_written':False,'render_started':False}),flush=True);sys.exit(2)
'''

def inspect_runtime(cfg):
    cfg={**cfg,'closed_override_sha256':sha(override(cfg['runtime']['image'],False).encode())}
    out=BASE/('execution-fix-inspect-'+uuid.uuid4().hex);out.mkdir(parents=True,exist_ok=False)
    with stage('room.v15.execution_review','readonly_runtime_ssh'):
        try:
            reply=subprocess.run(['ssh','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-p','7777',
                'zhaojy@172.25.76.201','python3 -B -c '+shlex.quote(READONLY_HOST)],input=json.dumps(cfg),
                text=True,encoding='utf-8',stdout=subprocess.PIPE,timeout=240)
            result=json.loads(reply.stdout)
        except (OSError,ValueError,subprocess.TimeoutExpired) as exc:
            (out/'inspection-unknown.json').write_text(json.dumps({'exception_type':type(exc).__name__,'retry':False}),encoding='utf-8')
            raise RuntimeError('Read-only inspection unknown; no automatic retry') from None
        result['trace_id']=current_context().get('trace_id')
        path=out/'runtime.json';path.write_text(json.dumps(result,indent=2),encoding='utf-8')
        if reply.returncode or result.get('runtime_verified') is not True:raise RuntimeError('Read-only inspection failed; inspect '+str(path)+'; no retry')
        return {'report':str(path),'receipt_sha256':sha(path.read_bytes()),**result}

def prepare(cfg):
    from experiments.story18_package import verify_sources
    frozen=verify_sources(ROOT)
    if MODULE in frozen['source_files']:raise ValueError('Cannot patch frozen engine')
    source=(ROOT/MODULE).read_bytes().replace(b'\r\n',b'\n')
    manifest,raw=candidate(cfg,source)
    out=BASE/('execution-fix-review-'+uuid.uuid4().hex);out.mkdir(parents=True,exist_ok=False)
    (out/'candidate.tar.gz').write_bytes(raw)
    params={'installation':manifest['installation'],'files':cfg['files'],'private_root':PRIVATE_ROOT,
        'trace_id':current_context().get('trace_id')}
    args=cpu_command(manifest['image'],params)
    (out/'cpu-trial.review.py').write_text(CPU_SOURCE,encoding='utf-8')
    (out/'cpu-trial-command.review.json').write_text(json.dumps({'executable':False,'timeout_seconds':180,'arguments':args},indent=2),encoding='utf-8')
    build={'executable':False,'expected_base_image_id':cfg['runtime']['image_id'],'candidate_image':manifest['image'],
        'arguments_template':['docker','build','--pull=false','--network=none','-f',
            '<NEW_VERIFIED_RELEASE_DIRECTORY>/Dockerfile.review','-t',manifest['image'],'<NEW_VERIFIED_RELEASE_DIRECTORY>'],
        'timeout_seconds':300,'requires':['fresh_closed_runtime','fresh_verified_backup','original_maintenance_lock',
            'base_tag_id_recheck','candidate_tag_absent','exact_three_regular_archive_entries','explicit_cpu_build_trial_approval']}
    deployment={'executable':False,'actual_closed_runtime':None,'actual_closed_compose_sha256':None,
        'candidate_image_id':None,'backup_receipt_sha256':None,'cpu_receipt_sha256':None,
        'target_service':'app-server','database_restore_allowed':False,'gpu_task_allowed':False,
        'blocked_by':['closed_runtime_not_yet_inspected','new_backup_not_yet_bound','cpu_trial_not_yet_executed','app_update_not_approved'],
        'switch_template':'preserve verified closed Compose order; append image-only closed-gate override; up app-server --no-deps --no-build --force-recreate --pull never',
        'rollback_template':'same verified closed Compose order; append verified NEW backup rollback-image override; application only',
        'failure_policy':'before_switch_stop; after_switch_recheck_idle_and_original_lock_before_application_rollback; unknown_stop_no_retry'}
    for name,value in [('build-command.review.json',build),('deployment.review.json',deployment)]:
        (out/name).write_text(json.dumps(value,indent=2),encoding='utf-8')
    review={'scope':'prepare_only_no_remote_execution','candidate_sha256':sha(raw),'candidate_image':manifest['image'],
        'base_image_id':cfg['runtime']['image_id'],'changed_files':manifest['changed_files'],
        'known_enabled_runtime':cfg['enabled_runtime'],'enable_receipt_sha256':ENABLE_SHA,
        'cpu_budget':{'cpus':2,'memory_gib':4,'tmpfs_mib':512,'timeout_seconds':180,'gpu':False},
        'output_storage_budget':'two_output_copies_plus_packages; frozen engine max output 5GiB; reserve >=12GiB',
        'build_budget':{'network':False,'pull':False,'install':False,'timeout_seconds':300},
        'required_gates':['fresh_closed_runtime_and_compose_hashes','fresh_protected_inputs_and_idle_probe',
            'new_backup_bound_to_closed_runtime_and_failed_job_evidence','original_gpu_lock_same_inode',
            'separate_candidate_build_cpu_trial_approval','actual_candidate_image_id_and_cpu_receipt',
            'separate_app_server_switch_and_application_rollback_approval'],
        'backup_bound':False,'cpu_trial_executed':False,'deployment_approved':False,'render_authorized':False,
        'deployment_executable':False,'rollback_scope':'same_closed_compose_application_image_only_no_database_restore',
        'files_sha256':{name:sha((out/name).read_bytes()) for name in ('candidate.tar.gz','cpu-trial.review.py',
            'cpu-trial-command.review.json','build-command.review.json','deployment.review.json')},
        'generator_sha256':sha(Path(__file__).read_bytes()),'readonly_host_sha256':sha(READONLY_HOST.encode())}
    path=out/'review.json';path.write_text(json.dumps(review,indent=2),encoding='utf-8')
    (out/'审核单.md').write_text('# 目录适配补丁审核（阻塞草稿）\n\n仅替换新版任务适配层，不改变冻结火烟、R3/V1或扫描资产。\n\n'
        '当前缺少新关闭窗口回执、新备份和候选CPU试跑回执。本包不可直接部署；旧批准、旧计划不可复用。\n\n'
        'CPU试跑：2核、4GiB内存、512MiB临时盘、180秒；无网络、无GPU、数据盘只读。必须实际运行冻结引擎CPU准备，而非只验证组包。\n\n'
        '构建：仅既有镜像COPY适配层，不拉取、不联网、不安装依赖。候选实际镜像ID须另行记录。\n\n'
        '最终仅app-server切换并保持提交关闭；失败仅在无活动任务且原锁通过时应用级回退，不恢复数据库。全部执行命令待新证据绑定后生成。\n',encoding='utf-8')
    return {'review':str(path),'review_sha256':sha(path.read_bytes()),'candidate':str(out/'candidate.tar.gz'),
        'candidate_sha256':sha(raw),'deployment_executable':False,'remote_files_written':False,'render_started':False}

def validate_closed(cfg,value):
    base=cfg['runtime'];actual=value.get('actual_runtime',{});paths=actual.get('compose_files','').split(',')
    names=base['compose_files'].split(',')
    if (value.get('mode')!='close' or value.get('window_configured') is not True
            or value.get('render_enabled') is not False or value.get('rollback_to_closed') is not False
            or value.get('gpu_task_submitted') is not False or value.get('database_modified') is not False
            or any(actual.get(k)!=v for k,v in base.items() if k!='compose_files')
            or len(paths)!=8 or paths[:-1]!=names or value.get('base_compose_files')!=names
            or value.get('base_compose_sha256')!=cfg['compose_sha256']):
        raise ValueError('Successful closed eight-Compose window required')
    import re
    if not re.fullmatch('/home/zhaojy/burnroom-prod/v15-window-[a-f0-9]{32}/close.yml',paths[-1]):
        raise ValueError('Unexpected closed override')
    expected={**cfg['compose_sha256'],paths[-1]:sha(override(base['image'],False).encode())}
    if value.get('compose_sha256')!=expected:raise ValueError('Closed Compose hashes differ')
    return actual,expected

def prepare_closed(cfg,path,receipt_sha):
    from tools.integration.room8_v15_backup import HELPER_SHA
    from tools.integration.room8_v15_patch_materials import BACKUP_PREFIX,FAILED_JOBS
    from tools.integration.v15_backup_payload import HOST as BACKUP_HOST
    path=Path(path).resolve()
    if not path.is_relative_to(BASE.resolve()) or sha(path.read_bytes())!=receipt_sha:
        raise ValueError('Closed receipt path or SHA differs')
    value=json.loads(path.read_text(encoding='utf-8'));actual,hashes=validate_closed(cfg,value)
    inspection=BASE/'execution-fix-inspect-9f457f78d9f74bddb935649cabc2446f/runtime.json'
    inspection_sha='ce9e54d16fb1a6f999e001c664d29b624cdd6753f047e4acbcc55cb3d198c2bf'
    if sha(inspection.read_bytes())!=inspection_sha:raise ValueError('Failed task inspection changed')
    observed=json.loads(inspection.read_text(encoding='utf-8'))
    if (observed.get('runtime_verified') is not True or observed.get('failed_job_state')!='failed'
            or observed.get('actual_runtime')!=cfg['enabled_runtime']):raise ValueError('Inspection binding differs')
    files=dict(cfg['files']);failed=observed['failed_job_sha256']
    if set(failed)!={'status.json','config_snapshot.json','api_failure.json','v15_engine.log'}:
        raise ValueError('Missing failed task hashes')
    import re
    for name,h in failed.items():
        if not re.fullmatch('[a-f0-9]{64}',h):raise ValueError('Invalid failed task hash')
        files['KK-EEz16cmU14/rooms/Room8/render_jobs/'+FAILED_JOB+'/'+name]=h
    helper=(ROOT/'deploy/scripts/prepare_deploy.sh').read_bytes()
    if sha(helper)!=HELPER_SHA or b'\r' in helper:raise ValueError('Backup helper changed')
    result=prepare(cfg);out=Path(result['review']).parent
    request={'expected_runtime':actual,'compose_sha256':hashes,'python':'/usr/bin/python3',
        'files':files,'activity_probe':cfg['activity_probe'],'backup_helper':base64.b64encode(helper).decode(),
        'backup_helper_sha256':HELPER_SHA,'failed_jobs':list(FAILED_JOBS),
        'trace_id':current_context().get('trace_id')}
    source=BACKUP_PREFIX+'\nexec(compile('+repr(BACKUP_HOST)+",'reviewed_backup','exec'),{})\n"
    compile(source,'bound-backup-host','exec')
    (out/'backup-request.review.json').write_text(json.dumps(request,indent=2),encoding='utf-8')
    (out/'backup-host.review.py').write_text(source,encoding='utf-8')
    compose=['docker','compose','--project-directory',actual['working_dir'],'-p',actual['project']]
    for name in actual['compose_files'].split(','):compose+=['-f',name]
    tail=['up','-d','--no-deps','--no-build','--force-recreate','--pull','never','app-server']
    deployment={'executable':False,'expected_runtime':actual,'compose_sha256':hashes,
        'deploy_arguments_template':compose+['-f','<NEW_REVIEWED_RELEASE>/closed-image.override.yml']+tail,
        'rollback_arguments_template':compose+['-f','<NEW_VERIFIED_BACKUP>/rollback-image.override.yml']+tail,
        'rollback_scope':'application_only_no_database_restore','gpu_authorized':False,
        'blocked_by':['new_backup_receipt','candidate_cpu_trial_and_actual_image_id','explicit_app_update_approval']}
    (out/'bound-deployment.review.json').write_text(json.dumps(deployment,indent=2),encoding='utf-8')
    bound={'scope':'closed_window_bound_backup_review_only','closed_receipt':str(path),
        'closed_receipt_sha256':receipt_sha,'inspection_sha256':inspection_sha,
        'candidate_sha256':result['candidate_sha256'],'initial_review_sha256':result['review_sha256'],
        'expected_runtime':actual,'compose_sha256':hashes,'backup_executed':False,
        'backup_scope':'database_dump_8_compose_current_app_rollback_selected_v1_v15_and_3_failed_jobs',
        'protected_files_minimum':29,'full_data_volume_backup':False,'database_restore_tested':False,
        'cpu_trial_executed':False,'deployed':False,'gpu_used':False,
        'files_sha256':{n:sha((out/n).read_bytes()) for n in ('backup-request.review.json',
            'backup-host.review.py','bound-deployment.review.json')},'generator_sha256':sha(Path(__file__).read_bytes())}
    target=out/'closed-bound-review.json';target.write_text(json.dumps(bound,indent=2),encoding='utf-8')
    (out/'新备份审核单.md').write_text('# 新备份审核（尚未执行）\n\n已绑定实际关闭窗口的八份Compose及当前f9c73846镜像。\n\n'
        '拟执行范围：再次检查无活动任务、安装/输入及Compose；新建私有备份目录，保存数据库dump、八份Compose、当前应用回退标签及29份指定V1/V15和三次失败任务证据。\n\n'
        '不重启服务、不切换镜像、不渲染、不恢复数据库、不删除历史文件。不是全数据卷备份，也没有数据库恢复测试。\n\n'
        '本审核仅申请新备份；候选构建/CPU试跑、部署及新GPU任务分别审核。取得明确批准后再生成单次执行计划。\n',encoding='utf-8')
    return {'review':str(target),'review_sha256':sha(target.read_bytes()),'closed_window_bound':True,
        'candidate_sha256':result['candidate_sha256'],'backup_executed':False,'deployed':False,'render_started':False}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--inspect-runtime',action='store_true')
    parser.add_argument('--closed-receipt',type=Path);parser.add_argument('--receipt-sha');args=parser.parse_args(argv)
    if bool(args.closed_receipt)!=bool(args.receipt_sha) or (args.inspect_runtime and args.closed_receipt):
        parser.error('Use either read-only inspection or a closed receipt with SHA')
    with bind_context(trace_id='v15-execution-review-'+uuid.uuid4().hex,sink=JsonlSink(ROOT/'data/logs/v15-execution-review')):
        with stage('room.v15.execution_review','validate_or_prepare'):
            cfg=configuration()
            result=(inspect_runtime(cfg) if args.inspect_runtime else prepare_closed(cfg,args.closed_receipt,args.receipt_sha)
                if args.closed_receipt else prepare(cfg))
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True);return result

if __name__=='__main__':main()
