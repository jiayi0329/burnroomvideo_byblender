"""CPU-only cache reader and in-memory diagnostic material recipes; no bake/render."""
from __future__ import annotations
from experiments.mantaflow_diagnostics import analyze_fields


def plain(value):
    if value is None or isinstance(value,(str,int,float,bool)):return value
    try:return [plain(v) for v in value]
    except TypeError:return str(type(value).__name__)


def node_audit(material):
    if not material or not material.use_nodes:return {'available':False}
    return {'available':True,'material':material.name,
            'nodes':[{'name':n.name,'type':n.bl_idname,'operation':getattr(n,'operation',None),
                      'clamp':getattr(n,'clamp',None),
                      'inputs':[{'name':s.name,'linked':s.is_linked,'value':plain(getattr(s,'default_value',None))} for s in n.inputs]}
                     for n in material.node_tree.nodes],
            'links':[{'from_node':l.from_node.name,'from_socket':l.from_socket.name,
                      'to_node':l.to_node.name,'to_socket':l.to_socket.name} for l in material.node_tree.links]}


def scene_audit(bpy,domain,roof):
    scene=bpy.context.scene;eevee=scene.eevee;camera=scene.camera
    quality={k:plain(getattr(eevee,k,None)) for k in ('taa_render_samples','volumetric_tile_size','volumetric_samples',
            'volumetric_shadow_samples','volumetric_start','volumetric_end','use_volumetric_shadows','volumetric_sample_distribution')}
    return {'engine':scene.render.engine,'resolution':[scene.render.resolution_x,scene.render.resolution_y,scene.render.resolution_percentage],
            'eevee':quality,'view':{k:plain(getattr(scene.view_settings,k,None)) for k in ('view_transform','look','exposure','gamma')},
            'camera':{'name':camera.name,'position':list(camera.matrix_world.translation),'matrix_world':[list(v) for v in camera.matrix_world],
                      'type':camera.data.type,'lens':camera.data.lens,'clip_start':camera.data.clip_start,'clip_end':camera.data.clip_end},
            'lights':[{'name':o.name,'type':o.data.type,'energy':o.data.energy,'color':list(o.data.color),
                       'matrix_world':[list(v) for v in o.matrix_world],'volume_factor':getattr(o.data,'volume_factor',None)}
                      for o in scene.objects if o.type=='LIGHT'],
            'world_nodes':node_audit(scene.world),'materials':[node_audit(s.material) for s in domain.material_slots],
            'roof':{'matrix_world':[list(v) for v in roof.matrix_world],'dimensions_m':list(roof.dimensions),'hide_render':roof.hide_render,
                    'effectors':[{'type':m.fluid_type,'show_viewport':m.show_viewport,'show_render':m.show_render,
                                 'use_effector':m.effector_settings.use_effector,'surface_distance':m.effector_settings.surface_distance}
                                for m in roof.modifiers if m.type=='FLUID' and m.fluid_type=='EFFECTOR']}}


def inspect_frame(bpy,domain,roof,seconds):
    from mathutils import Vector
    scene=bpy.context.scene;scene.frame_set(round(seconds*scene.render.fps)+1)
    evaluated=domain.evaluated_get(bpy.context.evaluated_depsgraph_get());ds=evaluated.modifiers['Mantaflow'].domain_settings
    if ds.use_adaptive_domain or ds.use_noise:raise ValueError('Only fixed unamplified cache indexing is supported')
    matrix=domain.matrix_world
    if any(abs(matrix[i][j])>1e-6 for i in range(3) for j in range(3) if i!=j):raise ValueError('Rotated domain needs explicit coordinate mapping')
    corners=[matrix@Vector(v) for v in domain.bound_box]
    bounds=[[min(v[k] for v in corners) for k in range(3)],[max(v[k] for v in corners) for k in range(3)]]
    roof_points=[roof.matrix_world@Vector(v) for v in roof.bound_box]
    roof_z=min(p.z for p in roof_points);roof_thickness=max(p.z for p in roof_points)-roof_z
    fields={};limitations={}
    for name in ('flame_grid','density_grid','temperature_grid','heat_grid','velocity_grid'):
        try:fields[name]=list(getattr(ds,name))
        except (AttributeError,RuntimeError) as exc:fields[name]=None;limitations[name]=type(exc).__name__
    if not fields['flame_grid'] or not fields['density_grid']:raise RuntimeError('Baked flame/density fields unavailable; do not simulate as fallback')
    for name in ('temperature_grid','heat_grid'):
        if fields[name] is not None and len(fields[name])!=len(fields['density_grid']):
            fields[name]=None;limitations[name]='array_length_mismatch_or_empty'
    report=analyze_fields(tuple(ds.domain_resolution),bounds,roof_z,roof_thickness,fields['flame_grid'],fields['density_grid'],
                          fields['temperature_grid'],fields['heat_grid'],fields['velocity_grid'],ds.flame_ignition,ds.flame_max_temp)
    # Volume API exposes stored grid metadata, not dense scalar values. Compare
    # stored names with RNA's synthesized temperature instead of inventing a VDB field.
    from pathlib import Path
    vdb=Path(bpy.path.abspath(ds.cache_directory))/'data'/('fluid_data_'+str(scene.frame_current).zfill(4)+'.vdb')
    volume=None
    try:
        volume=bpy.data.volumes.new('MF_ReadonlyGridMetadata');volume.filepath=str(vdb)
        if not volume.grids.load():raise RuntimeError('Volume metadata load unsuccessful')
        report['stored_vdb_grids']=[{'name':g.name,'data_type':g.data_type,'channels':g.channels} for g in volume.grids]
    except (AttributeError,RuntimeError) as exc:
        report['stored_vdb_grids']=None;report['vdb_metadata_limitation']=type(exc).__name__
    finally:
        if volume is not None:bpy.data.volumes.remove(volume)
    report.update(seconds=seconds,frame=scene.frame_current,field_limitations=limitations,
                  domain_temperature_controls={'flame_ignition':ds.flame_ignition,'flame_max_temp':ds.flame_max_temp})
    return report


def diagnostic_material(bpy,mode):
    """Build A/B/C in memory only; caller must separately authorize any rendering."""
    if mode not in ('A','B','C'):raise ValueError('Combined is not prepared or authorized')
    m=bpy.data.materials.new('MF_Diagnostic_'+mode);m.use_nodes=True;nodes=m.node_tree.nodes;nodes.clear();links=m.node_tree.links
    info=nodes.new('ShaderNodeVolumeInfo');volume=nodes.new('ShaderNodeVolumePrincipled');out=nodes.new('ShaderNodeOutputMaterial')
    for key in ('Density Attribute','Color Attribute','Temperature Attribute'):volume.inputs[key].default_value=''
    volume.inputs['Blackbody Intensity'].default_value=0;volume.inputs['Density'].default_value=0
    volume.inputs['Emission Strength'].default_value=0;volume.inputs['Color'].default_value=(.12,.12,.12,1)
    factor=nodes.new('ShaderNodeMath');factor.operation='MULTIPLY'
    if mode=='B':
        factor.inputs[1].default_value=1.5;links.new(info.outputs['Density'],factor.inputs[0]);links.new(factor.outputs[0],volume.inputs['Density'])
    else:
        factor.inputs[1].default_value=8;links.new(info.outputs['Flame'],factor.inputs[0]);links.new(factor.outputs[0],volume.inputs['Emission Strength'])
        if mode=='A':volume.inputs['Emission Color'].default_value=(1,.18,.015,1)
        else:
            kelvin=nodes.new('ShaderNodeMapRange');kelvin.clamp=True
            kelvin.inputs['From Min'].default_value=0;kelvin.inputs['From Max'].default_value=1
            kelvin.inputs['To Min'].default_value=1000;kelvin.inputs['To Max'].default_value=2400
            blackbody=nodes.new('ShaderNodeBlackbody');links.new(info.outputs['Flame'],kelvin.inputs['Value'])
            links.new(kelvin.outputs['Result'],blackbody.inputs['Temperature']);links.new(blackbody.outputs[0],volume.inputs['Emission Color'])
    links.new(volume.outputs['Volume'],out.inputs['Volume'])
    return m
