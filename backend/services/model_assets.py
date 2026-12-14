"""Independent uploaded-asset registry; file backed, no DB/GPU/Room8 mutation."""
from __future__ import annotations
import hashlib,json,os,re,stat,struct,zipfile,math
from pathlib import Path,PurePosixPath
from contextlib import contextmanager
from render_engine.jobs.operation_logging import traced,current_context
from render_engine.geometry.room_source_io import sha256

MAX_UPLOAD=256*1024**2
MAX_GLB=128*1024**2
MAX_EXPANDED=1024**3
IDENTIFIER=re.compile(r'^asset-[a-f0-9]{32}$')

class AssetError(ValueError):
    def __init__(self,status,code):self.status=status;self.code=code;super().__init__(code)

def root():
    from backend.services.room_job_service import DATA_ROOT
    base=Path(DATA_ROOT).resolve()/'uploaded_assets'
    if base.is_symlink():raise AssetError(409,'asset_storage_redirected')
    return base

def enabled():return os.getenv('MODEL_ASSET_UPLOAD_ENABLED')=='1'
def options():
    return {'schema_version':1,'upload_enabled':enabled(),'delete_enabled':os.getenv('MODEL_ASSET_DELETE_ENABLED')=='1',
        'max_zip_bytes':MAX_UPLOAD,'max_glb_bytes':MAX_GLB,'scan_zip_required':['OBJ','MTL','texture','points.json'],
        'glb_policy':'preview_only','room_processing_enabled':False,'spatial_api_available':True,'spatial_context_api_available':True,'cpu_obj_processing_enabled':os.getenv('MODEL_SPATIAL_PROCESS_ENABLED')=='1','render_enabled':False,
        'persistence':'independent_file_registry','postgres_registered':False}

def directory(asset_id):
    if not IDENTIFIER.fullmatch(asset_id):raise AssetError(404,'asset_not_found')
    p=root()/asset_id
    if p.resolve()!=p:raise AssetError(409,'asset_storage_redirected')
    return p

def save(folder,record):
    from datetime import datetime,timezone
    record['updated_at']=datetime.now(timezone.utc).isoformat()
    context=current_context()
    for key in ('trace_id','request_id'):
        if context.get(key):record['last_'+key]=context[key]
    temporary=folder/'record.next.json'
    with temporary.open('x',encoding='utf-8') as stream:json.dump(record,stream,ensure_ascii=False,allow_nan=False)
    temporary.replace(folder/'record.json')

def read(asset_id):
    p=directory(asset_id)/'record.json'
    if not p.is_file():raise AssetError(404,'asset_not_found')
    if p.is_symlink():raise AssetError(409,'asset_storage_redirected')
    return json.loads(p.read_text(encoding='utf-8'))

def public(record):
    return {k:v for k,v in record.items() if k!='request_fingerprint'}

@contextmanager
def metadata_lock(folder):
    path=folder/'metadata.lock'
    try:stream=path.open('x',encoding='utf-8')
    except FileExistsError:raise AssetError(409,'asset_operation_in_progress') from None
    try:
        with stream:stream.write(str(os.getpid()))
        yield
    finally:path.unlink()

@traced('model.asset','begin_upload')
def begin_upload(asset_id):
    if not enabled():raise AssetError(403,'asset_upload_disabled')
    folder=directory(asset_id)
    if not folder.is_dir():raise AssetError(404,'asset_not_found')
    with metadata_lock(folder):
        record=read(asset_id)
        if record['status']!='awaiting_upload':raise AssetError(409,'asset_upload_already_attempted')
        try:
            with (folder/'upload.started').open('x',encoding='utf-8') as marker:marker.write('one_attempt_only\n')
        except FileExistsError:raise AssetError(409,'asset_upload_already_attempted') from None
        record['status']='uploading';save(folder,record)
    return record

@traced('model.asset','list_registered')
def listing():
    base=root()
    if not base.exists():return {'assets':[]}
    records=[];incomplete=[]
    for p in base.iterdir():
        if not IDENTIFIER.fullmatch(p.name) or not p.is_dir():continue
        try:records.append(public(read(p.name)))
        except AssetError as e:
            if e.code!='asset_not_found':raise
            incomplete.append(p.name)
    return {'assets':sorted((r for r in records if r['status']!='deleted'),key=lambda r:r['created_at'],reverse=True),'incomplete_asset_ids':incomplete}

@traced('model.asset','reserve_upload')
def reserve(payload,key):
    if not enabled():raise AssetError(403,'asset_upload_disabled')
    if not re.fullmatch(r'[A-Za-z0-9_-]{16,96}',key or ''):raise AssetError(422,'asset_upload_key_required')
    kind=payload['kind'];size=payload['size_bytes'];name=payload['filename'];digest=payload['sha256']
    if kind not in ('scan_zip','preview_glb') or type(size)!=int or not 0<size<=(MAX_GLB if kind=='preview_glb' else MAX_UPLOAD):
        raise AssetError(422,'asset_upload_size_or_kind_invalid')
    if not re.fullmatch(r'[a-f0-9]{64}',digest):raise AssetError(422,'asset_upload_sha_invalid')
    if len(name)>160 or '/' in name or '\\' in name or any(ord(c)<32 for c in name) or not name.lower().endswith('.glb' if kind=='preview_glb' else '.zip'):
        raise AssetError(422,'asset_filename_invalid')
    fingerprint=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    asset_id='asset-'+hashlib.sha256(key.encode()).hexdigest()[:32];folder=directory(asset_id)
    folder.parent.mkdir(parents=True,exist_ok=True)
    try:folder.mkdir()
    except FileExistsError:
        old=read(asset_id)
        if old['request_fingerprint']!=fingerprint:raise AssetError(409,'asset_upload_key_conflict')
        return public(old)
    from datetime import datetime,timezone
    record={**payload,'asset_id':asset_id,'schema_version':1,'created_at':datetime.now(timezone.utc).isoformat(),
        'status':'awaiting_upload','validation':'not_started','request_fingerprint':fingerprint,
        'postgres_registered':False,'processing_enabled':False,'render_enabled':False,'files':[]}
    save(folder,record);return public(record)

def no_constants(value):raise ValueError('Nonfinite JSON')

def validate_glb(path):
    with path.open('rb') as stream:
        magic,version,length=struct.unpack('<4sII',stream.read(12))
        if magic!=b'glTF' or version!=2 or length!=path.stat().st_size:raise ValueError('Invalid GLB header')
        size,kind=struct.unpack('<II',stream.read(8))
        if kind!=0x4e4f534a or size>8*1024**2 or size%4:raise ValueError('Invalid GLB JSON chunk')
        data=json.loads(stream.read(size).decode('utf-8'),parse_constant=no_constants)
        if data.get('asset',{}).get('version')!='2.0' or not data.get('meshes'):raise ValueError('GLB mesh required')
        if len(data.get('nodes',[]))>50000 or any(a.get('count',0)>2000000 for a in data.get('accessors',[])):raise ValueError('GLB preview budget exceeded')
        def embedded(value):
            if isinstance(value,dict):
                if 'uri' in value:raise ValueError('Only embedded bufferView resources allowed')
                for v in value.values():embedded(v)
            elif isinstance(value,list):
                for v in value:embedded(v)
        embedded(data)
        remaining=length-stream.tell()
        buffers=data.get('buffers',[])
        if len(buffers)>1 or (buffers and not remaining):raise ValueError('Embedded GLB buffer required')
        binary_start=None
        if remaining:
            binary_size,binary_kind=struct.unpack('<II',stream.read(8))
            binary_start=stream.tell()
            if binary_kind!=0x004e4942 or binary_size+8!=remaining or binary_size%4:raise ValueError('Invalid GLB binary chunk')
            for buffer in data.get('buffers',[]):
                if not isinstance(buffer.get('byteLength'),int) or buffer['byteLength']>binary_size:raise ValueError('GLB buffer exceeds payload')
        views=data.get('bufferViews',[]);accessors=data.get('accessors',[])
        for view in views:
            if view.get('buffer')!=0 or not buffers or type(view.get('byteLength'))!=int or view['byteLength']<=0 or type(view.get('byteOffset',0))!=int or view.get('byteOffset',0)<0 or view.get('byteOffset',0)+view['byteLength']>buffers[0]['byteLength']:raise ValueError('Invalid GLB buffer view')
        for accessor in accessors:
            if type(accessor.get('count'))!=int or accessor['count']<=0 or 'bufferView' not in accessor or type(accessor['bufferView'])!=int or not 0<=accessor['bufferView']<len(views):raise ValueError('Invalid GLB accessor')
            sizes={5120:1,5121:1,5122:2,5123:2,5125:4,5126:4};components={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT2':4,'MAT3':9,'MAT4':16}
            if accessor.get('componentType') not in sizes or accessor.get('type') not in components:raise ValueError('Invalid accessor encoding')
            view=views[accessor['bufferView']];element=sizes[accessor['componentType']]*components[accessor['type']];stride=view.get('byteStride',element);offset=accessor.get('byteOffset',0)
            if type(stride)!=int or stride<element or type(offset)!=int or offset<0 or offset+(accessor['count']-1)*stride+element>view['byteLength']:raise ValueError('Accessor exceeds buffer view')
        positions=set()
        for mesh in data['meshes']:
            if not mesh.get('primitives'):raise ValueError('GLB mesh has no primitives')
            for primitive in mesh['primitives']:
                position=primitive.get('attributes',{}).get('POSITION')
                if type(position)!=int or not 0<=position<len(accessors) or accessors[position].get('type')!='VEC3':raise ValueError('Invalid GLB position accessor')
                positions.add(position)
        if sum(accessors[i]['count'] for i in positions)>2000000:raise ValueError('GLB preview position budget exceeded')
        for index in positions:
            accessor=accessors[index]
            if accessor['componentType']!=5126:continue
            view=views[accessor['bufferView']];stride=view.get('byteStride',12)
            stream.seek(binary_start+view.get('byteOffset',0)+accessor.get('byteOffset',0))
            values=stream.read((accessor['count']-1)*stride+12)
            if any(not all(math.isfinite(v) for v in struct.unpack_from('<3f',values,i*stride)) for i in range(accessor['count'])):raise ValueError('Nonfinite GLB geometry')
        for image in data.get('images',[]):
            if image.get('mimeType') not in ('image/png','image/jpeg','image/webp') or type(image.get('bufferView'))!=int or not 0<=image['bufferView']<len(views):raise ValueError('Invalid embedded GLB image')
        nodes=data.get('nodes',[]);done=set()
        for start in range(len(nodes)):
            active=set();stack=[(start,False)]
            while stack:
                index,leaving=stack.pop()
                if type(index)!=int or not 0<=index<len(nodes):raise ValueError('Invalid GLB node reference')
                if leaving:active.remove(index);done.add(index);continue
                if index in active:raise ValueError('Cyclic GLB nodes')
                if index in done:continue
                active.add(index);stack.append((index,True))
                stack.extend((child,False) for child in nodes[index].get('children',[]))
        return {'format':'glb2','mesh_count':len(data['meshes']),'external_resources':False}

def safe_name(name):
    p=PurePosixPath(name)
    if not name or any(c in name for c in '\\:%?#') or name.startswith('/') or any(x in ('','..','.') for x in name.split('/')) or any(ord(c)<32 for c in name):
        raise ValueError('Unsafe archive member')
    return p

def validate_zip(path,folder):
    destination=folder/'files';destination.mkdir(exist_ok=False)
    inventory=[]
    with zipfile.ZipFile(path) as archive:
        entries=[e for e in archive.infolist() if not e.is_dir()]
        if not 1<=len(entries)<=2048 or sum(e.file_size for e in entries)>MAX_EXPANDED:raise ValueError('Archive limits exceeded')
        seen=set()
        for entry in entries:
            name=safe_name(entry.filename);key=str(name).casefold()
            if key in seen or stat.S_ISLNK(entry.external_attr>>16) or entry.flag_bits&1:raise ValueError('Duplicate, symlink or encrypted entry')
            seen.add(key)
            if name.suffix.lower() not in ('.obj','.mtl','.png','.jpg','.jpeg','.json'):raise ValueError('Unsupported archive member')
            if entry.file_size>128*1024**2 or entry.file_size>max(1,entry.compress_size)*150:raise ValueError('Archive member limits exceeded')
            target=destination/str(name);target.parent.mkdir(parents=True,exist_ok=True)
            digest=hashlib.sha256();count=0
            with archive.open(entry) as source,target.open('xb') as output:
                while chunk:=source.read(1024**2):
                    count+=len(chunk)
                    if count>entry.file_size:raise ValueError('Archive member overflow')
                    digest.update(chunk);output.write(chunk)
            inventory.append({'path':name.as_posix(),'size_bytes':count,'sha256':digest.hexdigest()})
            if name.suffix.lower() in ('.png','.jpg','.jpeg'):
                with target.open('rb') as image:signature=image.read(8)
                if not (signature.startswith(b'\x89PNG\r\n\x1a\n') or signature.startswith(b'\xff\xd8\xff')):raise ValueError('Invalid texture header')
    objs=[p for p in destination.rglob('*') if p.is_file() and p.suffix.lower()=='.obj'];points=list(destination.rglob('points.json'))
    if len(objs)!=1 or len(points)!=1:raise ValueError('One OBJ and points.json required')
    obj=objs[0]
    if obj.stat().st_size>64*1024**2:raise ValueError('OBJ exceeds first-stage parsing budget')
    with obj.open(encoding='utf-8-sig') as stream:
        for line in stream:
            fields=line.split('#',1)[0].split()
            if fields and fields[0]=='vn' and (len(fields)!=4 or not all(math.isfinite(float(v)) and abs(float(v))<=3.4e38 for v in fields[1:])):raise ValueError('Invalid OBJ normal')
    from render_engine.geometry.room_source_io import read_obj,materials
    mesh=read_obj(obj);appearance=materials(obj.parent,mesh)
    if any(abs(v)>3.4e38 for p in mesh['vertices'] for v in p):raise ValueError('OBJ exceeds browser numeric range')
    if len(mesh['libraries'])!=1 or not appearance['textures'] or appearance['issues'] or any(f['material'] not in appearance['definitions'] for f in mesh['faces']):raise ValueError('Incomplete or unsupported material inputs')
    if any(Path(name).suffix.lower() not in ('.png','.jpg','.jpeg') for name in appearance['textures']):raise ValueError('Unsupported texture format')
    point_data=json.loads(points[0].read_text(encoding='utf-8-sig'),parse_constant=no_constants)
    if not isinstance(point_data,(dict,list)) or not point_data:raise ValueError('Nonempty point JSON required')
    return inventory,{'format':'obj_scan_bundle','obj_path':obj.relative_to(destination).as_posix(),
        'mtl_path':(obj.parent/mesh['libraries'][0]).relative_to(destination).as_posix(),
        'vertices':len(mesh['vertices']),'faces':len(mesh['faces']),'point_schema':'pending_spatial_configuration',
        'coordinate_system':'not_assigned','room_boundary':None,'ignition_point':None}

@traced('model.asset','validate_received_file')
def validate_received(asset_id):
    folder=directory(asset_id);record=read(asset_id);path=folder/'original.bin'
    digest=sha256(path)
    if digest!=record['sha256'] or path.stat().st_size!=record['size_bytes']:raise AssetError(422,'asset_uploaded_bytes_mismatch')
    if record['kind']=='preview_glb':
        summary=validate_glb(path);files=[];status='preview_only'
    else:files,summary=validate_zip(path,folder);status='awaiting_spatial_configuration'
    record.update(status=status,validation='passed',files=files,summary=summary,
        preview_url=f'/api/model-assets/{asset_id}/content' if record['kind']=='preview_glb' else None)
    save(folder,record);return public(record)

@traced('model.asset','delete_registered_asset')
def delete(asset_id):
    if os.getenv('MODEL_ASSET_DELETE_ENABLED')!='1':raise AssetError(403,'asset_delete_disabled')
    folder=directory(asset_id)
    if not folder.is_dir():raise AssetError(404,'asset_not_found')
    with metadata_lock(folder):
        record=read(asset_id)
        if record['status'] in ('uploading','validating'):raise AssetError(409,'asset_operation_in_progress')
        if (folder/'scene_builds').exists():
            from backend.services.model_build import listing as build_history
            if any(job['state'] in ('created','preparing') for job in build_history(asset_id)['jobs']):
                raise AssetError(409,'asset_operation_in_progress')
        record.update(status='deleted',preview_url=None,retention='original_bytes_retained_pending_cleanup')
        save(folder,record)
    return public(record)

def file_for(asset_id,name=None):
    record=read(asset_id)
    if record['status'] not in ('preview_only','awaiting_spatial_configuration'):raise AssetError(409,'asset_not_available')
    folder=directory(asset_id)
    if name is None:path=folder/'original.bin';expected=record['sha256']
    else:
        safe_name(name);entry=next((e for e in record['files'] if e['path']==name),None)
        if not entry:raise AssetError(404,'asset_file_not_found')
        path=folder/'files'/name;expected=entry['sha256']
    if path.resolve()!=path or not path.is_file():raise AssetError(409,'asset_file_invalid')
    if sha256(path)!=expected:raise AssetError(409,'asset_file_changed')
    return path,record
