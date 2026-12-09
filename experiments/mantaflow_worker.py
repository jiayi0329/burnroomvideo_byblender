"""Locked Blender-only stage-one worker. No production asset reads or writes."""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from experiments.mantaflow_plan import cache_inventory,check_cache,file_sha,frame_at
from experiments.run_mantaflow import load_snapshot,write_new
from render_engine.jobs.operation_logging import JsonlSink,inherited_context,stage


def main():
    p=argparse.ArgumentParser();p.add_argument('--snapshot',type=Path,required=True);p.add_argument('--action',choices=['build','bake','render'],required=True)
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);s=load_snapshot(args.snapshot);run=Path(s['output']);c=s['config']
    fd=int(os.getenv('ROOM_ANIMATION_LOCK_FD','-1'));lock=Path(s['data_root'])/'.room_animation_gpu.lock'
    if fd<3 or (os.fstat(fd).st_dev,os.fstat(fd).st_ino)!=(lock.stat().st_dev,lock.stat().st_ino):raise RuntimeError('Original inherited GPU lock required')
    if args.action=='bake' and c['simulation_authorized'] is not True:raise ValueError('Simulation not approved')
    if args.action=='render' and c['render_authorized'] is not True:raise ValueError('Rendering not approved')
    import bpy
    if bpy.app.version[:2]!=(4,2):raise RuntimeError('Blender version mismatch')
    start=time.perf_counter()
    with inherited_context(JsonlSink(run/'operations')),stage('room.mantaflow.prototype',args.action):
        if args.action=='build':
            from experiments.blender_mantaflow import construct
            scene,domain,details=construct(bpy,c,run/'cache')
            if any(m.show_viewport or m.show_render for obj in scene.objects for m in obj.modifiers if m.type=='FLUID'):
                raise RuntimeError('CPU build must not enable fluid evaluation')
            if (run/'cache').exists() and any((run/'cache').rglob('*')):
                raise RuntimeError('CPU build unexpectedly wrote cache; stop')
            if (run/'prototype.blend').exists():raise ValueError('Refuse overwrite')
            bpy.ops.wm.save_as_mainfile(filepath=str(run/'prototype.blend'))
            write_new(run/'build-receipt.json',{'binding':s['binding'],'blend_sha256':file_sha(run/'prototype.blend'),'details':details})
        else:
            receipt=json.loads((run/'build-receipt.json').read_text())
            if receipt['binding']!=s['binding'] or receipt['blend_sha256']!=file_sha(run/'prototype.blend'):raise ValueError('Scene fingerprint mismatch')
            bpy.ops.wm.open_mainfile(filepath=str(run/'prototype.blend'));scene=bpy.context.scene;domain=bpy.data.objects['MF_Domain']
            ds=domain.modifiers['Mantaflow'].domain_settings
            from experiments.blender_mantaflow import checked_cache_path
            checked_cache_path(bpy,ds.cache_directory,run)
            if args.action=='bake':
                if (run/'cache').exists():raise ValueError('Refuse cache reuse')
                from experiments.blender_mantaflow import activate_fluid_for_bake
                activate_fluid_for_bake(scene.objects)
                bpy.context.view_layer.objects.active=domain;domain.select_set(True)
                result=bpy.ops.fluid.bake_data()
                if 'FINISHED' not in result or not ds.has_cache_baked_data:raise RuntimeError('Bake did not finish')
                files=cache_inventory(run/'cache');vdb=[name for name in files if name.endswith('.vdb')]
                if len(vdb)<scene.frame_end-scene.frame_start+1:raise RuntimeError('Incomplete VDB frame cache')
                # No global .blend rewrite: a separate baked scene stores baked-cache flags.
                if (run/'baked.blend').exists():raise ValueError('Refuse baked scene overwrite')
                bpy.ops.wm.save_as_mainfile(filepath=str(run/'baked.blend'))
                write_new(run/'cache-receipt.json',{'binding':s['binding'],'simulation_completed':True,
                    'cache_reload_verified':False,'visual_approved':False,'files':files,
                    'cache_bytes':sum(v['bytes'] for v in files.values()),'baked_blend_sha256':file_sha(run/'baked.blend')})
            else:
                cache=check_cache(run,s['binding'])
                if file_sha(run/'baked.blend')!=cache['baked_blend_sha256']:raise ValueError('Baked scene changed')
                bpy.ops.wm.open_mainfile(filepath=str(run/'baked.blend'));scene=bpy.context.scene
                domain=bpy.data.objects['MF_Domain'];ds=domain.modifiers['Mantaflow'].domain_settings
                checked_cache_path(bpy,ds.cache_directory,run)
                if not ds.has_cache_baked_data:raise RuntimeError('Reload did not retain baked data')
                bpy.data.objects['MF_RoofCollision'].hide_render=True
                from render_engine.blender.F8_room_animation import renderer_info
                from render_engine.jobs.room_animation_job import verify_nvidia_renderer
                frames=[]
                for seconds in c['render']['key_times_s']:
                    check_cache(run,s['binding']);scene.frame_set(frame_at(seconds,scene.render.fps))
                    evaluated=domain.evaluated_get(bpy.context.evaluated_depsgraph_get())
                    fields_domain=evaluated.modifiers['Mantaflow'].domain_settings
                    density=list(fields_domain.density_grid);flame=list(fields_domain.flame_grid)
                    fields={'density_max':max(density,default=0),'flame_max':max(flame,default=0),
                            'density_positive_voxels':sum(v>1e-5 for v in density),'flame_positive_voxels':sum(v>1e-5 for v in flame)}
                    if fields['density_max']<=0:raise RuntimeError('Reloaded density grid empty; no visual success claim')
                    if seconds>=c['source']['fire_start_s']+.5 and fields['flame_max']<=0:
                        raise RuntimeError('Fire inflow did not produce a nonzero cached flame field')
                    image=run/('key-'+str(seconds)+'s.png')
                    if image.exists():raise ValueError('Refuse image overwrite')
                    scene.render.filepath=str(image);t=time.perf_counter();bpy.ops.render.render(write_still=True)
                    renderer=renderer_info();verify_nvidia_renderer(renderer)
                    frames.append({'seconds':seconds,'file':image.name,'sha256':file_sha(image),'render_call_and_validation_s':time.perf_counter()-t,
                                   'renderer':renderer,'fields':fields})
                check_cache(run,s['binding'])
                write_new(run/'render-receipt.json',{'binding':s['binding'],'cache_reload_verified':True,
                    'render_completed':True,'visual_approved':False,'frames':frames})
        usage=resource.getrusage(resource.RUSAGE_SELF)
        write_new(run/(args.action+'-worker-timing.json'),{'wall_seconds':time.perf_counter()-start,
            'cpu_user_seconds':usage.ru_utime,'cpu_system_seconds':usage.ru_stime,'process_peak_rss_kb':usage.ru_maxrss,
            'configured_threads':c['simulation']['threads'],'solver_substeps_actual':None})


if __name__=='__main__':main()
