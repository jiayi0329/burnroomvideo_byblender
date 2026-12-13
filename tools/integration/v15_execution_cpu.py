"""Inert, CPU-only external-workspace trial for a separately approved container."""

CPU_SOURCE = r'''
import base64,json,os,shutil,subprocess,sys,tempfile
from pathlib import Path
from types import SimpleNamespace
from backend.services import room_v15_service as service,room_v15_runtime as runtime,room_job_service as jobs
from render_engine.jobs.room_animation_job import digest,fingerprint
from render_engine.jobs.operation_logging import bind_context,JsonlSink
from experiments.story18_package import verify_sources
cfg=json.loads(base64.b64decode(sys.argv[1]))
def protect():
 for name,h in cfg['files'].items():
  p=Path('/app/data')/name
  if p.resolve(strict=True)!=p or digest(p)!=h:raise ValueError('protected_input_changed')
if {n:digest(Path('/app')/n) for n in cfg['installation']}!=cfg['installation']:
 raise ValueError('candidate_installation_changed')
protect();manifest=verify_sources(service.runtime_source_root())
asset=Path('/app/data/KK-EEz16cmU14/rooms/Room8/20261102T025550Z-7f677509/asset')
points=Path('/app/data/KK-EEz16cmU14/points.json')
with tempfile.TemporaryDirectory(prefix='v15-execution-cpu-') as tmp:
 root=Path(tmp);scene=root/'scene-copy';scene.mkdir();shutil.copyfile(points,scene/'points.json')
 job=scene/'rooms/Room8/render_jobs/cpu-only';job.mkdir(parents=True)
 with bind_context(trace_id=cfg['trace_id'],sink=JsonlSink(root/'operations')):
  code,control_sha=service.assemble(SimpleNamespace(asset=asset,scene=scene),job,Path(cfg['private_root']))
  spec={'inputs':{'asset':str(asset),'points':str(scene/'points.json')},'v15':{'control_sha256':control_sha}}
  spec['signature']=fingerprint(spec)
  old=jobs.DATA_ROOT;jobs.DATA_ROOT=root
  try:execution=runtime.prepare_execution(job,spec,code)
  finally:jobs.DATA_ROOT=old
  # A fresh Python interpreter imports the ACTUAL copied frozen planner.
  # No runner main, Blender, GPU lock, FFmpeg, SQL or HTTP is invoked.
  source="""
import json
from pathlib import Path
from experiments.story18_prepare import prepare
from render_engine.jobs.room_animation_job import check_guards
from render_engine.jobs.operation_logging import bind_context,JsonlSink
root=Path.cwd();c=json.loads((root/'movie-control.json').read_text());asset=Path(c['asset']);points=Path(c['points'])
with bind_context(trace_id=c['trace_id'],sink=JsonlSink(root.parent/'cpu-operations')):
 bad=points.parent/'render_jobs/rejected-output'
 try:prepare(root/'approved-first3.json',asset.parent/'candidate.json',asset,points,bad,v1_job=root/'v1-evidence')
 except ValueError as exc:
  if str(exc)!='Output root must be separate from all source scene data':raise
 else:raise ValueError('original_scene_guard_missing')
 if bad.exists():raise ValueError('rejected_output_written')
 out,snapshot=prepare(root/'approved-first3.json',asset.parent/'candidate.json',asset,points,root.parent/'movie-output',v1_job=root/'v1-evidence')
 check_guards(snapshot)
 print(json.dumps({'cpu_prepare_passed':True,'original_scene_guard_verified':True,'source_guards_verified':True,'render_started':False}),flush=True)
"""
  reply=subprocess.run([sys.executable,'-B','-c',source],cwd=execution,
   env=dict(os.environ,PYTHONPATH=str(execution),PYTHONDONTWRITEBYTECODE='1'),
   text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=150)
  (root/'cpu-stdout.log').write_text(reply.stdout);(root/'cpu-stderr.log').write_text(reply.stderr)
  if reply.returncode:raise ValueError('frozen_cpu_prepare_failed')
  result=json.loads(reply.stdout)
  if not all(result.get(k) is True for k in ('cpu_prepare_passed','original_scene_guard_verified','source_guards_verified')):
   raise ValueError('frozen_cpu_prepare_incomplete')
  if list(root.rglob('*.png')) or list(root.rglob('*.mp4')):raise ValueError('unexpected_render_output')
protect()
print(json.dumps({'cpu_trial_complete':True,**result,'installation_files_verified':len(cfg['installation']),
 'frozen_source_files':len(manifest['source_files']),'gpu_used':False,'database_accessed':False,
 'production_code_replaced':False,'workspace':'temporary_container_only'}),flush=True)
'''
