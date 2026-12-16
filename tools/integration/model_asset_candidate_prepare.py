"""Prepare an isolated app-only review package; no Docker/SSH/build/deploy."""
import argparse
import difflib
import hashlib
import json
import re
from pathlib import Path
import subprocess
import uuid

from backend.paths import BASELINE_MIGRATION_SHA256
from experiments.story18_package import verify_sources
from render_engine.jobs.operation_logging import bind_context, JsonlSink, stage
from tools.integration.model_asset_release_review import FILES, GATES, ROOT, packager_gaps
from tools.integration.room8_v15_patch_review import archive_bytes

SQL = 'backend/database/migrations/001_rooms.sql'


def dockerfile_for(runtime):
    reference=runtime['image']
    if reference.startswith('sha256:') or not re.fullmatch(r'[a-z0-9][a-z0-9._:/-]*',reference):
        raise ValueError('A verified local image tag is required for BuildKit')
    if not re.fullmatch(r'sha256:[a-f0-9]{64}',runtime['image_id']):
        raise ValueError('Exact base image ID required')
    return ('FROM '+reference+'\nWORKDIR /app\nCOPY install/ /app/\nENV '+
            ' '.join(name+'=0' for name in GATES)+'\n').encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git_bytes(revision, name):
    result = subprocess.run(['git', 'show', revision + ':' + name], cwd=ROOT,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=True)
    return result.stdout


def recover_source(name, expected_sha):
    revisions = subprocess.run(['git', 'log', '--all', '--format=%H', '--', name], cwd=ROOT,
                               capture_output=True, text=True, timeout=30, check=True).stdout.split()
    for revision in revisions:
        try:
            original = git_bytes(revision, name)
        except subprocess.CalledProcessError:
            continue
        for encoding, raw in (('git_blob', original), ('git_blob_crlf', original.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n'))):
            if sha(raw) == expected_sha:
                diff = ''.join(difflib.unified_diff(
                    raw.decode('utf-8').replace('\r\n', '\n').splitlines(True),
                    (ROOT/name).read_text(encoding='utf-8').splitlines(True),
                    fromfile='verified-production-source', tofile='candidate-source'))
                return {'commit':revision, 'encoding':encoding, 'production_sha256':expected_sha,
                        'candidate_sha256':sha((ROOT/name).read_bytes()), 'diff':diff}
    raise ValueError('No historical source matches production SHA: ' + name)


def approved_sql_bytes(worktree, committed):
    if sha(committed) != BASELINE_MIGRATION_SHA256:
        raise ValueError('Git baseline SQL does not match frozen SHA')
    if worktree != committed and worktree.replace(b'\r\n', b'\n') != committed:
        raise ValueError('SQL content differs beyond CRLF; stop')
    return committed


def prepare(review_path, runtime_path, runtime_sha, output_root=None):
    manifest_raw = Path(review_path).read_bytes()
    manifest = json.loads(manifest_raw)
    runtime_raw = Path(runtime_path).read_bytes()
    if sha(runtime_raw) != runtime_sha:
        raise ValueError('Runtime SHA mismatch')
    runtime = json.loads(runtime_raw)
    if manifest['scope'] != 'source_review_only_not_deployable' or set(manifest['files']) != set(FILES):
        raise ValueError('Unexpected review source set')
    if not runtime.get('readonly') or runtime.get('remote_files_written') is not False:
        raise ValueError('Read-only runtime evidence required')
    if runtime['active_tasks'] or runtime['invalid_status_files'] or any(runtime['gates_enabled'].get(n) is not False for n in GATES):
        raise ValueError('Idle project and closed gates required')
    image = runtime['actual_runtime']['image_id']
    if not image.startswith('sha256:') or len(image) != 71:
        raise ValueError('Exact base image ID required')
    if set(runtime['actual_runtime']['compose_files']) != set(runtime['compose_sha256']):
        raise ValueError('Compose hash set differs')
    files = {name:(ROOT/name).read_bytes() for name in FILES}
    if any(sha(raw) != manifest['files'][name] for name, raw in files.items()):
        raise ValueError('Reviewed source changed')
    if packager_gaps():
        raise ValueError('Canonical packager missing modules')
    work_sql = (ROOT/SQL).read_bytes()
    committed_sql = approved_sql_bytes(work_sql, git_bytes('HEAD', SQL))
    folder = Path(output_root or ROOT/'release/out/model-asset-release-review') / ('candidate-' + uuid.uuid4().hex)
    folder.mkdir(parents=True)
    with bind_context(sink=JsonlSink(folder/'operations')), stage('model.asset.release','prepare_candidate_only'):
        comparisons = {name:recover_source(name, runtime['source_sha256'][name])
                       for name in FILES if runtime['source_sha256'][name] is not None and runtime['source_sha256'][name] != manifest['files'][name]}
        frozen = verify_sources(ROOT)
        (folder/'sql-evidence').mkdir()
        (folder/'sql-evidence/001_rooms.sql').write_bytes(committed_sql)
        install = {'install/' + name:raw for name,raw in files.items()}
        dockerfile = dockerfile_for(runtime['actual_runtime'])
        archive = archive_bytes({**install, 'Dockerfile':dockerfile})
        (folder/'candidate-context.tar.gz').write_bytes(archive)
        (folder/'entrypoint-diff.json').write_text(json.dumps(comparisons,indent=2,ensure_ascii=False),encoding='utf-8')
        result = {'scope':'app_only_candidate_review_no_execution',
                  'review_sha256':sha(manifest_raw),'runtime_sha256':runtime_sha,
                  'expected_runtime':runtime['actual_runtime'], 'compose_sha256':runtime['compose_sha256'],
                  'app_data_mount':runtime['app_data_mount'], 'files':manifest['files'],
                  'candidate_context_sha256':sha(archive),'candidate_context_bytes':len(archive),
                  'dockerfile_sha256':sha(dockerfile),'source_comparisons_sha256':sha((folder/'entrypoint-diff.json').read_bytes()),
                  'canonical_packager_sha256':sha((ROOT/'deploy/scripts/build.ps1').read_bytes()),
                  'sql':{'worktree_sha256':sha(work_sql),'git_sha256':sha(committed_sql),
                         'staged_sha256':sha((folder/'sql-evidence/001_rooms.sql').read_bytes()),
                         'worktree_unchanged':work_sql==(ROOT/SQL).read_bytes(),
                         'included_in_image_update':False,'canonical_full_build_passed':False},
                  'closed_gates':list(GATES),'frozen_source_files':len(frozen['source_files']),
                  'backup_complete':False,'cpu_trial_complete':False,'candidate_image_id':None,
                  'execution_approved':False,'deployment_approved':False,'build_started':False,'deployed':False,
                  'remaining':['fresh_backup','approved_cpu_candidate_build_and_trial','final_app_update_approval','live_http_acceptance']}
        raw = json.dumps(result,sort_keys=True,indent=2).encode()
        (folder/'candidate-review.json').write_bytes(raw)
        return {'report':str(folder/'candidate-review.json'),'review_sha256':sha(raw),
                'candidate_context_sha256':sha(archive),'files':len(files),'source_comparisons':len(comparisons),
                'sql_worktree_unchanged':result['sql']['worktree_unchanged'],'build_started':False,'deployed':False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--review',type=Path,required=True)
    parser.add_argument('--runtime',type=Path,required=True)
    parser.add_argument('--runtime-sha',required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.review,args.runtime,args.runtime_sha),indent=2),flush=True)


if __name__ == '__main__':
    main()
