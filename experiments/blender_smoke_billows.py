"""Opt-in V09 volume smoke; no render, lock, or asset-loading entry point."""
import json
import math
from experiments.smoke_billows import controls, sources, packets


def material(bpy, config):
    p = controls(config)
    mat = bpy.data.materials.new('A2_BillowSmoke');mat.use_nodes = True
    mat.volume_intersection_method = 'ACCURATE'
    nodes = mat.node_tree.nodes;nodes.clear();links = mat.node_tree.links
    def node(code, name):
        n = nodes.new(code);n.name = name;return n
    def calc(op, a, b, name):
        n = node('ShaderNodeMath', name);n.operation = op
        for i, value in enumerate((a, b)):
            if isinstance(value, (int, float)): n.inputs[i].default_value = value
            else: links.new(value, n.inputs[i])
        return n
    coord = node('ShaderNodeTexCoord', 'BillowCoordinates')
    centered = node('ShaderNodeVectorMath', 'CenteredCoordinates');centered.operation = 'MULTIPLY_ADD'
    links.new(coord.outputs['Generated'], centered.inputs[0])
    centered.inputs[1].default_value = (2, 2, 2);centered.inputs[2].default_value = (-1, -1, -1)
    radial = node('ShaderNodeVectorMath', 'RadialDistance');radial.operation = 'LENGTH'
    links.new(centered.outputs[0], radial.inputs[0])
    edge = calc('SUBTRACT', 1, radial.outputs['Value'], 'SoftBoundary')
    edge = calc('DIVIDE', edge.outputs[0], p['edge_softness'], 'BoundaryWidth');edge.use_clamp = True
    world = node('ShaderNodeNewGeometry', 'SharedWorldPosition')
    flow = node('ShaderNodeVectorMath', 'BillowFlow');flow.operation = 'ADD'
    links.new(world.outputs['Position'], flow.inputs[0])
    noise = node('ShaderNodeTexNoise', 'BillowNoise');noise.noise_dimensions = '4D'
    noise.inputs['Scale'].default_value = p['noise_scale'];noise.inputs['Detail'].default_value = 3
    noise.inputs['Roughness'].default_value = .65
    links.new(flow.outputs[0], noise.inputs['Vector'])
    # Zero density is permitted: unlike V08 there is no positive fog floor.
    shape = calc('SUBTRACT', noise.outputs['Fac'], .25, 'NoiseThreshold');shape.use_clamp = True
    shape = calc('MULTIPLY', shape.outputs[0], p['noise_contrast'], 'NoiseContrast');shape.use_clamp = True
    mask = calc('MULTIPLY', edge.outputs[0], shape.outputs[0], 'BillowDensityMask')
    obj = node('ShaderNodeObjectInfo', 'PacketLifetime')
    mask = calc('MULTIPLY', mask.outputs[0], obj.outputs['Alpha'], 'LifetimeMask')
    scatter = node('ShaderNodeVolumeScatter', 'BillowScatter')
    scatter.inputs['Color'].default_value = p['color'];scatter.inputs['Anisotropy'].default_value = .15
    links.new(calc('MULTIPLY', mask.outputs[0], p['scatter_density'], 'ScatterDensity').outputs[0], scatter.inputs['Density'])
    absorb = node('ShaderNodeVolumeAbsorption', 'BillowAbsorption');absorb.inputs['Color'].default_value = (.5, .5, .5, 1)
    links.new(calc('MULTIPLY', mask.outputs[0], p['absorption_density'], 'AbsorptionDensity').outputs[0], absorb.inputs['Density'])
    combined = node('ShaderNodeAddShader', 'SmokeOptics')
    links.new(scatter.outputs[0], combined.inputs[0]);links.new(absorb.outputs[0], combined.inputs[1])
    out = node('ShaderNodeOutputMaterial', 'SmokeOutput');links.new(combined.outputs[0], out.inputs['Volume'])
    return mat


def attach(bpy, collection, scene, field, ring, config):
    """Called only within the existing fingerprinted/locked worker's construct."""
    p = controls(config);emitters = sources(field, ring, config)
    mat = material(bpy, config)
    # One shared closed sphere mesh, not repeated rigid smoke columns. Shape,
    # radius, opacity, world noise and phase all evolve with packet age.
    vertices = [(0, 0, -1)]
    sides = 16;levels = 10
    for i in range(1, levels):
        latitude = -math.pi/2+math.pi*i/levels
        for j in range(sides):
            angle = 2*math.pi*j/sides
            vertices.append((math.cos(latitude)*math.cos(angle), math.cos(latitude)*math.sin(angle), math.sin(latitude)))
    top = len(vertices);vertices.append((0, 0, 1));faces = []
    for j in range(sides):faces.append((0, 1+(j+1)%sides, 1+j))
    for i in range(levels-2):
        for j in range(sides):
            a = 1+i*sides+j;b = 1+i*sides+(j+1)%sides
            faces.append((a, b, b+sides, a+sides))
    for j in range(sides):faces.append((top, 1+(levels-2)*sides+j, 1+(levels-2)*sides+(j+1)%sides))
    mesh = bpy.data.meshes.new('A2_BillowUnit');mesh.from_pydata(vertices, [], faces);mesh.update();mesh.materials.append(mat)
    objects = []
    for index in range(p['max_packets']):
        obj = bpy.data.objects.new(f'A2_Billow_{index:03d}', mesh);collection.objects.link(obj);obj.hide_render = True;objects.append(obj)
    def apply(seconds):
        state = packets(field, ring, config, seconds, emitters)
        for obj in objects:obj.hide_render = True
        for obj, packet in zip(objects, state):
            obj.location = packet['position'];obj.scale = packet['scale'];obj.color = (1, 1, 1, packet['alpha']);obj.hide_render = False
        mat.node_tree.nodes['BillowFlow'].inputs[1].default_value = (0, 0, -seconds*p['rise_m_s'])
        mat.node_tree.nodes['BillowNoise'].inputs['W'].default_value = config['visual']['seed']+seconds*p['noise_speed']
        scene['a2_billow_smoke_json'] = json.dumps({'seconds': seconds, 'packets': state,
            'source_count': len(emitters), 'old_bulk_smoke_hidden': True, 'fluid_simulation': False})
    return apply
