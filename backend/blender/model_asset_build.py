"""Blender 4.2 CPU-only asset builder. No render/bake operators or fire effects.

Launched only by model_build_runtime against an isolated, verified job directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from render_engine.geometry.room_source_io import read_obj, materials, sha256


def confined(job, relative):
    path = job/relative
    if path.resolve() != path or not path.is_relative_to(job) or path == job:
        raise ValueError('scene_build_path_redirected')
    return path


def packed_images():
    return sorted({hashlib.sha256(bytes(image.packed_file.data)).hexdigest()
                   for image in bpy.data.images if image.packed_file and image.size[0] > 0})


def snapshot():
    geometry, uv = hashlib.sha256(), hashlib.sha256()
    count = 0
    material_names = []
    for obj in sorted((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o:o.name):
        for vertex in obj.data.vertices:
            geometry.update(struct.pack('<3f', *vertex.co))
        for face in obj.data.polygons:
            geometry.update(struct.pack('<I', face.material_index))
            geometry.update(struct.pack('<'+'I'*len(face.vertices), *face.vertices))
            count += len(face.vertices)-2
        layer = obj.data.uv_layers.active
        if layer is None:
            raise ValueError('scene_build_uv_missing')
        for item in layer.data:
            uv.update(struct.pack('<2f', *item.uv))
        material_names.extend(m.name for m in obj.data.materials)
    return {'geometry_sha256':geometry.hexdigest(), 'uv_sha256':uv.hexdigest(),
            'triangle_count':count, 'materials':material_names, 'packed_images':packed_images()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--job', type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    job = args.job
    if job.resolve() != job or bpy.app.version[:2] != (4, 2):
        raise ValueError('scene_build_blender_42_required')
    request = json.loads(confined(job, 'worker-request.json').read_text(encoding='utf-8'))
    for item in request['inputs']:
        if sha256(confined(job, item['path'])) != item['sha256']:
            raise ValueError('scene_build_input_changed')
    obj_path = confined(job, request['obj_path'])
    source = read_obj(obj_path)
    appearance = materials(obj_path.parent, source)
    if appearance['issues'] or any(len(f['corners']) != 3 for f in source['faces']):
        raise ValueError('scene_build_material_or_triangle_invalid')
    # Import only to obtain Blender's OBJ/MTL material nodes. Geometry is rebuilt
    # from raw derived XYZ/UV, avoiding importer-axis transforms or hidden offsets.
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for material in list(bpy.data.materials):
        bpy.data.materials.remove(material)
    bpy.ops.wm.obj_import(filepath=str(obj_path), up_axis='Z', forward_axis='Y')
    imported_materials = {m.name:m for m in bpy.data.materials}
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        if mesh.users == 0: bpy.data.meshes.remove(mesh)
    vertices, faces, uvs = [], [], []
    names = sorted({face['material'] for face in source['faces']})
    if any(name not in imported_materials for name in names):
        raise ValueError('scene_build_material_missing')
    for face in source['faces']:
        start = len(vertices)
        for vertex_index, uv_index in face['corners']:
            if uv_index is None: raise ValueError('scene_build_uv_missing')
            vertices.append(source['vertices'][vertex_index]); uvs.append(source['uvs'][uv_index])
        faces.append((start, start+1, start+2))
    mesh = bpy.data.meshes.new('DerivedScanGeometry')
    mesh.from_pydata(vertices, [], faces); mesh.update()
    obj = bpy.data.objects.new('DerivedScan', mesh)
    bpy.context.scene.collection.objects.link(obj)
    if len(mesh.vertices) != len(vertices) or any(struct.pack('<3f', *vertex.co) != struct.pack('<3f', *xyz)
                                               for vertex, xyz in zip(mesh.vertices, vertices)):
        raise ValueError('scene_build_raw_coordinates_changed')
    for name in names: mesh.materials.append(imported_materials[name])
    for polygon, face in zip(mesh.polygons, source['faces']):
        polygon.material_index = names.index(face['material'])
    uv_layer = mesh.uv_layers.new(name='ScanUV')
    for polygon in mesh.polygons:
        for loop in polygon.loop_indices:
            uv_layer.data[loop].uv = uvs[mesh.loops[loop].vertex_index]
    bpy.context.scene.unit_settings.system = 'METRIC'
    bpy.context.scene.unit_settings.scale_length = 1
    bpy.context.scene.render.threads_mode = 'FIXED'
    bpy.context.scene.render.threads = 4
    metadata = {'source_sha256':request['source_sha256'], 'configuration_signature':request['configuration_signature'],
                'spatial_approved':False,'render_enabled':False,'coordinate_basis':'raw_xyz_metres'}
    if request.get('mode') == 'static_scan':
        metadata.update(mode='static_scan',points=request['points'],polygon=None,ignition=None,roof_z=None,units='metres_user_confirmed')
    else:
        context = bpy.data.collections.new('EngineeringContext_NotMeasured')
        bpy.context.scene.collection.children.link(context)
        ignition = bpy.data.objects.new('AssumedIgnitionReference', None)
        context.objects.link(ignition)
        ignition.location = request['review']['ignition']['root_position']
        ignition.empty_display_type = 'SPHERE'; ignition.empty_display_size = .05
        ignition.hide_render = True
        curve = bpy.data.curves.new('AssumedRoofOutline', 'CURVE'); curve.dimensions = '3D'
        spline = curve.splines.new('POLY'); spline.points.add(len(request['polygon'])-1)
        for point, xy in zip(spline.points, request['polygon']):
            point.co = (*xy, request['review']['configuration']['roof_z_m'], 1)
        spline.use_cyclic_u = True
        roof = bpy.data.objects.new('AssumedRoofOutline_NotCollision', curve)
        context.objects.link(roof); roof.hide_render = True
        metadata.update(height_is_measured=False,polygon=request['polygon'],context=request['review']['configuration'],ignition=request['review']['ignition'])
    metadata_json = json.dumps(metadata, sort_keys=True)
    bpy.context.scene['uploaded_asset_metadata'] = metadata_json
    bpy.ops.file.pack_all()
    required = {item['sha256'] for item in appearance['textures'].values()}
    if not required or not required <= set(packed_images()):
        raise ValueError('scene_build_packed_textures_missing')
    before = snapshot()
    if before['triangle_count'] != request['triangle_count']:
        raise ValueError('scene_build_triangle_count_changed')
    output = confined(job, 'output')
    bpy.ops.wm.save_as_mainfile(filepath=str(output/'scene.blend'), compress=False)
    bpy.ops.wm.open_mainfile(filepath=str(output/'scene.blend'))
    if snapshot() != before or bpy.context.scene.get('uploaded_asset_metadata') != metadata_json:
        raise ValueError('scene_build_reopen_changed')
    bpy.ops.object.select_all(action='DESELECT')
    for item in bpy.context.scene.objects:
        item.select_set(item.type == 'MESH')
    bpy.ops.export_scene.gltf(filepath=str(output/'scene.glb'), export_format='GLB', export_yup=True,
                              use_selection=True, export_extras=True, export_animations=False)
    raw = (output/'scene.glb').read_bytes()
    if raw[:4] != b'glTF' or int.from_bytes(raw[8:12], 'little') != len(raw):
        raise ValueError('scene_build_glb_header_invalid')
    size = int.from_bytes(raw[12:16], 'little')
    gltf = json.loads(raw[20:20+size])
    if not gltf.get('meshes') or not gltf.get('images') or any('uri' in entry for field in ('buffers','images') for entry in gltf.get(field, [])):
        raise ValueError('scene_build_glb_external_or_empty')
    if any('TEXCOORD_0' not in primitive['attributes'] or 'material' not in primitive
           for model in gltf['meshes'] for primitive in model['primitives']):
        raise ValueError('scene_build_glb_uv_or_material_missing')
    # These checks are runtime evidence only when this script really runs in Blender.
    result = {key:True for key in ('blend_reopened_identical','packed_textures_verified',
                                  'glb_self_contained','raw_coordinates_preserved','uv_and_materials_present')}
    result.update(blender_version=bpy.app.version_string, snapshot=before, render_frames=0,
                  transmission_factors=[m.get('extensions', {}).get('KHR_materials_transmission', {}).get('transmissionFactor',0) for m in gltf.get('materials',[])])
    if request.get('mode')=='static_scan':
        result['static_no_engineering_objects']=all(o.type=='MESH' for o in bpy.data.objects)
        result['point_metadata_reloaded_identical']=bpy.context.scene.get('uploaded_asset_metadata')==metadata_json
        if not result['static_no_engineering_objects']:raise ValueError('Static mode contains engineering objects')
    (output/'checks.json').write_text(json.dumps(result, allow_nan=False), encoding='utf-8')


if __name__ == '__main__':
    main()
