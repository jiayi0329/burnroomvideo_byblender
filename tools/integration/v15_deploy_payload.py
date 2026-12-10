"""App-only deployment payload; inert on import, no GPU task or database write."""
HOST = r"""
import base64,fcntl,hashlib,io,json,os,signal,subprocess,sys,tarfile,time,urllib.request,uuid
from datetime import datetime,timezone
from pathlib import Path
cfg=json.load(sys.stdin);m=cfg['manifest'];phase='initial_checks';transition=False;new_id=None;target=None;events=[];http_checks=[];phase_started=time.monotonic();maintenance_handle=None
os.umask(0o077)
if hasattr(signal,'SIGHUP'):signal.signal(signal.SIGHUP,signal.SIG_IGN)
def note(name):
 global phase,phase_started
 now=time.monotonic()
 if events:
  events[-1]['duration_ms']=round((now-phase_started)*1000,3)
  events[-1].setdefault('event','success')
 phase=name;phase_started=now;events.append({'ts':datetime.now(timezone.utc).isoformat(),'operation':'room.v15.deploy','stage':name})
 if target is not None:(target/'deployment-progress.json').write_text(json.dumps({'trace_id':cfg['trace_id'],'stage':name,'transition_attempted':transition,'stages':events},indent=2))
 try:print('[app-only-update] '+name,file=sys.stderr,flush=True)
 except OSError:pass
def require(value):
 if not value:raise ValueError('guard_rejected')
def command(args,timeout=90):
 return subprocess.check_output(args,text=True,stderr=subprocess.PIPE,timeout=timeout).strip()
def digest(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as stream:
  for chunk in iter(lambda:stream.read(1048576),b''):h.update(chunk)
 return h.hexdigest()
def inspect_app(stopped=False):
 args=['docker','ps']+(['-a'] if stopped else [])+['--filter','label=com.docker.compose.service=app-server','--filter','label=com.docker.compose.project='+m['runtime']['project'],'--format','{{.ID}}']
 ids=command(args).splitlines();require(len(ids)==1);container=ids[0]
 raw=command(['docker','inspect','--format','{{json .Config.Labels}}|{{.Config.Image}}|{{.Image}}|{{json .Mounts}}|{{.State.Running}}',container])
 labels,image,image_id,mounts,running=raw.split('|',4);labels=json.loads(labels)
 actual={'image':image,'image_id':image_id,'compose_files':labels.get('com.docker.compose.project.config_files'),'working_dir':labels.get('com.docker.compose.project.working_dir'),'project':labels.get('com.docker.compose.project')}
 mounts=[x for x in json.loads(mounts) if x.get('Destination')=='/app/data'];require(len(mounts)==1 and mounts[0]['Type']=='bind' and mounts[0]['Source']=='/data/zhaojy/burnroom-data/app-data' and mounts[0].get('RW') is True)
 return container,actual,mounts[0]['Source'],running=='true'
def compose_files_unchanged():
 require(all(digest(p)==sha for p,sha in m['compose_sha256'].items()))
def activity(container=None):
 encoded=base64.b64encode(json.dumps(m['evidence_hashes']).encode()).decode()
 if container:
  args=['docker','exec',container,cfg['python'],'-B','-c',cfg['activity_probe'],encoded]
 else:
  # Fallback when a failed candidate cannot run: CPU old image, readonly data.
  args=['docker','run','--rm','--network','none','--runtime','runc','--read-only','-e','NVIDIA_VISIBLE_DEVICES=void','--mount','type=bind,source='+data_mount+',target=/app/data,readonly','--entrypoint',cfg['python'],m['base_image_tag'],'-B','-c',cfg['activity_probe'],encoded]
 result=json.loads(command(args));a=result['activity']
 require(a['status_files_checked']>0 and not a['active_tasks'] and a['invalid_status_files']==0 and a['render_processes']==0)
 require(result['evidence_hashes']==m['evidence_hashes'])
def source_hashes(image=None,container=None):
 source='import hashlib,json;from pathlib import Path;print(json.dumps({p:hashlib.sha256((Path("/app")/p).read_bytes()).hexdigest() for p in '+repr(list(m['source_sha256']))+'}))'
 args=(['docker','exec',container] if container else ['docker','run','--rm','--network','none','--runtime','runc','-e','NVIDIA_VISIBLE_DEVICES=void','--entrypoint',cfg['python'],image])+(['-B','-c',source] if not container else [cfg['python'],'-B','-c',source])
 require(json.loads(command(args))==m['source_sha256'])
def compose(override):
 args=['docker','compose','--project-directory',m['runtime']['working_dir'],'-p',m['runtime']['project']]
 for path in m['runtime']['compose_files'].split(','):args+=['-f',path]
 return args+['-f',str(override),'up','-d','--no-deps','--force-recreate','--no-build','--pull','never','app-server']
def get(path,label,range_request=False):
 headers={'X-Trace-ID':cfg['trace_id']}
 if range_request:headers['Range']='bytes=0-0'
 request=urllib.request.Request('http://127.0.0.1:8000'+path,headers=headers,method='GET')
 with urllib.request.urlopen(request,timeout=8) as response:
  status=response.status;body=response.read(2 if range_request else 1048577)
  rid=response.headers.get('X-Request-ID');trace=response.headers.get('X-Trace-ID')
  require(bool(rid) and trace==cfg['trace_id'])
  require(status==206 and len(body)==1 if range_request else status==200 and len(body)<=1048576)
 http_checks.append({'operation':label,'status':status,'request_id':rid,'trace_id':trace})
 return None if range_request else json.loads(body)
def wait_api():
 last=None
 for attempt in range(25):
  try:
   options=get('/api/room-jobs/options','options');require(options['direct_final_enabled'] is False)
   if cfg.get('accept_v15'):
    profile=options['profiles']['v15'];require(options['render_enabled'] is False and profile['enabled'] is False and profile['code_available'] is True)
    require(profile['baseline_id']=='room8-v15-18s-movie03' and profile['fps']==24 and profile['frame_count']==432 and profile['resolution']==[1280,720])
   return
  except Exception as exc:last=exc;time.sleep(2)
 raise RuntimeError('api_not_ready') from last
def smoke(spatial):
 cfg['accept_v15']=spatial
 wait_api()
 sources=get('/api/room-jobs/sources','sources')['sources']
 require(any(s['scene_code']=='KK-EEz16cmU14' and s['room_id']=='Room8' and s['asset_version']=='20261102T025550Z-7f677509' for s in sources))
 prefix='/api/room-jobs/20261105T040552Z_91f5fb7d'
 query='?scene_code=KK-EEz16cmU14&room_id=Room8'
 job=get(prefix+query,'v1_job');require(job['technical_complete'] is True and job['video_available'] is True and job['total_frames']==576)
 get(prefix+'/video'+query,'v1_single_byte_range',True)
 video_head(prefix+'/video'+query)
 if spatial:
  result=get(prefix+'/spatial-context'+query,'spatial_context')
  require(result['verified'] is True and result['verification_scope']=='file_consistency_only' and result['asset_version']=='20261102T025550Z-7f677509')
  require(len(result['boundary']['polygon_raw_xy'])==11 and len(result['members']['interior'])==13 and result['members']['boundary']==[32] and result['ignition']['device']==22)
  require(result['source']['glb_sha256']==m['evidence_hashes']['KK-EEz16cmU14/rooms/Room8/20261102T025550Z-7f677509/asset/room.glb'])
  report=get(prefix+'/report'+query,'v1_report');require(report['identity']['job_id']=='20261105T040552Z_91f5fb7d' and report['technical']['status']=='passed' and report['video']['status']=='verified')
  room=next(s for s in sources if s['scene_code']=='KK-EEz16cmU14' and s['room_id']=='Room8')
  assets=get('/api/catalog/rooms/'+str(room['database_room_id'])+'/assets','registered_assets')['assets']
  require(any(a['kind']=='room_glb' and a['uploaded'] and a['sha256']==result['source']['glb_sha256'] for a in assets))
  points=get('/api/catalog/rooms/'+str(room['database_room_id'])+'/points','registered_points')['points'];require(len(points)==14)
  media=[a for a in assets if a.get('uploaded') and a.get('kind') in ('room_glb','room_preview')];require(any(a['kind']=='room_glb' for a in media) and any(a['kind']=='room_preview' for a in media))
  for asset in media:asset_bytes(asset)
def video_head(path):
 request=urllib.request.Request('http://127.0.0.1:8000'+path,headers={'X-Trace-ID':cfg['trace_id']},method='HEAD')
 with urllib.request.urlopen(request,timeout=8) as response:
  require(response.status==200 and int(response.headers.get('Content-Length','0'))>0 and response.headers.get('Accept-Ranges')=='bytes')
  require(response.headers.get('X-Trace-ID')==cfg['trace_id'] and bool(response.headers.get('X-Request-ID')))
  http_checks.append({'operation':'v1_video_head','status':200,'trace_id':cfg['trace_id'],'request_id':response.headers.get('X-Request-ID')})

def asset_bytes(asset):
 import urllib.parse
 require(type(asset.get('id')) is int and asset['id']>0)
 require(type(asset.get('size_bytes')) is int and 0<asset['size_bytes']<=32*1024*1024)
 share=get('/api/catalog/assets/'+str(asset['id'])+'/share','registered_asset_share')
 signed=urllib.parse.urlsplit(share['url'])
 require(signed.scheme=='http' and signed.hostname=='172.25.76.201' and signed.port==9000 and not signed.username and not signed.password and not signed.fragment)
 class NoRedirect(urllib.request.HTTPRedirectHandler):
  def redirect_request(self,*args,**kwargs):return None
 request=urllib.request.Request('http://127.0.0.1:9000'+signed.path+'?'+signed.query,headers={'Host':signed.netloc},method='GET')
 with urllib.request.build_opener(NoRedirect).open(request,timeout=15) as response:
  body=response.read(32*1024*1024+1)
  require(response.status==200 and len(body)==asset['size_bytes'] and hashlib.sha256(body).hexdigest()==asset['sha256'])
 http_checks.append({'operation':'registered_asset_bytes','status':200,'asset_id':asset['id'],'bytes':len(body),'sha256_verified':True})

def write_result(value):
 if events:
  events[-1]['duration_ms']=round((time.monotonic()-phase_started)*1000,3)
  events[-1].setdefault('event','success' if value.get('deployed') or value.get('rollback_performed') else 'failure')
 value.update({'trace_id':cfg['trace_id'],'completed_at_utc':datetime.now(timezone.utc).isoformat(),'stages':events,'http_checks':http_checks,'gpu_tasks_authorized':False,'public_deployment_authorized':False})
 if target is not None:
  out=target/('deployment-receipt-'+uuid.uuid4().hex[:8]+'.json');out.write_text(json.dumps(value,indent=2));value['remote_receipt']=str(out)
 try:print(json.dumps(value),flush=True)
 except OSError:pass
try:
 note('verify_approved_bundle')
 require(cfg['approval']=='approved_app_only_and_controlled_rollback')
 package=base64.b64decode(cfg['package'],validate=True);require(hashlib.sha256(package).hexdigest()==cfg['package_sha256'])
 allowed={'Dockerfile.review','app-image.override.review.yml','rollback-image.override.review.yml','files.sha256.json','build-provenance.json',*('install/'+p for p in m['source_sha256'])}
 with tarfile.open(fileobj=io.BytesIO(package),mode='r:gz') as archive:
  members=archive.getmembers();require({x.name for x in members}==allowed and len(members)==len(allowed) and all(x.isfile() for x in members))
  payload={x.name:archive.extractfile(x).read() for x in members}
 require(json.loads(payload['files.sha256.json'])==m['source_sha256'])
 require(all(hashlib.sha256(payload['install/'+p]).hexdigest()==sha for p,sha in m['source_sha256'].items()))
 require(hashlib.sha256(payload['Dockerfile.review']).hexdigest()==m['dockerfile_sha256'])
 require(payload['app-image.override.review.yml'].decode()=='services:\n  app-server:\n    image: '+m['image']+'\n    environment:\n      ROOM_JOB_RENDER_ENABLED: "0"\n      ROOM_JOB_V15_ENABLED: "0"\n')
 note('verify_runtime_backup_activity')
 note('verify_existing_runtime')
 old_container,actual,data_mount,running=inspect_app();require(running and actual==m['runtime'])
 note('verify_compose_and_activity');compose_files_unchanged();activity(old_container)
 note('acquire_maintenance_lock')
 lock=Path(data_mount)/'.room_animation_gpu.lock';require(lock.resolve()==lock)
 # Linux flock on an existing local lock inode needs no content write.
 # Never create/truncate/chmod/unlink the launcher's root-owned lock file.
 maintenance_handle=lock.open('r',encoding='utf-8')
 fcntl.flock(maintenance_handle.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
 activity(old_container)
 note('verify_backup_artifacts')
 backup=Path(m['backup_directory']);require(json.loads((backup/'backup-receipt.json').read_text())==m['backup_receipt'])
 require(all(digest(backup/name)==sha for name,sha in m['backup_receipt']['sha256'].items()))
 require(command(['docker','image','inspect','--format','{{.Id}}',m['base_image_tag']])==m['base_image_id'])
 require(command(['docker','image','inspect','--format','{{.Id}}',m['from_image_tag']])==m['base_image_id'])
 require(not command(['docker','images','--quiet','--filter','reference='+m['image']]))
 note('create_separate_candidate_directory')
 proposed=Path('/home/zhaojy/burnroom-prod/v15-web-'+m['candidate_id'][:12]+'-'+cfg['request_id'])
 require(proposed.parent.resolve(strict=True)==Path(m['runtime']['working_dir']).parent.resolve(strict=True) and not proposed.exists())
 proposed.mkdir(mode=0o700);target=proposed
 for relative,content in payload.items():
  path=target/relative;path.parent.mkdir(parents=True,exist_ok=True)
  with path.open('xb') as stream:stream.write(content)
 with (target/'approved-candidate.tar.gz').open('xb') as stream:stream.write(package)
 note('build_cpu_image_no_install_steps')
 command(['docker','build','--pull=false','--network=none','-f',str(target/'Dockerfile.review'),'-t',m['image'],str(target)],timeout=300)
 require(command(['docker','image','inspect','--format','{{.Id}}',m['base_image_tag']])==m['base_image_id'])
 new_id=command(['docker','image','inspect','--format','{{.Id}}',m['image']])
 note('validate_image_sources_cpu_only');source_hashes(image=m['image'])
 command(['docker','run','--rm','--network','none','--runtime','runc','-e','NVIDIA_VISIBLE_DEVICES=void','-e','ROOM_JOB_RENDER_ENABLED=0','-e','ROOM_JOB_V15_ENABLED=0','--entrypoint',cfg['python'],m['image'],'-B','-c',cfg['cpu_smoke']],timeout=90)
 note('last_pre_switch_checks')
 old_container,actual,mount_now,running=inspect_app();require(running and actual==m['runtime'] and mount_now==data_mount)
 compose_files_unchanged();activity(old_container)
 transition=True;note('recreate_app_server_only')
 command(compose(target/'app-image.override.review.yml'),timeout=180)
 note('readonly_live_acceptance');smoke(True)
 current,actual,mount_now,running=inspect_app()
 require(running and actual['image']==m['image'] and actual['image_id']==new_id and mount_now==data_mount)
 require(actual['compose_files']==m['runtime']['compose_files']+','+str(target/'app-image.override.review.yml'))
 require(actual['project']==m['runtime']['project'] and actual['working_dir']==m['runtime']['working_dir'])
 compose_files_unchanged();source_hashes(container=current);activity(current)
 note('verified')
 write_result({'deployed':True,'deployment_approved':True,'image':m['image'],'image_id':new_id,'compose_files':actual['compose_files'],'inputs_unchanged':True,'source_sha256':m['source_sha256'],'production_endpoint_verified':True,'rollback_performed':False,'gpu_used':False,'database_modified':False})
except Exception as exc:
 if events:events[-1]['event']='failure'
 failure={'deployed':False,'deployment_approved':True,'failed_stage':phase,'exception_type':type(exc).__name__,'errno':getattr(exc,'errno',None),'command_exit_code':getattr(exc,'returncode',None),'transition_attempted':transition,'rollback_performed':False,'gpu_used':False,'database_modified':False}
 if transition:
  try:
   note('guard_controlled_application_rollback');compose_files_unchanged()
   current,actual,mount_now,running=inspect_app(stopped=True);require(mount_now==data_mount)
   allowed_compose=m['runtime']['compose_files']+','+str(target/'app-image.override.review.yml')
   require(actual['image_id'] in (m['base_image_id'],new_id) and actual['compose_files'] in (m['runtime']['compose_files'],allowed_compose))
   activity(current if running else None)
   rollback=Path(m['backup_directory'])/'rollback-image.override.yml'
   require(digest(rollback)==m['backup_receipt']['sha256']['rollback-image.override.yml'])
   require(command(['docker','image','inspect','--format','{{.Id}}',m['base_image_tag']])==m['base_image_id'])
   note('rollback_app_server_only');command(compose(rollback),timeout=180)
   smoke(False);current,actual,mount_now,running=inspect_app();require(running and actual['image_id']==m['base_image_id'])
   activity(current);failure['rollback_performed']=True;failure['rollback_verified']=True
  except Exception as rollback_error:
   if events:events[-1]['event']='failure'
   failure['rollback_requires_review']=True;failure['rollback_failed_stage']=phase;failure['rollback_exception_type']=type(rollback_error).__name__
 write_result(failure);sys.exit(2)

finally:
 if maintenance_handle is not None:maintenance_handle.close()
"""
