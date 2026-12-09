"""Add one boundary-band volume joined to the existing V09 ceiling smoke."""
import json
from experiments.blender_covered_smoke import attach as attach_ceiling
from experiments.edge_smoke import controls,build_map,bounds,growth,summary
from experiments.smoke_volume_field import carrier_mesh


def material(bpy,config,image):
    p=controls(config);s=config['billowing_smoke'];c=config['ceiling_coverage']
    base_low=config['visual']['roof_z_m']-.02-c['depth_m'];_,top=bounds(config)
    maximum=max(p['front_drop_m'],p['end_drop_m'])
    mat=bpy.data.materials.new('A2_EdgeSmoke');mat.use_nodes=True;mat.volume_intersection_method='ACCURATE'
    nodes=mat.node_tree.nodes;nodes.clear();links=mat.node_tree.links
    def node(code,name):
        n=nodes.new(code);n.name=name;return n
    def calc(op,a,b,name,clamp=False):
        n=node('ShaderNodeMath',name);n.operation=op;n.use_clamp=clamp
        for i,v in enumerate((a,b)):
            if isinstance(v,(int,float)):n.inputs[i].default_value=v
            else:links.new(v,n.inputs[i])
        return n.outputs[0]
    coords=node('ShaderNodeTexCoord','EdgeCoordinates');xyz=node('ShaderNodeSeparateXYZ','EdgeXYZ')
    links.new(coords.outputs['Generated'],xyz.inputs[0])
    uv=node('ShaderNodeCombineXYZ','EdgeUV');links.new(xyz.outputs['X'],uv.inputs['X']);links.new(xyz.outputs['Y'],uv.inputs['Y'])
    texture=node('ShaderNodeTexImage','EdgeArrivalDropBand');texture.image=image;texture.interpolation='Linear';texture.extension='EXTEND'
    links.new(uv.outputs[0],texture.inputs['Vector'])
    rgb=node('ShaderNodeSeparateRGB','EdgeMapChannels');links.new(texture.outputs['Color'],rgb.inputs[0])
    arrival=calc('ADD',calc('MULTIPLY',rgb.outputs['R'],c['complete_s']-c['start_s']-c['fade_s'],'PathTiming'),c['start_s'],'RoofArrival')
    time=node('ShaderNodeValue','EdgeTime');amount=node('ShaderNodeValue','EdgeGrowth')
    active=calc('DIVIDE',calc('SUBTRACT',time.outputs[0],arrival,'Age'),c['fade_s'],'Activation',True)
    active=calc('MULTIPLY',calc('MULTIPLY',active,active,'AgeSquared'),calc('SUBTRACT',3,calc('MULTIPLY',2,active,'AgeDouble'),'Ease'),'SmoothActivation')
    drop=calc('MULTIPLY',calc('MULTIPLY',rgb.outputs['G'],maximum,'DropHeight'),calc('MULTIPLY',amount.outputs[0],active,'Settling'),'ActiveDrop')
    floor=calc('SUBTRACT',base_low,drop,'LocalFloor')
    world=node('ShaderNodeNewGeometry','EdgeWorld');world_xyz=node('ShaderNodeSeparateXYZ','WorldXYZ')
    links.new(world.outputs['Position'],world_xyz.inputs[0])
    bottom=calc('DIVIDE',calc('SUBTRACT',world_xyz.outputs['Z'],floor,'FloorDistance'),p['feather_m'],'BottomFade',True)
    upper=calc('DIVIDE',calc('SUBTRACT',top,world_xyz.outputs['Z'],'TopDistance'),p['feather_m'],'TopFade',True)
    flow=node('ShaderNodeVectorMath','EdgeFlow');flow.operation='ADD';links.new(world.outputs['Position'],flow.inputs[0])
    noise=node('ShaderNodeTexNoise','EdgeNoise');noise.noise_dimensions='4D';noise.inputs['Scale'].default_value=s['noise_scale'];noise.inputs['Detail'].default_value=3
    links.new(flow.outputs[0],noise.inputs['Vector'])
    cloud=calc('ADD',c['noise_floor'],calc('MULTIPLY',noise.outputs['Fac'],1-c['noise_floor'],'Variation'),'Cloud')
    mask=calc('MULTIPLY',calc('MULTIPLY',bottom,upper,'Vertical'),calc('MULTIPLY',rgb.outputs['B'],calc('MULTIPLY',active,amount.outputs[0],'EdgeEnable'),'Band'),'Envelope')
    mask=calc('MULTIPLY',mask,cloud,'Density')
    scatter=node('ShaderNodeVolumeScatter','EdgeScatter');scatter.inputs['Color'].default_value=s['color'];scatter.inputs['Anisotropy'].default_value=.15
    links.new(calc('MULTIPLY',mask,s['scatter_density']*c['density_gain'],'ScatterDensity'),scatter.inputs['Density'])
    absorb=node('ShaderNodeVolumeAbsorption','EdgeAbsorption');absorb.inputs['Color'].default_value=(.5,.5,.5,1)
    links.new(calc('MULTIPLY',mask,s['absorption_density']*c['density_gain'],'AbsorptionDensity'),absorb.inputs['Density'])
    combined=node('ShaderNodeAddShader','EdgeOptics');links.new(scatter.outputs[0],combined.inputs[0]);links.new(absorb.outputs[0],combined.inputs[1])
    out=node('ShaderNodeOutputMaterial','EdgeOutput');links.new(combined.outputs[0],out.inputs['Volume'])
    return mat


def attach(bpy,collection,scene,field,ring,config):
    p=controls(config);base_apply=attach_ceiling(bpy,collection,scene,field,ring,config)
    data=build_map(field,ring,config);nx,ny=data['dimensions']
    image=bpy.data.images.new('A2_EdgeSmokeData',width=nx,height=ny,alpha=True,float_buffer=True)
    image.colorspace_settings.name='Non-Color';image.pixels.foreach_set(data['rgba']);image.update()
    low,high=bounds(config);mesh_data=carrier_mesh(ring,[[*data['bounds'][0],low],[*data['bounds'][1],high]])
    mesh=bpy.data.meshes.new('A2_EdgeSmokeCarrier');mesh.from_pydata(mesh_data['vertices'],[],mesh_data['faces']);mesh.update()
    mat=material(bpy,config,image);mesh.materials.append(mat)
    obj=bpy.data.objects.new('A2_EdgeSmoke',mesh);collection.objects.link(obj);obj.hide_render=True
    def apply(seconds):
        base_apply(seconds);nodes=mat.node_tree.nodes
        nodes['EdgeTime'].outputs[0].default_value=seconds;nodes['EdgeGrowth'].outputs[0].default_value=growth(config,seconds)
        nodes['EdgeFlow'].inputs[1].default_value=(-.12*seconds,.08*seconds,0)
        nodes['EdgeNoise'].inputs['W'].default_value=config['visual']['seed']+seconds*config['billowing_smoke']['noise_speed']
        obj.hide_render=growth(config,seconds)<=0 or config['visual']['mode'] not in ('smoke','combined')
        audit=json.loads(scene['a2_billow_smoke_json']);audit['edge_smoke']=summary(data,config,seconds)
        audit['edge_smoke'].update(material=mat.name,hide_render=obj.hide_render,volume_output_connected=nodes['EdgeOutput'].inputs['Volume'].is_linked)
        scene['a2_billow_smoke_json']=json.dumps(audit)
    return apply
