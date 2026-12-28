"""Unified Linux host coordinator. No CLI; staging/SSH approval wrapper required."""
import base64
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import time
from tools.integration.scene_import_backup_adapter import backup
from tools.integration.scene_import_storage_bridge import execute as storage,program
from tools.integration.scene_import_app_adapter import switch_app
from tools.integration.scene_import_runtime_adapter import reconcile,rollback
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage


def coordinate(cfg,directory,*,authorized=False):
    if authorized is not True:raise ValueError('Production release not approved')
    import fcntl,stat
    directory=Path(directory)
    if not directory.is_absolute() or directory.resolve()!=directory or not directory.is_dir():
        raise ValueError('Independent reviewed directory required')
    runtime=cfg['expected_runtime'];hashes=cfg['compose_sha256']
    result={'success':False,'stages':[],'rollback':'not_requested','storage_outcome':'not_started'}
    def save(event):
        result.update(event)
        part=directory/'receipt.next'
        with part.open('w',encoding='utf-8') as stream:
            json.dump(result,stream,indent=2);stream.flush();os.fsync(stream.fileno())
        part.replace(directory/'receipt.json')
    def probe():
        stream=io.StringIO()
        with contextlib.redirect_stdout(stream):exec(cfg['probe'],{})
        return json.loads(stream.getvalue())
    def idle(value):
        return not (value['active_tasks'] or value['invalid_status_files'] or value['blender_pids'] or value['gpu_pids']) and value['gpu_query_ok']
    def original():
        value=probe()
        return value['actual_runtime']==runtime and value['compose_sha256']==hashes and idle(value)
    def closed():
        from tools.integration.scene_import_candidate_trial import GATES
        code='import os,json;print(json.dumps({k:os.getenv(k,"0") for k in '+repr(GATES)+'}))'
        value=json.loads(subprocess.check_output(['docker','exec',container(),'/usr/bin/python3','-B','-c',code],text=True,timeout=30))
        return all(v=='0' for v in value.values())
    def inputs_unchanged():
        encoded=base64.b64encode(json.dumps(cfg['protected_inputs']).encode()).decode()
        ids=subprocess.check_output(['docker','ps','-q','--filter','label=com.docker.compose.service=app-server',
                 '--filter','label=com.docker.compose.project='+runtime['project']],text=True,timeout=30).split()
        if len(ids)!=1:return False
        reply=subprocess.check_output(['docker','exec',ids[0],'/usr/bin/python3','-B','-c',cfg['activity_probe'],encoded],text=True,timeout=90)
        value=json.loads(reply)
        return value['evidence_hashes']==cfg['protected_inputs'] and not value['activity']['active_tasks'] and not value['activity']['invalid_status_files']
    def container():
        ids=subprocess.check_output(['docker','ps','-q','--filter','label=com.docker.compose.service=app-server',
            '--filter','label=com.docker.compose.project='+runtime['project']],text=True,timeout=30).split()
        if len(ids)!=1:raise ValueError('App count')
        return ids[0]
    initial=probe()
    if not original():raise ValueError('Preflight changed')
    candidate_id=subprocess.check_output(['docker','image','inspect','--format','{{.Id}}',cfg['candidate_image']],text=True,timeout=30).strip()
    if candidate_id!=cfg['candidate_image_id']:raise ValueError('Candidate image changed')
    lock_path=Path(initial['app_data_mount']['Source'])/'.room_animation_gpu.lock'
    if lock_path.resolve()!=lock_path or not stat.S_ISREG(lock_path.stat().st_mode):raise ValueError('Original lock required')
    with lock_path.open('rb') as handle,bind_context(sink=JsonlSink(directory/'operations')):
        found=os.fstat(handle.fileno())
        if cfg['expected_lock']!={'inode':found.st_ino,'device':found.st_dev}:raise ValueError('Lock changed')
        fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if not original() or not inputs_unchanged() or not closed():raise ValueError('Protected runtime changed')
        pg=subprocess.check_output(['docker','ps','-q','--filter','label=com.docker.compose.service=postgres',
            '--filter','label=com.docker.compose.project='+runtime['project']],text=True,timeout=30).split()
        if pg!=[cfg['postgres_container_id']]:raise ValueError('Postgres container changed')
        subprocess.run(['docker','exec',pg[0],'/bin/sh','-c',
            'test "$POSTGRES_DB" = burnroom && test "${POSTGRES_USER:-postgres}" = postgres'],
            check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
        save({'pending_stage':'backup'})
        try:
            receipt=backup(runtime,hashes,cfg['postgres_container_id'],original,handle.fileno(),
                authorized=True,verify_protected_inputs=inputs_unchanged,expected_lock=cfg['expected_lock'])
            save({'backup':receipt,'stages':['backup']})
            save({'pending_stage':'storage','storage_outcome':'unknown_until_receipt'})
            storage_cfg={'sql':cfg['migration_base64'],'sql_sha':cfg['migration_sha256'],
                         'backup':receipt,'runtime':runtime,'compose_sha256':hashes}
            configured=storage(container(),storage_cfg,cfg['storage_program_sha256'],original,save,authorized=True)
            save({'storage':configured,'storage_outcome':'configured','stages':['backup','storage']})
            override=directory/'app.override.yml'
            raw=cfg['override_text'].encode()
            if hashlib.sha256(raw).hexdigest()!=cfg['override_sha256']:raise ValueError('Override changed')
            with override.open('xb') as stream:stream.write(raw)
            save({'pending_stage':'switch_app','override':str(override)})
            switch_app(runtime,str(override),expected_image_id=cfg['candidate_image_id'],candidate_tag=cfg['candidate_image'],
                       verify_current=original,verify_idle_and_closed=lambda:original() and closed(),save=save,authorized=True,override_sha256=cfg['override_sha256'])
            state=reconcile(runtime,cfg['candidate_image_id'],cfg['candidate_image'],str(override))
            if state.get('verified') is not True or state['state']!='candidate':raise ValueError('Post-switch runtime differs')
            save({'pending_stage':'readonly_http','stages':['backup','storage','switch_app']})
            # Loopback acceptance runs inside container network namespace, not host.
            check_code=cfg['http_program']+'\nprint(json.dumps(check('+repr(cfg['http_checks'])+',"scene-release-readonly")),flush=True)\n'
            accepted=False
            for attempt in range(10):
                try:
                    raw=subprocess.check_output(['docker','exec',container(),'/usr/bin/python3','-B','-c',check_code],text=True,stderr=subprocess.PIPE,timeout=60)
                    checks=json.loads(raw)
                    if checks.get('verified') is not True:raise ValueError('HTTP checks incomplete')
                    accepted=True;break
                except (subprocess.CalledProcessError,subprocess.TimeoutExpired):
                    if attempt==9:raise
                    time.sleep(2)
            if not accepted or not inputs_unchanged():raise ValueError('Final acceptance incomplete')
            save({'success':True,'pending_stage':None,'http':checks,'stages':['backup','storage','switch_app','readonly_http']})
        except Exception as exc:
            failed=result.get('pending_stage')
            save({'error_type':type(exc).__name__,'failed_stage':failed})
            if failed in ('switch_app','readonly_http'):
                save({'rollback':'requires_reconciliation'})
                try:
                    original_receipt=result['backup']
                    backup_rb=Path(original_receipt['backup_directory'])/'rollback-image.override.yml'
                    rb=directory/'rollback.override.yml'
                    rb_raw=backup_rb.read_bytes()
                    expected_rb_sha=original_receipt['sha256']['rollback-image.override.yml']
                    if hashlib.sha256(rb_raw).hexdigest()!=expected_rb_sha:raise ValueError('Rollback backup changed')
                    with rb.open('xb') as stream:stream.write(rb_raw)
                    def safe():
                        value=probe()
                        state=reconcile(runtime,cfg['candidate_image_id'],cfg['candidate_image'],str(override))
                        return idle(value) and state['state'] in ('candidate','original') and state.get('mount_verified') is True
                    rolled=rollback(runtime,str(rb),expected_rb_sha,original_receipt['rollback_image'],safe,save,authorized=True)
                    save({'rollback':'verified','rollback_result':rolled,'success':False})
                except Exception as error:save({'rollback':'blocked_or_failed','rollback_error_type':type(error).__name__})
            return result
    return result
