"""App-only switch/guarded rollback payload. Inert on import."""
import ast
from tools.integration.v15_deploy_payload import HOST as PREVIOUS_HOST
from tools.integration.v15_backup_payload import ACTIVITY_PROBE

NAMES={'command','digest','inspect_app','compose_files_unchanged','activity','compose','get','wait_api','video_head'}
functions=[n for n in ast.parse(PREVIOUS_HOST).body if isinstance(n,ast.FunctionDef) and n.name in NAMES]
if {n.name for n in functions}!=NAMES:raise ValueError('Maintained deployment helpers changed')
HELPERS='\n\n'.join(ast.get_source_segment(PREVIOUS_HOST,n) for n in functions)

# Preserve the existing source/render checks and additionally detect CPU jobs.
ACTIVITY=("import contextlib,io,json\nstream=io.StringIO()\nwith contextlib.redirect_stdout(stream):exec("+repr(ACTIVITY_PROBE)+",{})\n"
          "result=json.loads(stream.getvalue())\n"+r'''
from pathlib import Path
for path in Path('/app/data/uploaded_assets').glob('*/scene_builds/*/status.json'):
 result['activity']['status_files_checked']+=1
 try:
  if path.is_symlink() or path.stat().st_size>1048576:raise ValueError()
  value=json.loads(path.read_text())
  if value.get('state') not in ('created','preparing','awaiting_visual_review','failed','interrupted'):raise ValueError()
  if value['state'] in ('created','preparing'):result['activity']['active_tasks'].append({'kind':'cpu_scene_build'})
 except Exception:result['activity']['invalid_status_files']+=1
for path in Path('/proc').glob('[0-9]*/cmdline'):
 try:
  parts=path.read_bytes().split(bytes([0]))
  if any(p==b'backend.cli.run_model_build' or p.endswith(b'/run_model_build.py') for p in parts):result['activity']['render_processes']+=1
 except OSError:pass
print(json.dumps(result))
''')

PREFIX=r'''
import base64,fcntl,hashlib,json,os,re,signal,subprocess,sys,time,urllib.request,uuid
from pathlib import Path
cfg=json.load(sys.stdin);m=cfg['manifest'];phase='configuration';target=None;transition=False;events=[];http_checks=[];lock=None;data_mount=None;http_operation=None;phase_started=time.monotonic()
os.umask(0o077)
if hasattr(signal,'SIGHUP'):signal.signal(signal.SIGHUP,signal.SIG_IGN)
def require(ok):
 if not ok:raise ValueError('app_only_update_guard_rejected')
def close_stage(outcome):
 if events and 'result' not in events[-1]:events[-1].update(result=outcome,duration_ms=round((time.monotonic()-phase_started)*1000,3))
def note(name):
 global phase,http_operation,phase_started
 close_stage('success');phase=name;phase_started=time.monotonic();http_operation=None;events.append({'stage':name,'ts':time.time()})
 print('[model-asset-update] '+name,file=sys.stderr,flush=True)
def finish(result):
 close_stage('success' if result.get('deployed') or result.get('rollback_verified') else 'failure')
 result.update(trace_id=cfg['trace_id'],events=events,http_checks=http_checks,gpu_used=False,database_modified=False,
               render_started=False,new_asset_imported=False,cpu_receipt_sha256=cfg['cpu_receipt_sha256'])
 if target:
  path=target/'deployment-receipt.json';path.write_text(json.dumps(result,indent=2));result['remote_receipt']=str(path)
 print(json.dumps(result),flush=True)
def verify_sources(container,expected):
 code='import hashlib,json;from pathlib import Path;root=Path("/app");print(json.dumps({n:hashlib.sha256((root/n).read_bytes()).hexdigest() if (root/n).is_file() else None for n in '+repr(list(expected))+'}))'
 require(json.loads(command(['docker','exec',container,cfg['python'],'-B','-c',code]))==expected)
def closed_gates(container):
 code='import os,json;print(json.dumps({n:os.getenv(n)=="1" for n in '+repr(cfg['gates'])+'}))'
 require(all(v is False for v in json.loads(command(['docker','exec',container,cfg['python'],'-B','-c',code])).values()))
def evidence():
 backup=Path(m['backup_directory']);require(backup.parent==Path('/data/zhaojy/burnroom-data/deploy-backups') and backup.resolve(strict=True)==backup)
 require(digest(backup/'backup-receipt.json')==cfg['backup_receipt_sha256'])
 require(json.loads((backup/'backup-receipt.json').read_text())==m['backup'])
 for name,sha in m['backup']['sha256'].items():require(Path(name).name==name and digest(backup/name)==sha)
 cpu=Path(cfg['remote_cpu_receipt'])
 require(cpu.resolve(strict=True)==cpu and cpu.parent.parent==Path(m['runtime']['working_dir']).parent and re.fullmatch(r'model-asset-batch-[a-f0-9]{32}',cpu.parent.name))
 require(digest(cpu)==cfg['remote_cpu_receipt_sha256'] and json.loads(cpu.read_text())==cfg['remote_cpu_content'])
 for tag,expected in ((m['runtime']['image'],m['base_image_id']),(m['base_image_tag'],m['base_image_id']),(m['image'],m['image_id'])):
  require(command(['docker','image','inspect','--format','{{.Id}}',tag])==expected)
def range_check(path,label):
 global http_operation
 http_operation=label
 request=urllib.request.Request('http://127.0.0.1:8000'+path,headers={'X-Trace-ID':cfg['trace_id'],'Range':'bytes=0-0'})
 with urllib.request.urlopen(request,timeout=8) as response:
  require(response.status==206 and len(response.read(2))==1 and re.fullmatch(r'bytes 0-0/[1-9][0-9]*',response.headers.get('Content-Range','')))
  require(response.headers.get('X-Trace-ID')==cfg['trace_id'] and bool(response.headers.get('X-Request-ID')))
  http_checks.append({'operation':label,'status':206,'trace_id':cfg['trace_id'],'request_id':response.headers['X-Request-ID']})
def old_http():
 cfg['accept_v15']=True;wait_api()
 options=get('/api/room-jobs/options','closed_render_options')
 require(options['render_enabled'] is False and options['direct_final_enabled'] is False and options['profiles']['v15']['enabled'] is False)
 if 'v15_controlled' in options['profiles']:require(options['profiles']['v15_controlled']['enabled'] is False)
 sources=get('/api/room-jobs/sources','sources')['sources']
 require(any(s['scene_code']=='KK-EEz16cmU14' and s['room_id']=='Room8' and s['asset_version']=='20261102T025550Z-7f677509' for s in sources))
 query='?scene_code=KK-EEz16cmU14&room_id=Room8'
 prefix='/api/room-jobs/20261105T040552Z_91f5fb7d'
 job=get(prefix+query,'v1_job');require(job['technical_complete'] and job['video_available'] and job['total_frames']==576)
 report=get(prefix+'/report'+query,'v1_report');require(report['technical']['status']=='passed' and report['video']['status']=='verified')
 spatial=get(prefix+'/spatial-context'+query,'spatial_context')
 require(spatial['verified'] and len(spatial['boundary']['polygon_raw_xy'])==11 and len(spatial['members']['interior'])==13 and spatial['members']['boundary']==[32] and spatial['ignition']['device']==22)
 range_check(prefix+'/video'+query,'v1_range');video_head(prefix+'/video'+query)
 if not cfg.get('v15_job_id'):
  jobs=get('/api/room-jobs'+query+'&limit=100','history')['jobs']
  candidates=[j for j in jobs if j.get('style_preset')=='v15' and j.get('technical_complete') and j.get('video_available') and j.get('total_frames')==432]
  require(bool(candidates));cfg['v15_job_id']=candidates[0]['job_id']
 require(re.fullmatch(r'[A-Za-z0-9_-]{1,96}',cfg['v15_job_id']))
 prefix='/api/room-jobs/'+cfg['v15_job_id']
 job=get(prefix+query,'v15_job');require(job['technical_complete'] and job['video_available'] and job['total_frames']==432)
 report=get(prefix+'/report'+query,'v15_report');require(report['technical']['status']=='passed' and report['video']['status']=='verified')
 if cfg.get('v15_video_sha'):require(report['video']['sha256']==cfg['v15_video_sha'])
 else:cfg['v15_video_sha']=report['video']['sha256']
 range_check(prefix+'/video'+query,'v15_range');video_head(prefix+'/video'+query)
 http_checks[-1]['operation']='v15_video_head'
def new_http():
 options=get('/api/model-assets/options','model_asset_options')
 require(options['upload_enabled'] is False and options['delete_enabled'] is False and options['cpu_obj_processing_enabled'] is False and options['render_enabled'] is False)
 require(options['scene_build']['api_available'] is True and options['scene_build']['static_scan_available'] is True and options['scene_build']['submission_enabled'] is False)
 require(isinstance(get('/api/model-assets','model_assets')['assets'],list))
def identity_allowed(actual,mount):
 return (mount==data_mount and actual['project']==m['runtime']['project'] and actual['working_dir']==m['runtime']['working_dir']
  and actual['image_id'] in (m['base_image_id'],m['image_id']) and actual['image'] in (m['runtime']['image'],m['image'])
  and actual['compose_files'] in (m['runtime']['compose_files'],m['runtime']['compose_files']+','+str(target/'app-image.override.yml')))
'''

BODY=r'''
read_get=get
def get(path,label,range_request=False):
 global http_operation
 http_operation=label
 try:return read_get(path,label,range_request)
 except Exception as error:
  headers=getattr(error,'headers',{}) or {}
  http_checks.append({'operation':label,'status':getattr(error,'code',None),'event':'failure',
                      'request_id':headers.get('X-Request-ID'),'trace_id':headers.get('X-Trace-ID')})
  raise
try:
 require(cfg['scope']=='model_asset_app_update_and_guarded_rollback')
 note('verify_original_runtime_sources_and_closed_gates')
 container,actual,data_mount,running=inspect_app();require(running and actual==m['runtime'])
 compose_files_unchanged();activity(container);closed_gates(container);verify_sources(container,m['old_sources'])
 note('acquire_original_maintenance_lock')
 path=Path(data_mount)/'.room_animation_gpu.lock';require(path.resolve(strict=True)==path and path.stat().st_ino==cfg['lock_inode'])
 lock=path.open('r');require(os.fstat(lock.fileno()).st_ino==cfg['lock_inode']);fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
 note('verify_backup_cpu_receipt_and_candidate_image');evidence();activity(container)
 note('baseline_readonly_http');old_http()
 note('create_reviewed_overrides')
 require(re.fullmatch(r'[a-f0-9]{32}',cfg['request_id']))
 target=Path(m['runtime']['working_dir']).parent/('model-asset-update-'+cfg['request_id'])
 require(target.parent.resolve(strict=True)==target.parent and not target.exists());target.mkdir(mode=0o700)
 override=target/'app-image.override.yml';rollback=target/'rollback-image.override.yml'
 override.write_text(cfg['override']);rollback.write_text(cfg['rollback_override'])
 note('last_runtime_activity_and_closed_gate_checks')
 current,actual,mount_now,running=inspect_app();require(running and actual==m['runtime'] and mount_now==data_mount)
 compose_files_unchanged();activity(current);closed_gates(current);evidence()
 require(override.read_text()==cfg['override'] and rollback.read_text()==cfg['rollback_override'])
 note('recreate_app_server_only_no_build_no_pull');transition=True
 command(compose(override),timeout=180)
 note('readonly_live_acceptance');old_http();new_http()
 current,actual,mount_now,running=inspect_app()
 require(running and actual=={**m['runtime'],'image':m['image'],'image_id':m['image_id'],'compose_files':m['runtime']['compose_files']+','+str(override)} and mount_now==data_mount)
 compose_files_unchanged();activity(current);closed_gates(current);verify_sources(current,m['sources'])
 note('verified')
 finish({'deployed':True,'image':m['image'],'image_id':m['image_id'],'compose_files':actual['compose_files'],
         'readonly_acceptance_passed':True,'rollback_performed':False,'inputs_unchanged':True,'app_server_recreated':True})
except Exception as exc:
 close_stage('failure')
 failed={'deployed':False,'failed_stage':phase,'exception_type':type(exc).__name__,'command_exit_code':getattr(exc,'returncode',None),
         'failed_http_operation':http_operation,'http_status':getattr(exc,'code',None),
         'transition_attempted':transition,'rollback_attempted':False,'rollback_performed':False}
 if transition:
  try:
   note('guard_application_only_rollback');compose_files_unchanged();evidence()
   current,actual,mount_now,running=inspect_app(stopped=True);require(identity_allowed(actual,mount_now))
   activity(current if running else None)
   require(rollback.read_text()==cfg['rollback_override'])
   note('rollback_app_server_only');failed['rollback_attempted']=True;command(compose(rollback),timeout=180)
   failed['rollback_performed']=True
   old_http()
   current,actual,mount_now,running=inspect_app()
   require(running and actual=={**m['runtime'],'image':m['base_image_tag'],'compose_files':m['runtime']['compose_files']+','+str(rollback)} and mount_now==data_mount)
   compose_files_unchanged();activity(current);closed_gates(current);verify_sources(current,m['old_sources'])
   failed.update(rollback_performed=True,rollback_verified=True)
  except Exception as error:
   failed.update(rollback_requires_review=True,rollback_failed_stage=phase,rollback_exception_type=type(error).__name__)
 finish(failed);sys.exit(2)
finally:
 if lock:lock.close()
'''

HOST=PREFIX+'\n'+HELPERS+'\n'+BODY
