"""Reviewed host payload: candidate CPU build/trial only, never switch production."""
import base64
import contextlib
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tarfile
import tempfile
import time


def run(cfg):
    receipt = {'success':False, 'production_switched':False, 'database_modified':False,
               'render_started':False, 'candidate_image':cfg['candidate_image']}
    started=time.monotonic()
    def query(args, timeout=60):
        return subprocess.check_output(args, stderr=subprocess.PIPE, text=True, timeout=timeout).strip()
    def probe():
        stream=io.StringIO()
        with contextlib.redirect_stdout(stream): exec(cfg['probe'], {})
        value=json.loads(stream.getvalue())
        if value['actual_runtime'] != cfg['expected_runtime'] or value['compose_sha256'] != cfg['compose_sha256']:
            raise ValueError('Runtime changed')
        if value['active_tasks'] or value['invalid_status_files'] or value['blender_pids'] or value['gpu_pids'] or not value['gpu_query_ok']:
            raise ValueError('Resources unavailable')
        return value
    current=probe()
    lock_path=Path(current['app_data_mount']['Source'])/'.room_animation_gpu.lock'
    if lock_path.resolve()!=lock_path or not stat.S_ISREG(lock_path.stat().st_mode): raise ValueError('Lock path differs')
    os.umask(0o077)
    with lock_path.open('r') as lock:
        if os.fstat(lock.fileno()).st_ino != current['lock']['inode']: raise ValueError('Lock changed')
        fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        probe()
        if query(['docker','image','inspect','--format','{{.Id}}',cfg['expected_runtime']['image']]) != cfg['expected_runtime']['image_id']:
            raise ValueError('Base tag changed')
        if cfg.get('existing_image_id'):
            if query(['docker','image','inspect','--format','{{.Id}}',cfg['candidate_image']]) != cfg['existing_image_id']:
                raise ValueError('Existing candidate image changed')
        elif query(['docker','images','--quiet','--filter','reference='+cfg['candidate_image']]):
            raise ValueError('Candidate already exists; reconcile without retry')
        raw=base64.b64decode(cfg['context'],validate=True)
        if hashlib.sha256(raw).hexdigest()!=cfg['context_sha256']:raise ValueError('Context changed')
        directory=Path(tempfile.mkdtemp(prefix='scene-image-trial-'))
        receipt['directory']=str(directory)
        def save():
            receipt['elapsed_seconds']=time.monotonic()-started
            (directory/'receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
        save()
        try:
            with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as archive:
                seen=set()
                for item in archive:
                    if not item.isfile() or item.name in seen or item.name.startswith('/') or '..' in Path(item.name).parts:
                        raise ValueError('Unsafe context')
                    seen.add(item.name)
                    target=directory/item.name;target.parent.mkdir(parents=True,exist_ok=True)
                    target.write_bytes(archive.extractfile(item).read())
            dockerfile=(directory/'Dockerfile.review').read_text()
            if not dockerfile.startswith('FROM '+cfg['expected_runtime']['image']+'\n'):
                raise ValueError('Base differs')
            # Evidence remains host-private; do not mount host directories into trial.
            (directory/'driver.py').write_text(cfg['driver'],encoding='utf-8')
            (directory/'installation.json').write_text(json.dumps(cfg['installation']),encoding='utf-8')
            receipt['stage']='reuse_image' if cfg.get('existing_image_id') else 'build';save()
            if not cfg.get('existing_image_id'):
                with (directory/'build.log').open('wb') as log:
                    subprocess.run(['docker','build','--network=none','--pull=false','-f',str(directory/'Dockerfile.review'),
                                    '-t',cfg['candidate_image'],str(directory)],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600)
            receipt['image_id']=query(['docker','image','inspect','--format','{{.Id}}',cfg['candidate_image']])
            receipt['stage']='isolated_api';save()
            name='scene-api-'+cfg['request_id']
            command=['docker','run','--name',name,'--label','burnscape.scene_trial='+cfg['request_id'],
                     '--network=none','--runtime=runc','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges',
                     '--user','0:0','--cpus=2','--memory=4g','--memory-swap=4g','--pids-limit=128',
                     '--tmpfs','/tmp:rw,nosuid,nodev,size=128m']
            for gate in cfg['gates']: command+=['-e',gate+'=0']
            command += ['-e','PYTHONDONTWRITEBYTECODE=1','-e','HOME=/tmp','-e','PYTHONPATH=/app', '--entrypoint','/usr/bin/python3',
                        cfg['candidate_image'],'-B','-c',cfg['driver']]
            try:
                try:
                    value=query(command,timeout=120)
                except subprocess.CalledProcessError as error:
                    # Private evidence only. Never put raw subprocess text in public receipt.
                    (directory/'api-stdout.log').write_text(error.stdout or '',encoding='utf-8')
                    (directory/'api-stderr.log').write_text(error.stderr or '',encoding='utf-8')
                    receipt['api_exit_code']=error.returncode
                    raise
                (directory/'api.json').write_text(value,encoding='utf-8')
                result=json.loads(value.splitlines()[-1])
                if result.get('closed_api_verified') is not True:raise ValueError('API trial incomplete')
                receipt['api']=result
            finally:
                # Only this exact name and unique label may be removed.
                found=query(['docker','ps','-aq','--filter','name=^/'+name+'$','--filter','label=burnscape.scene_trial='+cfg['request_id']]).split()
                if len(found)>1:raise ValueError('Ambiguous cleanup')
                for container in found:query(['docker','rm','-f',container])
            probe();receipt['success']=True;receipt['runtime_unchanged']=True
        except Exception as exc:
            receipt['error_type']=type(exc).__name__
        save()
        return receipt


if __name__=='__main__':
    result=run(json.load(sys.stdin));print(json.dumps(result),flush=True)
    if not result['success']:raise SystemExit(2)
