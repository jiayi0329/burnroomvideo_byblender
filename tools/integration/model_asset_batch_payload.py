"""Reviewed remote batch payload; inert until explicitly approved executor calls it."""
import inspect


def remote_main():
    import base64, contextlib, fcntl, hashlib, io, json, os, stat, subprocess, sys, tarfile, time
    from pathlib import Path
    cfg=json.load(sys.stdin);phase='configuration';target=None;backup=None;container_name=None;events=[]
    os.umask(0o077)
    def require(condition):
        if not condition:raise ValueError('batch_guard_rejected')
    def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    def note(name):
        nonlocal phase
        phase=name;events.append({'stage':name,'ts':time.time()})
        print('[model-asset-batch] '+name,file=sys.stderr,flush=True)
    def query(args,timeout=30):return subprocess.check_output(args,stderr=subprocess.PIPE,text=True,timeout=timeout).strip()
    def inspect_runtime():
        stream=io.StringIO()
        with contextlib.redirect_stdout(stream):exec(cfg['readonly_probe'],{})
        actual=json.loads(stream.getvalue())
        require(actual['actual_runtime']==cfg['runtime'] and actual['compose_sha256']==cfg['compose_sha256'])
        require(actual['app_data_mount']==cfg['app_data_mount'])
        require(actual['lock']==cfg['original_lock'])
        require(actual['source_sha256']==cfg['base_sources'])
        require(actual['original_launcher_sha256']==cfg['original_launcher_sha256'])
        require(not actual['active_tasks'] and not actual['invalid_status_files'] and not actual['blender_pids'])
        require(actual['gpu_query_ok'] and not actual['gpu_pids'])
        require(all(actual['gates_enabled'].get(n) is False for n in cfg['gates']))
        require(actual['memory']['available_bytes']>=8*1024**3 and actual['free_bytes']>=4*1024**3)
        return actual
    def unpack(encoded,expected_sha,expected_files):
        require(len(encoded)<=48*1024**2)
        raw=base64.b64decode(encoded,validate=True)
        require(hashlib.sha256(raw).hexdigest()==expected_sha)
        with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as archive:
            entries=archive.getmembers()
            require(len(entries)==len(expected_files) and {e.name for e in entries}==set(expected_files))
            require(all(e.isfile() and not e.name.startswith('/') and '..' not in Path(e.name).parts for e in entries))
            payload={e.name:archive.extractfile(e).read() for e in entries}
        require(all(hashlib.sha256(raw).hexdigest()==expected_files[name] for name,raw in payload.items()))
        return payload
    def write_payload(root,payload):
        for name,raw in payload.items():
            path=root/name;path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as stream:stream.write(raw)
    try:
        require(cfg['scope'] in ('backup_build_cpu_trial_no_switch','resume_candidate_build_cpu_trial','trial_existing_candidate_only'))
        require(len(cfg['request_id'])==32 and all(c in '0123456789abcdef' for c in cfg['request_id']))
        context=unpack(cfg['candidate'],cfg['candidate_sha256'],cfg['context_files'])
        trial=unpack(cfg['trial'],cfg['trial_sha256'],cfg['trial_files'])
        expected=('FROM '+cfg['runtime']['image']+'\nWORKDIR /app\nCOPY install/ /app/\nENV '+' '.join(n+'=0' for n in cfg['gates'])+'\n').encode()
        require(context['Dockerfile']==expected)
        note('fresh_readonly_runtime_and_closed_gates');inspect_runtime()
        lock_path=Path(cfg['app_data_mount']['Source'])/'.room_animation_gpu.lock'
        require(lock_path.resolve(strict=True)==lock_path and stat.S_ISREG(lock_path.stat().st_mode))
        with lock_path.open('r') as lock:
            require(os.fstat(lock.fileno()).st_ino==cfg['original_lock']['inode'])
            note('acquire_original_maintenance_lock');fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
            inspect_runtime()
            if cfg['scope']=='trial_existing_candidate_only':
                require(query(['docker','image','inspect','--format','{{.Id}}',cfg['candidate_image']])==cfg['existing_image_id'])
                require(os.getuid()==cfg['trial_identity']['uid'] and os.getgid()==cfg['trial_identity']['gid'])
            else:
                require(not query(['docker','images','--quiet','--filter','reference='+cfg['candidate_image']]))
            backup_cfg=cfg['backup_request']
            require(backup_cfg['expected_runtime']=={**cfg['runtime'],'compose_files':','.join(cfg['runtime']['compose_files'])})
            require(backup_cfg['compose_sha256']==cfg['compose_sha256'])
            if cfg['scope']!='backup_build_cpu_trial_no_switch':
                note('reuse_verified_backup_no_new_dump_or_tag')
                require('backup_host' not in cfg)
                backup=cfg['reuse_backup']['receipt']
                ids=query(['docker','ps','-q','--filter','label=com.docker.compose.service=app-server',
                           '--filter','label=com.docker.compose.project='+cfg['runtime']['project']]).split()
                require(len(ids)==1)
                encoded=base64.b64encode(json.dumps(backup_cfg['files']).encode()).decode()
                activity=json.loads(query(['docker','exec',ids[0],'/usr/bin/python3','-B','-c',backup_cfg['activity_probe'],encoded],timeout=90))
                require(activity['evidence_hashes']==backup_cfg['files'] and not activity['activity']['active_tasks']
                        and not activity['activity']['invalid_status_files'] and not activity['activity']['render_processes'])
            else:
                note('new_production_backup_no_restart')
                stream=io.StringIO();saved=sys.stdin
                try:
                    sys.stdin=io.StringIO(json.dumps(backup_cfg))
                    with contextlib.redirect_stdout(stream):exec(cfg['backup_host'],{})
                except BaseException:
                    try:backup=json.loads(stream.getvalue())
                    except ValueError:backup=None
                    raise
                finally:sys.stdin=saved
                backup=json.loads(stream.getvalue())
            require(backup['backup_complete'] and backup['running_image_unchanged'] and backup['original_inputs_unchanged'])
            directory=Path(backup['backup_directory'])
            require(directory.parent==Path('/data/zhaojy/burnroom-data/deploy-backups') and directory.resolve(strict=True)==directory)
            require(json.loads((directory/'backup-receipt.json').read_text())==backup)
            if cfg['scope']!='backup_build_cpu_trial_no_switch':
                require(digest(directory/'backup-receipt.json')==cfg['reuse_backup']['receipt_sha256'])
            for name,sha in backup['sha256'].items():
                require(Path(name).name==name and digest(directory/name)==sha)
            require(query(['docker','image','inspect','--format','{{.Id}}',backup['rollback_image']])==cfg['runtime']['image_id'])
            inspect_runtime()
            note('create_separate_candidate_directory')
            parent=Path(cfg['runtime']['working_dir']).parent
            require(parent.resolve(strict=True)==parent)
            target=parent/('model-asset-batch-'+cfg['request_id']);require(not target.exists());target.mkdir(mode=0o700)
            if cfg['scope']!='trial_existing_candidate_only':write_payload(target/'context',context)
            write_payload(target/'review',trial)
            (target/'trial-data').mkdir()
            # The no-capability root process reads image-owned /app files and
            # uses only the SSH writer's group to access private trial mounts.
            trial_gid=os.getgid()
            for path in [target/'review',*(target/'review').rglob('*')]:
                require(path.stat().st_uid==os.getuid() and path.stat().st_gid==trial_gid)
                path.chmod(0o750 if path.is_dir() else 0o640)
            (target/'trial-data').chmod(0o770)
            require(query(['docker','image','inspect','--format','{{.Id}}',cfg['runtime']['image']])==cfg['runtime']['image_id'])
            if cfg['scope']=='trial_existing_candidate_only':
                note('reuse_existing_candidate_no_build')
            else:
                note('build_candidate_no_network_no_install')
                built=subprocess.run(['docker','build','--pull=false','--network=none','-t',cfg['candidate_image'],str(target/'context')],
                                     stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
                (target/'build.log').write_bytes(built.stdout);built.check_returncode()
            image_id=query(['docker','image','inspect','--format','{{.Id}}',cfg['candidate_image']]);require(image_id.startswith('sha256:'))
            if cfg['scope']=='trial_existing_candidate_only':require(image_id==cfg['existing_image_id'])
            require(query(['docker','image','inspect','--format','{{.Id}}',cfg['runtime']['image']])==cfg['runtime']['image_id'])
            base_layers=json.loads(query(['docker','image','inspect','--format','{{json .RootFS.Layers}}',cfg['runtime']['image_id']]))
            candidate_layers=json.loads(query(['docker','image','inspect','--format','{{json .RootFS.Layers}}',image_id]))
            require(candidate_layers[:len(base_layers)]==base_layers)
            inspect_runtime()
            note('isolated_cpu_api_trial_no_blender')
            container_name='model-asset-trial-'+cfg['request_id']
            args=['docker','run','--name',container_name,'--label','burnscape.asset-trial='+cfg['request_id'],
                  '--user','0:'+str(trial_gid),'--workdir','/app',
                  '--pull','never','--runtime','runc','--network','none','--read-only','--cpus','4','--memory','8g','--memory-swap','8g',
                  '--pids-limit','256','--cap-drop','ALL','--security-opt','no-new-privileges','--init',
                  '--tmpfs','/tmp:rw,nosuid,size=268435456',
                  '--mount','type=bind,src='+str(target/'review')+',dst=/review,readonly',
                  '--mount','type=bind,src='+str(target/'trial-data')+',dst=/trial-data',
                  '--env','NVIDIA_VISIBLE_DEVICES=void','--env','NVIDIA_DRIVER_CAPABILITIES=',
                  '--env','CUDA_VISIBLE_DEVICES=','--env','PYTHONDONTWRITEBYTECODE=1','--env','OPERATION_LOG_ROOT=/trial-data/logs',
                  '--env','PYTHONPATH=/app','--env','HOME=/tmp',
                  '--entrypoint','/usr/bin/python3',image_id,'-B','/review/driver.py','/review/trial.json']
            result=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
            (target/'cpu-stdout.log').write_bytes(result.stdout);(target/'cpu-stderr.log').write_bytes(result.stderr)
            result.check_returncode()
            receipt=json.loads((target/'trial-data/trial-receipt.json').read_text())
            require(receipt['cpu_trial_complete'] and receipt['main_application_imported'] and receipt['real_outputs_verified']==2)
            require(all(receipt[n] is False for n in ('blender_build_started','gpu_used','database_accessed','production_modified')))
            require(sum(p.stat().st_size for p in (target/'trial-data').rglob('*') if p.is_file())<=2*1024**3)
            note('verify_production_unchanged');inspect_runtime()
            output={'backup_complete':True,'backup':backup,'backup_receipt_sha256':digest(directory/'backup-receipt.json'),
                    'backup_reused':cfg['scope']!='backup_build_cpu_trial_no_switch',
                    'candidate_reused':cfg['scope']=='trial_existing_candidate_only',
                    'candidate_image':cfg['candidate_image'],'candidate_image_id':image_id,'cpu_trial_complete':True,
                    'trial':receipt,'runtime_unchanged':True,'deployed':False,'production_rebuilt':False,
                    'gpu_used':False,'database_modified':False,'render_started':False,'events':events}
            (target/'batch-receipt.json').write_text(json.dumps(output,indent=2))
            output['remote_receipt']=str(target/'batch-receipt.json')
            print(json.dumps(output),flush=True)
    except BaseException as exc:
        output={'error_code':'asset_batch_stopped','failed_stage':phase,'exception_type':type(exc).__name__,
                'command_exit_code':getattr(exc,'returncode',None),'backup_complete':bool(backup and backup.get('backup_complete')),
                'backup_directory':backup.get('backup_directory') if backup else None,
                'backup_failed_stage':backup.get('failed_stage') if backup else None,
                'remote_directory':str(target) if target else None,'deployed':False,'render_started':False,'retry':False,'events':events}
        if target:(target/'batch-failure.json').write_text(json.dumps(output,indent=2))
        print(json.dumps(output),flush=True)
        raise SystemExit(2)
    finally:
        if container_name:
            try:
                owner=query(['docker','inspect','--format','{{index .Config.Labels "burnscape.asset-trial"}}',container_name])
                if owner==cfg['request_id']:
                    if query(['docker','inspect','--format','{{.State.Running}}',container_name])=='true':
                        query(['docker','stop','--time','5',container_name])
                    query(['docker','rm',container_name])
            except Exception:
                print('[model-asset-batch] temporary container cleanup needs review',file=sys.stderr,flush=True)


HOST = inspect.getsource(remote_main) + '\nremote_main()\n'
