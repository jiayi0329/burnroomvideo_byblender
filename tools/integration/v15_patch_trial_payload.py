"""Inert candidate build/CPU trial payload. Never recreates production services."""
HOST=r'''
import base64,fcntl,hashlib,io,json,os,subprocess,sys,tarfile,time,uuid
from pathlib import Path
cfg=json.load(sys.stdin);phase='validate_configuration';target=None;lock=None;events=[];trial_name=None;new_id=None;safe_detail={}
os.umask(0o077)
def require(ok):
 if not ok:raise ValueError('cpu_trial_guard_rejected')
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def note(name):
 global phase
 phase=name;events.append({'stage':name,'ts':time.time()})
 print('[v15-cpu-trial] '+name,file=sys.stderr,flush=True)
def query(args,timeout=30):return subprocess.check_output(args,text=True,stderr=subprocess.PIPE,timeout=timeout).strip()
def inspect_app():
 r=cfg['runtime']
 ids=query(['docker','ps','--filter','label=com.docker.compose.service=app-server','--filter','label=com.docker.compose.project='+r['project'],'--format','{{.ID}}']).splitlines()
 require(len(ids)==1)
 labels,image,image_id,mounts=query(['docker','inspect','--format','{{json .Config.Labels}}|{{.Config.Image}}|{{.Image}}|{{json .Mounts}}',ids[0]]).split('|',3)
 labels=json.loads(labels)
 actual={'image':image,'image_id':image_id,'compose_files':labels['com.docker.compose.project.config_files'],'project':labels['com.docker.compose.project'],'working_dir':labels['com.docker.compose.project.working_dir']}
 require(actual==r)
 selected=[m for m in json.loads(mounts) if m.get('Destination')=='/app/data']
 require(len(selected)==1 and selected[0].get('Type')=='bind' and selected[0].get('RW') is True and selected[0].get('Source')==cfg['data_mount'])
 require(all(digest(p)==h for p,h in cfg['compose_sha256'].items()))
 return ids[0]
def activity(container):
 encoded=base64.b64encode(json.dumps(cfg['files']).encode()).decode()
 value=json.loads(query(['docker','exec',container,'/usr/bin/python3','-B','-c',cfg['activity_probe'],encoded],timeout=90))
 a=value['activity'];require(a['status_files_checked']>0 and not a['active_tasks'] and not a['invalid_status_files'] and not a['render_processes'])
 require(value['evidence_hashes']==cfg['files'])
def finish(result):
 result.update(trace_id=cfg['trace_id'],candidate_sha256=cfg['candidate_sha256'],backup_receipt_sha256=cfg['backup_receipt_sha256'],
  remote_backup_receipt_sha256=cfg['remote_backup_receipt_sha256'],
  events=events,gpu_used=False,deployed=False,production_rebuilt=False,database_modified=False,render_started=False)
 if target:
  path=target/'cpu-trial-receipt.json';path.write_text(json.dumps(result,indent=2));result['remote_receipt']=str(path)
 print(json.dumps(result),flush=True)
try:
 require(cfg['scope']=='candidate_build_cpu_trial_only')
 package=base64.b64decode(cfg['candidate'],validate=True)
 require(hashlib.sha256(package).hexdigest()==cfg['candidate_sha256'])
 with tarfile.open(fileobj=io.BytesIO(package),mode='r:gz') as archive:
  entries=archive.getmembers();allowed={'Dockerfile.review','patch-manifest.json','install/backend/services/room_v15_service.py'}
  require(len(entries)==3 and {e.name for e in entries}==allowed and all(e.isfile() for e in entries))
  payload={e.name:archive.extractfile(e).read() for e in entries}
 manifest=json.loads(payload['patch-manifest.json'])
 require(manifest['expected_base_runtime']==cfg['runtime'] and manifest['compose_sha256']==cfg['compose_sha256'])
 require(manifest['image']==cfg['image'] and manifest['expected_installation_sha256']==cfg['installation'])
 require(hashlib.sha256(payload['Dockerfile.review']).hexdigest()==manifest['dockerfile_sha256'])
 require(hashlib.sha256(payload['install/backend/services/room_v15_service.py']).hexdigest()==cfg['installation']['backend/services/room_v15_service.py'])
 note('verify_runtime_compose_inputs')
 container=inspect_app();activity(container)
 note('acquire_original_maintenance_lock')
 path=Path(cfg['data_mount'])/'.room_animation_gpu.lock';require(path.resolve(strict=True)==path)
 lock=path.open('r');fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
 activity(container)
 note('verify_new_backup_and_base_image')
 note('verify_backup_directory')
 backup=Path(cfg['backup']['backup_directory']);require(backup.resolve(strict=True)==backup and backup.parent==Path('/data/zhaojy/burnroom-data/deploy-backups'))
 note('verify_remote_backup_receipt')
 receipt=backup/'backup-receipt.json'
 safe_detail={'actual_remote_receipt_sha256':digest(receipt),'expected_remote_receipt_sha256':cfg['remote_backup_receipt_sha256']}
 require(safe_detail['actual_remote_receipt_sha256']==cfg['remote_backup_receipt_sha256'] and json.loads(receipt.read_text())==cfg['backup'])
 safe_detail={}
 note('verify_backup_artifact_hashes')
 for name,h in cfg['backup']['sha256'].items():
  require(Path(name).name==name and digest(backup/name)==h)
 note('verify_base_and_rollback_image')
 require(query(['docker','image','inspect','--format','{{.Id}}',cfg['backup']['rollback_image']])==cfg['runtime']['image_id'])
 require(query(['docker','image','inspect','--format','{{.Id}}',cfg['runtime']['image']])==cfg['runtime']['image_id'])
 note('verify_candidate_tag_absent')
 require(not query(['docker','images','--quiet','--filter','reference='+cfg['image']]))
 note('create_independent_trial_directory')
 require(len(cfg['request_id'])==32 and all(c in '0123456789abcdef' for c in cfg['request_id']))
 proposed=Path('/home/zhaojy/burnroom-prod')/('v15-launch-fix-trial-'+cfg['request_id'])
 require(proposed.parent.resolve()==Path(cfg['runtime']['working_dir']).parent.resolve() and not proposed.exists())
 proposed.mkdir(mode=0o700);target=proposed
 for name,raw in payload.items():
  p=target/name;p.parent.mkdir(parents=True,exist_ok=True)
  with p.open('xb') as stream:stream.write(raw)
 (target/'approved-candidate.tar.gz').write_bytes(package)
 note('build_cpu_candidate_no_network_no_install')
 # Fixed reviewed Dockerfile: no RUN, no package installation.
 require(payload['Dockerfile.review'].decode()==('FROM '+cfg['runtime']['image']+'\nCOPY install/backend/services/room_v15_service.py /app/backend/services/room_v15_service.py\nENV ROOM_JOB_RENDER_ENABLED=0 ROOM_JOB_V15_ENABLED=0 ROOM_JOB_V15_INPUT_ROOT=""\n'))
 built=subprocess.run(['docker','build','--pull=false','--network=none','-f',str(target/'Dockerfile.review'),'-t',cfg['image'],str(target)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=300)
 (target/'build.log').write_text(built.stdout)
 require(built.returncode==0)
 require(query(['docker','image','inspect','--format','{{.Id}}',cfg['runtime']['image']])==cfg['runtime']['image_id'])
 new_id=query(['docker','image','inspect','--format','{{.Id}}',cfg['image']]);require(new_id.startswith('sha256:'))
 note('run_isolated_cpu_trial')
 args=list(cfg['cpu_command'])
 # The caller binds the exact reviewed command. Use immutable built image ID
 # and a named/labelled temporary container for guarded timeout cleanup.
 image_index=args.index('--entrypoint')+2;require(args[image_index]==cfg['image'])
 args[image_index]=new_id
 trial_name='v15-cpu-'+cfg['request_id']
 args[2:2]=['--name',trial_name,'--label','burnroom.cpu-trial.request='+cfg['request_id']]
 params=json.loads(base64.b64decode(args[-1]));params['trace_id']=cfg['trace_id']
 args[-1]=base64.b64encode(json.dumps(params).encode()).decode()
 try:
  trial=subprocess.run(args,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=180)
 except subprocess.TimeoutExpired:
  # Stop only this exact labelled temporary container; never app-server.
  owner=query(['docker','inspect','--format','{{index .Config.Labels "burnroom.cpu-trial.request"}}',trial_name])
  require(owner==cfg['request_id'])
  query(['docker','stop','--time','5',trial_name]);raise
 (target/'cpu-stdout.log').write_text(trial.stdout);(target/'cpu-stderr.log').write_text(trial.stderr)
 require(trial.returncode==0)
 result=json.loads(trial.stdout)
 require(all(result.get(k) is True for k in ('cpu_trial_complete','nested_scene_guard_verified','real_package_validate_passed')))
 require(result.get('installation_files_verified')==len(cfg['installation']) and result.get('protected_inputs')==len(cfg['files']) and result.get('frozen_source_files')==75 and result.get('schedule_frames')==432)
 require(all(result.get(k) is False for k in ('gpu_used','render_started','database_accessed','production_code_replaced')))
 note('verify_production_unchanged')
 container=inspect_app();activity(container)
 require(query(['docker','image','inspect','--format','{{.Id}}',cfg['image']])==new_id)
 note('verified')
 finish({'cpu_trial_complete':True,'candidate_image':cfg['image'],'candidate_image_id':new_id,'runtime_unchanged':True,
  'inputs_unchanged':True,'trial':result,'elapsed_seconds':events[-1]['ts']-events[0]['ts']})
except Exception as exc:
 finish({'cpu_trial_complete':False,'failed_stage':phase,'exception_type':type(exc).__name__,
  'command_exit_code':getattr(exc,'returncode',None),'candidate_image_id':new_id,
  'manual_review_required':True,'automatic_retry':False,**safe_detail})
 sys.exit(2)
finally:
 if lock:lock.close()
'''
