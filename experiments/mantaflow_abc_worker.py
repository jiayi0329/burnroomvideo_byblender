"""Separately approved A6/B6/C6 only, reading immutable existing cache."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from experiments.mantaflow_plan import check_cache,digest,file_sha
from experiments.blender_mantaflow import checked_cache_path
from experiments.blender_mantaflow_diagnostics import diagnostic_material,node_audit,scene_audit
from experiments.mantaflow_diagnostics import validate_abc_request,verify_abc_controls
from render_engine.jobs.operation_logging import JsonlSink,inherited_context,stage
from render_engine.jobs.room_animation_job import check_guards,verify_nvidia_renderer


def main():
    p=argparse.ArgumentParser();p.add_argument('--request',type=Path,required=True);p.add_argument('--approved-request-sha',required=True)
    p.add_argument('--confirm-abc-render',action='store_true')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    if not args.confirm_abc_render or file_sha(args.request)!=args.approved_request_sha:raise ValueError('Exact approved request and explicit confirmation required')
    request=json.loads(args.request.read_text());validate_abc_request(request)
    if request['gpu_authorized'] is not True:raise ValueError('Diagnostic GPU render not authorized')
    run=Path(request['source_run']).resolve(strict=True);out=Path(request['output']).resolve(strict=True)
    if out.is_relative_to(run):raise ValueError('Output must not be within immutable source run')
    s=json.loads((run/'snapshot.json').read_text());unsigned=dict(s);signature=unsigned.pop('signature')
    if digest(unsigned)!=signature or s['binding']!=request['source_binding'] or Path(s['output']).resolve()!=run:raise ValueError('Original source binding differs')
    fd=int(os.getenv('ROOM_ANIMATION_LOCK_FD','-1'));lock=Path(s['data_root'])/'.room_animation_gpu.lock'
    if fd<3 or (os.fstat(fd).st_dev,os.fstat(fd).st_ino)!=(lock.stat().st_dev,lock.stat().st_ino):raise RuntimeError('Original inherited GPU lock required')
    check_guards({'guards':s['guards']});cache=check_cache(run,s['binding'])
    if file_sha(run/'cache-receipt.json')!=request['cache_receipt_sha256'] or file_sha(run/'baked.blend')!=cache['baked_blend_sha256']:
        raise ValueError('Original cached scene or receipt changed')
    baseline=request['field_audit'];report={'source_binding':s['binding'],'request_sha256':file_sha(args.request),
        'rebaked':False,'visual_approved':False,'frames':[]}
    with inherited_context(JsonlSink(out/'operations')),stage('room.mantaflow.diagnostics','approved_abc_stills'):
        try:
            import bpy
            if bpy.app.version[:2]!=(4,2):raise RuntimeError('Blender version differs')
            bpy.ops.wm.open_mainfile(filepath=str(run/'baked.blend'))
            scene=bpy.context.scene;domain=bpy.data.objects['MF_Domain'];roof=bpy.data.objects['MF_RoofCollision']
            ds=domain.modifiers['Mantaflow'].domain_settings;checked_cache_path(bpy,ds.cache_directory,run)
            if not ds.has_cache_baked_data or ds.cache_type!='MODULAR' or scene.render.fps!=12:
                raise ValueError('Missing immutable modular cache; no simulation fallback')
            if ds.cache_frame_start!=1 or ds.cache_frame_end!=73 or ds.resolution_max!=64:raise ValueError('Simulation scope differs')
            # Original rendered frames hid the roof in-memory after loading. The
            # read-only audit inspected the saved blend (roof visible); match the
            # original render display, preserving all cached collision settings.
            roof.hide_render=True;expected=deepcopy(baseline);expected['roof']['hide_render']=True
            verify_abc_controls(expected,scene_audit(bpy,domain,roof))
            scene.frame_set(request['frame'])
            evaluated=domain.evaluated_get(bpy.context.evaluated_depsgraph_get());fields=evaluated.modifiers['Mantaflow'].domain_settings
            for name in ('density','flame'):
                values=list(getattr(fields,name+'_grid'));reference=request['field_reference'][name]
                if not values or abs(max(values)-reference['max'])>1e-6 or sum(v>1e-5 for v in values)!=reference['positive_count']:
                    raise ValueError('Cached frame field differs from read-only audit: '+name)
            from render_engine.blender.F8_room_animation import renderer_info
            for mode in request['modes']:
                with stage('room.mantaflow.diagnostics','render_'+mode,completed_outputs=len(report['frames'])):
                    check_cache(run,s['binding']);check_guards({'guards':s['guards']})
                    material=diagnostic_material(bpy,mode);domain.data.materials.clear();domain.data.materials.append(material)
                    audit=scene_audit(bpy,domain,roof);verify_abc_controls(expected,audit)
                    image=out/(mode+'6.png')
                    if image.exists():raise ValueError('Refuse existing result overwrite')
                    scene.render.filepath=str(image);start=time.perf_counter();bpy.ops.render.render(write_still=True)
                    renderer=renderer_info();verify_nvidia_renderer(renderer)
                    report['frames'].append({'mode':mode,'seconds':6,'frame':73,'file':image.name,'sha256':file_sha(image),
                        'render_call_and_validation_s':time.perf_counter()-start,'renderer':renderer,'material':node_audit(material),
                        'scene_controls':{k:v for k,v in audit.items() if k!='materials'}})
            report['render_completed']=True
        finally:
            check_cache(run,s['binding']);check_guards({'guards':s['guards']})
            if file_sha(run/'baked.blend')!=cache['baked_blend_sha256']:raise ValueError('Source blend changed')
            report['source_cache_unchanged']=True
            with (out/'abc-render-receipt.json').open('x',encoding='utf-8') as f:json.dump(report,f,indent=2)


if __name__=='__main__':main()
