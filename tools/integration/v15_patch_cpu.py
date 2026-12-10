"""Inert CPU trial script, for an isolated candidate container only."""
CPU_SOURCE = r'''
import base64,hashlib,json,os,shutil,sys,tempfile
from pathlib import Path
from types import SimpleNamespace
cfg=json.loads(base64.b64decode(sys.argv[1]))
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def protect():
 for relative,expected in cfg['files'].items():
  p=Path('/app/data')/relative
  if p.resolve(strict=True)!=p or digest(p)!=expected:raise ValueError('protected_input_changed')
actual={name:digest(Path('/app')/name) for name in cfg['installation']}
if actual!=cfg['installation']:raise ValueError('candidate_installation_changed')
protect()
from backend.services import room_v15_service as service
from experiments.story18_package import prepare,verify_sources
from experiments.story18_contract import validate
from render_engine.jobs.operation_logging import bind_context
root=service.runtime_source_root();manifest=verify_sources(root)
asset=Path('/app/data/KK-EEz16cmU14/rooms/Room8/20261102T025550Z-7f677509/asset')
original_points=Path('/app/data/KK-EEz16cmU14/points.json')
private=Path(cfg['private_root'])
with tempfile.TemporaryDirectory(prefix='v15-cpu-real-inputs-') as tmp:
 scene=Path(tmp)/'scene-copy';scene.mkdir()
 shutil.copyfile(original_points,scene/'points.json')
 if digest(scene/'points.json')!=digest(original_points):raise ValueError('points_copy_changed')
 job=scene/'rooms/Room8/render_jobs/cpu-only';job.mkdir(parents=True)
 # Exercise the exact nesting that failed, without writing the real scene.
 try:prepare(root,private,job/'packages',str(asset),str(scene/'points.json'))
 except ValueError as exc:
  if str(exc)!='Separate package output required':raise
 else:raise ValueError('original_packager_guard_missing')
 # Authorization is scoped to this no-network, no-GPU CPU process. No API
 # server is running here; no production environment is changed.
 with bind_context(trace_id=cfg['trace_id']):
  code,control_sha=service.assemble(SimpleNamespace(asset=asset,scene=scene),job,private)
 control=json.loads((code/'movie-control.json').read_text())
 if control.get('asset')!=str(asset) or digest(code/'movie-control.json')!=control_sha:raise ValueError('invalid_package')
 schedule=validate(control,code)
 if len(schedule)!=432:raise ValueError('schedule_changed')
 if list(job.glob('*.mp4')) or list(job.glob('frames/*.png')):raise ValueError('unexpected_render_output')
protect()
print(json.dumps({'cpu_trial_complete':True,'installation_files_verified':len(actual),'protected_inputs':len(cfg['files']),
 'frozen_source_files':len(manifest['source_files']),'nested_scene_guard_verified':True,'real_package_validate_passed':True,
 'schedule_frames':len(schedule),'job_directory':'temporary_container_only','gpu_used':False,'render_started':False,
 'database_accessed':False,'production_code_replaced':False}),flush=True)
'''
