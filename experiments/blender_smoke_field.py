"""V10 single smoke volume, with a CPU density atlas and explicit z blending.

The texture is an in-memory float data image, not an imported smoke picture.
No external cache, surface billboard, simulated VDB or render entry point.
"""
import json
from experiments.smoke_billows import sources
from experiments.smoke_volume_field import controls,density_grid,summary,atlas_pixels,carrier_mesh


def material(bpy,config,grid,image):
    p=controls(config);smoke=config['billowing_smoke'];nx,ny,nz=grid['dimensions']
    mat=bpy.data.materials.new('A2_MergedSmoke');mat.use_nodes=True
    mat.volume_intersection_method='ACCURATE'
    nodes=mat.node_tree.nodes;nodes.clear();links=mat.node_tree.links
    def node(code,name):
        n=nodes.new(code);n.name=name;return n
    def calc(op,a,b,name):
        n=node('ShaderNodeMath',name);n.operation=op
        for i,value in enumerate((a,b)):
            if isinstance(value,(float,int)):n.inputs[i].default_value=value
            else:links.new(value,n.inputs[i])
        return n.outputs[0]
    tex=node('ShaderNodeTexCoord','FieldCoordinates');xyz=node('ShaderNodeSeparateXYZ','FieldXYZ')
    links.new(tex.outputs['Generated'],xyz.inputs[0])
    clamp=lambda value,lo,hi,name:calc('MINIMUM',calc('MAXIMUM',value,lo,name+'Min'),hi,name+'Max')
    x=clamp(xyz.outputs['X'],.5/nx,1-.5/nx,'ClampX')
    y=clamp(xyz.outputs['Y'],.5/ny,1-.5/ny,'ClampY')
    z=clamp(calc('SUBTRACT',calc('MULTIPLY',xyz.outputs['Z'],nz,'ZScale'),.5,'ZCenter'),0,nz-1,'ClampZ')
    z0=calc('FLOOR',z,0,'SliceFloor');fraction=calc('SUBTRACT',z,z0,'SliceFraction')
    z1=calc('MINIMUM',calc('ADD',z0,1,'NextSlice'),nz-1,'LastSlice')
    def sample(index,label):
        uv=node('ShaderNodeCombineXYZ',label+'UV');links.new(x,uv.inputs['X'])
        v=calc('DIVIDE',calc('ADD',index,y,label+'Row'),nz,label+'V')
        links.new(v,uv.inputs['Y'])
        texture=node('ShaderNodeTexImage',label);texture.image=image
        texture.interpolation='Linear';texture.extension='EXTEND';texture.projection='FLAT'
        links.new(uv.outputs[0],texture.inputs['Vector'])
        rgb=node('ShaderNodeSeparateRGB',label+'Density');links.new(texture.outputs['Color'],rgb.inputs[0])
        return rgb.outputs['R']
    lower=sample(z0,'DensityLower');upper=sample(z1,'DensityUpper')
    density=calc('ADD',calc('MULTIPLY',lower,calc('SUBTRACT',1,fraction,'LowerWeight'),'LowerDensity'),
                 calc('MULTIPLY',upper,fraction,'UpperDensity'),'InterpolatedDensity')
    world=node('ShaderNodeNewGeometry','SharedSmokeWorld')
    flow=node('ShaderNodeVectorMath','MergedFlow');flow.operation='ADD';links.new(world.outputs['Position'],flow.inputs[0])
    noise=node('ShaderNodeTexNoise','MergedNoise');noise.noise_dimensions='4D'
    noise.inputs['Scale'].default_value=smoke['noise_scale'];noise.inputs['Detail'].default_value=3
    links.new(flow.outputs[0],noise.inputs['Vector'])
    # Continuous detail modulation, no per-packet radial mask/threshold holes.
    detail=calc('ADD',1,calc('MULTIPLY',calc('SUBTRACT',noise.outputs['Fac'],.5,'NoiseCenter'),p['noise_strength'],'NoiseAmplitude'),'ContinuousDetail')
    density=calc('MULTIPLY',density,detail,'MergedDensity')
    scatter=node('ShaderNodeVolumeScatter','MergedScatter');scatter.inputs['Color'].default_value=smoke['color']
    scatter.inputs['Anisotropy'].default_value=.15
    links.new(calc('MULTIPLY',density,smoke['scatter_density'],'ScatterDensity'),scatter.inputs['Density'])
    absorption=node('ShaderNodeVolumeAbsorption','MergedAbsorption');absorption.inputs['Color'].default_value=(.5,.5,.5,1)
    links.new(calc('MULTIPLY',density,smoke['absorption_density'],'AbsorptionDensity'),absorption.inputs['Density'])
    combined=node('ShaderNodeAddShader','MergedOptics');links.new(scatter.outputs[0],combined.inputs[0]);links.new(absorption.outputs[0],combined.inputs[1])
    out=node('ShaderNodeOutputMaterial','MergedOutput');links.new(combined.outputs[0],out.inputs['Volume'])
    return mat


def attach(bpy,collection,scene,field,ring,config):
    controls(config);emitters=sources(field,ring,config)
    initial=density_grid(field,ring,config,0);nx,ny,nz=initial['dimensions']
    image=bpy.data.images.new('A2_MergedSmokeDensity',width=nx,height=ny*nz,alpha=True,float_buffer=True)
    image.colorspace_settings.name='Non-Color';image.use_fake_user=True
    image.pixels.foreach_set(atlas_pixels(initial));image.update()
    mat=material(bpy,config,initial,image)
    payload=carrier_mesh(ring,initial['bounds'])
    mesh=bpy.data.meshes.new('A2_MergedSmokeCarrier');mesh.from_pydata(payload['vertices'],[],payload['faces']);mesh.update();mesh.materials.append(mat)
    obj=bpy.data.objects.new('A2_MergedSmoke',mesh);collection.objects.link(obj);obj.hide_render=True
    def apply(seconds):
        grid=density_grid(field,ring,config,seconds)
        image.pixels.foreach_set(atlas_pixels(grid));image.update()
        obj.hide_render=not any(grid['values'])
        smoke=config['billowing_smoke'];nodes=mat.node_tree.nodes
        nodes['MergedFlow'].inputs[1].default_value=(0,0,-seconds*smoke['rise_m_s'])
        nodes['MergedNoise'].inputs['W'].default_value=config['visual']['seed']+seconds*smoke['noise_speed']
        audit=summary(grid)
        audit.update({'source_count':len(emitters),'old_bulk_smoke_hidden':True,'fluid_simulation':False,
                      'smoke_objects':1,'density_image':image.name,'image_dimensions':list(image.size),
                      'material':mat.name,'atlas_filter':'xy_linear_z_explicit_linear',
                      'volume_output_connected':nodes['MergedOutput'].inputs['Volume'].is_linked})
        scene['a2_billow_smoke_json']=json.dumps(audit)
    return apply
