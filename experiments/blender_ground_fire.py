"""V12 Blender adapter: retain accepted V11 tongues/smoke, add terrain bands.

No rendering CLI. Usable only through a separately signed/locked worker.
"""
import hashlib
import json
from pathlib import Path
from experiments.ground_fire import controls,domain,evaluate
from experiments.continuous_field import field_from_config
from render_engine.jobs.operation_logging import traced


def material(bpy,p):
    """Shared world-space flame field with ZERO positive density floor."""
    controls(p)
    mat=bpy.data.materials.new('A2_V12_FireBands');mat.use_nodes=True
    mat.volume_intersection_method='ACCURATE';nodes=mat.node_tree.nodes;nodes.clear();links=mat.node_tree.links
    def node(code,name):
        n=nodes.new(code);n.name=name;return n
    def calc(op,a,b,name):
        n=node('ShaderNodeMath',name);n.operation=op
        for i,v in enumerate((a,b)):
            if isinstance(v,(int,float)):n.inputs[i].default_value=v
            else:links.new(v,n.inputs[i])
        return n
    position=node('ShaderNodeNewGeometry','WorldPosition')
    flow=node('ShaderNodeVectorMath','BandFlow');flow.operation='ADD';links.new(position.outputs['Position'],flow.inputs[0])
    noise=node('ShaderNodeTexNoise','BandNoise');noise.noise_dimensions='4D'
    noise.inputs['Scale'].default_value=p['noise_scale'];noise.inputs['Detail'].default_value=3;noise.inputs['Roughness'].default_value=.65
    links.new(flow.outputs[0],noise.inputs['Vector'])
    threshold=calc('SUBTRACT',noise.outputs['Fac'],p['noise_threshold'],'ZeroDensityThreshold');threshold.use_clamp=True
    mask=calc('DIVIDE',threshold.outputs[0],1-p['noise_threshold'],'NoiseMask');mask.use_clamp=True
    coords=node('ShaderNodeTexCoord','CarrierCoordinates');xyz=node('ShaderNodeSeparateXYZ','CarrierHeight');links.new(coords.outputs['Generated'],xyz.inputs[0])
    top=calc('SUBTRACT',1,xyz.outputs['Z'],'TopClearance')
    fade=calc('MULTIPLY',top.outputs[0],3,'TopFade');fade.use_clamp=True
    field=calc('MULTIPLY',mask.outputs[0],fade.outputs[0],'FlameField')
    volume=node('ShaderNodeVolumePrincipled','BandVolume');volume.inputs['Blackbody Intensity'].default_value=0
    for key in ('Density Attribute','Color Attribute','Temperature Attribute'):
        if key in volume.inputs:volume.inputs[key].default_value=''
    density=calc('MULTIPLY',field.outputs[0],p['density'],'BandDensity');links.new(density.outputs[0],volume.inputs['Density'])
    sharp=calc('POWER',field.outputs[0],1.6,'BrightCore')
    emit=calc('MULTIPLY',sharp.outputs[0],p['emission'],'BandEmission');links.new(emit.outputs[0],volume.inputs['Emission Strength'])
    colors=node('ShaderNodeValToRGB','CoreColors');colors.color_ramp.elements[0].color=(1,.07,.003,1)
    colors.color_ramp.elements[1].color=(1,.95,.55,1);links.new(field.outputs[0],colors.inputs['Fac'])
    links.new(colors.outputs['Color'],volume.inputs['Emission Color'])
    output=node('ShaderNodeOutputMaterial','BandOutput');links.new(volume.outputs['Volume'],output.inputs['Volume'])
    mat['positive_density_floor']=0;mat['representation']='terrain_contour_ribbons_not_filled_room'
    return mat


@traced('room.ground_fire','construct_guarded_candidate')
def construct(snapshot,recipe_path,placement_path,ground_path,candidate_path):
    from experiments.blender_r3_front_fire import construct as frozen_construct
    for path in (ground_path,candidate_path):
        path=Path(path).resolve()
        if snapshot['guards'].get(str(path))!=hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError('V12 input must be protected by snapshot SHA')
    p=json.loads(Path(ground_path).read_text(encoding='utf-8'));controls(p)
    if p['scan_display_cut_z_m']!=snapshot['config']['display_cut_z_m']:
        raise ValueError('Support audit must use the actual display cut')
    candidate=json.loads(Path(candidate_path).read_text(encoding='utf-8'))
    if hashlib.sha256(Path(candidate_path).read_bytes()).hexdigest()!=snapshot['config']['candidate_sha256']:
        raise ValueError('Wrong scan support candidate')
    scene,apply_effect=frozen_construct(snapshot,recipe_path,placement_path)
    return scene,attach(scene,apply_effect,snapshot,candidate,p)


@traced('room.ground_fire','attach_carpet_and_bands')
def attach(scene,apply_effect,snapshot,candidate,p):
    import bpy
    c=snapshot['config'];field=field_from_config(c,snapshot['polygon'],snapshot['seed_xy']);support=domain(candidate,field,p)
    collection=bpy.data.collections.new('A2_V12_GroundFire');scene.collection.children.link(collection)
    mat=material(bpy,p);objects={}
    def make(name):
        mesh=bpy.data.meshes.new(name);mesh.materials.append(mat)
        obj=bpy.data.objects.new(name,mesh);collection.objects.link(obj);obj.hide_render=True;return obj
    carpet=make('A2_V12_Carpet')
    count=int((max(support['field'].arrival_s.values())-min(support['field'].arrival_s.values()))/p['band_interval_s'])+2
    for i in range(count):objects[i]=make('A2_V12_Band_'+str(i))
    def update(obj,mesh,visible):
        obj.data.clear_geometry();obj.data.from_pydata(mesh['vertices'],[],mesh['faces']);obj.data.update()
        obj.hide_render=not visible or not mesh['faces']
    def apply(seconds):
        apply_effect(seconds)
        smoke_before=scene['a2_billow_smoke_json'];state=evaluate(support,snapshot['polygon'],c,p,seconds)
        bpy.data.objects['A2_body'].hide_render=True # Replace V11's flat connector only.
        visible=c['visual']['mode'] in ('flame','combined')
        update(carpet,state['carpet'],visible)
        for obj in objects.values():obj.hide_render=True
        for band in state['ribbons']:update(objects[band['id']],band['mesh'],visible)
        mat.node_tree.nodes['BandFlow'].inputs[1].default_value=(.07*seconds,-.04*seconds,-p['noise_speed']*seconds)
        mat.node_tree.nodes['BandNoise'].inputs['W'].default_value=c['visual']['seed']+seconds*p['noise_speed']
        if smoke_before!=scene['a2_billow_smoke_json']:raise ValueError('V12 changed selected smoke')
        scene['a2_v12_ground_fire_json']=json.dumps({'seconds':seconds,'active_support_area_m2':state['active_support_area_m2'],
            'ribbon_meshes':sum(bool(b['mesh']['faces']) for b in state['ribbons']),
            'excluded_support_nodes':support['excluded_nodes'],'preserves_v11_tongues':True,
            'zero_positive_density_floor':True,'visual_approved':False})
    def frame_change(current,*args):apply((current.frame_current-1+current.frame_subframe)/current.render.fps)
    handlers=bpy.app.handlers.frame_change_pre
    matches=[]
    for i,handler in enumerate(handlers):
        if handler.__module__!='experiments.blender_visual' or handler.__name__!='frame_change':continue
        for cell in handler.__closure__ or ():
            try:
                if cell.cell_contents is apply_effect:matches.append(i);break
            except ValueError:pass
    if len(matches)!=1:raise ValueError('Exactly one owned fire callback required')
    frame_change.__module__='experiments.blender_visual';handlers[matches[0]]=frame_change
    apply(0)
    return apply
