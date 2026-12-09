"""Keep V09 billows and add one exact-room upper smoke continuity layer."""
import json
from array import array
from experiments.blender_upper_smoke import attach as attach_upper
from experiments.ceiling_coverage import controls,arrival_map,report
from experiments.smoke_volume_field import carrier_mesh


def material(bpy,config,image):
    p=controls(config);s=config['billowing_smoke']
    mat=bpy.data.materials.new('A2_CeilingContinuity');mat.use_nodes=True
    mat.volume_intersection_method='ACCURATE';nodes=mat.node_tree.nodes;nodes.clear();links=mat.node_tree.links
    def node(code,name):
        n=nodes.new(code);n.name=name;return n
    def calc(op,a,b,name,clamp=False):
        n=node('ShaderNodeMath',name);n.operation=op;n.use_clamp=clamp
        for i,v in enumerate((a,b)):
            if isinstance(v,(int,float)):n.inputs[i].default_value=v
            else:links.new(v,n.inputs[i])
        return n.outputs[0]
    coords=node('ShaderNodeTexCoord','CeilingCoordinates');xyz=node('ShaderNodeSeparateXYZ','CeilingXYZ')
    links.new(coords.outputs['Generated'],xyz.inputs[0])
    uv=node('ShaderNodeCombineXYZ','CeilingUV');links.new(xyz.outputs['X'],uv.inputs['X']);links.new(xyz.outputs['Y'],uv.inputs['Y'])
    texture=node('ShaderNodeTexImage','CeilingArrival');texture.image=image;texture.interpolation='Linear';texture.extension='EXTEND'
    links.new(uv.outputs[0],texture.inputs['Vector'])
    channels=node('ShaderNodeSeparateRGB','ArrivalData');links.new(texture.outputs['Color'],channels.inputs[0])
    distance=calc('MULTIPLY',channels.outputs['R'],1,'ArrivalClamp',True)
    arrival=calc('ADD',calc('MULTIPLY',distance,p['complete_s']-p['start_s']-p['fade_s'],'PathTiming'),p['start_s'],'RoofArrival')
    time=node('ShaderNodeValue','CeilingTime')
    active=calc('DIVIDE',calc('SUBTRACT',time.outputs[0],arrival,'RoofAge'),p['fade_s'],'RoofActivation',True)
    # Smoothstep matches the offline arrival samples.
    active=calc('MULTIPLY',calc('MULTIPLY',active,active,'AgeSquared'),calc('SUBTRACT',3,calc('MULTIPLY',2,active,'AgeDouble'),'AgeEase'),'AgeSmooth')
    bottom=calc('DIVIDE',xyz.outputs['Z'],p['edge_fade_fraction'],'BottomFade',True)
    top=calc('DIVIDE',calc('SUBTRACT',1,xyz.outputs['Z'],'TopDistance'),p['edge_fade_fraction'],'TopFade',True)
    world=node('ShaderNodeNewGeometry','CeilingWorld');flow=node('ShaderNodeVectorMath','CeilingFlow');flow.operation='ADD'
    links.new(world.outputs['Position'],flow.inputs[0])
    noise=node('ShaderNodeTexNoise','CeilingNoise');noise.noise_dimensions='4D'
    noise.inputs['Scale'].default_value=s['noise_scale'];noise.inputs['Detail'].default_value=3
    links.new(flow.outputs[0],noise.inputs['Vector'])
    cloud=calc('ADD',p['noise_floor'],calc('MULTIPLY',noise.outputs['Fac'],1-p['noise_floor'],'CloudVariation'),'CloudBody')
    density=calc('MULTIPLY',calc('MULTIPLY',bottom,top,'VerticalProfile'),calc('MULTIPLY',active,cloud,'SpreadCloud'),'CeilingDensity')
    scatter=node('ShaderNodeVolumeScatter','CeilingScatter');scatter.inputs['Color'].default_value=s['color'];scatter.inputs['Anisotropy'].default_value=.15
    links.new(calc('MULTIPLY',density,s['scatter_density']*p['density_gain'],'CeilingScatterDensity'),scatter.inputs['Density'])
    absorb=node('ShaderNodeVolumeAbsorption','CeilingAbsorption');absorb.inputs['Color'].default_value=(.5,.5,.5,1)
    links.new(calc('MULTIPLY',density,s['absorption_density']*p['density_gain'],'CeilingAbsorptionDensity'),absorb.inputs['Density'])
    combined=node('ShaderNodeAddShader','CeilingOptics');links.new(scatter.outputs[0],combined.inputs[0]);links.new(absorb.outputs[0],combined.inputs[1])
    out=node('ShaderNodeOutputMaterial','CeilingOutput');links.new(combined.outputs[0],out.inputs['Volume'])
    return mat


def attach(bpy,collection,scene,field,ring,config):
    p=controls(config);base_apply=attach_upper(bpy,collection,scene,field,ring,config)
    data=arrival_map(field,ring,config);nx,ny=data['dimensions']
    image=bpy.data.images.new('A2_CeilingArrivalData',width=nx,height=ny,alpha=True,float_buffer=True)
    image.colorspace_settings.name='Non-Color'
    pixels=array('f')
    for value in data['values']:pixels.extend((value,value,value,1.))
    image.pixels.foreach_set(pixels);image.update()
    roof=config['visual']['roof_z_m']-.02;low=roof-p['depth_m']
    payload=carrier_mesh(ring,[[*data['bounds'][0],low],[*data['bounds'][1],roof]])
    mesh=bpy.data.meshes.new('A2_FullRoomCeilingSmoke');mesh.from_pydata(payload['vertices'],[],payload['faces']);mesh.update()
    mat=material(bpy,config,image);mesh.materials.append(mat)
    obj=bpy.data.objects.new('A2_FullRoomCeilingSmoke',mesh);collection.objects.link(obj);obj.hide_render=True
    def apply(seconds):
        base_apply(seconds)
        mat.node_tree.nodes['CeilingTime'].outputs[0].default_value=seconds
        mat.node_tree.nodes['CeilingFlow'].inputs[1].default_value=(-.12*seconds,.08*seconds,0)
        mat.node_tree.nodes['CeilingNoise'].inputs['W'].default_value=config['visual']['seed']+seconds*config['billowing_smoke']['noise_speed']
        obj.hide_render=seconds<=p['start_s'] or config['visual']['mode'] not in ('smoke','combined')
        audit=json.loads(scene['a2_billow_smoke_json']);audit['ceiling_coverage']=report(data,config,seconds)
        audit['ceiling_coverage'].update(material=mat.name,volume_output_connected=mat.node_tree.nodes['CeilingOutput'].inputs['Volume'].is_linked,hide_render=obj.hide_render)
        scene['a2_billow_smoke_json']=json.dumps(audit)
    return apply
