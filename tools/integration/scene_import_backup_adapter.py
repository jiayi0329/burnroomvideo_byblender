"""Host backup primitive. No CLI; future executor must hold original lock."""
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import uuid
from render_engine.jobs.operation_logging import traced,stage


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1048576),b''):h.update(chunk)
    return h.hexdigest()


@traced('scene.import.release','new_production_backup')
def backup(runtime,compose_sha256,postgres_id,verify_idle_runtime,lock_fd,*,authorized=False,
           verify_protected_inputs=None,expected_lock=None):
    if authorized is not True:raise ValueError('Backup not approved')
    import fcntl,os,stat
    held=os.fstat(lock_fd)
    if expected_lock!={'inode':held.st_ino,'device':held.st_dev}:
        raise ValueError('Original maintenance lock binding differs')
    # Reassert exclusive lock on the same descriptor; never open/create another lock.
    if not stat.S_ISREG(held.st_mode):raise ValueError('Invalid maintenance lock')
    fcntl.flock(lock_fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if verify_idle_runtime() is not True:raise ValueError('Runtime preconditions failed')
    if verify_protected_inputs is None or verify_protected_inputs() is not True:
        raise ValueError('Protected input hashes required')
    files=runtime['compose_files']
    if list(compose_sha256)!=files or any(digest(Path(p))!=compose_sha256[p] for p in files):
        raise ValueError('Compose changed')
    suffix=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]
    root=Path('/data/zhaojy/burnroom-data/deploy-backups')
    if root.resolve(strict=True)!=root:raise ValueError('Backup root redirected')
    directory=root/suffix;directory.mkdir(mode=0o700)
    receipt={'backup_complete':False,'backup_directory':str(directory),'expected_runtime':runtime,
             'compose_sha256':compose_sha256,'database_restore_tested':False,'full_data_volume_backup':False,
             'full_image_export':False,'sha256':{}}
    def save():(directory/'backup-receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    def command(args,**kwargs):return subprocess.run(args,check=True,stderr=subprocess.PIPE,timeout=300,**kwargs)
    save()
    try:
        with stage('scene.import.release','database_dump'):
            receipt['pending_stage']='database_dump';save()
            target=directory/'database.dump'
            with target.open('xb') as output:
                command(['docker','exec',postgres_id,'pg_dump','-U','postgres','-Fc','burnroom'],stdout=output)
            if not target.stat().st_size:raise ValueError('Empty database dump')
            with target.open('rb') as source:
                command(['docker','exec','-i',postgres_id,'pg_restore','--list'],stdin=source,stdout=subprocess.DEVNULL)
            receipt['database_dump_format_checked']=True
        receipt['pending_stage']='compose_and_image';save()
        for i,name in enumerate(files,1):
            raw=Path(name).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=compose_sha256[name]:raise ValueError('Compose changed during backup')
            (directory/f'compose-{i}.yml').write_bytes(raw)
        rollback='burnroom-app:rollback-'+suffix
        # Refuse an existing tag before creating this unique reference.
        found=subprocess.check_output(['docker','images','-q','--filter','reference='+rollback],text=True,timeout=30).strip()
        if found:raise ValueError('Rollback tag exists')
        command(['docker','tag',runtime['image_id'],rollback],stdout=subprocess.DEVNULL)
        actual=subprocess.check_output(['docker','image','inspect','--format','{{.Id}}',rollback],text=True,timeout=30).strip()
        if actual!=runtime['image_id']:raise ValueError('Rollback image differs')
        (directory/'image-tag.txt').write_text(rollback+'\n',encoding='utf-8')
        (directory/'rollback-image.override.yml').write_text('services:\n  app-server:\n    image: '+rollback+'\n',encoding='utf-8')
        if verify_idle_runtime() is not True:raise ValueError('Runtime changed during backup')
        if verify_protected_inputs() is not True:raise ValueError('Protected inputs changed')
        receipt.update(rollback_image=rollback,running_image_unchanged=True,compose_unchanged=True,
                       original_inputs_unchanged=True,backup_complete=True,pending_stage=None)
        receipt['sha256']={p.name:digest(p) for p in directory.iterdir() if p.name!='backup-receipt.json'}
    except Exception as exc:
        receipt['error_type']=type(exc).__name__
        save()
        raise
    save();return receipt
