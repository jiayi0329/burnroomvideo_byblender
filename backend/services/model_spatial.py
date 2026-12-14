"""Explicit raw-space configuration and CPU clipping preview, no Blender."""
import math
from backend.services import model_assets as assets
from render_engine.geometry.room_source_io import read_obj
from render_engine.geometry.room_clip_geometry import triangulate,clip_mesh
from render_engine.jobs.operation_logging import traced

@traced('model.spatial','validate_and_preview')
def preview(asset_id,payload):
    record=assets.read(asset_id)
    if record['kind']!='scan_zip' or record['status']!='awaiting_spatial_configuration':raise assets.AssetError(409,'scan_asset_required')
    if payload.get('coordinate_basis')!='raw_obj_xy' or payload.get('units')!='metres' or payload.get('confirmed') is not True:raise assets.AssetError(422,'explicit_coordinate_confirmation_required')
    polygon=payload.get('polygon')
    if not isinstance(polygon,list) or not 3<=len(polygon)<=64:raise assets.AssetError(422,'invalid_spatial_polygon')
    if any(not isinstance(p,list) or len(p)!=2 or any(type(v) not in (int,float) or not math.isfinite(v) for v in p) for p in polygon):raise assets.AssetError(422,'invalid_spatial_polygon')
    triangulate(polygon)
    # Verify every registered source byte before reading model/material inputs.
    for entry in record['files']:assets.file_for(asset_id,entry['path'])
    path,_=assets.file_for(asset_id,record['summary']['obj_path'])
    result=clip_mesh(read_obj(path),polygon)
    return {'schema_version':1,'asset_id':asset_id,'source_sha256':record['sha256'],
        'coordinate_basis':'raw_obj_xy','units':'metres','polygon':polygon,
        'triangle_count':result['triangle_count'],'retained_source_face_count':result['retained_source_face_count'],
        'open_cut_edges':True,'scope':'cpu_clipping_preview_only','persisted':False,
        'spatial_approved':False,'render_enabled':False,'ignition_point':None}
