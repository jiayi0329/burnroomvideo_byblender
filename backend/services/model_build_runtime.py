"""Linux-only isolated CPU Blender supervisor; never renders frames."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import time

from backend.paths import project_root
from backend.services import model_assets as assets, model_build as builds, model_spatial as spatial
from render_engine.jobs.operation_logging import bind_context, child_environment, stage, traced
from render_engine.jobs.room_animation_job import write_json
from render_engine.jobs.run_room_animation import gpu_lock, stop_child


class BuildFailure(RuntimeError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def process_metrics(pid):
    values = {}
    for line in Path(f'/proc/{pid}/status').read_text().splitlines():
        if line.startswith(('VmRSS:', 'VmHWM:')):
            name, value, _ = line.split()
            values[name[:-1]] = int(value)*1024
    return values


def output_size(job):
    return sum(p.stat().st_size for p in job.rglob('*') if p.is_file())


def apply_limits(budget):
    import resource
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS, (budget['memory_limit_bytes'], budget['memory_limit_bytes']))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    cpu_seconds = budget['timeout_seconds']*budget['threads']+5
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
    resource.setrlimit(resource.RLIMIT_FSIZE, (budget['output_limit_bytes'], budget['output_limit_bytes']))


def supervise(process, job, budget):
    started = time.monotonic()
    peak = 0
    try:
        while process.poll() is None:
            if time.monotonic()-started > budget['timeout_seconds']:
                raise BuildFailure('scene_build_timeout')
            try:
                sample = process_metrics(process.pid)
                peak = max(peak, sample.get('VmRSS', 0), sample.get('VmHWM', 0))
            except FileNotFoundError:
                sample = {}
            if peak > budget['memory_limit_bytes']:
                raise BuildFailure('scene_build_memory_limit')
            if output_size(job) > budget['output_limit_bytes']:
                raise BuildFailure('scene_build_disk_limit')
            time.sleep(1)
        if process.returncode:
            raise BuildFailure('scene_build_blender_failed')
        if output_size(job) > budget['output_limit_bytes']:
            raise BuildFailure('scene_build_disk_limit')
        return {'elapsed_seconds': time.monotonic()-started, 'sampled_peak_rss_bytes': peak,
                'sampling_interval_seconds': 1, 'sampling_is_exact_peak': False}
    finally:
        if process.poll() is None:
            stop_child(process)


def copy_inputs(job, source, review, asset_id):
    static=source.get('mode')=='static_scan'
    folder = assets.directory(asset_id)/'files' if static else spatial.version_path(asset_id, source['version'])
    records = []
    for entry in source['outputs']:
        if not static and not entry['path'].startswith('assets/'):
            continue
        original = folder/entry['path']
        target = job/'input'/entry['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original, target)
        if assets.sha256(target) != entry['sha256']:
            raise BuildFailure('scene_build_copy_mismatch')
        records.append({'path': target.relative_to(job).as_posix(), 'sha256': entry['sha256']})
    request = {'obj_path': 'input/'+source['obj_path'], 'inputs': records,
               'triangle_count': source['triangle_count'], 'polygon': source['polygon'],
               'review': review, 'source_sha256': source['source_sha256'],
               'configuration_signature': builds.snapshot(job)['signature']}
    request['mode']='static_scan' if static else 'room_derived'
    if static:request['points']=source['points']
    write_json(job/'worker-request.json', request)
    return request


def validate_outputs(job, spec, metrics):
    checks = builds.document(job/'output', 'checks.json')
    required = ('blend_reopened_identical', 'packed_textures_verified', 'glb_self_contained',
                'raw_coordinates_preserved', 'uv_and_materials_present')
    if any(checks.get(key) is not True for key in required):
        raise BuildFailure('scene_build_validation_failed')
    blend, glb = job/'output/scene.blend', job/'output/scene.glb'
    if blend.resolve() != blend or glb.resolve() != glb:
        raise BuildFailure('scene_build_output_redirected')
    with blend.open('rb') as stream:
        if stream.read(7) != b'BLENDER':
            raise BuildFailure('scene_build_blend_invalid')
    try:
        assets.validate_glb(glb)
    except (ValueError, OSError):
        raise BuildFailure('scene_build_glb_invalid') from None
    import resource
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {'schema_version': 1, 'job_id': job.name, 'scope':'cpu_scene_build_no_render',
              'configuration_signature': spec['signature'], 'source_sha256':spec['source_sha256'],
              'asset_id':spec['asset_id'], 'request':spec['request'],
              'mode':spec['request'].get('mode','room_derived'),
              'parent_report_sha256':spec['parent_report_sha256'], 'review_sha256':spec['review_sha256'],
              'worker_request_sha256':assets.sha256(job/'worker-request.json'),
              'code_sha256':spec['code_sha256'], 'budget':spec['budget'], 'checks':checks,
              'metrics':{**metrics, 'cpu_user_seconds':usage.ru_utime, 'cpu_system_seconds':usage.ru_stime,
                         'process_peak_rss_bytes':usage.ru_maxrss*1024, 'job_bytes':output_size(job)},
              'trace_id':spec.get('trace_id'), 'request_id':spec.get('request_id'),
              'spatial_approved':False, 'render_enabled':False, 'visual_review':'not_recorded',
              'gpu_render_used':False, 'rendered_frames':0,
              'coordinates':{'blend':'raw_xyz_metres', 'glb':'gltf_y_up; raw(x,y,z)->(x,z,-y)'},
              'warnings':(['no_fire_or_roof_configuration'] if spec['request'].get('mode')=='static_scan' else ['engineering_height_not_measurement'])+['derived_normals_recomputed',
                          'not_a_render_ready_source', 'visual_material_review_required'],
              'outputs':[{'file':p.name, 'size_bytes':p.stat().st_size, 'sha256':assets.sha256(p)} for p in (blend, glb)]}
    write_json(job/'build-report.json', result)
    (job/'report.sha256').write_text(assets.sha256(job/'build-report.json'), encoding='ascii')
    return result


@traced('model.build', 'run_cpu_build')
def execute(asset_id, job_id):
    job = builds.directory(asset_id, job_id)
    if builds.document(job, 'status.json')['state'] != 'created':
        raise BuildFailure('scene_build_already_attempted')
    started = time.monotonic()
    try:
        with (job/'execution.started').open('x', encoding='ascii') as marker:
            marker.write('one_attempt_only\n')
        if not builds.options()['submission_enabled']:
            raise BuildFailure('scene_build_submission_disabled')
        spec = builds.snapshot(job)
        builds.verify_code(spec)
        if spec['budget'] != builds.options()['budget'] or spec['budget']['render_frames'] != 0:
            raise BuildFailure('scene_build_budget_changed')
        from backend.services.room_job_service import DATA_ROOT, check_idle, JobError
        with assets.metadata_lock(assets.directory(asset_id)), gpu_lock(DATA_ROOT) as lock_fd:
            with stage('model.build', 'preflight_inputs_and_conflicts'):
                try:
                    check_idle()
                except JobError as exc:
                    raise BuildFailure(exc.code) from None
                except RuntimeError:
                    raise BuildFailure('scene_build_resource_busy') from None
                source, review = builds.verify_inputs(asset_id, spec)
                if shutil.disk_usage(job).free < spec['budget']['minimum_free_bytes']:
                    raise BuildFailure('scene_build_disk_space_low')
                write_json(job/'status.json', {'state':'preparing', 'phase':'copy_verified_inputs', 'technical_complete':False})
                request = copy_inputs(job, source, review, asset_id)
            (job/'output').mkdir()
            environment = dict(os.environ)
            environment.update(child_environment())
            environment.update(OMP_NUM_THREADS='4', OPENBLAS_NUM_THREADS='4', MKL_NUM_THREADS='4',
                               CUDA_VISIBLE_DEVICES='', HIP_VISIBLE_DEVICES='')
            write_json(job/'status.json', {'state':'preparing', 'phase':'blender_cpu_build', 'technical_complete':False})
            command = [shutil.which('blender'), '--background', '--factory-startup', '--disable-autoexec',
                       '--threads', str(spec['budget']['threads']), '--python-exit-code', '20',
                       '--python', str(project_root()/'backend/blender/model_asset_build.py'), '--', '--job', str(job)]
            with stage('model.build', 'blender_cpu_subprocess'), (job/'blender.log').open('xb') as log:
                process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                    cwd=job, env=environment, start_new_session=True, close_fds=True, pass_fds=(lock_fd,),
                    preexec_fn=lambda: apply_limits(spec['budget']))
                metrics = supervise(process, job, spec['budget'])
            with stage('model.build', 'verify_outputs_and_sources'):
                builds.verify_code(spec)
                builds.verify_inputs(asset_id, spec)
                for entry in request['inputs']:
                    if assets.sha256(job/entry['path']) != entry['sha256']:
                        raise BuildFailure('scene_build_copy_changed')
                validate_outputs(job, spec, metrics)
            write_json(job/'status.json', {'state':'awaiting_visual_review', 'phase':'technical_complete',
                       'technical_complete':True, 'elapsed_seconds':time.monotonic()-started})
    except Exception as exc:
        code = exc.code if isinstance(exc, (BuildFailure, assets.AssetError)) else 'scene_build_supervisor_failed'
        if isinstance(exc.__cause__, BlockingIOError): code = 'scene_build_resource_busy'
        if isinstance(exc, PermissionError): code = 'scene_build_permission_denied'
        write_json(job/'status.json', {'state':'failed', 'phase':'stopped', 'technical_complete':False,
                   'error_code':code, 'elapsed_seconds':time.monotonic()-started})
        raise


def run_reserved(job):
    from backend.services.room_job_service import DATA_ROOT
    job = Path(job)
    if job.resolve() != job:
        raise BuildFailure('scene_build_path_redirected')
    relative = job.relative_to(DATA_ROOT.resolve()).parts
    if len(relative) != 4 or relative[0] != 'uploaded_assets' or relative[2] != 'scene_builds':
        raise BuildFailure('scene_build_path_invalid')
    asset_id, job_id = relative[1], relative[3]
    if job != builds.directory(asset_id, job_id):
        raise BuildFailure('scene_build_path_invalid')
    import sys
    if sys.stdin.readline() != 'go\n' or builds.document(job, 'launch.json')['pid'] != os.getpid():
        raise BuildFailure('scene_build_parent_handoff_invalid')
    with bind_context(job_id=job_id):
        execute(asset_id, job_id)
