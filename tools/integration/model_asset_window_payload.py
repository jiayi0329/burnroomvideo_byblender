"""Inert environment-only asset acceptance window; no upload or build requests."""
import ast
from tools.integration.model_asset_update_payload import PREFIX, HELPERS

_names = {'verify_sources', 'closed_gates', 'range_check', 'old_http'}
_nodes = [n for n in ast.parse(PREFIX).body if isinstance(n, ast.FunctionDef) and n.name in _names]
if {n.name for n in _nodes} != _names:
    raise ValueError('Maintained readonly acceptance helpers changed')
READONLY = '\n\n'.join(ast.get_source_segment(PREFIX, n) for n in _nodes)

HOST = r'''
import base64,fcntl,hashlib,json,os,re,signal,subprocess,sys,time,urllib.request
from pathlib import Path
cfg=json.load(sys.stdin);m=cfg['manifest'];phase='initial';phase_started=time.monotonic()
events=[];http_checks=[];lock=None;target=Path(cfg['remote_directory']);data_mount=None;transition=False;http_operation=None;owned=False
os.umask(0o077)
if hasattr(signal,'SIGHUP'):signal.signal(signal.SIGHUP,signal.SIG_IGN)
def require(ok):
 if not ok:raise ValueError('asset_window_guard_rejected')
def end_stage(outcome):
 if events and 'result' not in events[-1]:events[-1].update(result=outcome,duration_ms=round((time.monotonic()-phase_started)*1000,3))
def note(name):
 global phase,phase_started
 end_stage('success');phase=name;phase_started=time.monotonic();events.append({'stage':name,'ts':time.time()})
 print('[model-asset-window] '+name,file=sys.stderr,flush=True)
def finish(result):
 end_stage('success' if result.get('window_configured') else 'failure')
 result.update(mode=cfg['mode'],trace_id=cfg['trace_id'],events=events,http_checks=http_checks,
  gpu_used=False,render_started=False,asset_imported=False,cpu_build_started=False,database_modified=False)
 if owned:
  path=target/('window-'+cfg['mode']+'-receipt.json');path.write_text(json.dumps(result,indent=2));result['remote_receipt']=str(path)
 print(json.dumps(result),flush=True)
''' + '\n' + HELPERS + '\n' + READONLY + r'''
def identity(actual,mount,extra):
 return mount==data_mount and actual=={**m['runtime'],'compose_files':m['runtime']['compose_files']+extra}
def uploads_idle(container):
 code='import json;from pathlib import Path;rows=[json.loads(p.read_text()) for p in Path("/app/data/uploaded_assets").glob("asset-*/record.json")];print(json.dumps({"active":any(r["status"] in ("uploading","validating") for r in rows)}))'
 require(json.loads(command(['docker','exec',container,cfg['python'],'-B','-c',code]))['active'] is False)
def verify_gates(container,opened):
 expected={n:opened and n.startswith('MODEL_') for n in cfg['gates']}
 code='import json,os;print(json.dumps({n:os.getenv(n)=="1" for n in '+repr(cfg['gates'])+'}))'
 require(json.loads(command(['docker','exec',container,cfg['python'],'-B','-c',code]))==expected)
def verify_api(opened):
 old_http()
 value=get('/api/model-assets/options','model_asset_options')
 require(value['upload_enabled'] is opened and value['delete_enabled'] is opened and value['cpu_obj_processing_enabled'] is opened and value['render_enabled'] is False)
 require(value['scene_build']['api_available'] is True and value['scene_build']['submission_enabled'] is opened)
 require(isinstance(get('/api/model-assets','model_assets')['assets'],list))
def owned_files():
 require(target.resolve(strict=True)==target)
 for name,text in cfg['overrides'].items():require((target/name).resolve(strict=True)==target/name and (target/name).read_text()==text)
try:
 require(cfg['approval_scope']=='approved_limited_asset_environment_window')
 require(cfg['mode'] in ('open','close'))
 require(target.parent==Path(m['runtime']['working_dir']).parent and re.fullmatch(r'model-asset-window-[a-f0-9]{32}',target.name))
 note('verify_actual_runtime_sources_and_inputs')
 container,actual,data_mount,running=inspect_app();require(running)
 expected_extra='' if cfg['mode']=='open' else ','+str(target/'open.yml')
 require(identity(actual,data_mount,expected_extra));compose_files_unchanged();activity(container);uploads_idle(container);verify_sources(container,m['sources']);verify_gates(container,cfg['mode']=='close')
 note('acquire_original_maintenance_lock')
 path=Path(data_mount)/'.room_animation_gpu.lock';require(path.resolve(strict=True)==path and path.stat().st_ino==cfg['lock_inode'])
 lock=path.open('r');require(os.fstat(lock.fileno()).st_ino==cfg['lock_inode']);fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
 activity(container);uploads_idle(container)
 require(command(['docker','image','inspect','--format','{{.Id}}',m['runtime']['image']])==m['runtime']['image_id'])
 if cfg['mode']=='open':
  note('fresh_resources_and_closed_api')
  require(not command(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader,nounits']))
  resources=json.loads(command(['docker','exec',container,cfg['python'],'-B','-c','import json,shutil;from pathlib import Path;print(json.dumps({"free":shutil.disk_usage("/app/data").free,"memory":int(next(x for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:")).split()[1])*1024}))']))
  require(resources['free']>=cfg['budget']['minimum_free_bytes'] and resources['memory']>=cfg['budget']['memory_limit_bytes']+2*1024**3)
  verify_api(False)
  note('create_separate_environment_overrides')
  require(not target.exists());target.mkdir(mode=0o700);owned=True
  for name,text in cfg['overrides'].items():
   require(name in ('open.yml','close.yml'))
   with (target/name).open('x') as stream:stream.write(text)
 else:
  note('verify_owned_open_window_receipt')
  owned_files();require(digest(target/'window-open-receipt.json')==cfg['open_remote_receipt_sha256']);owned=True
 note('last_activity_and_identity_recheck')
 container,actual,mount,running=inspect_app();require(running and identity(actual,mount,expected_extra))
 compose_files_unchanged();owned_files();activity(container);uploads_idle(container);verify_sources(container,m['sources']);verify_gates(container,cfg['mode']=='close')
 chosen=target/(cfg['mode']+'.yml')
 note('recreate_app_server_environment_only');transition=True
 command(compose(chosen),timeout=180)
 note('readonly_window_and_historical_acceptance');verify_api(cfg['mode']=='open')
 container,actual,mount,running=inspect_app();require(running and identity(actual,mount,','+str(chosen)))
 compose_files_unchanged();owned_files();activity(container);uploads_idle(container);verify_sources(container,m['sources']);verify_gates(container,cfg['mode']=='open')
 note('verified')
 finish({'window_configured':True,'actual_runtime':actual,'opened_at_epoch':time.time() if cfg['mode']=='open' else cfg['opened_at_epoch'],'window_id':cfg['window_id'],'plan_sha256':cfg['plan_sha256'],'rollback_to_closed':False,'v15_job_id':cfg['v15_job_id'],'v15_video_sha':cfg['v15_video_sha']})
except Exception as exc:
 end_stage('failure');result={'window_configured':False,'failed_stage':phase,'exception_type':type(exc).__name__,'command_exit_code':getattr(exc,'returncode',None),'transition_attempted':transition,'rollback_to_closed':False}
 if transition:
  try:
   note('guarded_reclose_environment_only');owned_files();compose_files_unchanged()
   container,actual,mount,running=inspect_app(stopped=True)
   require(any(identity(actual,mount,e) for e in ('',','+str(target/'open.yml'),','+str(target/'close.yml'))))
   activity(container if running else None)
   if running:uploads_idle(container)
   command(compose(target/'close.yml'),timeout=180);verify_api(False)
   container,actual,mount,running=inspect_app();require(running and identity(actual,mount,','+str(target/'close.yml')))
   verify_sources(container,m['sources']);verify_gates(container,False);activity(container);uploads_idle(container)
   result['rollback_to_closed']=True
  except Exception as error:result.update(manual_review_required=True,rollback_failed_stage=phase,rollback_exception_type=type(error).__name__)
 finish(result);sys.exit(2)
finally:
 if lock:lock.close()
'''
