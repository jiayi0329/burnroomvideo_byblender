"""Guarded Blender-only movie worker; samples frozen procedural effects."""
import argparse
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from experiments.story18_contract import read,sha,validate,verify_camera
from render_engine.jobs.room_animation_job import fingerprint,check_guards,verify_nvidia_renderer
from render_engine.jobs.operation_logging import inherited_context,JsonlSink,stage,emit


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--snapshot',type=Path,required=True)
    parser.add_argument('--control',type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    root=Path(__file__).resolve().parents[1]
    control=read(args.control);schedule=validate(control,root)
    snapshot=read(args.snapshot);signature=snapshot.pop('signature')
    if fingerprint(snapshot)!=signature or snapshot['config']!=read(root/'approved-first3.json'):
        raise ValueError('Snapshot changed')
    if snapshot['config_path']!=str(root/'approved-first3.json'):
        raise ValueError('Wrong effect config')
    out=args.snapshot.resolve().parent
    if out!=Path(snapshot['output']).resolve() or str(args.control.resolve()) not in snapshot['guards']:
        raise ValueError('Output/control not guarded')
    fd=int(os.getenv('ROOM_ANIMATION_LOCK_FD','-1'))
    lock=Path(snapshot['data_root'])/'.room_animation_gpu.lock'
    if fd<3 or (os.fstat(fd).st_dev,os.fstat(fd).st_ino)!=(lock.stat().st_dev,lock.stat().st_ino):
        raise ValueError('Inherited GPU lock required')
    check_guards({'guards':snapshot['guards']})
    import bpy
    from experiments.blender_story18 import construct as story_construct
    def construct(snapshot):
        return story_construct(snapshot,root/'configs/experiments/room8_r3_front_fire_v11.json',root/'fire-placements.json',
            root/'configs/experiments/room8_reference_fire_v13.json',root/'configs/experiments/room8_guided_timeline_v14.json',
            root/'configs/experiments/room8_story18_v15.json')
    from experiments.blender_shortfilm import attach,audit_view
    from render_engine.blender.F8_room_animation import renderer_info,camera_parameters
    with inherited_context(JsonlSink(out/'operations')),stage('room.shortfilm','render_432_frames'):
        scene,apply=construct(snapshot)
        apply,frame=attach(scene,apply,control['story'],control['cameras'])
        if scene.render.engine!='BLENDER_EEVEE_NEXT' or scene.render.fps!=12:
            raise ValueError('Frozen EEVEE/effect clock changed')
        if (scene.eevee.taa_render_samples!=64 or scene.eevee.volumetric_samples!=96 or
            scene.eevee.volumetric_tile_size!='2' or
            [scene.render.resolution_x,scene.render.resolution_y]!=[1280,720]):
            raise ValueError('Actual movie quality differs from approval')
        scene.render.threads_mode='FIXED';scene.render.threads=4
        scene.render.image_settings.file_format='PNG'
        (out/'frames').mkdir(exist_ok=False)
        # CPU-only lifecycle sweep BEFORE the first render: catch Blender/API,
        # closure and post-12s clock errors without spending 432 GPU frames.
        lifecycle=[]
        from experiments.story18_clock import interpolate
        with stage('room.story18','cpu_scene_lifecycle'):
            for t in (0.,1.,3.,119/24,5.,8.,12.,431/24,18.):
                legacy=t*12;whole=int(legacy)
                scene.frame_set(whole+1,subframe=legacy-whole);apply(t)
                clock=json.loads(scene['a2_v15_clock_json'])
                smoke=json.loads(scene['a2_billow_smoke_json'])
                if (abs(clock['seconds']-t)>1e-6 or abs(clock['motion_seconds']-t)>1e-6 or
                    abs(clock['progress_seconds']-interpolate(t))>1e-6 or abs(smoke['seconds']-t)>1e-6):
                    raise ValueError('CPU lifecycle clock failed')
                audit_view(scene,snapshot,control['story'],t)
                lifecycle.append(clock)
            # Exercise backward evaluation after the endpoint as well.
            scene.frame_set(1,subframe=0);apply(0.)
        (out/'cpu-scene-lifecycle.json').write_text(json.dumps(lifecycle,indent=2),encoding='utf-8')
        records=[]
        for request in schedule:
            check_guards({'guards':snapshot['guards']})
            if frame(request['output_frame'])!=request:
                raise ValueError('Frame sampling changed')
            view=audit_view(scene,snapshot,control['story'],request['seconds'])
            name=f"frames/frame_{request['output_frame']:06d}.png"
            path=out/name
            if path.exists():raise ValueError('Refuse overwrite')
            scene.render.filepath=str(path)
            started=time.perf_counter()
            with stage('room.shortfilm','render_frame'):
                bpy.ops.render.render(write_still=True)
                renderer=renderer_info();verify_nvidia_renderer(renderer)
                camera=camera_parameters(scene.camera)
                verify_camera(camera,control['cameras'][request['camera']],request['camera'])
                if not path.is_file():raise ValueError('Rendered file missing')
            smoke=json.loads(scene['a2_billow_smoke_json'])
            if (scene.frame_current!=request['effect_frame'] or
                abs(scene.frame_subframe-request['effect_subframe'])>1e-6 or
                abs(smoke['seconds']-request['seconds'])>1e-6):
                raise ValueError('Render re-evaluation changed absolute effect time')
            record={'request':request,'file':name,'sha256':sha(path),
                    'render_seconds':time.perf_counter()-started,'effective_camera':camera,
                    'renderer':renderer,'view_gate':view,
                    'smoke_packets':len(smoke['packets']),
                    'upper_smoke_packets':smoke['upper_smoke']['total_packets']}
            record['story18_clock']=json.loads(scene['a2_v15_clock_json'])
            from experiments.story18_clock import interpolate
            clock=record['story18_clock']
            if (abs(clock['seconds']-request['seconds'])>1e-6 or
                abs(clock['motion_seconds']-request['seconds'])>1e-6 or
                abs(clock['progress_seconds']-interpolate(request['seconds']))>1e-6):
                raise ValueError('Render re-evaluation changed 18s dual clock')
            records.append(record)
            with (out/'frames.jsonl').open('a',encoding='utf-8') as log:
                log.write(json.dumps(record)+'\n');log.flush()
            if len(records)%24==0:
                emit('progress',operation='room.shortfilm',stage='render_432_frames',completed_outputs=len(records))
                print('[shortfilm] completed='+str(len(records))+'/432',flush=True)
        check_guards({'guards':snapshot['guards']})
        (out/'render-manifest.json').write_text(json.dumps({'worker_complete':True,
            'signature':signature,'frames':records},indent=2),encoding='utf-8')


if __name__=='__main__':main()
