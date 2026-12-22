"""Local preparation only. Never starts Blender, SSH, containers or tasks."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid

from render_engine.controlled_v15.contract import SCHEMA, snapshot
from render_engine.jobs.operation_logging import JsonlSink, bind_context, stage

ROOT = Path(__file__).resolve().parents[2]


def inspect_runtime(path, expected_sha):
    path = Path(path).resolve()
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError('Review SHA mismatch; no SSH')
    review = json.loads(raw)
    if review.get('scope') != 'controlled_v15_cpu_compatibility_review_only':
        raise ValueError('Wrong review scope; no SSH')
    for relative, expected in review['source_sha256'].items():
        source = (ROOT / relative).resolve()
        if source.parent != ROOT / 'render_engine/controlled_v15':
            raise ValueError('Unexpected adapter path; no SSH')
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError('Adapter changed; prepare new review')
    # Reuse the established read-only Docker/Compose/lock/resource probe.
    # Its result binds runtime evidence only; no CPU execution is authorized.
    from tools.integration.model_scene_build_review import inspect_runtime as inspect
    result = inspect(path, expected_sha)
    return {**result, 'scope': review['scope'],
            'asset_binding_complete': False, 'cpu_execution_ready': False}


def prepare(output_root):
    folder = Path(output_root).resolve() / ('review-' + uuid.uuid4().hex)
    folder.mkdir(parents=True, exist_ok=False)
    with bind_context(trace_id='controls-review-' + uuid.uuid4().hex,
                      sink=JsonlSink(folder / 'operations')), stage('room.controls.review', 'prepare_only'):
        defaults = {key: rule['default'] for key, rule in SCHEMA.items()}
        cases = [{'name': 'defaults', 'snapshot': snapshot(defaults)}]
        for key, rule in SCHEMA.items():
            for endpoint in ('min', 'max'):
                cases.append({'name': key + '-' + endpoint,
                              'snapshot': snapshot({**defaults, key: rule[endpoint]})})
        files = [ROOT/'render_engine/controlled_v15'/name for name in
                 ('__init__.py','contract.py','materials.py','runner.py','worker.py','effects.py')]
        review = {
            'schema_version': 1, 'scope': 'controlled_v15_cpu_compatibility_review_only',
            'baseline_id': 'room8-v15-18s-movie03',
            'source_sha256': {str(p.relative_to(ROOT)).replace('\\', '/'): hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
            'cases': cases, 'sample_seconds': [0, 1, 3, 119/24, 5, 8, 12, 18, 3, 3],
            'proposed_limits': {'threads': 4, 'memory_limit_gib': 8, 'timeout_seconds': 600,
                                'render_frames': 0, 'gpu_devices_exposed': False},
            'required_checks': ['frozen_source_and_real_asset_sha', 'original_maintenance_lock_and_idle_tasks',
                'isolated_output_and_readonly_inputs', 'actual_blender_4_2_nodes_and_handlers',
                'default_identity', 'six_smoke_density_inputs', 'exposure_offset',
                'rooted_height_xy_and_roof_limit', 'emission_no_accumulation',
                'shared_progression_and_camera_cut', 'jump_backward_and_repeated_evaluation',
                'production_and_inputs_unchanged'],
            'blockers': ['fresh_runtime_and_input_inventory_required',
                         'isolated_cpu_executor_and_package_binding_required',
                         'explicit_cpu_execution_approval_required'],
            'execution_approved': False, 'blender_started': False, 'render_started': False,
            'production_modified': False,
        }
        path = folder / 'review.json'
        path.write_text(json.dumps(review, indent=2, ensure_ascii=False), encoding='utf-8')
        return {'review': str(path), 'review_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                'cases': len(cases), 'blender_started': False, 'execution_approved': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-root', type=Path, default=ROOT/'release/out/controlled-v15-review')
    parser.add_argument('--inspect-runtime', action='store_true')
    parser.add_argument('--review', type=Path)
    parser.add_argument('--review-sha')
    args = parser.parse_args()
    if args.inspect_runtime and (not args.review or not args.review_sha):
        parser.error('Review and SHA required')
    result = inspect_runtime(args.review, args.review_sha) if args.inspect_runtime else prepare(args.output_root)
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)


if __name__ == '__main__':
    main()
