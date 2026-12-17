"""Inspect or prepare/execute a pinned deletion-only window; default performs no action."""
import argparse
import json
from pathlib import Path
from pathlib import PurePosixPath
import shlex
import subprocess
import time
import uuid

from render_engine.jobs.operation_logging import JsonlSink, bind_context, stage
from tools.integration.model_asset_delete_review import ROOT, ASSET, GLB_SHA, digest, document
from tools.integration.model_asset_delete_payload import INSPECT, EXECUTE

SOURCES = ('tools/integration/model_asset_delete.py', 'tools/integration/model_asset_delete_payload.py',
           'tools/integration/model_asset_delete_review.py', 'tools/integration/model_asset_window_payload.py',
           'tools/integration/model_asset_update_payload.py', 'tools/integration/v15_deploy_payload.py',
           'tools/integration/v15_backup_payload.py')


def checked(path, expected):
    path = Path(path).resolve()
    if digest(path) != expected:
        raise ValueError('Pinned material changed')
    return document(path)


def configuration(review_path, expected):
    path = Path(review_path).resolve(); review = checked(path, expected)
    if review['scope'] != 'single_existing_preview_registration_delete_review' or review['asset_id'] != ASSET or review['asset_sha256'] != GLB_SHA:
        raise ValueError('Deletion scope changed')
    for name, sha in review['evidence_sha256'].items():
        checked(Path(name), sha)
    for name, sha in review['materials_sha256'].items():
        if Path(name).name != name or digest(path.parent/name) != sha:
            raise ValueError('Overlay changed')
    if Path(review['original_delete_marker']).exists():
        raise ValueError('Original deletion already requested; no retry')
    previous = Path(review['original_delete_marker']).parent.parent
    cfg = document(previous/'window-config.json')
    scope = document(previous/'browser-scope.json')
    cfg['manifest']['runtime'] = review['expected_runtime']
    cfg['manifest']['compose_sha256'] = review['compose_sha256']
    cfg.update(delete_asset_id=ASSET, delete_sha256=GLB_SHA, scan_asset_id=scope['ids']['scan'],
               scan_sha256=scope['payloads']['scan']['sha256'], build_id=scope['ids']['build'])
    # Bind the downloaded real task/report, not a new build or inferred result.
    report = document(ROOT/'release/out/model-asset-acceptance/readonly-cpu-recovery-20261217/build-report.json')
    if report['asset_id'] != cfg['scan_asset_id'] or report['job_id'] != cfg['build_id'] or report['gpu_render_used'] is not False:
        raise ValueError('Original CPU report differs')
    cfg.update(cpu_outputs=report['outputs'], cpu_configuration_signature=report['configuration_signature'])
    return path, review, cfg


def transport(cfg, source, output, label):
    output.mkdir(parents=True, exist_ok=False)
    trace = 'asset-delete-' + uuid.uuid4().hex
    cfg = {**cfg, 'trace_id': trace}
    with bind_context(trace_id=trace, sink=JsonlSink(output/'operations')), stage('model.asset.delete', label):
        try:
            reply = subprocess.run(['ssh', '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=10',
                '-p', '7777', 'zhaojy@172.25.76.201', 'python3 -B -c '+shlex.quote(source)],
                input=json.dumps(cfg), stdout=subprocess.PIPE, text=True, encoding='utf-8', timeout=900)
            result = json.loads(reply.stdout)
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            (output/'outcome-unknown.json').write_text(json.dumps({'outcome':'unknown','exception_type':type(error).__name__,'automatic_retry':False}), encoding='utf-8')
            raise RuntimeError('Unknown outcome; preserve evidence, no retry') from None
        target = output/'receipt.json'; target.write_text(json.dumps(result, indent=2), encoding='utf-8')
        valid = result.get('runtime_verified') if label == 'readonly_inspection' else result.get('delete_verified') and result.get('closed_verified')
        if reply.returncode or valid is not True:
            raise RuntimeError('Stopped; inspect '+str(target)+'; no retry')
        return {'report':str(target),'receipt_sha256':digest(target),**result}


def inspect(path, expected):
    path, _, cfg = configuration(path, expected)
    return transport(cfg, INSPECT, path.parent/('inspect-'+uuid.uuid4().hex), 'readonly_inspection')


def prepare(path, expected, runtime_path, runtime_sha):
    path, review, cfg = configuration(path, expected)
    runtime = checked(runtime_path, runtime_sha)
    if (runtime.get('readonly') is not True or runtime.get('runtime_verified') is not True or runtime.get('blockers') != []
            or runtime.get('actual_runtime') != review['expected_runtime'] or runtime.get('compose_sha256') != review['compose_sha256']
            or not 0 <= time.time()-runtime.get('inspected_at_epoch', 0) <= 3600):
        raise ValueError('Fresh matching runtime inspection required')
    folder = path.parent/('execution-review-'+uuid.uuid4().hex); folder.mkdir()
    with bind_context(sink=JsonlSink(folder/'operations')), stage('model.asset.delete', 'prepare_execution_review'):
        cfg['window_id'] = uuid.uuid4().hex
        cfg['remote_directory'] = str(PurePosixPath(cfg['manifest']['runtime']['working_dir']).parent/('model-asset-window-'+cfg['window_id']))
        cfg['overrides'] = {'open.yml':(path.parent/'delete-only-open.yml').read_text(encoding='utf-8'),
                            'close.yml':(path.parent/'delete-only-close.yml').read_text(encoding='utf-8')}
        cfg.update(mode='open', scope='approved_single_preview_registration_delete', approval_scope='approved_limited_asset_environment_window')
        (folder/'config.json').write_text(json.dumps(cfg, indent=2), encoding='utf-8')
        (folder/'host.py').write_text(EXECUTE, encoding='utf-8')
        plan = {'scope':cfg['scope'], 'review':str(path), 'review_sha256':expected,
            'runtime':str(Path(runtime_path).resolve()), 'runtime_sha256':runtime_sha,
            'sources':{n:digest(ROOT/n) for n in SOURCES},
            'materials':{n:digest(folder/n) for n in ('config.json','host.py')},
            'original_delete_marker':review['original_delete_marker'], 'asset_id':ASSET,
            'maximum_delete_attempts':1, 'execution_approved':False}
        target = folder/'plan.json'; target.write_text(json.dumps(plan, indent=2), encoding='utf-8')
        return {'plan':str(target),'plan_sha256':digest(target),'execution_approved':False}


def execute(path, expected):
    path = Path(path).resolve(); plan = checked(path, expected)
    if plan['scope'] != 'approved_single_preview_registration_delete' or plan['asset_id'] != ASSET or plan['maximum_delete_attempts'] != 1:
        raise ValueError('Unapproved scope')
    configuration(plan['review'], plan['review_sha256'])
    checked(plan['runtime'], plan['runtime_sha256'])
    if set(plan['sources']) != set(SOURCES) or set(plan['materials']) != {'config.json','host.py'}:
        raise ValueError('Material set changed')
    for name, sha in plan['sources'].items():
        if digest(ROOT/name) != sha: raise ValueError('Reviewed source changed')
    for name, sha in plan['materials'].items():
        if digest(path.parent/name) != sha: raise ValueError('Execution material changed')
    cfg = document(path.parent/'config.json')
    if (path.parent/'host.py').read_text(encoding='utf-8') != EXECUTE:
        raise ValueError('Executor differs')
    # A one-shot claim is intentionally conservative, including SSH failures.
    marker = Path(plan['original_delete_marker'])
    with marker.open('x', encoding='utf-8') as stream:
        json.dump({'operation':'glb_delete','requested_at_epoch':time.time(),'plan_sha256':expected,'automatic_retry':False}, stream)
    cfg['plan_sha256'] = expected
    return transport(cfg, EXECUTE, path.parent/('execution-'+uuid.uuid4().hex), 'approved_single_delete_and_reclose')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument('--inspect-runtime', action='store_true')
    actions.add_argument('--prepare-execution', action='store_true')
    actions.add_argument('--execute-approved-delete', action='store_true')
    parser.add_argument('--review', type=Path); parser.add_argument('--review-sha')
    parser.add_argument('--runtime', type=Path); parser.add_argument('--runtime-sha')
    parser.add_argument('--plan', type=Path); parser.add_argument('--plan-sha')
    parser.add_argument('--submissions-paused', action='store_true')
    args = parser.parse_args()
    if args.execute_approved_delete:
        if not (args.plan and args.plan_sha and args.submissions_paused): parser.error('Pinned plan and paused submissions required')
        result = execute(args.plan, args.plan_sha)
    else:
        if not (args.review and args.review_sha): parser.error('Pinned review required')
        if args.inspect_runtime: result = inspect(args.review, args.review_sha)
        else:
            if not (args.runtime and args.runtime_sha): parser.error('Pinned fresh runtime required')
            result = prepare(args.review, args.review_sha, args.runtime, args.runtime_sha)
    print(json.dumps(result, indent=2), flush=True)


if __name__ == '__main__':
    main()
