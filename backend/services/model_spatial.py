"""Explicit raw-space configuration and CPU clipping preview, no Blender."""
import math,os
import hashlib,json,re,shutil,uuid,zipfile,time
from datetime import datetime,timezone
from backend.services import model_assets as assets
from render_engine.geometry.room_source_io import read_obj
from render_engine.geometry.room_clip_geometry import triangulate,clip_mesh
from render_engine.jobs.operation_logging import traced

def simple_polygon(polygon):
    if len({tuple(p) for p in polygon})!=len(polygon):return False
    def cross(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    def on(a,b,p):return abs(cross(a,b,p))<=1e-9 and all(min(a[k],b[k])-1e-9<=p[k]<=max(a[k],b[k])+1e-9 for k in (0,1))
    n=len(polygon)
    for i in range(n):
        a,b=polygon[i],polygon[(i+1)%n]
        for j in range(i+1,n):
            if j==i+1 or (i==0 and j==n-1):continue
            c,d=polygon[j],polygon[(j+1)%n]
            if any((on(a,b,c),on(a,b,d),on(c,d,a),on(c,d,b))) or (cross(a,b,c)*cross(a,b,d)<0 and cross(c,d,a)*cross(c,d,b)<0):return False
    return True

def version_path(asset_id,version):
    if not re.fullmatch(r'spatial-[a-f0-9]{32}',version):raise assets.AssetError(404,'spatial_version_not_found')
    path=assets.directory(asset_id)/'spatial_versions'/version
    if path.resolve()!=path:raise assets.AssetError(409,'spatial_path_redirected')
    return path

@traced('model.spatial','list_versions')
def versions(asset_id):
    record=assets.read(asset_id)
    if record['status']=='deleted':raise assets.AssetError(409,'asset_not_available')
    root=assets.directory(asset_id)/'spatial_versions'
    if not root.exists():return {'versions':[]}
    return {'versions':[report(asset_id,p.name) for p in sorted(root.iterdir()) if re.fullmatch(r'spatial-[a-f0-9]{32}',p.name) and (p/'report.json').is_file()]}

@traced('model.spatial','read_processing_report')
def report(asset_id,version):
    if assets.read(asset_id)['status']=='deleted':raise assets.AssetError(409,'asset_not_available')
    folder=version_path(asset_id,version)
    path=folder/'report.json'
    if not path.is_file():raise assets.AssetError(404,'spatial_version_not_found')
    data=json.loads(path.read_text(encoding='utf-8'))
    for entry in data['outputs']:
        p=folder/entry['path']
        if p.resolve()!=p or not p.is_relative_to(folder) or assets.sha256(p)!=entry['sha256']:raise assets.AssetError(409,'spatial_output_changed')
    return data

@traced('model.spatial','save_configuration_and_clip')
def process(asset_id,payload,key):
    started=time.monotonic()
    if os.getenv('MODEL_SPATIAL_PROCESS_ENABLED')!='1':raise assets.AssetError(403,'spatial_processing_disabled')
    if not re.fullmatch(r'[A-Za-z0-9_-]{16,96}',key or ''):raise assets.AssetError(422,'spatial_key_required')
    digest=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    version='spatial-'+hashlib.sha256(key.encode()).hexdigest()[:32]
    folder=version_path(asset_id,version)
    with assets.metadata_lock(assets.directory(asset_id)):
        if folder.exists():
            existing=report(asset_id,version)
            if existing['configuration_sha256']!=digest:raise assets.AssetError(409,'spatial_key_conflict')
            return existing
        checked=preview(asset_id,payload)
        record=assets.read(asset_id)
        source,_=assets.file_for(asset_id,record['summary']['obj_path'])
        clipped=clip_mesh(read_obj(source),payload['polygon'])
        base=folder.parent;base.mkdir(exist_ok=True)
        staging=base/('pending-'+uuid.uuid4().hex);staging.mkdir()
        source_material=record['summary']['mtl_path'];material_path='assets/'+source_material
        # Preserve the original relative material/texture directory layout.
        model_relative='assets/'+record['summary']['obj_path']
        obj=staging/model_relative;obj.parent.mkdir(parents=True,exist_ok=True)
        library=read_obj(source)['libraries'][0]
        lines=['mtllib '+json.dumps(library,ensure_ascii=False)];index=1
        for face in clipped['faces']:
            lines.append('usemtl '+face['material'])
            for x,y,z,u,v in face['corners']:lines.extend((f'v {x:.17g} {y:.17g} {z:.17g}',f'vt {u:.17g} {v:.17g}'))
            lines.append('f '+' '.join(f'{i}/{i}' for i in range(index,index+3)));index+=3
        obj.write_text('\n'.join(lines)+'\n',encoding='utf-8')
        outputs=[]
        for entry in record['files']:
            if entry['path']==source_material or entry['path'].lower().endswith(('.png','.jpg','.jpeg')):
                original,_=assets.file_for(asset_id,entry['path']);target=staging/'assets'/entry['path'];target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(original,target)
        configuration={**payload,'asset_id':asset_id,'source_sha256':record['sha256'],'version':version}
        (staging/'configuration.json').write_text(json.dumps(configuration,ensure_ascii=False,allow_nan=False),encoding='utf-8')
        members=[p for p in staging.rglob('*') if p.is_file()]
        with zipfile.ZipFile(staging/'derived.zip','x',compression=zipfile.ZIP_DEFLATED) as archive:
            for path in members:archive.write(path,path.relative_to(staging).as_posix())
        for path in sorted(staging.rglob('*')):
            if path.is_file():outputs.append({'path':path.relative_to(staging).as_posix(),'sha256':assets.sha256(path),'size_bytes':path.stat().st_size})
        assets.file_for(asset_id)
        for entry in record['files']:assets.file_for(asset_id,entry['path'])
        from render_engine.jobs.operation_logging import current_context
        result={**checked,'version':version,'persisted':True,'scope':'cpu_derived_obj_not_render_ready',
            'configuration_sha256':digest,'created_at':datetime.now(timezone.utc).isoformat(),'elapsed_seconds':time.monotonic()-started,'outputs':outputs,
            'obj_path':model_relative,'mtl_path':material_path,'normals_preserved':False,'normals_policy':'recompute_in_future_scene_build','trace_id':current_context().get('trace_id'),
            'request_id':current_context().get('request_id'),'source_unchanged':True}
        (staging/'report.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf-8')
        staging.rename(folder)
        return result

@traced('model.spatial','validate_and_preview')
def preview(asset_id,payload):
    if os.getenv('MODEL_SPATIAL_PROCESS_ENABLED')!='1':raise assets.AssetError(403,'spatial_processing_disabled')
    record=assets.read(asset_id)
    if record['kind']!='scan_zip' or record['status']!='awaiting_spatial_configuration':raise assets.AssetError(409,'scan_asset_required')
    if payload.get('coordinate_basis')!='raw_obj_xy' or payload.get('units')!='metres' or payload.get('confirmed') is not True:raise assets.AssetError(422,'explicit_coordinate_confirmation_required')
    polygon=payload.get('polygon')
    if not isinstance(polygon,list) or not 3<=len(polygon)<=64:raise assets.AssetError(422,'invalid_spatial_polygon')
    if any(not isinstance(p,list) or len(p)!=2 or any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>3.4e38 for v in p) for p in polygon):raise assets.AssetError(422,'invalid_spatial_polygon')
    if not simple_polygon(polygon):raise assets.AssetError(422,'spatial_polygon_invalid')
    try:triangulate(polygon)
    except ValueError:raise assets.AssetError(422,'spatial_polygon_invalid') from None
    # Verify every registered source byte before reading model/material inputs.
    assets.file_for(asset_id)
    for entry in record['files']:assets.file_for(asset_id,entry['path'])
    path,_=assets.file_for(asset_id,record['summary']['obj_path'])
    mesh=read_obj(path)
    if any(len(face['corners'])!=3 for face in mesh['faces']):raise assets.AssetError(422,'spatial_source_triangulation_required')
    try:result=clip_mesh(mesh,polygon)
    except ValueError:raise assets.AssetError(422,'spatial_intersection_empty_or_invalid') from None
    return {'schema_version':1,'asset_id':asset_id,'source_sha256':record['sha256'],
        'coordinate_basis':'raw_obj_xy','units':'metres','polygon':polygon,
        'triangle_count':result['triangle_count'],'retained_source_face_count':result['retained_source_face_count'],
        'open_cut_edges':True,'scope':'cpu_clipping_preview_only','persisted':False,
        'spatial_approved':False,'render_enabled':False,'ignition_point':None}
