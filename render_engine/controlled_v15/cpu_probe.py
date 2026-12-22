"""Blender-only compatibility probe. No render, bake, save or task submission.

Requires a separately approved isolated CPU supervisor and inherited original lock.
It is deliberately excluded from the six-file production adapter package.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--snapshot',type=Path,required=True)
    parser.add_argument('--control',type=Path,required=True)
    parser.add_argument('--review',type=Path,required=True)
    parser.add_argument('--review-sha',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if hashlib.sha256(args.review.read_bytes()).hexdigest()!=args.review_sha:
        raise ValueError('CPU approval changed')
    review=json.loads(args.review.read_text(encoding='utf-8'))
    if review.get('scope')!='controlled_v15_isolated_cpu_trial' or review.get('execution_approved') is not True:
        raise ValueError('Separate CPU execution approval required')
    if review.get('render_frames')!=0 or review.get('gpu_devices_exposed') is not False:
        raise ValueError('CPU-only limits required')
    if os.getenv('NVIDIA_VISIBLE_DEVICES')!='void':
        raise ValueError('GPU-free container required')
    root=args.control.resolve().parent;sys.path.insert(0,str(root))
    from render_engine.jobs.room_animation_job import check_guards,fingerprint
    from render_engine.jobs.operation_logging import JsonlSink,inherited_context,stage
    from controlled_v15.contract import validate_snapshot
    from controlled_v15.materials import attach,TARGETS
    from controlled_v15.effects import worker_clock,progression
    snapshot=json.loads(args.snapshot.read_text(encoding='utf-8'))
    signature=snapshot.pop('signature')
    if fingerprint(snapshot)!=signature:raise ValueError('Snapshot changed')
    check_guards(snapshot)
    fd=int(os.getenv('ROOM_ANIMATION_LOCK_FD','-1'))
    lock=Path(snapshot['data_root'])/'.room_animation_gpu.lock'
    if fd<3 or (os.fstat(fd).st_dev,os.fstat(fd).st_ino)!=(lock.stat().st_dev,lock.stat().st_ino):
        raise ValueError('Inherited original maintenance lock required')
    control=json.loads(args.control.read_text(encoding='utf-8'))
    # CPU approval never promotes a movie control into 432-frame approval.
    if control.get('approved') is not False:raise ValueError('Movie approval must stay disabled')
    for name,expected in control['files'].items():
        path=(root/name).resolve()
        if not path.is_relative_to(root) or hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
            raise ValueError('CPU package source changed')
    from experiments.story18_clock import story_from
    if control['story']!=story_from(control['parent_story'],json.loads((root/'configs/experiments/room8_story18_v15.json').read_text(encoding='utf-8'))):
        raise ValueError('Storyboard changed')
    if args.output.exists():raise ValueError('Refuse overwrite')
    output=args.output.resolve()
    data=Path(snapshot['data_root']).resolve()
    if output.is_relative_to(data) or data.is_relative_to(output):
        raise ValueError('CPU output must be separate from source mount')
    output.mkdir(parents=True,exist_ok=False)
    import bpy
    from experiments.blender_story18 import construct
    from experiments.blender_shortfilm import attach as original_attach
    def fire_state(scene):
        geometry={obj.name:[tuple(round(float(c),6) for c in v.co) for v in obj.data.vertices]
                  for obj in scene.objects if obj.type=='MESH' and not obj.hide_render and
                  (obj.name.startswith('A2_V11_Tongues_') or obj.name.startswith('A2_tongue-') or obj.name=='A2_flame')}
        emission={mat.name:round(float(mat.node_tree.nodes['EmissionEnvelope'].outputs[0].default_value),6)
                  for mat in bpy.data.materials if mat.use_nodes and
                  (mat.name.startswith('A2_V11_Tongues_') or mat.name.startswith('A2_CF_body') or mat.name in ('A2_CF_flame','A2_R3_tongue'))}
        return geometry,emission
    records=[]
    with inherited_context(JsonlSink(output/'operations')),stage('room.controls.cpu','real_blender_compatibility'):
        if bpy.app.version[:2]!=(4,2):raise ValueError('Blender 4.2 required')
        for case in review['cases']:
            settings=validate_snapshot(case['snapshot'])
            with stage('room.controls.cpu','construct_parameter_case'),worker_clock(settings):
                bpy.ops.wm.read_factory_settings(use_empty=True)
                scene,apply=construct(snapshot,root/'configs/experiments/room8_r3_front_fire_v11.json',
                    root/'fire-placements.json',root/'configs/experiments/room8_reference_fire_v13.json',
                    root/'configs/experiments/room8_guided_timeline_v14.json',root/'configs/experiments/room8_story18_v15.json')
                effect_apply=apply
                apply,frame=attach(scene,apply,control['story'],control['cameras'],original_attach,
                                   bpy.data.materials,settings,bpy.app.handlers.frame_change_pre)
                for seconds in review['sample_seconds']:
                    legacy=seconds*12;scene.frame_set(int(legacy)+1,subframe=legacy-int(legacy));apply(seconds)
                    clock=json.loads(scene['a2_v15_clock_json'])
                    if abs(clock['progress_seconds']-progression(seconds,settings['parameters']['spread_duration_s']))>1e-6:
                        raise ValueError('Actual callback clock mismatch')
                    if clock.get('controlled_parameters')!=settings:raise ValueError('Snapshot evidence missing')
                    optics=json.loads(scene['controlled_parameters_json'])
                    if optics['material_inputs']!=6:raise ValueError('Smoke inputs missing')
                    if abs(optics['effective_exposure_ev']-optics['base_exposure_ev']-settings['parameters']['exposure_ev'])>1e-6:
                        raise ValueError('Exposure mismatch')
                    densities=[float(bpy.data.materials[name].node_tree.nodes[node].inputs[1].default_value)
                               for name,nodes in TARGETS.items() for node in nodes]
                    fire=json.loads(scene['controlled_fire_json'])
                    before=fire_state(scene)
                    apply(seconds)
                    repeated=[float(bpy.data.materials[name].node_tree.nodes[node].inputs[1].default_value)
                              for name,nodes in TARGETS.items() for node in nodes]
                    if densities!=repeated:raise ValueError('Repeated density evaluation drift')
                    if before!=fire_state(scene):raise ValueError('Repeated fire geometry or emission drift')
                    if case['name']=='defaults':
                        effect_apply(seconds)
                        if before!=fire_state(scene):raise ValueError('Default fire controls changed baseline')
                        apply(seconds)
                    records.append({'case':case['name'],'seconds':seconds,'clock':clock,
                                    'optics':optics,'fire':fire,'density_inputs':densities})
                check_guards(snapshot)
        (output/'cpu-compatibility.json').write_text(json.dumps({'records':records,'render_frames':0,
            'blender_version':bpy.app.version_string,'visual_approved':False},indent=2),encoding='utf-8')


if __name__=='__main__':main()
