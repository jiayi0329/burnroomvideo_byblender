"""Evidence copies only. Never delete, render, deploy or touch source assets."""
from pathlib import Path
import json
import hashlib
from experiments.story18_package import confined
from render_engine.jobs.operation_logging import traced,current_context

VIDEO_SHA='1f4fd165f52323c0a28c0c261c95fc25ddc94225b564cf889e413fa83ab3bfd2'


@traced('room.v15.baseline','verify_original_evidence')
def verify_evidence(directory):
    root=Path(directory).resolve();receipt=json.loads((root/'execution-receipt.json').read_text(encoding='utf-8'))
    if receipt.get('rendered') is not True or receipt.get('exit_code')!=0 or receipt.get('scope')!='room8_v15_18s_432frames':raise ValueError('Not successful V15 movie03')
    video=receipt['video']
    if video['sha256']!=VIDEO_SHA or not video['full_decode_passed'] or not video['inputs_unchanged']:raise ValueError('Wrong selected video')
    for name,h in receipt['artifacts'].items():
        if hashlib.sha256(confined(root,name).read_bytes()).hexdigest()!=h:raise ValueError('Evidence changed: '+name)
    return receipt


@traced('room.v15.baseline','archive_local_evidence')
def archive_local(directory,output_root):
    from datetime import datetime,timezone
    import uuid
    root=Path(directory).resolve();output_root=Path(output_root).resolve();receipt=verify_evidence(root)
    if output_root.is_relative_to(root) or root.is_relative_to(output_root):raise ValueError('Independent archive directory required')
    output_root.mkdir(parents=True,exist_ok=True)
    target=output_root/('v15-'+uuid.uuid4().hex);target.mkdir()
    hashes=dict(receipt['artifacts']);hashes['execution-receipt.json']=hashlib.sha256((root/'execution-receipt.json').read_bytes()).hexdigest()
    for name,h in hashes.items():
        src=confined(root,name);dst=confined(target/'evidence',name);dst.parent.mkdir(parents=True,exist_ok=True)
        with dst.open('xb') as stream:stream.write(src.read_bytes())
        if hashlib.sha256(dst.read_bytes()).hexdigest()!=h:raise ValueError('Archive copy differs')
    acceptance={'baseline_id':'room8-v15-18s-movie03','user_visual_confirmation':True,'mentor_visual_approval':False,
        'trace_id':current_context().get('trace_id'),
        'confirmed_on':'2026-12-09','recorded_at_utc':datetime.now(timezone.utc).isoformat(),'video_sha256':VIDEO_SHA,
        'historical_receipts_unchanged':True,'evidence_files':len(hashes),'full_frame_sequence_present':False,
        'note':'Local evidence includes 11 selected PNGs; all 432 PNGs require remote persistent archive.'}
    (target/'user-acceptance.json').write_text(json.dumps(acceptance,indent=2),encoding='utf-8')
    (target/'files.sha256.json').write_text(json.dumps(hashes,indent=2),encoding='utf-8')
    return {'archive':str(target),'files_verified':len(hashes),'remote_full_archive_complete':False}


def remote_archive(cfg):
    """Self-contained CPU-only function shipped to the existing container.

    Caller MUST first verify its /app/data bind mount and reviewed image.
    """
    import hashlib,json,os,shutil,stat,time,uuid
    from pathlib import Path
    started=time.monotonic();source=Path(cfg['source'])
    if source.parent!=Path('/tmp') or not source.name.startswith('room8-story18-') or source.is_symlink():raise ValueError('Unexpected source directory')
    source=source.resolve(strict=True);receipt_path=source/'execution-receipt.json'
    def digest(p):
        h=hashlib.sha256()
        with p.open('rb') as stream:
            for chunk in iter(lambda:stream.read(1024*1024),b''):h.update(chunk)
        return h.hexdigest()
    if digest(receipt_path)!=cfg['receipt_sha256']:raise ValueError('Original receipt differs')
    r=json.loads(receipt_path.read_text(encoding='utf-8'))
    if not r.get('rendered') or r.get('exit_code')!=0 or r['video']['sha256']!=cfg['video_sha256']:raise ValueError('Unexpected movie evidence')
    hashes={}
    for p in source.rglob('*'):
        mode=p.lstat().st_mode
        if stat.S_ISLNK(mode) or not (stat.S_ISDIR(mode) or stat.S_ISREG(mode)):raise ValueError('Symlink/special file refused')
        if p.is_file():hashes[p.relative_to(source).as_posix()]=digest(p)
    for name,h in r['artifacts'].items():
        if hashes.get(name)!=h:raise ValueError('Remote original artifact differs')
    manifests=list(source.glob('movie-output/*/render-manifest.json'))
    if len(manifests)!=1:raise ValueError('Unique render manifest required')
    frames=json.loads(manifests[0].read_text(encoding='utf-8'))['frames'];parent=manifests[0].parent
    if len(frames)!=432 or len({v['file'] for v in frames})!=432:raise ValueError('Full frame manifest missing')
    for v in frames:
        p=(parent/v['file']).resolve()
        if not p.is_relative_to(parent) or hashes.get(p.relative_to(source).as_posix())!=v['sha256']:raise ValueError('Full PNG sequence incomplete/corrupt')
    expected={f'frame_{i:06d}.png' for i in range(1,433)}
    if {p.name for p in (parent/'frames').iterdir()}!=expected:raise ValueError('Unexpected PNG sequence')
    base=Path('/app/data/archives/room8-v15-18s')
    probe=base
    while not probe.exists():probe=probe.parent
    if probe.resolve()!=probe:raise ValueError('Archive ancestor redirects')
    size=sum((source/name).stat().st_size for name in hashes)
    if size>8*1024**3 or shutil.disk_usage(probe).free<size+512*1024**2:raise ValueError('Archive disk budget insufficient')
    base.mkdir(parents=True,exist_ok=True);target=base/('archive-'+uuid.uuid4().hex);target.mkdir()
    for name,h in hashes.items():
        src=source/name;dst=target/'evidence'/name;dst.parent.mkdir(parents=True,exist_ok=True)
        with src.open('rb') as incoming,dst.open('xb') as outgoing:
            shutil.copyfileobj(incoming,outgoing,1024*1024);outgoing.flush();os.fsync(outgoing.fileno())
        if digest(dst)!=h or digest(src)!=h:raise ValueError('Source changed or copied bytes differ; keep incomplete archive for review')
    report={'archived':True,'baseline_id':'room8-v15-18s-movie03','archive_directory':str(target),
        'user_visual_confirmation':True,'mentor_visual_approval':False,'confirmed_on':'2026-12-09',
        'files_verified':len(hashes),'complete_png_frames':432,'video_sha256':cfg['video_sha256'],
        'source_receipt_sha256':cfg['receipt_sha256'],'inputs_unchanged':True,'render_started':False,
        'production_modified':False,'trace_id':cfg['trace_id'],'bytes_copied':size,'elapsed_s':time.monotonic()-started}
    (target/'archive-files.json').write_text(json.dumps(hashes,indent=2),encoding='utf-8')
    (target/'archive-receipt.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report


REMOTE_HOST=r'''
import json,subprocess,sys
cfg=json.load(sys.stdin)
def query(command):return subprocess.run(command,capture_output=True,text=True,check=True,timeout=20).stdout.strip()
ids=query(['docker','ps','--filter','label=com.docker.compose.service=app-server','--filter','label=com.docker.compose.project=burnroom-deploy-package','--format','{{.ID}}']).splitlines()
if len(ids)!=1:raise RuntimeError('Unique existing app-server required')
detail=json.loads(query(['docker','inspect',ids[0]]))[0]
if detail['Image']!='sha256:c009543fba4c67b0cd8e8d8594056fcbf24733c765197bb9c490c244254ed5ae':raise RuntimeError('Reviewed image changed; stop')
mounts=[m for m in detail['Mounts'] if m['Destination']=='/app/data']
if len(mounts)!=1 or mounts[0]['Type']!='bind' or mounts[0]['Source']!='/data/zhaojy/burnroom-data/app-data' or not mounts[0]['RW']:raise RuntimeError('Persistent mount not verified; stop')
script=cfg.pop('container_script')
reply=subprocess.run(['docker','exec','-i',ids[0],'/usr/bin/python3','-B','-c',script],input=json.dumps(cfg),text=True,capture_output=True,timeout=1800)
if reply.stderr:sys.stderr.write(reply.stderr);sys.stderr.flush()
if reply.returncode:raise RuntimeError('Archive failed; inspect errors, no automatic retry')
report=json.loads(reply.stdout);report['host_archive_directory']=report['archive_directory'].replace('/app/data/','/data/zhaojy/burnroom-data/app-data/',1)
print(json.dumps(report),flush=True)
'''


INSPECT_HOST=r'''
import json,subprocess
def query(command):return subprocess.run(command,capture_output=True,text=True,check=True,timeout=20).stdout.strip()
ids=query(['docker','ps','--filter','label=com.docker.compose.service=app-server','--filter','label=com.docker.compose.project=burnroom-deploy-package','--format','{{.ID}}']).splitlines()
if len(ids)!=1:raise RuntimeError('Unique existing app-server required')
detail=json.loads(query(['docker','inspect',ids[0]]))[0]
print(json.dumps({'readonly':True,'image_id':detail['Image'],
 'mounts':[{k:m.get(k) for k in ('Type','Source','Destination','RW')} for m in detail['Mounts']],
 'render_started':False,'remote_files_written':False}),flush=True)
'''


@traced('room.v15.baseline','inspect_runtime_mounts_readonly')
def inspect_runtime(result_root):
    import shlex,subprocess,uuid
    root=Path(result_root).resolve();root.mkdir(parents=True,exist_ok=True)
    out=root/('inspect-'+uuid.uuid4().hex);out.mkdir()
    command=['ssh','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-p','7777','zhaojy@172.25.76.201','python3 -B -c '+shlex.quote(INSPECT_HOST)]
    # SSH uses the user's console for authentication; no password is read here.
    reply=subprocess.run(command,stdout=subprocess.PIPE,text=True,check=True,timeout=120)
    report=json.loads(reply.stdout)
    if report.get('readonly') is not True:raise ValueError('Unexpected inspection response')
    report['trace_id']=current_context().get('trace_id')
    (out/'inspection.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return {'inspection':str(out/'inspection.json'),**report}


@traced('room.v15.baseline','archive_remote_transport')
def archive_remote(directory,result_root):
    import inspect,shlex,subprocess,sys,threading,os,uuid
    from experiments.shortfilm_contract import sha
    root=Path(directory).resolve();r=verify_evidence(root)
    result_root=Path(result_root).resolve();result_root.mkdir(parents=True,exist_ok=True)
    out=result_root/('archive-request-'+uuid.uuid4().hex);out.mkdir()
    cfg={'source':r['remote_directory'],'receipt_sha256':sha(root/'execution-receipt.json'),
        'video_sha256':VIDEO_SHA,'trace_id':current_context().get('trace_id') or 'v15-archive-'+uuid.uuid4().hex}
    cfg['container_script']=inspect.getsource(remote_archive)+"\nimport json,sys\nprint(json.dumps(remote_archive(json.load(sys.stdin))),flush=True)\n"
    (out/'request.json').write_text(json.dumps({k:v for k,v in cfg.items() if k!='container_script'},indent=2),encoding='utf-8')
    command=['ssh','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-p','7777','zhaojy@172.25.76.201','python3 -B -c '+shlex.quote(REMOTE_HOST)]
    process=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    def relay():
        while True:
            chunk=os.read(process.stderr.fileno(),4096)
            if not chunk:break
            sys.stderr.write(chunk.decode('utf-8',errors='replace'));sys.stderr.flush()
    thread=threading.Thread(target=relay,daemon=True);thread.start()
    try:process.stdin.write(json.dumps(cfg).encode('utf-8'));process.stdin.close()
    except BrokenPipeError:pass
    response=process.stdout.read();process.wait();thread.join()
    (out/'response.json').write_bytes(response)
    if process.returncode:raise RuntimeError('SSH/archive failed; preserve request, no automatic retry')
    report=json.loads(response)
    if not report.get('archived') or report['video_sha256']!=VIDEO_SHA or report['complete_png_frames']!=432:raise ValueError('Archive receipt invalid')
    return report
