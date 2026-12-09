"""Independent V15 timeline adapter; no render or GPU launch entry point."""
from contextlib import ExitStack
import hashlib
import json
import math
from pathlib import Path
from experiments.blender_guided_timeline import binding,construct as guided_construct
from experiments.story18_clock import interpolate,motion_clock,motion_variant,smoke_packets
from render_engine.jobs.operation_logging import traced


def variants():
    from experiments import conflagration,r3_front_fire,visual_composition
    return (motion_variant(conflagration.body_height,[
        ("clock=seconds*p['noise_speed']","clock=motion_time(seconds)*p['noise_speed']")]),
        motion_variant(r3_front_fire.evaluate,[('t*2.7','motion_time(t)*2.7'),('t*1.9','motion_time(t)*1.9')]),
        motion_variant(visual_composition.composition,[('seconds*3*','motion_time(seconds)*3*'),
            ("phase+seconds*style['art']['smoke']['morph_speed']","phase+motion_time(seconds)*style['art']['smoke']['morph_speed']")]))


def release_legacy_motion_curves(materials):
    """Remove ONLY the two legacy shader clocks in this independent scene.

    Their old curves end at 12s. The new absolute-time callback owns them for
    18s; unrelated animation must never be removed to make this work.
    """
    removed=[]
    for mat in materials:
        if not mat.use_nodes or not mat.name.startswith('A2_'):continue
        tree=mat.node_tree;animation=tree.animation_data
        if animation is None or animation.action is None:continue
        nodes=tree.nodes
        if not nodes.get('EffectFlow') or not nodes.get('EffectNoise'):raise ValueError('Unexpected animated material')
        allowed={nodes['EffectFlow'].inputs[1].path_from_id('default_value'),nodes['EffectNoise'].inputs['W'].path_from_id('default_value')}
        if any(curve.data_path not in allowed for curve in animation.action.fcurves):raise ValueError('Unrelated shader animation present')
        tree.animation_data_clear();removed.append(mat.name)
    return removed


def update_motion_materials(scene,config,seconds,progress):
    """Change clock values only. Keep envelope, density, color and shader links."""
    import bpy
    from experiments.visual_state import adaptation_style
    style=adaptation_style(config);f=style['art']['flame'];cf=config['conflagration'];s=config['billowing_smoke']
    touched=[]
    for mat in bpy.data.materials:
        if not mat.use_nodes or not mat.name.startswith('A2_'):continue
        n=mat.node_tree.nodes
        if n.get('CF_Flow'):
            n['CF_Flow'].inputs[1].default_value=(.13*seconds,-.07*seconds,-seconds*cf['noise_speed'])
            for name,tempo in (('CF_Noise',1),('CF_FineNoise',1.37)):
                n[name].inputs['W'].default_value=config['visual']['seed']+seconds*cf['noise_speed']*tempo
            touched.append(mat.name)
        if n.get('EffectFlow') and (mat.name.startswith('A2_V11_Tongues_') or mat.name=='A2_R3_tongue'):
            phase=0.
            if mat.name.startswith('A2_V11_Tongues_'):
                index=int(mat.name.rsplit('_',1)[1]);phase=0 if index==10000 else index*.713
            n['EffectFlow'].inputs[1].default_value=(phase*.17,phase*.11,-seconds*f['flow_speed'])
            n['EffectNoise'].inputs['W'].default_value=(style['art']['seed'] if mat.name.startswith('A2_V11_') else config['visual']['seed'])+seconds*f['morph_speed']
            # Preserve the evaluated envelope/transition while advancing flicker.
            old=1+f['flicker_amplitude']*math.sin(progress*f['flicker_hz']*2*math.pi)
            new=1+f['flicker_amplitude']*math.sin(seconds*f['flicker_hz']*2*math.pi)
            if abs(old)<1e-6:raise ValueError('Invalid flicker denominator')
            n['EmissionEnvelope'].outputs[0].default_value*=new/old
            touched.append(mat.name)
        for prefix in ('Billow','Ceiling','Edge'):
            if n.get(prefix+'Flow'):
                n[prefix+'Flow'].inputs[1].default_value=((0,0,-seconds*s['rise_m_s']) if prefix=='Billow' else (-.12*seconds,.08*seconds,0))
                n[prefix+'Noise'].inputs['W'].default_value=config['visual']['seed']+seconds*s['noise_speed']
                touched.append(mat.name)
    if not touched:raise ValueError('No accepted motion materials found')
    return sorted(set(touched))


@traced('room.story18','construct_independent_timeline')
def construct(snapshot,recipe_path,placement_path,restoration_path,guided_path,story18_path):
    path=Path(story18_path).resolve()
    if snapshot['guards'].get(str(path))!=hashlib.sha256(path.read_bytes()).hexdigest():raise ValueError('18s preset must be guarded')
    from experiments.story18_clock import story_from
    story_from({'output':{},'timeline':{}},json.loads(path.read_text(encoding='utf-8')))
    from experiments import conflagration,r3_front_fire,visual_composition,blender_r3_front_fire,blender_smoke_billows
    height,evaluate,composition=variants();packet_fn=blender_smoke_billows.packets
    # blender_visual.construct imports composition into its apply closure.
    # Bind its real owner BEFORE construction, so that closure captures the
    # derived motion evaluator. There is no blender_visual.composition global.
    with binding(visual_composition,'composition',composition):
        scene,original=guided_construct(snapshot,recipe_path,placement_path,restoration_path,guided_path)
    def packets(field,ring,config,progress,emitters):
        return smoke_packets(packet_fn,field,ring,config,progress,emitters)
    def apply(seconds):
        progress=interpolate(seconds)
        with motion_clock(seconds),ExitStack() as stack:
            for module,name,value in ((conflagration,'body_height',height),(r3_front_fire,'evaluate',evaluate),
                    (blender_r3_front_fire,'evaluate',evaluate),
                    (blender_smoke_billows,'packets',packets)):
                stack.enter_context(binding(module,name,value))
            original(progress)
        materials=update_motion_materials(scene,snapshot['config'],seconds,progress)
        smoke=json.loads(scene['a2_billow_smoke_json']);smoke.update(seconds=seconds,progress_seconds=progress)
        scene['a2_billow_smoke_json']=json.dumps(smoke)
        scene['a2_v15_clock_json']=json.dumps({'seconds':seconds,'progress_seconds':progress,
            'motion_seconds':seconds,'smoke_transport':'real_age_after_retimed_source_start','motion_materials':materials})
    import bpy
    removed=release_legacy_motion_curves(bpy.data.materials)
    scene['a2_v15_legacy_motion_curves_json']=json.dumps(removed)
    handlers=bpy.app.handlers.frame_change_pre
    matches=[i for i,h in enumerate(handlers) if h.__module__=='experiments.blender_visual' and h.__name__=='frame_change'
             and any(cell.cell_contents is original for cell in h.__closure__ or ())]
    if len(matches)!=1:raise ValueError('Exactly one selected V14 effect callback required')
    def frame_change(current,*args):apply((current.frame_current-1+current.frame_subframe)/current.render.fps)
    frame_change.__module__='experiments.blender_visual';handlers[matches[0]]=frame_change
    apply(0)
    return scene,apply
