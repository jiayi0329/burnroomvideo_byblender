"""Read ONLY an existing baked cache; never invoke simulation/render/save operators."""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from experiments.mantaflow_plan import check_cache,digest,file_sha
from experiments.blender_mantaflow import checked_cache_path
from experiments.blender_mantaflow_diagnostics import inspect_frame,scene_audit
from experiments.mantaflow_diagnostics import diagnostic_recipes
from render_engine.jobs.operation_logging import JsonlSink,inherited_context,stage
from render_engine.jobs.room_animation_job import check_guards


def main():
    p=argparse.ArgumentParser();p.add_argument('--source-run',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);run=args.source_run.resolve(strict=True);out=args.output.resolve(strict=True)
    if out==run or out.is_relative_to(run):raise ValueError('Inspection output must be outside immutable source run')
    s=json.loads((run/'snapshot.json').read_text());unsigned=dict(s);signature=unsigned.pop('signature')
    if digest(unsigned)!=signature or Path(s['output']).resolve()!=run:raise ValueError('Original source binding differs')
    check_guards({'guards':s['guards']})
    fd=int(os.getenv('ROOM_ANIMATION_LOCK_FD','-1'));lock=Path(s['data_root'])/'.room_animation_gpu.lock'
    if fd<3 or (os.fstat(fd).st_dev,os.fstat(fd).st_ino)!=(lock.stat().st_dev,lock.stat().st_ino):raise RuntimeError('Inherited original GPU lock required')
    cache=check_cache(run,s['binding'])
    if file_sha(run/'baked.blend')!=cache['baked_blend_sha256']:raise ValueError('Baked scene changed')
    start=time.perf_counter();report={'read_only_cache_inspection':True,'simulation_requested':False,'render_requested':False,
                                   'source_binding':s['binding'],'cache_bytes':cache['cache_bytes'],'frames':[]}
    with inherited_context(JsonlSink(out/'operations')),stage('room.mantaflow.diagnostics','inspect_existing_cache'):
        try:
            import bpy
            if bpy.app.version[:2]!=(4,2):raise RuntimeError('Only Blender 4.2 targeted')
            bpy.ops.wm.open_mainfile(filepath=str(run/'baked.blend'))
            domain=bpy.data.objects['MF_Domain'];roof=bpy.data.objects['MF_RoofCollision'];ds=domain.modifiers['Mantaflow'].domain_settings
            checked_cache_path(bpy,ds.cache_directory,run)
            if not ds.has_cache_baked_data or ds.cache_type!='MODULAR':raise RuntimeError('Missing completed modular cache; stop without simulation')
            if ds.cache_frame_start!=1 or ds.cache_frame_end!=73 or ds.resolution_max!=64 or bpy.context.scene.render.fps!=12:
                raise ValueError('Source simulation scope changed')
            report['scene_audit']=scene_audit(bpy,domain,roof)
            for seconds in (1,3,6):
                check_cache(run,s['binding'])
                with stage('room.mantaflow.diagnostics','read_keyframe',completed_outputs=len(report['frames'])):
                    report['frames'].append(inspect_frame(bpy,domain,roof,seconds))
            report['recipes']=diagnostic_recipes();report['inspection_completed']=True
        finally:
            # Integrity evidence even on failure; never rewrite or repair the cache.
            check_cache(run,s['binding']);check_guards({'guards':s['guards']})
            if file_sha(run/'baked.blend')!=cache['baked_blend_sha256']:raise ValueError('Source blend changed during inspection')
            report['source_cache_unchanged']=True;usage=resource.getrusage(resource.RUSAGE_SELF)
            report['resources']={'wall_s':time.perf_counter()-start,'cpu_user_s':usage.ru_utime,'cpu_system_s':usage.ru_stime,
                                 'process_peak_rss_kb':usage.ru_maxrss}
            with (out/'field-diagnostics.json').open('x',encoding='utf-8') as f:json.dump(report,f,indent=2,allow_nan=False)


if __name__=='__main__':main()
