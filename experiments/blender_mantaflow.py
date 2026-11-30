"""Blender 4.2 adapter. Import is inert; no automatic baking or rendering."""
from __future__ import annotations

import json
from pathlib import Path
from experiments.mantaflow_plan import frame_at, source_state, validate


def checked_cache_path(bpy,directory,run):
    """Resolve Blender // relative to the open blend, then enforce exact binding.

    Do not silently replace an unexpected path or interpret // using pathlib's
    OS-root/UNC convention. Absolute paths and equivalent //cache are accepted.
    """
    actual=Path(bpy.path.abspath(directory)).resolve()
    expected=(Path(run)/'cache').resolve()
    if actual!=expected:raise ValueError('Cache path mismatch after Blender path resolution')
    return actual


def dormant_fluid(obj,name,kind):
    """Create RNA settings without evaluating an incomplete gas solver.

    CPU build leaves all fluid modifiers dormant in the saved file. The approved
    bake worker explicitly enables them together after loading the complete scene.
    """
    modifier=obj.modifiers.new(name,'FLUID')
    modifier.show_viewport=False;modifier.show_render=False
    modifier.fluid_type=kind
    settings=getattr(modifier,{'DOMAIN':'domain_settings','FLOW':'flow_settings','EFFECTOR':'effector_settings'}[kind])
    if settings is None:raise RuntimeError('Fluid RNA initialization failed before evaluation: '+kind)
    return modifier,settings


def activate_fluid_for_bake(objects):
    """Only the separately approved bake branch calls this, never CPU build."""
    modifiers=[m for obj in objects for m in obj.modifiers if m.type=='FLUID']
    if sorted(m.fluid_type for m in modifiers)!=['DOMAIN','EFFECTOR','FLOW']:
        raise RuntimeError('Unexpected prototype fluid modifier set')
    for modifier in modifiers:
        modifier.show_viewport=True;modifier.show_render=True


def assign(target, values):
    """Fail on missing RNA, invalid enums or Blender silently clamping settings."""
    for key, value in values.items():
        if not hasattr(target, key): raise RuntimeError('Blender 4.2 RNA missing: ' + key)
        setattr(target, key, value)
        actual = getattr(target, key)
        if isinstance(value, float):
            equal = abs(actual - value) <= 1e-5 * max(1, abs(value))
        elif isinstance(value, (list, tuple)): equal = all(abs(a-b) < 1e-5 for a,b in zip(actual, value))
        else: equal = actual == value
        if not equal: raise RuntimeError('Blender rejected/clamped setting: ' + key)


def field_material(bpy, config):
    p = config['material']; material = bpy.data.materials.new('MF_FieldMaterial'); material.use_nodes = True
    nodes = material.node_tree.nodes; nodes.clear(); links = material.node_tree.links
    info = nodes.new('ShaderNodeVolumeInfo')
    volume = nodes.new('ShaderNodeVolumePrincipled')
    for key in ('Density Attribute', 'Color Attribute', 'Temperature Attribute'):
        if key not in volume.inputs: raise RuntimeError('Missing Principled Volume socket: ' + key)
        volume.inputs[key].default_value = ''
    volume.inputs['Blackbody Intensity'].default_value = 0
    volume.inputs['Color'].default_value = p['smoke_color']
    density = nodes.new('ShaderNodeMath'); density.operation = 'MULTIPLY'
    density.inputs[1].default_value = p['density_multiplier']
    links.new(info.outputs['Density'], density.inputs[0]); links.new(density.outputs[0], volume.inputs['Density'])
    temperature = nodes.new('ShaderNodeMapRange'); temperature.clamp = True
    temperature.inputs['From Min'].default_value = 0; temperature.inputs['From Max'].default_value = 1
    temperature.inputs['To Min'].default_value = p['temperature_min_k']
    temperature.inputs['To Max'].default_value = p['temperature_max_k']
    links.new(info.outputs['Temperature'], temperature.inputs['Value'])
    blackbody = nodes.new('ShaderNodeBlackbody'); links.new(temperature.outputs['Result'], blackbody.inputs['Temperature'])
    links.new(blackbody.outputs[0], volume.inputs['Emission Color'])
    emission = nodes.new('ShaderNodeMath'); emission.operation = 'MULTIPLY'
    emission.inputs[1].default_value = p['fire_emission']
    links.new(info.outputs['Flame'], emission.inputs[0]); links.new(emission.outputs[0], volume.inputs['Emission Strength'])
    output = nodes.new('ShaderNodeOutputMaterial'); links.new(volume.outputs['Volume'], output.inputs['Volume'])
    return material


def construct(bpy, config, cache_directory):
    validate(config)
    if bpy.app.version[:2] != (4, 2): raise RuntimeError('Only Blender 4.2 has been targeted')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene; sim=config['simulation']; d=config['domain']; s=config['source']
    scene.render.fps=sim['fps']; scene.frame_start=1; scene.frame_end=frame_at(sim['duration_s'],sim['fps'])
    scene.render.engine=config['render']['engine']; scene.render.resolution_percentage=100
    scene.render.resolution_x,scene.render.resolution_y=config['render']['resolution']
    assign(scene.eevee, {'taa_render_samples': config['render']['samples']})
    scene.view_settings.view_transform='AgX'; scene.view_settings.exposure=config['camera']['exposure']
    scene.render.image_settings.file_format='PNG'; scene.render.threads_mode='FIXED'; scene.render.threads=sim['threads']
    def cube(name, center, size):
        bpy.ops.mesh.primitive_cube_add(size=1, location=center); obj=bpy.context.object; obj.name=name
        obj.dimensions=size; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        return obj
    size=d['size_m']; domain=cube('MF_Domain',(0,0,size[2]/2),size)
    mod,ds=dormant_fluid(domain,'Mantaflow','DOMAIN')
    settings={'domain_type':'GAS','resolution_max':d['resolution'],'cache_type':'MODULAR',
              'cache_data_format':'OPENVDB','cache_directory':str(Path(cache_directory).resolve()),
              'cache_frame_start':1,'cache_frame_end':scene.frame_end,'cache_frame_offset':0,
              'use_noise':False,'use_adaptive_domain':False,'use_dissolve_smoke':False,
              'vorticity':d['vorticity'],'burning_rate':d['burning_rate'],'flame_smoke':d['flame_smoke'],
              'alpha':d['buoyancy_density'],'beta':d['buoyancy_heat'],
              'timesteps_min':d['timesteps_min'],'timesteps_max':d['timesteps_max'],'time_scale':1.0}
    settings.update({'use_collision_border_'+side:side not in d['open_sides'] for side in ('front','back','left','right','top','bottom')})
    assign(ds, settings); domain.data.materials.append(field_material(bpy,config))
    roof=cube('MF_RoofCollision',(0,0,d['roof_z_m']+d['roof_thickness_m']/2),(size[0],size[1],d['roof_thickness_m']))
    modifier,effector=dormant_fluid(roof,'RoofEffector','EFFECTOR')
    assign(effector,{'effector_type':'COLLISION','use_effector':True,'surface_distance':0.0})
    # The roof remains in physics. Only after baking is its display hidden.
    floor=cube('MF_Floor',(0,0,-.05),(size[0],size[1],.1))
    source=cube('MF_LocalSource',(*s['center_xy_m'],s['bottom_z_m']+s['thickness_m']/2),(*s['size_xy_m'],s['thickness_m']))
    modifier,fs=dormant_fluid(source,'FireSmokeInflow','FLOW')
    assign(fs,{'flow_type':'BOTH','flow_behavior':'INFLOW','flow_source':'MESH','use_absolute':True,
               'surface_distance':s['surface_distance_voxels'],'volume_density':1.0,
               'temperature':s['temperature_difference'],'use_initial_velocity':True,
               'velocity_coord':(0.,0.,s['upward_velocity_m_s']),'smoke_color':tuple(config['material']['smoke_color'][:3])})
    for seconds in (0,s['smoke_start_s'],s['fire_start_s'],sim['duration_s']):
        state=source_state(config,seconds)
        for key,value in state.items():
            setattr(fs,key,value); fs.keyframe_insert(data_path=key,frame=frame_at(seconds,sim['fps']))
    if source.animation_data and source.animation_data.action:
        for curve in source.animation_data.action.fcurves:
            for key in curve.keyframe_points:key.interpolation='CONSTANT'
    # Hide only visible surface, keeping the emitter in the evaluated dependency graph.
    transparent=bpy.data.materials.new('MF_EmitterInvisible');transparent.use_nodes=True
    transparent.node_tree.nodes.clear();n=transparent.node_tree.nodes.new('ShaderNodeBsdfTransparent')
    output=transparent.node_tree.nodes.new('ShaderNodeOutputMaterial')
    transparent.node_tree.links.new(n.outputs[0],output.inputs['Surface']);source.data.materials.append(transparent)
    camera_data=bpy.data.cameras.new('MF_Camera'); camera=bpy.data.objects.new('MF_Camera',camera_data)
    scene.collection.objects.link(camera); camera.location=config['camera']['position']; camera_data.lens=config['camera']['lens_mm']
    from mathutils import Vector
    camera.rotation_euler=(Vector(config['camera']['target'])-camera.location).to_track_quat('-Z','Y').to_euler();scene.camera=camera
    world=bpy.data.worlds.new('MF_World');world.use_nodes=True;scene.world=world
    world.node_tree.nodes['Background'].inputs['Strength'].default_value=config['lighting']['world_strength']
    for name,location,energy in [('MF_Key',(2,-3,4),config['lighting']['key_energy']),('MF_Rim',(-2,2,3),config['lighting']['rim_energy'])]:
        data=bpy.data.lights.new(name,'AREA');data.energy=energy;data.shape='DISK';data.size=3
        obj=bpy.data.objects.new(name,data);scene.collection.objects.link(obj);obj.location=location
        obj.rotation_euler=(Vector((0,0,1.2))-obj.location).to_track_quat('-Z','Y').to_euler()
    scene.frame_set(1)
    return scene,domain,{'blender_version':bpy.app.version_string,'domain_settings':settings,
                        'roof_engineering_assumption':True,'source_settings':s,'material_fields':['density','flame','temperature'],
                        'build_only':True,'fluid_evaluation_enabled':False,'simulation_completed':False,'render_completed':False}


def install_dynamic_source(bpy, objects, field, ring, config):
    """Stage-two candidate; not installed by stage-one construct().

    Exactly two continuous thin inflows (smoke lead / fire), not per-cell objects.
    Callback is re-registered by the future bake worker after reload; .blend alone
    does not persist Python handlers. Cache effect remains unverified.
    """
    from experiments.mantaflow_plan import dynamic_emitter
    if set(objects)!= {'smoke','fire'}:raise ValueError('Two explicitly typed inflows required')
    def update(scene,*_):
        seconds=(scene.frame_current-1)/scene.render.fps
        for kind,obj in objects.items():
            payload=dynamic_emitter(field,ring,seconds,config['bottom_z_m'],config['thickness_m'],config[kind+'_delay_s'])
            mesh=obj.data;mesh.clear_geometry();mesh.from_pydata(payload['vertices'],[],payload['faces']);mesh.update();obj.update_tag(refresh={'DATA'})
            fs=next(m.flow_settings for m in obj.modifiers if m.type=='FLUID' and m.fluid_type=='FLOW')
            fs.use_inflow=bool(payload['faces'])
    bpy.app.handlers.frame_change_pre.append(update)
    return update
