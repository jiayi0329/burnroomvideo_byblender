"""Closed V15 release candidate; optional explicit read-only SSH inspection.

Builds the canonical release from an immutable Git archive, overlays only the
approved frozen sources, then imports/checks the extracted installation on CPU.
Working-tree SQL/presets, Git settings and historical fingerprints stay intact.
No deployment, Docker mutation, database access or GPU execution command.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import inspect
from pathlib import Path, PurePosixPath
import subprocess
import shlex
import sys
import tarfile
import uuid

from backend.paths import PACKAGE_FILES, BASELINE_MIGRATION_SHA256
from render_engine.paths import CODE_FILES
from experiments.story18_package import MANIFEST, confined, verify_sources
from render_engine.jobs.operation_logging import bind_context, JsonlSink, stage, traced

ROOT = Path(__file__).resolve().parents[2]
# Last approved receipt, not a claim about the server's present state.
BASE_IMAGE = 'burnroom-app:spatial-readonly-aded5eb08095'
BASE_IMAGE_ID = 'sha256:c009543fba4c67b0cd8e8d8594056fcbf24733c765197bb9c490c244254ed5ae'
REVIEWED_OVERLAY = ('backend/services/room_v15_service.py', 'backend/services/room_v15_runtime.py')
PRIVATE_ROOT = '/app/data/archives/room8-v15-18s/archive-cc9a67e8ceda462c89f410c918ff264d/evidence/code'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def closed_override(image):
    return ('services:\n  app-server:\n    image: ' + image + '\n    environment:\n'
        '      ROOM_JOB_RENDER_ENABLED: "0"\n      ROOM_JOB_V15_ENABLED: "0"\n')


def frozen_bytes(path, name, entry):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != entry['sha256']:
        raise ValueError('Exact frozen bytes unavailable: ' + name)
    return raw


def collect_frozen(root, commit):
    """Select existing exact bytes; never normalize LF/CRLF or edit guards."""
    root = Path(root).resolve()
    manifest = json.loads((root / MANIFEST).read_text(encoding='utf-8'))
    blobs, origins = {}, {}
    for name, entry in manifest['source_files'].items():
        confined(root, name)  # Validate before passing a repository path to Git.
        raw = subprocess.check_output(['git', 'show', commit + ':' + name], cwd=root)
        if hashlib.sha256(raw).hexdigest() == entry['sha256']:
            blobs[name], origins[name] = raw, 'git_blob_exact'
        else:
            blobs[name] = frozen_bytes(root / name, name, entry)
            origins[name] = 'working_tree_exact_sha'
    return blobs, origins


def unpack(archive, destination):
    """Only fresh regular files/directories; refuse links, traversal and duplicates."""
    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=False)
    seen = set()
    with tarfile.open(archive, 'r:*') as stream:
        for member in stream:
            name = member.name.rstrip('/')
            raw = PurePosixPath(name)
            if (not name or raw.is_absolute() or '..' in raw.parts or
                    '\\' in name or ':' in name or name in seen or
                    not (member.isfile() or member.isdir())):
                raise ValueError('Unsafe candidate archive member')
            seen.add(name)
            target = confined(destination, name)
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with stream.extractfile(member) as source, target.open('xb') as output:
                    output.write(source.read())


@traced('room.v15.release', 'assemble_closed_installation')
def assemble(snapshot, canonical, install, frozen_blobs=None):
    snapshot, canonical, install = map(lambda p: Path(p).resolve(), (snapshot, canonical, install))
    if any(install.is_relative_to(p) or p.is_relative_to(install) for p in (snapshot, canonical)):
        raise ValueError('Independent installation directory required')
    manifest = json.loads((snapshot / MANIFEST).read_text(encoding='utf-8'))
    if len(manifest['source_files']) != 75 or len(manifest['private_inputs']) != 8:
        raise ValueError('Frozen release scope changed')
    if frozen_blobs is None:
        commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=snapshot, text=True).strip()
        frozen_blobs, _ = collect_frozen(snapshot, commit)
    install.mkdir(parents=True, exist_ok=False)
    for name in dict.fromkeys((*PACKAGE_FILES, *CODE_FILES)):
        target = confined(install, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(confined(canonical, name).read_bytes())
    frozen = install / 'v15-runtime'
    for name, entry in manifest['source_files'].items():
        target = confined(frozen, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = frozen_blobs[name]
        if hashlib.sha256(raw).hexdigest() != entry['sha256']:
            raise ValueError('Selected frozen bytes changed')
        target.write_bytes(raw)
        if name.startswith('experiments/'):
            public = confined(install, name)
            public.parent.mkdir(parents=True, exist_ok=True)
            public.write_bytes(target.read_bytes())
    target = confined(frozen, MANIFEST)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((snapshot / MANIFEST).read_bytes())
    if digest(install / 'backend/database/migrations/001_rooms.sql') != BASELINE_MIGRATION_SHA256:
        raise ValueError('Approved SQL fingerprint differs')
    for name in manifest['private_inputs']:
        if (install / name).exists() or (frozen / name).exists():
            raise ValueError('Private input must not enter code release')
    verify_sources(frozen)
    return {p.relative_to(install).as_posix(): digest(p) for p in sorted(install.rglob('*')) if p.is_file()}


SMOKE = r'''
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from experiments.story18_package import verify_sources
from backend.paths import migration_files
from render_engine.paths import source_paths
from fastapi.testclient import TestClient
from backend.api.main import app
assert len(verify_sources(Path.cwd()/'v15-runtime')['source_files'])==75
migration_files();source_paths(Path.cwd())
with TestClient(app) as client:
    response=client.get('/api/room-jobs/options')
    assert response.status_code==200
    profile=response.json()['profiles']['v15']
    assert profile['code_available'] is True and profile['enabled'] is False
    assert profile['private_inputs_configured'] is False
    missing=client.get('/api/room-jobs/missing-release-test/report?scene_code=release-test&room_id=Room8')
    assert missing.status_code==404
print(json.dumps({'asgi_import':True,'options_http':200,'missing_report_http':404,
    'v15_code_available':True,'v15_enabled':False,'private_inputs_configured':False,
    'frozen_sources_verified':75,'gpu_started':False}),flush=True)
'''


@traced('room.v15.release', 'prepare_local_candidate')
def prepare(root, output_root):
    root, output_root = Path(root).resolve(), Path(output_root).resolve()
    if not output_root.is_relative_to(root / 'release/out'):
        raise ValueError('Release output must stay inside release/out')
    manifest = json.loads((root / MANIFEST).read_text(encoding='utf-8'))
    guard_names = ('backend/database/migrations/001_rooms.sql', MANIFEST,
        *(f'configs/render/room_fire_round{i}.json' for i in (1, 2, 3)))
    workspace_guards = {name: digest(root / name) for name in dict.fromkeys((*guard_names, *manifest['source_files']))}
    paths = ['backend', 'render_engine', 'experiments', 'configs', 'deploy', 'Dockerfile', 'requirements.txt']
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    frozen_blobs, frozen_origins = collect_frozen(root, commit)
    dirty = subprocess.check_output(['git', 'status', '--porcelain', '--', *paths], cwd=root)
    # Permit only the two explicit compatibility fixes in this review, with
    # their individual hashes recorded. Never silently package other edits.
    changed = [line[3:] for line in dirty.decode('utf-8').splitlines()]
    if any(name not in REVIEWED_OVERLAY for name in changed):
        raise ValueError('Unreviewed runtime inputs have uncommitted changes; stop')
    overlay = {name: digest(root / name) for name in changed}
    run = output_root / ('candidate-' + uuid.uuid4().hex)
    run.mkdir(parents=True, exist_ok=False)
    with stage('room.v15.release', 'archive_commit'):
        subprocess.run(['git', 'archive', '--format=tar', '--output=' + str(run / 'commit.tar'), commit], cwd=root, check=True, timeout=60)
        unpack(run / 'commit.tar', run / 'snapshot')
    snapshot = run / 'snapshot'
    for name, expected in overlay.items():
        raw = (root / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError('Reviewed overlay changed during packaging')
        (snapshot / name).write_bytes(raw)
    with stage('room.v15.release', 'canonical_cpu_package'):
        # Only this child process; no system execution policy or workspace edits.
        reply = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
            '-File', str(snapshot / 'deploy/scripts/build.ps1')], cwd=snapshot, capture_output=True, timeout=120)
        (run / 'canonical-build.log').write_bytes(reply.stdout + reply.stderr)
        if reply.returncode:
            raise RuntimeError('Canonical build failed; inspect preserved log, no retry')
        packages = list((snapshot / 'release/out').glob('burnroom-deploy-package-*.tar.gz'))
        if len(packages) != 1:
            raise ValueError('Unique canonical package required')
        unpack(packages[0], run / 'canonical')
    files = assemble(snapshot, run / 'canonical/burnroom-deploy-package', run / 'install', frozen_blobs)
    with stage('room.v15.release', 'installed_cpu_smoke'):
        env = {k: v for k, v in os.environ.items() if not k.startswith('ROOM_') and k != 'PYTHONPATH'}
        env.update(PYTHONDONTWRITEBYTECODE='1', OPERATION_LOG_ROOT=str(run / 'smoke-logs'))
        reply = subprocess.run([sys.executable, '-B', '-c', SMOKE], cwd=run / 'install', env=env,
            capture_output=True, timeout=60)
        (run / 'installed-smoke.log').write_bytes(reply.stdout + reply.stderr)
        if reply.returncode:
            raise RuntimeError('Installed CPU smoke failed; inspect preserved log, no retry')
        smoke = json.loads(reply.stdout.decode('utf-8').splitlines()[-1])
    identity = hashlib.sha256(json.dumps({'commit': commit, 'base': BASE_IMAGE_ID, 'files': files, 'overlay': overlay}, sort_keys=True).encode()).hexdigest()
    image = 'burnroom-app:v15-web-' + identity[:12]
    (run / 'Dockerfile.review').write_text(f'FROM {BASE_IMAGE}\n' + ''.join(
        f'COPY install/{name}/ /app/{name}/\n' for name in ('backend', 'render_engine', 'configs', 'experiments', 'v15-runtime')),
        encoding='utf-8', newline='\n')
    (run / 'app-image.override.review.yml').write_text(
        closed_override(image), encoding='utf-8', newline='\n')
    (run / 'rollback-image.override.review.yml').write_text(
        closed_override(BASE_IMAGE), encoding='utf-8', newline='\n')
    provenance = {'git_commit': commit, 'runtime_overlay_sha256': overlay,
        'packaging_tool_sha256': digest(Path(__file__)), 'frozen_byte_origins': frozen_origins,
        'newline_conversion_performed': False, 'deployment_approved': False, 'gpu_authorized': False}
    (run / 'build-provenance.json').write_text(json.dumps(provenance, indent=2), encoding='utf-8')
    (run / 'files.sha256.json').write_text(json.dumps(files, indent=2), encoding='utf-8')
    with tarfile.open(run / 'candidate.tar.gz', 'w:gz') as stream:
        for p in sorted((run / 'install').rglob('*')):
            if p.is_file():
                stream.add(p, arcname=p.relative_to(run).as_posix(), recursive=False)
        for name in ('Dockerfile.review', 'app-image.override.review.yml', 'rollback-image.override.review.yml',
                     'files.sha256.json', 'build-provenance.json'):
            stream.add(run / name, arcname=name, recursive=False)
    with stage('room.v15.release', 'sealed_archive_recheck'):
        unpack(run / 'candidate.tar.gz', run / 'sealed-check')
        sealed = run / 'sealed-check/install'
        actual_names = {p.relative_to(sealed).as_posix() for p in sealed.rglob('*') if p.is_file()}
        if actual_names != set(files) or any(digest(sealed / name) != h for name, h in files.items()):
            raise ValueError('Sealed installation differs from reviewed file list')
        verify_sources(sealed / 'v15-runtime')
        if digest(sealed / 'backend/database/migrations/001_rooms.sql') != BASELINE_MIGRATION_SHA256:
            raise ValueError('Sealed canonical SQL differs')
        for p in sealed.rglob('*.py'):
            compile(p.read_bytes(), p.name, 'exec')
    if any(digest(root / name) != expected for name, expected in workspace_guards.items()):
        raise ValueError('Protected working-tree input changed during local build')
    report = {'git_commit': commit, 'reviewed_uncommitted_overlay': overlay, 'candidate_id': identity, 'image': image,
        'base_image_from_historical_receipt': BASE_IMAGE, 'expected_base_image_id': BASE_IMAGE_ID,
        'files': len(files), 'source_files_verified': 75, 'private_inputs_included': False,
        'packaging_tool_sha256': provenance['packaging_tool_sha256'],
        'sealed_archive_files_verified': len(files), 'python_sources_compiled': True,
        'frozen_byte_origins': frozen_origins, 'newline_conversion_performed': False,
        'candidate_sha256': digest(run / 'candidate.tar.gz'), 'candidate_bytes': (run / 'candidate.tar.gz').stat().st_size,
        'installed_cpu_smoke': smoke, 'directory': str(run), 'remote_runtime_rechecked': False,
        'fresh_backup_complete': False, 'deployment_approved': False, 'gpu_authorized': False,
        'deployed': False, 'render_started': False,
        'workspace_guard_sha256': workspace_guards,
        'checkout_sql_and_presets_unchanged': True,
        'scope': 'closed_local_cpu_candidate_not_deployment_or_gpu_acceptance'}
    (run / 'release-review.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report


def container_probe(cfg):
    """Read selected hashes/statuses only; never import the running application."""
    import hashlib, json, shutil, subprocess, sys
    from pathlib import Path
    data = Path('/app/data')
    private = Path(cfg['private_root'])
    def checked(path):
        if path.resolve() != path or not path.is_file() or not path.is_relative_to(data):
            raise ValueError('Probe path is missing or redirects')
        h = hashlib.sha256()
        with path.open('rb') as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b''): h.update(chunk)
        return h.hexdigest()
    def matches(path, expected, phase, name):
        cfg['_probe_stage'] = phase
        cfg['_probe_input'] = name
        return checked(path) == expected
    private_ok = all(matches(private / name, h, 'private_inputs', name) for name, h in cfg['private_inputs'].items())
    scene = data / 'KK-EEz16cmU14'
    room = scene / 'rooms/Room8/20261102T025550Z-7f677509'
    asset_ok = all(matches(scene / name if name == 'points.json' else room / 'asset' / name, h, 'room_assets', name)
        for name, h in cfg['asset_binding'].items())
    candidate_ok = matches(room / 'candidate.json', cfg['candidate_sha256'], 'room_boundary', 'candidate.json')
    cfg['_probe_stage'] = 'task_status'
    cfg.pop('_probe_input', None)
    active = invalid = 0
    statuses = list(data.glob('*/rooms/*/render_jobs/*/status.json'))
    if len(statuses) > 10000: raise ValueError('Status probe bound exceeded')
    for path in statuses:
        if path.resolve() != path: raise ValueError('Status path redirects')
        try:
            state = json.loads(path.read_text(encoding='utf-8')).get('state')
            if state not in ('created', 'preparing', 'rendering', 'encoding', 'awaiting_visual_review', 'failed', 'interrupted'):
                invalid += 1
            if state in ('created', 'preparing', 'rendering', 'encoding'): active += 1
        except (ValueError, OSError): invalid += 1
    cfg['_probe_stage'] = 'blender_version'
    blender = subprocess.run(['blender', '--version'], capture_output=True, text=True, check=True, timeout=20).stdout.splitlines()[0]
    cfg['_probe_stage'] = 'disk_space'
    return {'python': sys.version.split()[0], 'blender': blender,
        'private_inputs_verified': private_ok, 'private_files': len(cfg['private_inputs']),
        'asset_inputs_verified': asset_ok, 'candidate_verified': candidate_ok,
        'active_project_tasks': active, 'invalid_status_files': invalid,
        'data_free_bytes': shutil.disk_usage(data).free, 'remote_files_written': False}


REMOTE_HOST = r'''
import hashlib,json,os,subprocess,sys
from pathlib import Path
cfg=json.load(sys.stdin)
def query(args):return subprocess.run(args,capture_output=True,text=True,check=True,timeout=30).stdout.strip()
ids=query(['docker','ps','--filter','label=com.docker.compose.service=app-server','--filter','label=com.docker.compose.project=burnroom-deploy-package','--format','{{.ID}}']).splitlines()
if len(ids)!=1:raise RuntimeError('Unique app-server required')
raw=query(['docker','inspect','--format','{{json .Mounts}}|{{json .Config.Labels}}|{{.Config.Image}}|{{.Image}}',ids[0]])
mounts,labels,image,image_id=raw.rsplit('|',3);mounts=json.loads(mounts);labels=json.loads(labels)
if image_id!=cfg['expected_image_id']:raise RuntimeError('Running image differs; stop and review')
if not any(m.get('Type')=='bind' and m.get('Source')=='/data/zhaojy/burnroom-data/app-data' and m.get('Destination')=='/app/data' and m.get('RW') is True for m in mounts):raise RuntimeError('Persistent mount differs')
script=cfg.pop('container_script')
reply=subprocess.run(['docker','exec','-i',ids[0],'/usr/bin/python3','-B','-c',script],input=json.dumps(cfg),text=True,capture_output=True,timeout=120)
if reply.returncode:
    try:detail=json.loads(reply.stdout)
    except ValueError:detail={'error_code':'container_process_failed','failed_stage':'container_start_or_python','command_exit_code':reply.returncode}
    print(json.dumps(detail),flush=True);sys.exit(2)
result=json.loads(reply.stdout)
permissions={}
for label,path in {'gpu_lock':'/data/zhaojy/burnroom-data/app-data/.room_animation_gpu.lock','backup_receipt':'/data/zhaojy/burnroom-data/deploy-backups/20261209T154746Z-4191931/backup-receipt.json'}.items():
    try:
        stat=Path(path).stat()
        permissions[label]={'stat_ok':True,'uid':stat.st_uid,'gid':stat.st_gid,'mode':oct(stat.st_mode & 0o777),'readable':os.access(path,os.R_OK),'writable':os.access(path,os.W_OK)}
    except OSError as exc:permissions[label]={'stat_ok':False,'exception_type':type(exc).__name__,'errno':exc.errno}
result['host_permissions']={'uid':os.getuid(),'gid':os.getgid(),'resources':permissions}
compose_paths=labels.get('com.docker.compose.project.config_files','').split(',')
if not compose_paths or any(not p.startswith('/home/zhaojy/burnroom-prod/') or Path(p).resolve()!=Path(p) or not Path(p).is_file() for p in compose_paths):raise RuntimeError('Compose paths missing or redirecting')
result['compose_sha256']={p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in compose_paths}
pgids=query(['docker','ps','--filter','label=com.docker.compose.service=postgres','--filter','label=com.docker.compose.project=burnroom-deploy-package','--format','{{.ID}}']).splitlines()
result['postgres_service_count']=len(pgids)
if len(pgids)==1:result['pg_dump_version']=query(['docker','exec',pgids[0],'pg_dump','--version'])
gpu=query(['nvidia-smi','--query-gpu=index,memory.total,memory.free,utilization.gpu','--format=csv,noheader,nounits'])
pids=query(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader,nounits'])
result.update(image=image,image_id=image_id,compose_files=labels.get('com.docker.compose.project.config_files'),working_dir=labels.get('com.docker.compose.project.working_dir'),project=labels.get('com.docker.compose.project'),gpu_rows=gpu.splitlines(),gpu_pids=[int(v) for v in pids.splitlines() if v.isdigit()],readonly=True,deployed=False,render_started=False)
print(json.dumps(result),flush=True)
'''

PROBE_ENTRY = r'''
import json,sys
cfg=json.load(sys.stdin)
try:
    print(json.dumps(container_probe(cfg)),flush=True)
except Exception as exc:
    print(json.dumps({'error_code':'container_readonly_probe_failed',
        'failed_stage':cfg.get('_probe_stage','initialization'),
        'input_name':cfg.get('_probe_input'), 'exception_type':type(exc).__name__,
        'errno':getattr(exc,'errno',None),'command_exit_code':getattr(exc,'returncode',None)}),flush=True)
    sys.exit(2)
'''


@traced('room.v15.release', 'remote_readonly_preflight')
def inspect_remote(output_root):
    output_root = Path(output_root).resolve()
    if not output_root.is_relative_to(ROOT / 'release/out'):
        raise ValueError('Probe output must stay inside release/out')
    manifest = verify_sources(ROOT)
    cfg = {'expected_image_id': BASE_IMAGE_ID, 'private_root': PRIVATE_ROOT,
        **{k: manifest[k] for k in ('private_inputs', 'asset_binding', 'candidate_sha256')}}
    cfg['container_script'] = inspect.getsource(container_probe) + PROBE_ENTRY
    reply = subprocess.run(['ssh', '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=10',
        '-p', '7777', 'zhaojy@172.25.76.201', 'python3 -B -c ' + shlex.quote(REMOTE_HOST)],
        input=json.dumps(cfg), text=True, stdout=subprocess.PIPE, timeout=180)
    if reply.returncode:
        try:
            failure=json.loads(reply.stdout)
            safe={k:failure[k] for k in ('error_code','failed_stage','input_name','exception_type','errno','command_exit_code') if k in failure}
        except (ValueError,TypeError):safe={'error_code':'ssh_probe_failed','command_exit_code':reply.returncode}
        raise RuntimeError('Read-only probe stopped: '+json.dumps(safe)+'; no automatic retry')
    report = json.loads(reply.stdout)
    run = output_root / ('remote-inspect-' + uuid.uuid4().hex)
    run.mkdir(parents=True, exist_ok=False)
    (run / 'runtime-preflight.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    return {'report': str(run / 'runtime-preflight.json'), **report}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-root', type=Path, default=ROOT / 'release/out/v15-release-review')
    parser.add_argument('--log-root', type=Path, default=ROOT / 'data/logs/v15-release-review')
    parser.add_argument('--inspect-runtime', action='store_true', help='Explicit SSH read-only probe; password only in terminal')
    args = parser.parse_args(argv)
    with bind_context(trace_id='v15-release-' + uuid.uuid4().hex, sink=JsonlSink(args.log_root)):
        report = inspect_remote(args.output_root) if args.inspect_runtime else prepare(ROOT, args.output_root)
        print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == '__main__':
    main()
