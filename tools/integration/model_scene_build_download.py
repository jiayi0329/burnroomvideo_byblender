"""Read only an existing approved CPU trial archive; never runs Docker or Blender."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shlex
import subprocess
import tarfile
import uuid

from tools.integration import model_scene_build_review as review
from render_engine.jobs.operation_logging import bind_context, JsonlSink, stage
from render_engine.jobs.room_animation_job import fingerprint


def unpack(archive_path, destination):
    destination=Path(destination).resolve();destination.mkdir(exist_ok=False)
    with tarfile.open(archive_path,'r:') as archive:
        members=archive.getmembers()
        if len(members)>5000 or sum(m.size for m in members)>64*1024**2:raise ValueError('Evidence budget exceeded')
        for item in members:
            rel=PurePosixPath(item.name)
            if rel.is_absolute() or '..' in rel.parts or '\\' in item.name or ':' in item.name:raise ValueError('Unsafe evidence path')
            target=destination.joinpath(*rel.parts)
            if len(str(target))>240:raise ValueError('Evidence destination still too long')
            if item.isdir():target.mkdir(parents=True,exist_ok=True);continue
            if not item.isfile() or target.resolve()!=target:raise ValueError('Evidence links refused')
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open('xb') as stream:stream.write(archive.extractfile(item).read())


def verify_download(download, expected):
    receipt=json.loads((download/'trial-receipt.json').read_text(encoding='utf-8'))
    if receipt!=expected['receipt'] or receipt.get('technical_complete') is not True:raise ValueError('Trial receipt changed')
    for value,prefix in ((receipt['asset_id'],'asset-'),(receipt['job_id'],'build-')):
        if not value.startswith(prefix) or len(value)!=len(prefix)+32 or any(c not in '0123456789abcdef' for c in value[len(prefix):]):raise ValueError('Invalid artifact identity')
    job=download/'uploaded_assets'/receipt['asset_id']/'scene_builds'/receipt['job_id']
    spec=json.loads((job/'configuration.json').read_text(encoding='utf-8'))
    if fingerprint({k:v for k,v in spec.items() if k!='signature'})!=spec['signature']:raise ValueError('Snapshot changed')
    report=job/'build-report.json'
    if review.digest(report.read_bytes())!=(job/'report.sha256').read_text(encoding='ascii'):raise ValueError('Report SHA changed')
    result=json.loads(report.read_text(encoding='utf-8'))
    if result['configuration_signature']!=spec['signature'] or result['outputs']!=receipt['outputs']:raise ValueError('Output binding changed')
    for entry in result['outputs']:
        if entry['file'] not in ('scene.blend','scene.glb'):raise ValueError('Unknown artifact')
        path=job/'output'/entry['file']
        if path.stat().st_size!=entry['size_bytes'] or review.digest(path.read_bytes())!=entry['sha256']:raise ValueError('Artifact changed')
    with (job/'output/scene.blend').open('rb') as stream:
        if stream.read(7)!=b'BLENDER':raise ValueError('BLEND header invalid')
    from backend.services.model_assets import validate_glb
    validate_glb(job/'output/scene.glb')
    return {'blend':str(job/'output/scene.blend'),'glb':str(job/'output/scene.glb'),
            'build_report':str(report),'blender_log':str(job/'blender.log'),
            'checks':result['checks'],'metrics':result['metrics'],'outputs':result['outputs']}


def recover(plan_path, plan_sha, receipt_path):
    plan_path,receipt_path=Path(plan_path),Path(receipt_path)
    raw=plan_path.read_bytes()
    if review.digest(raw)!=plan_sha:raise ValueError('Plan changed; no SSH')
    plan=json.loads(raw);receipt=json.loads(receipt_path.read_text(encoding='utf-8'))
    if receipt.get('technical_complete') is not True or receipt.get('remote_directory')!=plan['remote_directory']:raise ValueError('Successful bound receipt required')
    if len(receipt.get('evidence_sha256',''))!=64:raise ValueError('Evidence SHA missing')
    root=review.ROOT/'data/cpu'/uuid.uuid4().hex[:8];root.mkdir(parents=True)
    remote=receipt['remote_directory']+'/evidence.tar'
    code=("import hashlib,sys;from pathlib import Path;p=Path("+repr(remote)+");"
          "assert p.resolve()==p and p.is_file() and p.stat().st_size<=67108864;"
          "h=hashlib.sha256(p.read_bytes()).hexdigest();assert h=="+repr(receipt['evidence_sha256'])+";"
          "f=p.open('rb');\nfor block in iter(lambda:f.read(1048576),b''):sys.stdout.buffer.write(block)\n")
    with bind_context(sink=JsonlSink(root/'operations')),stage('model.build.trial','readonly_evidence_download'):
        archive=root/'evidence.tar'
        with archive.open('xb') as target:
            reply=subprocess.run(['ssh','-p','7777','-o','ConnectTimeout=10','-o','ServerAliveInterval=15','-o','ServerAliveCountMax=2',
                'zhaojy@172.25.76.201','python3 -c '+shlex.quote(code)],stdout=target,timeout=180)
        if reply.returncode:raise RuntimeError('Read-only download failed; no build/retry requested')
        if archive.stat().st_size>64*1024**2 or review.digest(archive.read_bytes())!=receipt['evidence_sha256']:raise ValueError('Downloaded evidence SHA mismatch')
        download=root/'f';unpack(archive,download)
        result={**verify_download(download,receipt),'scope':'readonly_existing_cpu_trial_evidence',
                'local_directory':str(root),'new_build_started':False,'remote_files_written':False,
                'artifact_sha_verified':True,'visual_approved':False}
        (root/'download-receipt.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',required=True,type=Path);parser.add_argument('--plan-sha',required=True)
    parser.add_argument('--receipt',required=True,type=Path)
    args=parser.parse_args();print(json.dumps(recover(args.plan,args.plan_sha,args.receipt),indent=2),flush=True)


if __name__=='__main__':main()
