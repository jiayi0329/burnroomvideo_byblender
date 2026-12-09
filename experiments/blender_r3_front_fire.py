"""Blender construction adapter only, no CLI/render/lock bypass.

Delegates all scan assets, V09 smoke, lighting and old cameras to the frozen
constructor; replaces visible fire objects only in the isolated memory scene.
"""
import json
import math
from copy import deepcopy
from pathlib import Path
from experiments.r3_front_fire import controls,layout,evaluate
from experiments.continuous_field import field_from_config
from experiments.visual_state import adaptation_style
from render_engine.jobs.operation_logging import traced


@traced('room.fire_revision','construct_candidate')
def construct(snapshot,recipe_path,placement_path=None):
    from experiments.r3_front_fire import load_recipe
    from experiments.blender_visual import construct as construct_frozen
    recipe,base=load_recipe(Path(recipe_path))
    actual=deepcopy(snapshot['config']);expected=deepcopy(base)
    for key in ('render_authorized','key_times_s','comparison_mode','resolution'):
        actual.pop(key,None);expected.pop(key,None)
    mode=actual['visual']['mode']
    if mode not in ('none','flame','smoke','combined'):raise ValueError('Invalid comparison mode')
    actual['visual']['mode']=expected['visual']['mode']
    if actual!=expected:raise ValueError('Frozen smoke/scene parameters changed')
    if placement_path is None:raise ValueError('Verified scan-supported placement plan required')
    from experiments.front_fire_placement import load
    patches=load(placement_path,base['candidate_sha256'],recipe_path)
    import hashlib
    bound=snapshot['guards'].get(str(Path(placement_path).resolve()))
    if bound!=hashlib.sha256(Path(placement_path).read_bytes()).hexdigest():
        raise ValueError('Placement plan must be guarded by the experiment snapshot')
    scene,apply_effect=construct_frozen(snapshot)
    return scene,attach(scene,apply_effect,snapshot,recipe,patches)


@traced('room.fire_revision','attach_r3_fire')
def attach(scene,apply_effect,snapshot,recipe,patches=None):
    import bpy
    from render_engine.blender.F8_room_fire_style import volume_material
    config=snapshot['config'];ring=snapshot['polygon'];p=controls(recipe)
    if patches is None:raise ValueError('Audited fire roots required')
    field=field_from_config(config,ring,snapshot['seed_xy'])
    collection=bpy.data.collections.new('A2_V11_R3FrontFire');scene.collection.children.link(collection)
    style=adaptation_style(config);flame=style['art']['flame'];objects={}
    for patch in patches:
        name='A2_V11_Tongues_'+str(patch['id'])
        phase=0 if patch['id']==10000 else patch['id']*.713
        mat,nodes=volume_material(name,False,style,phase,145)
        mat.node_tree.animation_data_clear()
        mesh=bpy.data.meshes.new(name);mesh.materials.append(mat)
        obj=bpy.data.objects.new(name,mesh);collection.objects.link(obj);obj.hide_render=True
        objects[patch['id']]=(obj,mat,nodes)
    body=bpy.data.objects['A2_body'];body.data.materials[0]=body.data.materials[0].copy()
    body_mat=body.data.materials[0]
    def apply(seconds):
        apply_effect(seconds) # Unchanged smoke, scan, lighting and global clock.
        smoke_before=scene['a2_billow_smoke_json']
        state=evaluate(field,ring,config,recipe,seconds,patches)
        for obj in scene.objects:
            if obj.name=='A2_flame' or obj.name.startswith('A2_tongue-'):obj.hide_render=True
        payload=state['connector'];body.data.clear_geometry()
        body.data.from_pydata(payload['vertices'],[],payload['faces']);body.data.update()
        body.hide_render=config['visual']['mode'] not in ('flame','combined')
        from experiments.conflagration_material import update_material
        update_material(body_mat,{'density':body_mat.node_tree.nodes['DensityEnvelope'].outputs[0],
            'emission':body_mat.node_tree.nodes['EmissionEnvelope'].outputs[0]},config,'body',seconds)
        body_mat.node_tree.nodes['DensityEnvelope'].outputs[0].default_value=p['connector_density']
        body_mat.node_tree.nodes['EmissionEnvelope'].outputs[0].default_value=p['connector_emission']
        for obj,mat,nodes in objects.values():obj.hide_render=True
        for group in state['tongues']:
            obj,mat,nodes=objects[group['id']];mesh=group['mesh']
            obj.data.clear_geometry();obj.data.from_pydata(mesh['vertices'],[],mesh['faces']);obj.data.update()
            obj.hide_render=config['visual']['mode'] not in ('flame','combined')
            nodes['density'].default_value=flame['density']
            nodes['emission'].default_value=flame['emission']*group['intensity']*(1+flame['flicker_amplitude']*math.sin(seconds*flame['flicker_hz']*2*math.pi))
            phase=0 if group['id']==10000 else group['id']*.713
            mat.node_tree.nodes['EffectFlow'].inputs[1].default_value=(phase*.17,phase*.11,-seconds*flame['flow_speed'])
            mat.node_tree.nodes['EffectNoise'].inputs['W'].default_value=style['art']['seed']+seconds*flame['morph_speed']
        if scene['a2_billow_smoke_json']!=smoke_before:raise ValueError('Fire revision altered smoke')
        scene['a2_v11_fire_json']=json.dumps({'seconds':seconds,'tongue_groups':len(state['tongues']),
            'connector_height_m':p['connector_height_m'],'old_high_body_removed':True,'visual_approved':False})
    # A guarded worker supplies this returned apply to blender_shortfilm.attach,
    # which replaces this uniquely owned callback, preserving the 12fps clock.
    def frame_change(current,*args):apply((current.frame_current-1+current.frame_subframe)/current.render.fps)
    handlers=bpy.app.handlers.frame_change_pre
    matches=[i for i,h in enumerate(handlers) if h.__module__=='experiments.blender_visual' and h.__name__=='frame_change'
             and any(cell.cell_contents is apply_effect for cell in h.__closure__ or ())]
    if len(matches)!=1:raise ValueError('Exactly one frozen effect callback required')
    # Match the camera adapter ownership protocol without changing its source.
    frame_change.__module__='experiments.blender_visual'
    handlers[matches[0]]=frame_change
    apply(0)
    return apply
