"""App-only switch to the already CPU-validated image; inert on import."""
import ast
from tools.integration.v15_deploy_payload import HOST as PREVIOUS_HOST

# Reuse the previously accepted read-only HTTP/asset/Compose helpers without
# executing the old deployment's upload/build/top-level state machine.
_NAMES={'command','digest','inspect_app','compose_files_unchanged','activity','compose',
        'get','wait_api','smoke','video_head','asset_bytes'}
_TREE=ast.parse(PREVIOUS_HOST)
_FUNCTIONS=[n for n in _TREE.body if isinstance(n,ast.FunctionDef) and n.name in _NAMES]
if {n.name for n in _FUNCTIONS}!=_NAMES:
    raise ValueError('Reviewed deployment helpers changed')
HELPERS='\n\n'.join(ast.get_source_segment(PREVIOUS_HOST,n) for n in _FUNCTIONS)

PREFIX=r'''
import base64,fcntl,hashlib,json,os,signal,subprocess,sys,time,urllib.request,uuid
from datetime import datetime,timezone
from pathlib import Path
cfg=json.load(sys.stdin);m=cfg['manifest'];phase='initial_checks';target=None;transition=False;events=[];http_checks=[];lock=None;data_mount=None
os.umask(0o077)
if hasattr(signal,'SIGHUP'):signal.signal(signal.SIGHUP,signal.SIG_IGN)
def require(ok):
 if not ok:raise ValueError('app_update_guard_rejected')
def note(name):
 global phase
 phase=name;events.append({'stage':name,'ts':datetime.now(timezone.utc).isoformat()})
 print('[v15-patch-update] '+name,file=sys.stderr,flush=True)
def finish(result):
 result.update(trace_id=cfg['trace_id'],events=events,http_checks=http_checks,
  cpu_receipt_sha256=cfg['cpu_receipt_sha256'],backup_receipt_sha256=cfg['backup_receipt_sha256'],
  gpu_used=False,database_modified=False,gpu_tasks_authorized=False,public_deployment_authorized=False)
 if target:
  path=target/'deployment-receipt.json';path.write_text(json.dumps(result,indent=2));result['remote_receipt']=str(path)
 print(json.dumps(result),flush=True)
def verify_install(container,expected):
 source='import hashlib,json;from pathlib import Path;print(json.dumps({p:hashlib.sha256((Path("/app")/p).read_bytes()).hexdigest() for p in '+repr(list(expected))+'}))'
 require(json.loads(command(['docker','exec',container,'/usr/bin/python3','-B','-c',source]))==expected)
def closed_options():
 value=get('/api/room-jobs/options','closed_gates')
 profile=value['profiles']['v15']
 require(value['render_enabled'] is False and profile['enabled'] is False and profile['private_inputs_configured'] is False)
def verify_backup_and_cpu():
 backup=Path(m['backup_directory']);require(backup.resolve(strict=True)==backup and backup.parent==Path('/data/zhaojy/burnroom-data/deploy-backups'))
 note('verify_backup_receipt_bytes_and_content')
 require(digest(backup/'backup-receipt.json')==cfg['remote_backup_receipt_sha256'])
 require(json.loads((backup/'backup-receipt.json').read_text())==m['backup_receipt'])
 note('verify_backup_artifact_bytes')
 for name,h in m['backup_receipt']['sha256'].items():
  require(Path(name).name==name and digest(backup/name)==h)
 cpu=Path(cfg['remote_cpu_receipt'])
 require(cpu.resolve(strict=True)==cpu and cpu.parent.parent==Path('/home/zhaojy/burnroom-prod') and cpu.parent.name.startswith('v15-launch-fix-trial-'))
 note('verify_cpu_receipt_bytes_and_content')
 require(digest(cpu)==cfg['remote_cpu_receipt_sha256'] and json.loads(cpu.read_text())==cfg['remote_cpu_content'])
 note('verify_base_rollback_and_candidate_image_ids')
 require(command(['docker','image','inspect','--format','{{.Id}}',m['base_image_tag']])==m['base_image_id'])
 require(command(['docker','image','inspect','--format','{{.Id}}',m['runtime']['image']])==m['base_image_id'])
 require(command(['docker','image','inspect','--format','{{.Id}}',m['image']])==m['image_id'])
'''

BODY=r'''
try:
 require(cfg['scope']=='app_server_patch_only_and_guarded_rollback')
 note('verify_original_runtime_closed_gates_and_inputs')
 container,actual,data_mount,running=inspect_app();require(running and actual==m['runtime'])
 compose_files_unchanged();activity(container);closed_options();verify_install(container,m['old_source_sha256'])
 note('acquire_original_maintenance_lock')
 path=Path(data_mount)/'.room_animation_gpu.lock';require(path.resolve(strict=True)==path)
 lock=path.open('r');fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
 activity(container)
 note('verify_actual_backup_cpu_receipt_and_image_ids')
 verify_backup_and_cpu()
 note('create_separate_image_override_directory')
 require(len(cfg['request_id'])==32 and all(c in '0123456789abcdef' for c in cfg['request_id']))
 proposed=Path('/home/zhaojy/burnroom-prod')/('v15-patch-update-'+cfg['request_id'])
 require(proposed.parent.resolve()==Path(m['runtime']['working_dir']).parent.resolve() and not proposed.exists())
 proposed.mkdir(mode=0o700);target=proposed
 override=target/'app-image.override.review.yml'
 with override.open('x') as stream:stream.write(cfg['override'])
 note('last_runtime_activity_and_image_checks')
 container,actual,mount_now,running=inspect_app();require(running and actual==m['runtime'] and mount_now==data_mount)
 compose_files_unchanged();activity(container);closed_options();verify_backup_and_cpu()
 expected='services:\n  app-server:\n    image: '+m['image']+'\n    environment:\n      ROOM_JOB_RENDER_ENABLED: "0"\n      ROOM_JOB_V15_ENABLED: "0"\n      ROOM_JOB_V15_INPUT_ROOT: ""\n'
 require(override.read_text()==expected and cfg['override']==expected)
 transition=True;note('recreate_app_server_only_no_build_no_pull')
 command(compose(override),timeout=180)
 note('readonly_live_acceptance')
 smoke(True);closed_options()
 container,actual,mount_now,running=inspect_app()
 require(running and mount_now==data_mount and actual['image']==m['image'] and actual['image_id']==m['image_id'])
 require(actual['project']==m['runtime']['project'] and actual['working_dir']==m['runtime']['working_dir'])
 require(actual['compose_files']==m['runtime']['compose_files']+','+str(override))
 compose_files_unchanged();activity(container);verify_install(container,m['source_sha256'])
 note('verified')
 finish({'deployed':True,'deployment_approved':True,'image':m['image'],'image_id':m['image_id'],
  'compose_files':actual['compose_files'],'inputs_unchanged':True,'production_endpoint_verified':True,
  'source_sha256':m['source_sha256'],'rollback_performed':False,'render_enabled':False})
except Exception as exc:
 failure={'deployed':False,'deployment_approved':True,'failed_stage':phase,'exception_type':type(exc).__name__,
  'command_exit_code':getattr(exc,'returncode',None),'transition_attempted':transition,'rollback_performed':False}
 if transition:
  try:
   note('guard_application_only_rollback')
   compose_files_unchanged();verify_backup_and_cpu()
   current,actual,mount_now,running=inspect_app(stopped=True)
   require(mount_now==data_mount and actual['image_id'] in (m['base_image_id'],m['image_id']))
   require(actual['project']==m['runtime']['project'] and actual['working_dir']==m['runtime']['working_dir'])
   require(actual['image'] in (m['runtime']['image'],m['image']))
   require(actual['compose_files'] in (m['runtime']['compose_files'],m['runtime']['compose_files']+','+str(override)))
   activity(current if running else None)
   rollback=Path(m['backup_directory'])/'rollback-image.override.yml'
   require(digest(rollback)==m['backup_receipt']['sha256']['rollback-image.override.yml'])
   note('rollback_app_server_only')
   command(compose(rollback),timeout=180)
   smoke(True);closed_options()
   current,actual,mount_now,running=inspect_app()
   require(running and actual['image_id']==m['base_image_id'] and actual['image']==m['base_image_tag'] and mount_now==data_mount)
   require(actual['compose_files']==m['runtime']['compose_files']+','+str(rollback))
   compose_files_unchanged();activity(current);verify_install(current,m['old_source_sha256'])
   failure.update(rollback_performed=True,rollback_verified=True)
  except Exception as rollback_error:
   failure.update(rollback_requires_review=True,rollback_failed_stage=phase,rollback_exception_type=type(rollback_error).__name__)
 finish(failure);sys.exit(2)
finally:
 if lock:lock.close()
'''

HOST=PREFIX+'\n'+HELPERS+'\n'+BODY
