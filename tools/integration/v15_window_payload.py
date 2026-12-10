"""Inert, environment-only maintenance payload. No render POST or database write."""
HOST=r'''
import base64,fcntl,hashlib,json,os,subprocess,sys,time,urllib.request,uuid
from pathlib import Path
cfg=json.load(sys.stdin);phase='runtime_check';switched=False;target=None;lock=None;events=[];gpu_rows=[]
os.umask(0o077)
def note(name):
 global phase
 phase=name;events.append({'stage':name,'ts':time.time()})
 print('[v15-window] '+name,file=sys.stderr,flush=True)
def require(ok):
 if not ok:raise ValueError('window_guard_rejected')
def command(args,timeout=60):return subprocess.check_output(args,text=True,stderr=subprocess.PIPE,timeout=timeout).strip()
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def inspect_app():
 ids=command(['docker','ps','--filter','label=com.docker.compose.service=app-server','--filter','label=com.docker.compose.project='+cfg['runtime']['project'],'--format','{{.ID}}']).splitlines()
 require(len(ids)==1)
 raw=command(['docker','inspect','--format','{{json .Config.Labels}}|{{.Config.Image}}|{{.Image}}|{{json .Mounts}}',ids[0]])
 labels,image,image_id,mounts=raw.split('|',3);labels=json.loads(labels)
 actual={'image':image,'image_id':image_id,'compose_files':labels.get('com.docker.compose.project.config_files'),'working_dir':labels.get('com.docker.compose.project.working_dir'),'project':labels.get('com.docker.compose.project')}
 mounts=[m for m in json.loads(mounts) if m.get('Destination')=='/app/data']
 require(len(mounts)==1 and mounts[0].get('Type')=='bind' and mounts[0].get('Source')=='/data/zhaojy/burnroom-data/app-data' and mounts[0].get('RW') is True)
 return ids[0],actual
def activity(container):
 encoded=base64.b64encode(json.dumps(cfg['files']).encode()).decode()
 r=json.loads(command(['docker','exec',container,'/usr/bin/python3','-B','-c',cfg['activity_probe'],encoded]))
 a=r['activity'];require(a['status_files_checked']>0 and not a['active_tasks'] and not a['invalid_status_files'] and not a['render_processes'])
 require(r['evidence_hashes']==cfg['files'])
def compose(override):
 args=['docker','compose','--project-directory',cfg['runtime']['working_dir'],'-p',cfg['runtime']['project']]
 for name in cfg['base_compose_files']:args+=['-f',name]
 return args+['-f',str(override),'up','-d','--no-deps','--no-build','--force-recreate','--pull','never','app-server']
def get(path):
 request=urllib.request.Request('http://127.0.0.1:8000'+path,headers={'X-Trace-ID':cfg['trace_id']},method='GET')
 with urllib.request.urlopen(request,timeout=8) as response:
  require(response.status==200);return json.loads(response.read(1048576))
def verify_api(enabled):
 last=None
 for attempt in range(20):
  try:
   o=get('/api/room-jobs/options');p=o['profiles']['v15']
   require(o['render_enabled'] is enabled and p['enabled'] is enabled and p['code_available'] is True)
   require(p['baseline_id']=='room8-v15-18s-movie03' and p['frame_count']==432 and p['fps']==24 and p['duration_seconds']==18 and p['resolution']==[1280,720] and p['camera_mode']=='storyboard' and p['preset']=='story18')
   if enabled:
    require(p['private_inputs_configured'] is True)
    sources=get('/api/room-jobs/sources')['sources'];require(any(all(s.get(k)==v for k,v in cfg['source'].items()) for s in sources))
   return
  except Exception as exc:last=exc;time.sleep(1)
 raise RuntimeError('window_api_check_failed') from last
def finish(result):
 result.update(trace_id=cfg['trace_id'],events=events,gpu_task_submitted=False,database_modified=False)
 if target:
  path=target/('window-receipt-'+cfg['request_id']+'.json');path.write_text(json.dumps(result,indent=2));result['remote_receipt']=str(path)
 print(json.dumps(result),flush=True)
try:
 require(cfg['approval']=='approved_environment_window_only')
 note('verify_runtime_and_original_inputs')
 container,actual=inspect_app();require(actual==cfg['runtime'])
 require(all(sha(p)==h for p,h in cfg['compose_sha256'].items()))
 require(command(['docker','image','inspect','--format','{{.Id}}',actual['image']])==actual['image_id'])
 activity(container)
 source_check='import hashlib,json;from pathlib import Path;print(json.dumps({p:hashlib.sha256((Path("/app")/p).read_bytes()).hexdigest() for p in '+repr(list(cfg['source_sha256']))+'}))'
 require(json.loads(command(['docker','exec',container,'/usr/bin/python3','-B','-c',source_check]))==cfg['source_sha256'])
 note('acquire_original_maintenance_lock')
 path=Path('/data/zhaojy/burnroom-data/app-data/.room_animation_gpu.lock');require(path.resolve()==path)
 lock=path.open('r');fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
 activity(container)
 if cfg['mode']=='enable':
  note('gpu_idle_check')
  require(not command(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader,nounits']))
  gpu_rows=command(['nvidia-smi','--query-gpu=index,memory.free,utilization.gpu','--format=csv,noheader,nounits']).splitlines()
  require(gpu_rows and all(len(row.split(','))==3 and int(row.split(',')[1])>=4096 and int(row.split(',')[2])==0 for row in gpu_rows))
 note('write_separate_environment_overrides')
 target=Path('/home/zhaojy/burnroom-prod/v15-window-'+cfg['request_id']);require(not target.exists() and target.parent.resolve()==Path(cfg['runtime']['working_dir']).parent.resolve())
 target.mkdir(mode=0o700)
 for name,text in cfg['overrides'].items():
  require(name in ('enable.yml','close.yml'))
  with (target/name).open('x') as stream:stream.write(text)
 note('last_activity_and_compose_recheck')
 container,actual=inspect_app();require(actual==cfg['runtime']);activity(container)
 require(all(sha(p)==h for p,h in cfg['compose_sha256'].items()))
 chosen=target/('enable.yml' if cfg['mode']=='enable' else 'close.yml')
 switched=True;note('recreate_app_server_environment_only');command(compose(chosen),timeout=180)
 note('verify_environment_and_readonly_contract');verify_api(cfg['mode']=='enable')
 container,actual=inspect_app()
 require(actual['image']==cfg['runtime']['image'] and actual['image_id']==cfg['runtime']['image_id'])
 require(actual['compose_files']==','.join(cfg['base_compose_files'])+','+str(chosen))
 activity(container)
 hashes={p:sha(p) for p in actual['compose_files'].split(',')}
 finish({'window_configured':True,'mode':cfg['mode'],'actual_runtime':actual,'compose_sha256':hashes,'base_compose_files':cfg['base_compose_files'],'base_compose_sha256':{p:cfg['compose_sha256'][p] for p in cfg['base_compose_files']},'render_enabled':cfg['mode']=='enable','rollback_to_closed':False,'gpu_preflight_rows':gpu_rows})
except Exception as exc:
 result={'window_configured':False,'mode':cfg['mode'],'failed_stage':phase,'exception_type':type(exc).__name__,'errno':getattr(exc,'errno',None),'transition_attempted':switched,'rollback_to_closed':False}
 if switched:
  try:
   note('guard_reclose_window')
   container,actual=inspect_app()
   require(actual['image_id']==cfg['runtime']['image_id'] and actual['compose_files'] in (cfg['runtime']['compose_files'],','.join(cfg['base_compose_files'])+','+str(chosen)))
   require(all(sha(p)==h for p,h in cfg['compose_sha256'].items()));activity(container)
   command(compose(target/'close.yml'),timeout=180);verify_api(False)
   result['rollback_to_closed']=True
  except Exception:result['manual_review_required']=True
 finish(result);sys.exit(2)
finally:
 if lock:lock.close()
'''
