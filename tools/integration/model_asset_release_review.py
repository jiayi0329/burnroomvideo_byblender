"""Prepare source-only release review and inspect runtime; no build or deployment."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import uuid

from experiments.story18_package import verify_sources
from render_engine.jobs.operation_logging import bind_context, JsonlSink, stage
from tools.integration.model_scene_build_review import remote_probe
from tools.integration.room8_v15_patch_review import archive_bytes

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'release/out/model-asset-release-review'
FILES = (
    'backend/api/main.py', 'backend/api/model_assets.py', 'backend/paths.py',
    'backend/services/model_assets.py', 'backend/services/model_point_adapter.py',
    'backend/services/model_spatial.py', 'backend/services/model_spatial_review.py',
    'backend/services/model_build.py', 'backend/services/model_build_runtime.py',
    'backend/cli/run_model_build.py', 'backend/blender/model_asset_build.py',
    'configs/processing/model_scene_build_v1.json',
)
GATES = ('MODEL_ASSET_UPLOAD_ENABLED', 'MODEL_ASSET_DELETE_ENABLED',
         'MODEL_SPATIAL_PROCESS_ENABLED', 'MODEL_SCENE_BUILD_ENABLED',
         'ROOM_JOB_RENDER_ENABLED', 'ROOM_JOB_V15_ENABLED',
         'ROOM_JOB_V15_CONTROLLED_ENABLED', 'ROOM_JOB_DIRECT_FINAL_ENABLED')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def packager_gaps():
    text = (ROOT / 'deploy/scripts/build.ps1').read_text(encoding='utf-8-sig')
    block = text.split('$BackendModules = @{', 1)[1].split('\n}', 1)[0]
    members = set()
    for group, names in re.findall(r"^\s*([A-Za-z/]+|\'[A-Za-z/]+\')\s*=\s*@\(([^)]*)\)", block, re.M):
        for name in re.findall(r"'([^']+)'", names):
            members.add('backend/' + group.strip("'") + '/' + name + '.py')
    members.update(re.findall(r"'((?:configs/processing|backend)/[^']+)'", text))
    return sorted(set(FILES) - members)


def prepare(output_root=BASE):
    folder = Path(output_root) / ('review-' + uuid.uuid4().hex)
    folder.mkdir(parents=True)
    with bind_context(sink=JsonlSink(folder / 'operations')), stage('model.asset.release', 'prepare_review'):
        frozen = verify_sources(ROOT)
        files = {name: (ROOT / name).read_bytes() for name in FILES}
        for name, raw in files.items():
            if name.endswith('.py'):
                ast.parse(raw.decode('utf-8-sig'), feature_version=(3, 10))
        package = archive_bytes({'review-source/' + name: raw for name, raw in files.items()})
        manifest = {
            'schema_version': 1, 'scope': 'source_review_only_not_deployable',
            'files': {name: digest(raw) for name, raw in files.items()},
            'package_sha256': digest(package), 'package_bytes': len(package),
            'canonical_packager_sha256': digest((ROOT / 'deploy/scripts/build.ps1').read_bytes()),
            'frozen_files_verified': len(frozen['source_files']),
            'required_closed_gates': list(GATES),
            'runtime_bound': False, 'backup_complete': False,
            'execution_approved': False, 'deployment_approved': False,
            'build_started': False, 'render_started': False,
            'canonical_packager_gap': packager_gaps(),
        }
        raw = json.dumps(manifest, sort_keys=True, indent=2).encode()
        (folder / 'review.json').write_bytes(raw)
        (folder / 'source-review.tar.gz').write_bytes(package)
        return {'review': str(folder / 'review.json'), 'review_sha256': digest(raw),
                'source_files': len(files), 'package_bytes': len(package),
                'deployment_approved': False, 'runtime_bound': False}


def capability_probe(names):
    """Read files/AST and explicit gate booleans; never imports the live app."""
    return """
import ast,hashlib,json,os,importlib.metadata
from pathlib import Path
names=__NAMES__
files={}
for name in names:
 path=Path('/app')/name
 files[name]=hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
versions={}
for name in ('fastapi','pydantic','uvicorn','httpx'):
 try:versions[name]=importlib.metadata.version(name)
 except importlib.metadata.PackageNotFoundError:versions[name]=None
api=Path('/app/backend/api/model_assets.py')
routes=[]
if api.is_file():
 for node in ast.walk(ast.parse(api.read_text(encoding='utf-8-sig'))):
  if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
   for d in node.decorator_list:
    if isinstance(d,ast.Call) and isinstance(d.func,ast.Attribute) and d.func.attr in ('get','head','post','put','delete') and d.args and isinstance(d.args[0],ast.Constant):
     routes.append({'method':d.func.attr.upper(),'suffix':d.args[0].value})
print(json.dumps({'source_sha256':files,'dependency_versions':versions,'source_declared_routes':routes,
 'gates_enabled':{name:os.getenv(name)=='1' for name in __GATES__},'http_contract_verified':False}))
""".replace('__NAMES__', repr(list(names))).replace('__GATES__', repr(list(GATES)))


def inspection_code(names):
    # Existing read-only host/Compose/mount/task/GPU probe remains unchanged.
    return (
        'import contextlib,io,json,subprocess\nstream=io.StringIO()\n'
        'with contextlib.redirect_stdout(stream):exec(' + repr(remote_probe()) + ',{})\n'
        'result=json.loads(stream.getvalue())\n'
        "ids=subprocess.run(['docker','ps','-q','--filter','label=com.docker.compose.service=app-server'],capture_output=True,text=True,check=True).stdout.split()\n"
        "if len(ids)!=1:raise ValueError('app_count_changed')\n"
        "reply=subprocess.run(['docker','exec',ids[0],'/usr/bin/python3','-B','-c'," + repr(capability_probe(names)) + "],capture_output=True,text=True,timeout=60)\n"
        "if reply.returncode:raise RuntimeError('readonly_capability_probe_failed')\n"
        'result.update(json.loads(reply.stdout))\nprint(json.dumps(result))\n'
    )


def inspect_runtime(review, expected_sha):
    path = Path(review).resolve()
    raw = path.read_bytes()
    if digest(raw) != expected_sha:
        raise ValueError('Review SHA mismatch; no SSH')
    manifest = json.loads(raw)
    if manifest['scope'] != 'source_review_only_not_deployable' or set(manifest['files']) != set(FILES):
        raise ValueError('Review scope invalid; no SSH')
    for name, sha in manifest['files'].items():
        if digest((ROOT / name).read_bytes()) != sha:
            raise ValueError('Local review source changed; prepare new review')
    folder = path.parent / ('inspect-' + uuid.uuid4().hex)
    folder.mkdir()
    with bind_context(sink=JsonlSink(folder / 'operations')), stage('model.asset.release', 'readonly_inspection'):
        command = ['ssh', '-p', '7777', '-o', 'ConnectTimeout=10', '-o', 'ServerAliveInterval=15',
                   '-o', 'ServerAliveCountMax=2', 'zhaojy@172.25.76.201',
                   'python3 -c ' + shlex.quote(inspection_code(manifest['files']))]
        reply = subprocess.run(command, stdout=subprocess.PIPE, text=True, timeout=180)
        if reply.returncode:
            raise RuntimeError('Read-only inspection stopped; no automatic retry')
        actual = json.loads(reply.stdout)
        (folder / 'runtime.json').write_text(json.dumps(actual, indent=2), encoding='utf-8')
        diff = {name: {'local': sha, 'remote': actual['source_sha256'][name],
                      'state': 'missing' if actual['source_sha256'][name] is None else
                      'identical' if actual['source_sha256'][name] == sha else 'different'}
                for name, sha in manifest['files'].items()}
        blockers = ['canonical_packager_update_required', 'fresh_backup_and_candidate_trial_required',
                    'deployment_not_approved', 'live_http_contract_not_verified']
        if any(actual['gates_enabled'].values()):
            blockers.append('write_or_render_gate_enabled_review_required')
        if actual['active_tasks'] or actual['invalid_status_files']:
            blockers.append('activity_or_status_requires_review')
        result = {'review_sha256': expected_sha, 'runtime_sha256': digest((folder / 'runtime.json').read_bytes()),
                  'differences': diff, 'blockers': blockers, 'readonly': True,
                  'remote_files_written': False, 'deployed': False, 'render_started': False}
        (folder / 'difference.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
        return {'report': str(folder / 'difference.json'), 'blockers': blockers,
                'readonly': True, 'deployed': False, 'render_started': False}


def bind_runtime(review, runtime, expected_sha):
    """Local evidence binding only; never grants execution or contacts SSH."""
    path = Path(review).resolve()
    manifest = json.loads(path.read_bytes())
    raw = Path(runtime).read_bytes()
    if digest(raw) != expected_sha:
        raise ValueError('Runtime SHA mismatch')
    actual = json.loads(raw)
    if not actual.get('readonly') or actual.get('remote_files_written') is not False:
        raise ValueError('Read-only runtime evidence required')
    if set(manifest['files']) != set(FILES):
        raise ValueError('Unexpected source set')
    for name, sha in manifest['files'].items():
        if digest((ROOT/name).read_bytes()) != sha:
            raise ValueError('Reviewed source changed')
    identity = actual['actual_runtime']
    if set(identity['compose_files']) != set(actual['compose_sha256']):
        raise ValueError('Compose SHA set differs')
    if any(actual['gates_enabled'].get(name) is not False for name in GATES):
        raise ValueError('Closed gates not verified')
    if actual['active_tasks'] or actual['invalid_status_files']:
        raise ValueError('Project activity requires review')
    folder = path.parent / ('bound-' + uuid.uuid4().hex)
    folder.mkdir()
    with bind_context(sink=JsonlSink(folder/'operations')), stage('model.asset.release','bind_runtime'):
        changes = {name: {'before': actual['source_sha256'][name], 'after': sha}
                   for name, sha in manifest['files'].items() if actual['source_sha256'][name] != sha}
        result = {'scope':'runtime_bound_review_not_execution', 'review_sha256':digest(path.read_bytes()),
                  'runtime_sha256':expected_sha, 'expected_runtime':identity,
                  'compose_sha256':actual['compose_sha256'], 'app_data_mount':actual['app_data_mount'],
                  'changes':changes, 'canonical_packager_sha256':digest((ROOT/'deploy/scripts/build.ps1').read_bytes()),
                  'canonical_packager_gap':packager_gaps(),
                  'required_closed_gates':list(GATES), 'backup_complete':False,
                  'candidate_image_id':None, 'cpu_trial_complete':False,
                  'deployment_approved':False, 'execution_approved':False,
                  'remaining':['sql_worktree_crlf_guard_blocker','fresh_backup','candidate_cpu_trial','entrypoint_content_diff_review','final_deployment_approval','live_http_acceptance'],
                  'frozen_files_verified':len(verify_sources(ROOT)['source_files']),
                  'remote_files_written':False,'deployed':False,'render_started':False}
        output = folder/'bound-review.json'
        output.write_text(json.dumps(result,sort_keys=True,indent=2),encoding='utf-8')
        return {'report':str(output),'sha256':digest(output.read_bytes()),'changed_files':len(changes),
                'canonical_packager_gap':result['canonical_packager_gap'],'deployed':False,'execution_approved':False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare', action='store_true')
    parser.add_argument('--inspect-runtime', action='store_true')
    parser.add_argument('--bind-runtime', type=Path)
    parser.add_argument('--runtime-sha')
    parser.add_argument('--review', type=Path)
    parser.add_argument('--review-sha')
    args = parser.parse_args()
    if sum((args.prepare, args.inspect_runtime, bool(args.bind_runtime))) != 1:
        parser.error('Choose exactly one read-only operation')
    if args.inspect_runtime and (not args.review or not args.review_sha):
        parser.error('--review and --review-sha required')
    if args.bind_runtime and (not args.review or not args.runtime_sha):
        parser.error('--review and --runtime-sha required')
    result = (prepare() if args.prepare else bind_runtime(args.review,args.bind_runtime,args.runtime_sha)
              if args.bind_runtime else inspect_runtime(args.review,args.review_sha))
    print(json.dumps(result, indent=2), flush=True)


if __name__ == '__main__':
    main()
