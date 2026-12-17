"""Prepare a single existing preview registration deletion review; never execute it."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import uuid

from render_engine.jobs.operation_logging import JsonlSink, bind_context, stage

ASSET = 'asset-18dcbaec96ad4ac5a22e70768cd7bfa4'
GLB_SHA = '3b76655d1c1a973207b195222a0c942c8ac47bc0cbd1842e7b9f9930e12fb183'
OLD_PLAN_SHA = '578e7cf0aee68fb7bdac9e0334e4b2e8e5f9b5d69ec5186d3c82facdad75909f'
ROOT = Path(__file__).resolve().parents[2]
PREVIOUS = ROOT / 'release/out/model-asset-acceptance/review-0b1858aeb7c84788bf01edb15837f475/window-import-repair-ce255756a99f4d818097ccb55fe871e0'
EVIDENCE = ROOT / 'release/out/model-asset-readonly-recovery/closeout'
EXPECTED_OPERATIONS = {'cpu_build', 'glb_reserve', 'glb_upload', 'scan_reserve',
                       'scan_upload', 'spatial_preview', 'spatial_review', 'spatial_save'}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def document(path: Path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def prepare(previous: Path, evidence: Path, output: Path):
    """Bind existing evidence without trusting edited old source snapshots or issuing SSH."""
    output.mkdir(parents=True, exist_ok=False)
    with bind_context(trace_id='asset-delete-review-' + uuid.uuid4().hex,
                      sink=JsonlSink(output / 'operations')), stage('model.asset.delete_review', 'prepare_only'):
        plan_path = previous / 'plan.json'
        if digest(plan_path) != OLD_PLAN_SHA:
            raise ValueError('Original approved plan changed')
        old = document(plan_path)
        for name in ('browser-scope.json', 'window-config.json', 'host.py'):
            if digest(previous / name) != old['materials'][name]:
                raise ValueError('Original material changed')
        scope = document(previous / 'browser-scope.json')
        cfg = document(previous / 'window-config.json')
        closed = document(previous / 'close-receipt.json')
        if (closed.get('window_configured') is not True or closed.get('mode') != 'close'
                or closed.get('plan_sha256') != OLD_PLAN_SHA or closed.get('window_id') != old['window_id']):
            raise ValueError('Verified original close receipt required')
        names = {p.stem for p in (previous / 'browser-ledger').glob('*.json')}
        if names != EXPECTED_OPERATIONS:
            raise ValueError('Expected eight prior operations and no deletion attempt')
        for name in names:
            if document(previous / 'browser-ledger' / (name + '.json')).get('operation') != name:
                raise ValueError('Original operation marker changed')
        options, asset = document(evidence / 'options.json'), document(evidence / 'preview-asset.json')
        if (asset.get('asset_id') != ASSET or asset.get('kind') != 'preview_glb'
                or asset.get('status') != 'preview_only' or asset.get('sha256') != GLB_SHA):
            raise ValueError('Only the original preview GLB is eligible')
        if any(options.get(k) is not False for k in ('delete_enabled', 'upload_enabled', 'cpu_obj_processing_enabled', 'render_enabled')) or options['scene_build']['submission_enabled'] is not False:
            raise ValueError('Closed API evidence required')
        operation = [o for o in scope['operations'] if o['id'] == 'glb_delete']
        expected = {'id': 'glb_delete', 'method': 'DELETE', 'path': '/api/model-assets/' + ASSET,
                    'json': {'confirm_delete': True}}
        if operation != [expected] or scope['ids']['glb'] != ASSET:
            raise ValueError('Original deletion operation differs')
        runtime = closed['actual_runtime']
        expected_runtime = {**cfg['manifest']['runtime'], 'compose_files':
                            cfg['manifest']['runtime']['compose_files'] + ',' + cfg['remote_directory'] + '/close.yml'}
        if runtime != expected_runtime:
            raise ValueError('Close receipt runtime differs')
        gates = cfg['gates']
        if 'MODEL_ASSET_DELETE_ENABLED' not in gates:
            raise ValueError('Delete gate missing')
        def overlay(opened):
            return 'services:\n  app-server:\n    image: ' + runtime['image'] + '\n    environment:\n' + ''.join(
                '      ' + name + ': "' + ('1' if opened and name == 'MODEL_ASSET_DELETE_ENABLED' else '0') + '"\n' for name in gates)
        (output / 'delete-only-open.yml').write_text(overlay(True), encoding='utf-8')
        (output / 'delete-only-close.yml').write_text(overlay(False), encoding='utf-8')
        bound = [plan_path, previous / 'close-receipt.json', previous / 'browser-scope.json',
                 evidence / 'options.json', evidence / 'preview-asset.json']
        result = {
            'schema_version': 1, 'scope': 'single_existing_preview_registration_delete_review',
            'execution_approved': False, 'execution_ready': False,
            'asset_id': ASSET, 'asset_sha256': GLB_SHA, 'operation': expected,
            'expected_runtime': runtime, 'source_window_id': old['window_id'],
            'original_delete_marker': str(previous / 'browser-ledger/glb_delete.json'),
            'original_markers_preserved': True, 'maximum_delete_attempts': 1,
            'retention': 'original_bytes_retained_pending_cleanup',
            'allowed_open_gate': 'MODEL_ASSET_DELETE_ENABLED',
            'compose_sha256': {**cfg['manifest']['compose_sha256'],
                               cfg['remote_directory'] + '/close.yml': hashlib.sha256(cfg['overrides']['close.yml'].encode()).hexdigest()},
            'evidence_sha256': {str(p): digest(p) for p in bound},
            'materials_sha256': {name: digest(output / name) for name in ('delete-only-open.yml', 'delete-only-close.yml')},
            'required_before_execution': ['fresh_readonly_runtime_compose_mount_sources_and_lock_check',
                'no_active_tasks_or_uploads', 'fresh_preview_id_kind_sha_and_status_check',
                'reviewed_executor_and_failure_reclose_checks', 'explicit_delete_window_approval'],
            'execution_order': ['verify_and_acquire_original_maintenance_lock',
                'recreate_only_app_server_with_delete_gate', 'verify_only_delete_gate_open',
                'claim_original_delete_marker_exclusively', 'single_delete_no_retry',
                'verify_deleted_registration_and_preserved_scan_cpu_outputs',
                'close_all_gates_and_verify_historical_endpoints'],
            'failure_policy': 'no_retry; reclose_only_when_owned_runtime_and_idle; otherwise_manual_review',
            'gpu_authorized': False, 'cpu_build_authorized': False, 'upload_authorized': False,
            'database_authorized': False, 'physical_cleanup_authorized': False,
            'remote_files_written': False,
        }
        target = output / 'review.json'
        target.write_text(json.dumps(result, indent=2), encoding='utf-8')
        return {'review': str(target), 'review_sha256': digest(target), 'execution_ready': False,
                'execution_approved': False, 'remote_files_written': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-root', type=Path, default=ROOT / 'release/out/model-asset-delete-review')
    args = parser.parse_args()
    result = prepare(PREVIOUS, EVIDENCE, args.output_root / ('review-' + uuid.uuid4().hex))
    print(json.dumps(result, indent=2), flush=True)


if __name__ == '__main__':
    main()
