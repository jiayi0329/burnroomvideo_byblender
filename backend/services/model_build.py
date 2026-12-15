"""File-authoritative CPU scene-build reservations; not a fire renderer."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
from contextvars import copy_context
from datetime import datetime, timezone

from backend.paths import project_root
from backend.services import model_assets as assets, model_spatial as spatial, model_spatial_review as reviews
from render_engine.jobs.operation_logging import traced, current_context, child_environment, stage
from render_engine.jobs.room_animation_job import write_json, fingerprint

CONFIG = 'configs/processing/model_scene_build_v1.json'
SOURCES = ('backend/services/model_build.py', 'backend/services/model_build_runtime.py', 'backend/services/model_point_adapter.py',
           'backend/cli/run_model_build.py', 'backend/blender/model_asset_build.py',
           'backend/services/model_assets.py', 'backend/services/model_spatial.py',
           'backend/services/model_spatial_review.py', 'render_engine/geometry/room_source_io.py',
           'render_engine/geometry/room_clip_geometry.py', 'render_engine/geometry/floorplan_alignment.py',
           'render_engine/jobs/run_room_animation.py', 'render_engine/jobs/room_animation_job.py',
           'render_engine/jobs/operation_logging.py', CONFIG)


def worker_available():
    return sys.platform == 'linux' and bool(shutil.which('blender')) and Path('/proc').is_dir()


def options():
    return {'api_available': True, 'static_scan_available':True, 'submission_enabled': os.getenv('MODEL_SCENE_BUILD_ENABLED') == '1' and worker_available(),
            'worker_available': worker_available(), 'scope': 'cpu_scene_build_no_render',
            'requires_confirmation': True, 'requires_idempotency_key': True, 'real_blender_validated': False,
            'budget': json.loads((project_root()/CONFIG).read_text(encoding='utf-8'))}


def root(asset_id):
    record = assets.read(asset_id)
    if record['kind'] != 'scan_zip' or record['status'] != 'awaiting_spatial_configuration':
        raise assets.AssetError(409, 'scan_asset_required')
    path = assets.directory(asset_id)/'scene_builds'
    if path.resolve() != path:
        raise assets.AssetError(409, 'scene_build_path_redirected')
    return path


def directory(asset_id, job_id):
    if not re.fullmatch(r'build-[a-f0-9]{32}', job_id):
        raise assets.AssetError(404, 'scene_build_not_found')
    path = root(asset_id)/job_id
    if path.resolve() != path:
        raise assets.AssetError(409, 'scene_build_path_redirected')
    if not path.is_dir():
        raise assets.AssetError(404, 'scene_build_not_found')
    return path


def document(job, name):
    path = job/name
    if path.resolve() != path:
        raise assets.AssetError(409, 'scene_build_path_redirected')
    return json.loads(path.read_text(encoding='utf-8'))


def snapshot(job):
    spec = document(job, 'configuration.json')
    if fingerprint({k:v for k,v in spec.items() if k != 'signature'}) != spec['signature']:
        raise assets.AssetError(409, 'scene_build_snapshot_changed')
    if spec.get('job_id') != job.name or spec.get('asset_id') != job.parent.parent.name:
        raise assets.AssetError(409, 'scene_build_snapshot_changed')
    return spec


def verify_inputs(asset_id, spec):
    if spec['request'].get('mode')=='static_scan':
        source=static_source(asset_id)
        if fingerprint(source)!=spec['static_source_fingerprint']:raise assets.AssetError(409,'scene_build_inputs_changed')
        return source,None
    source = spatial.report(asset_id, spec['request']['version'])
    review = reviews.read_review(asset_id, spec['request']['version'], spec['request']['review_id'])
    folder = spatial.version_path(asset_id, spec['request']['version'])
    review_file = reviews.review_root(asset_id, spec['request']['version'])/spec['request']['review_id']/'report.json'
    if assets.sha256(folder/'report.json') != spec['parent_report_sha256'] or assets.sha256(review_file) != spec['review_sha256']:
        raise assets.AssetError(409, 'scene_build_inputs_changed')
    assets.file_for(asset_id)
    for item in assets.read(asset_id)['files']:
        assets.file_for(asset_id, item['path'])
    return source, review


@traced('model.build','verify_static_scan_source')
def static_source(asset_id):
    from render_engine.geometry.room_source_io import read_obj,materials
    record=assets.read(asset_id);root(asset_id);assets.file_for(asset_id)
    for entry in record['files']:assets.file_for(asset_id,entry['path'])
    path,_=assets.file_for(asset_id,record['summary']['obj_path']);mesh=read_obj(path)
    appearance=materials(path.parent,mesh)
    if appearance['issues'] or any(len(f['corners'])!=3 for f in mesh['faces']):raise assets.AssetError(422,'scene_build_static_geometry_invalid')
    points=reviews.points(asset_id)
    return {'mode':'static_scan','source_sha256':record['sha256'],'obj_path':record['summary']['obj_path'],
            'triangle_count':len(mesh['faces']),'outputs':record['files'],'points':points,
            'polygon':None,'ignition':None,'roof_z':None}


def verify_code(spec):
    for name, sha in spec['code_sha256'].items():
        if name not in SOURCES or assets.sha256(project_root()/name) != sha:
            raise assets.AssetError(409, 'scene_build_code_changed')
    if set(spec['code_sha256']) != set(SOURCES):
        raise assets.AssetError(409, 'scene_build_code_changed')


@traced('model.build', 'read_report')
def report(asset_id, job_id):
    job = directory(asset_id, job_id)
    spec = snapshot(job)
    state = document(job, 'status.json')
    if state['state'] != 'awaiting_visual_review' or not state.get('technical_complete'):
        raise assets.AssetError(409, 'scene_build_output_not_ready')
    path = job/'build-report.json'
    if path.resolve() != path or (job/'report.sha256').resolve() != job/'report.sha256' or assets.sha256(path) != (job/'report.sha256').read_text(encoding='ascii'):
        raise assets.AssetError(409, 'scene_build_report_changed')
    result = document(job, 'build-report.json')
    if result['configuration_signature'] != spec['signature']:
        raise assets.AssetError(409, 'scene_build_report_changed')
    if len(result['outputs']) != 2 or {item['file'] for item in result['outputs']} != {'scene.blend','scene.glb'}:
        raise assets.AssetError(409, 'scene_build_output_invalid')
    for item in result['outputs']:
        if item['file'] not in ('scene.blend', 'scene.glb'):
            raise assets.AssetError(409, 'scene_build_output_invalid')
        output = job/'output'/item['file']
        if output.resolve() != output or output.stat().st_size != item['size_bytes'] or assets.sha256(output) != item['sha256']:
            raise assets.AssetError(409, 'scene_build_output_changed')
    return result


@traced('model.build', 'read_task')
def get(asset_id, job_id):
    job = directory(asset_id, job_id)
    spec, state = snapshot(job), document(job, 'status.json')
    from backend.services.room_job_service import ACTIVE, TERMINAL
    if state['state'] not in ACTIVE | TERMINAL:
        raise assets.AssetError(409, 'scene_build_state_invalid')
    result = {'job_id': job_id, 'asset_id': asset_id, 'version': spec['request'].get('version'),
              'review_id': spec['request'].get('review_id'), 'mode':spec['request'].get('mode','room_derived'), 'created_at': spec['created_at'],
              'state': state['state'], 'phase': state.get('phase'), 'error_code': state.get('error_code'),
              'elapsed_seconds': state.get('elapsed_seconds'), 'technical_complete': False,
              'visual_review': 'not_recorded', 'render_enabled': False, 'outputs': [],
              'trace_id': spec.get('trace_id'), 'request_id': spec.get('request_id')}
    if state['state'] == 'awaiting_visual_review':
        result.update(technical_complete=True, outputs=report(asset_id, job_id)['outputs'])
    return result


@traced('model.build', 'list_tasks')
def listing(asset_id):
    base = root(asset_id)
    return {'jobs': [get(asset_id, p.name) for p in sorted(base.iterdir())
                     if re.fullmatch(r'build-[a-f0-9]{32}', p.name)] if base.exists() else []}


def dispatch(job):
    """Detached Python supervisor receives explicit parent pipe handoff."""
    environment = dict(os.environ)
    environment.update(child_environment())
    process = None
    try:
        with (job/'launcher.log').open('xb') as log:
            process = subprocess.Popen([sys.executable, '-u', '-m', 'backend.cli.run_model_build', '--job', str(job)],
                cwd=project_root(), env=environment, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT,
                close_fds=True, start_new_session=True)
        write_json(job/'launch.json', {'pid': process.pid})
        process.stdin.write(b'go\n'); process.stdin.flush(); process.stdin.close()
        context = copy_context()
        def reap():
            with stage('model.build', 'supervisor_exit'):
                if process.wait() != 0:
                    from render_engine.jobs.operation_logging import mark_failure
                    mark_failure('scene_build_supervisor_failed')
        threading.Thread(target=lambda: context.run(reap), daemon=True).start()
    except BaseException:
        if process is not None:
            from render_engine.jobs.run_room_animation import stop_child
            stop_child(process)
        raise


@traced('model.build', 'submit_cpu_build')
def submit(asset_id, payload, key):
    if not re.fullmatch(r'[A-Za-z0-9_-]{16,96}', key or ''):
        raise assets.AssetError(422, 'scene_build_key_required')
    if payload.get('confirmed') is not True:
        raise assets.AssetError(422, 'scene_build_confirmation_required')
    job_id = 'build-'+hashlib.sha256(key.encode()).hexdigest()[:32]
    with assets.metadata_lock(assets.directory(asset_id)):
        base = root(asset_id)
        job = base/job_id
        if job.exists():
            if snapshot(job)['request'] != payload:
                raise assets.AssetError(409, 'scene_build_key_conflict')
            return {**get(asset_id, job_id), 'reused': True}
        if not options()['submission_enabled']:
            raise assets.AssetError(403, 'scene_build_submission_disabled')
        if any(j['state'] in ('created', 'preparing') for j in listing(asset_id)['jobs']):
            raise assets.AssetError(409, 'scene_build_active')
        static=payload.get('mode')=='static_scan'
        if static and (payload.get('units')!='metres' or payload.get('units_confirmed') is not True):raise assets.AssetError(422,'scene_build_units_confirmation_required')
        source = static_source(asset_id) if static else spatial.report(asset_id, payload['version'])
        if not static:reviews.read_review(asset_id, payload['version'], payload['review_id'])
        budget = options()['budget']
        inputs = source['outputs'] if static else [p for p in source['outputs'] if p['path'].startswith('assets/')]
        if source['triangle_count'] > budget['maximum_triangles'] or sum(p['size_bytes'] for p in inputs) > budget['maximum_input_bytes']:
            raise assets.AssetError(422, 'scene_build_input_budget_exceeded')
        parent = None if static else spatial.version_path(asset_id, payload['version'])
        spec = {'schema_version': 1, 'asset_id': asset_id, 'job_id': job_id, 'request': payload,
                'created_at': datetime.now(timezone.utc).isoformat(), 'budget': budget,
                'source_sha256': source['source_sha256'], 'parent_report_sha256': None if static else assets.sha256(parent/'report.json'),
                'review_sha256': None if static else assets.sha256(reviews.review_root(asset_id, payload['version'])/payload['review_id']/'report.json'),
                'code_sha256': {name: assets.sha256(project_root()/name) for name in SOURCES},
                'trace_id': current_context().get('trace_id'), 'request_id': current_context().get('request_id')}
        if static:spec['static_source_fingerprint']=fingerprint(source)
        spec['signature'] = fingerprint(spec)
        base.mkdir(exist_ok=True)
        job.mkdir()
        write_json(job/'configuration.json', spec)
        write_json(job/'status.json', {'state':'created', 'phase':'reserved', 'technical_complete':False})
    # Release metadata lock before handing off: child must acquire the same lock.
    try:
        dispatch(job)
    except Exception:
        write_json(job/'status.json', {'state':'failed', 'phase':'launch', 'error_code':'scene_build_launch_failed', 'technical_complete':False})
        raise assets.AssetError(503, 'scene_build_launch_failed') from None
    return {**get(asset_id, job_id), 'reused': False}
