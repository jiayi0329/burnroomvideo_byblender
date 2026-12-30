"""App-only repair coordinator. No database dump/migration/object mutations."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import time
from tools.integration.scene_import_app_adapter import switch_app
from tools.integration.scene_import_runtime_adapter import reconcile,rollback
from tools.integration.scene_import_candidate_trial import GATES
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage


def coordinate(cfg,directory,*,authorized=False):
    if authorized is not True:raise ValueError('App-only patch not approved')
    if cfg.get('scope')!='options_patch_app_only':raise ValueError('Unexpected scope')
    import fcntl,stat
    root=Path(directory);runtime=cfg['expected_runtime']
    result={'success':False,'database_modified':False,'bucket_modified':False,'render_started':False,'rollback':'not_requested'}
    def save(event):
        result.update(event)
        path=root/'receipt.next'
        with path.open('w',encoding='utf-8') as out:
            json.dump(result,out,indent=2);out.flush();os.fsync(out.fileno())
        path.replace(root/'receipt.json')
    def probe():
        output=io.StringIO()
        with contextlib.redirect_stdout(output):exec(cfg['probe'],{})
        return json.loads(output.getvalue())
    def idle(value):return not (value['active_tasks'] or value['invalid_status_files'] or value['blender_pids'] or value['gpu_pids']) and value['gpu_query_ok']
    def original():
        value=probe()
        return idle(value) and value['actual_runtime']==runtime and value['compose_sha256']==cfg['compose_sha256']
    def app():
        ids=subprocess.check_output(['docker','ps','-q','--filter','label=com.docker.compose.service=app-server',
            '--filter','label=com.docker.compose.project='+runtime['project']],text=True,timeout=30).split()
        if len(ids)!=1:raise ValueError('App count')
        return ids[0]
    def closed():
        code='import json,os;print(json.dumps([os.getenv(k,"0") for k in '+repr(GATES)+']))'
        raw=subprocess.check_output(['docker','exec',app(),'/usr/bin/python3','-B','-c',code],text=True,timeout=30)
        return all(v=='0' for v in json.loads(raw))
    initial=probe()
    if not original() or not closed():raise ValueError('Initial state differs')
    lock=Path(initial['app_data_mount']['Source'])/'.room_animation_gpu.lock'
    if lock.resolve()!=lock or not stat.S_ISREG(lock.stat().st_mode):raise ValueError('Original lock required')
    with lock.open('rb') as held,bind_context(sink=JsonlSink(root/'operations')):
        st=os.fstat(held.fileno())
        if cfg['expected_lock']!={'inode':st.st_ino,'device':st.st_dev}:raise ValueError('Lock changed')
        fcntl.flock(held,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if not original() or not closed():raise ValueError('Locked state differs')
        # Preserve exact current Compose and image identity; DB unchanged so no new dump.
        for index,name in enumerate(runtime['compose_files'],1):
            raw=Path(name).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=cfg['compose_sha256'][name]:raise ValueError('Compose changed')
            (root/f'compose-{index}.yml').write_bytes(raw)
        old_id=subprocess.check_output(['docker','image','inspect','--format','{{.Id}}',runtime['image']],text=True,timeout=30).strip()
        if old_id!=runtime['image_id']:raise ValueError('Rollback tag changed')
        rb=root/'rollback.override.yml';rb.write_text('services:\n  app-server:\n    image: '+runtime['image']+'\n',encoding='utf-8')
        rb_sha=hashlib.sha256(rb.read_bytes()).hexdigest()
        override=root/'app.override.yml'
        if hashlib.sha256(cfg['override_text'].encode()).hexdigest()!=cfg['override_sha256']:raise ValueError('Override changed')
        override.write_text(cfg['override_text'],encoding='utf-8')
        save({'pending_stage':'switch_app','original_image_id':old_id})
        try:
            switch_app(runtime,str(override),expected_image_id=cfg['candidate_image_id'],candidate_tag=cfg['candidate_image'],
                verify_current=original,verify_idle_and_closed=lambda:original() and closed(),save=save,authorized=True,override_sha256=cfg['override_sha256'])
            state=reconcile(runtime,cfg['candidate_image_id'],cfg['candidate_image'],str(override))
            if state.get('verified') is not True or state['state']!='candidate':raise ValueError('Candidate state differs')
            save({'pending_stage':'readonly_http'})
            code=cfg['http_program']+'\nprint(json.dumps(check('+repr(cfg['http_checks'])+',"options-patch-readonly")),flush=True)\n'
            for attempt in range(10):
                try:
                    raw=subprocess.check_output(['docker','exec',app(),'/usr/bin/python3','-B','-c',code],text=True,stderr=subprocess.PIPE,timeout=60)
                    checks=json.loads(raw)
                    if checks.get('verified') is not True:raise ValueError('HTTP not verified')
                    break
                except (subprocess.CalledProcessError,subprocess.TimeoutExpired):
                    if attempt==9:raise
                    time.sleep(2)
            save({'success':True,'pending_stage':None,'http':checks,'actual_runtime':state['actual_runtime'],'runtime_unknown':False})
        except Exception as exc:
            save({'error_type':type(exc).__name__,'rollback':'requires_reconciliation'})
            try:
                def safe():
                    value=probe();state=reconcile(runtime,cfg['candidate_image_id'],cfg['candidate_image'],str(override))
                    return idle(value) and state['state'] in ('candidate','original') and state.get('mount_verified') is True and closed()
                checked=rollback(runtime,str(rb),rb_sha,runtime['image'],safe,save,authorized=True)
                save({'rollback':'verified','rollback_result':checked,'success':False})
            except Exception as error:save({'rollback':'blocked_or_failed','rollback_error_type':type(error).__name__})
        return result
