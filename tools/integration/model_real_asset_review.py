"""Prepare Room8 as an optional real-asset candidate; read-only remote inventory.

Does not upload, normalize points, construct a ZIP, import Blender or submit jobs.
"""
from __future__ import annotations
import argparse
import io
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import tarfile
import uuid

from render_engine.jobs.operation_logging import bind_context, JsonlSink, stage

ROOT=Path(__file__).resolve().parents[2]
DEFAULT_CANDIDATE=ROOT/'release/out/room8-readonly-acceptance/runs/20261117-174745-cb39b80c/data/KK-EEz16cmU14/rooms/Room8/20261102T025550Z-7f677509/candidate.json'
REQUIRED=('mesh.obj','mesh.mtl','texture1.jpg','points.json')


def digest(raw):return hashlib.sha256(raw).hexdigest()


def prepare(candidate=DEFAULT_CANDIDATE, output_root=None):
    path=Path(candidate);raw=path.read_bytes();value=json.loads(raw)
    if not re.fullmatch(r'[A-Za-z0-9_-]+',value.get('scene_code','')) or value.get('room_id')!='Room8':raise ValueError('Explicit Room8 candidate required')
    hashes={name:value['source_fingerprints'][name] for name in REQUIRED}
    if any(not re.fullmatch('[a-f0-9]{64}',sha) for sha in hashes.values()):raise ValueError('Invalid expected source SHA')
    folder=Path(output_root or ROOT/'release/out/real-asset-review')/uuid.uuid4().hex;folder.mkdir(parents=True)
    with bind_context(sink=JsonlSink(folder/'operations')),stage('model.asset.review','prepare_readonly_inventory'):
        request={'scope':'readonly_known_room8_source_inventory','candidate_sha256':digest(raw),
            'scene_code':value['scene_code'],'files':hashes,'source_face_count_historical':value['geometry']['source_face_count'],
            'clipped_triangles_historical':value['geometry']['triangle_count'],
            'point_schema_expected':'scanner_pose_device_v1','asset_choice_confirmed':False,
            'build_authorized':False,'upload_authorized':False,'render_authorized':False}
        encoded=json.dumps(request,sort_keys=True,indent=2).encode();(folder/'request.json').write_bytes(encoded)
        return {'request':str(folder/'request.json'),'request_sha256':digest(encoded),'asset_choice_confirmed':False,
                'build_authorized':False,'point_adapter_required':True}


CONTAINER_PROBE=r'''
import hashlib,json,math,sys
from pathlib import Path
cfg=json.loads(sys.argv[1]);root=Path('/app/data')/cfg['scene_code']
if root.resolve()!=root or not root.is_dir():raise ValueError('Source directory invalid')
files=[]
for name,expected in cfg['files'].items():
 if name not in ('mesh.obj','mesh.mtl','texture1.jpg','points.json'):raise ValueError('File not allowed')
 path=root/name
 if path.resolve()!=path or not path.is_file():raise ValueError('Source path invalid')
 h=hashlib.sha256()
 with path.open('rb') as stream:
  for block in iter(lambda:stream.read(1048576),b''):h.update(block)
 files.append({'name':name,'size_bytes':path.stat().st_size,'sha256':h.hexdigest(),'matches_historical_sha':h.hexdigest()==expected})
counts={'vertices':0,'uvs':0,'faces':0,'non_triangle_faces':0}
with (root/'mesh.obj').open(encoding='utf-8-sig') as stream:
 for line in stream:
  fields=line.split('#',1)[0].split()
  if not fields:continue
  if fields[0]=='v':counts['vertices']+=1
  elif fields[0]=='vt':counts['uvs']+=1
  elif fields[0]=='f':
   counts['faces']+=1;counts['non_triangle_faces']+=len(fields)!=4
points=json.loads((root/'points.json').read_text(encoding='utf-8-sig'))
schema='unsupported';valid=False
if isinstance(points,list) and 0<len(points)<=10000:
 ids=set();valid=True
 for point in points:
  if not isinstance(point,dict) or type(point.get('device')) not in (int,str):valid=False;break
  ident=str(point['device']);translation=point.get('pose',{}).get('translation',{})
  if ident in ids or any(type(translation.get(axis)) not in (float,int) or not math.isfinite(translation[axis]) or abs(translation[axis])>1e6 for axis in ('x','y','z')):valid=False;break
  ids.add(ident)
 if valid:schema='scanner_pose_device_v1'
blockers=[]
if not all(item['matches_historical_sha'] for item in files):blockers.append('source_sha_changed')
if counts['non_triangle_faces']:blockers.append('explicit_triangulation_required')
if next(item['size_bytes'] for item in files if item['name']=='mesh.obj')>64*1024**2:blockers.append('obj_upload_parser_budget')
if sum(item['size_bytes'] for item in files)>512*1024**2:blockers.append('cpu_input_budget')
if not valid:blockers.append('point_schema_invalid_or_unsupported')
elif schema!='canonical_id_position_v1':blockers.append('explicit_point_adapter_and_review_required')
print(json.dumps({'readonly':True,'files':files,'geometry':counts,'point_schema':schema,'point_count':len(points) if isinstance(points,list) else None,
 'blockers':blockers,'remote_files_written':False,'blender_started':False,'render_started':False}))
'''


HOST_PROBE=r'''
import json,subprocess,sys
cfg=json.load(sys.stdin)
def run(args):return subprocess.run(args,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=60).stdout
try:
 ids=run(['docker','ps','-q','--filter','label=com.docker.compose.service=app-server']).split()
 if len(ids)!=1:raise ValueError('app_count')
 container=json.loads(run(['docker','inspect',ids[0]]))[0]
 result=json.loads(run(['docker','exec',ids[0],'/usr/bin/python3','-B','-c',cfg['probe'],json.dumps(cfg['request'])]))
 result['image_id']=container['Image'];print(json.dumps(result))
except Exception as exc:
 print(json.dumps({'readonly':True,'exception_type':type(exc).__name__,'command_exit_code':getattr(exc,'returncode',None),
 'remote_files_written':False,'render_started':False}));raise SystemExit(1)
'''


def inspect_source(path, expected_sha):
    path=Path(path);raw=path.read_bytes()
    if digest(raw)!=expected_sha:raise ValueError('Request SHA mismatch; no SSH')
    request=json.loads(raw);folder=path.parent/('inspect-'+uuid.uuid4().hex);folder.mkdir()
    with bind_context(sink=JsonlSink(folder/'operations')),stage('model.asset.review','readonly_source_inventory'):
        reply=subprocess.run(['ssh','-p','7777','-o','ConnectTimeout=10','zhaojy@172.25.76.201','python3 -c '+shlex.quote(HOST_PROBE)],
            input=json.dumps({'request':request,'probe':CONTAINER_PROBE}),stdout=subprocess.PIPE,text=True,timeout=180)
        result=json.loads(reply.stdout);(folder/'inventory.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        if reply.returncode:raise RuntimeError('Read-only inventory failed; preserve '+str(folder)+'; no retry')
        return {'report':str(folder/'inventory.json'),'blockers':result['blockers'],'readonly':True,'build_started':False}


def download_source(path, expected_sha):
    path=Path(path);raw=path.read_bytes()
    if digest(raw)!=expected_sha:raise ValueError('Request SHA mismatch; no SSH')
    cfg=json.loads(raw)
    folder=ROOT/'data/real-src'/uuid.uuid4().hex[:8];folder.mkdir(parents=True)
    source=r'''
import hashlib,io,json,subprocess,sys,tarfile
cfg=json.load(sys.stdin)
ids=subprocess.run(['docker','ps','-q','--filter','label=com.docker.compose.service=app-server'],check=True,stdout=subprocess.PIPE,text=True).stdout.split()
if len(ids)!=1:raise ValueError('app_count')
code="""
import hashlib,io,json,sys,tarfile
from pathlib import Path
cfg=json.loads(sys.argv[1]);root=Path('/app/data')/cfg['scene_code'];files={}
if root.resolve()!=root:raise ValueError('Source redirected')
if set(cfg['files'])!={'mesh.obj','mesh.mtl','texture1.jpg','points.json'}:raise ValueError('File allowlist')
for name,sha in cfg['files'].items():
 path=root/name
 if path.resolve()!=path or path.stat().st_size>67108864:raise ValueError('File path/budget')
 raw=path.read_bytes()
 if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError('Source changed')
 files[name]=raw
out=io.BytesIO()
with tarfile.open(fileobj=out,mode='w') as archive:
 for name,raw in sorted(files.items()):
  item=tarfile.TarInfo(name);item.size=len(raw);archive.addfile(item,io.BytesIO(raw))
sys.stdout.buffer.write(out.getvalue())
"""
reply=subprocess.run(['docker','exec',ids[0],'/usr/bin/python3','-B','-c',code,json.dumps(cfg)],stdout=sys.stdout.buffer)
raise SystemExit(reply.returncode)
'''
    with bind_context(sink=JsonlSink(folder/'operations')),stage('model.asset.review','download_four_original_files_readonly'):
        archive_path=folder/'originals.tar'
        with archive_path.open('xb') as stream:
            reply=subprocess.run(['ssh','-p','7777','-o','ConnectTimeout=10','zhaojy@172.25.76.201','python3 -c '+shlex.quote(source)],
                input=json.dumps(cfg).encode(),stdout=stream,timeout=180)
        if reply.returncode:raise RuntimeError('Read-only source download stopped; preserve '+str(folder))
        destination=folder/'original';destination.mkdir()
        with tarfile.open(archive_path,'r:') as archive:
            members=archive.getmembers()
            if len(members)!=4 or {p.name for p in members}!=set(REQUIRED):raise ValueError('Archive inventory mismatch')
            for member in members:
                if not member.isfile() or member.size>64*1024**2:raise ValueError('File type/budget')
                data=archive.extractfile(member).read()
                if digest(data)!=cfg['files'][member.name]:raise ValueError('Source SHA mismatch')
                with (destination/member.name).open('xb') as stream:stream.write(data)
        result={'local_source':str(destination),'source_sha256':cfg['files'],'all_sha_verified':True,
                'remote_files_written':False,'asset_registered':False,'blender_started':False}
        (folder/'download-receipt.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        return result


def offline_check(source, candidate=DEFAULT_CANDIDATE):
    from backend.services.model_point_adapter import adapt
    from render_engine.geometry.room_source_io import read_obj, materials
    from render_engine.geometry.room_clip_geometry import clip_mesh
    source=Path(source).resolve();candidate=Path(candidate)
    expected=json.loads(candidate.read_text(encoding='utf-8'))
    def check_hashes():
        for name in REQUIRED:
            path=source/name
            if path.resolve()!=path or digest(path.read_bytes())!=expected['source_fingerprints'][name]:raise ValueError('Explicit Room8 source SHA differs')
    folder=source.parent/'offline-check';folder.mkdir(exist_ok=False)
    with bind_context(sink=JsonlSink(folder/'operations')),stage('model.asset.review','offline_actual_source_compatibility'):
        check_hashes();mesh=read_obj(source/'mesh.obj');appearance=materials(source,mesh)
        if appearance['issues'] or not appearance['uv_complete']:raise ValueError('Material/UV compatibility failed')
        raw_points=json.loads((source/'points.json').read_text(encoding='utf-8-sig'));normalized=adapt(raw_points)
        exact=all(point['position']==[raw['pose']['translation'][axis] for axis in ('x','y','z')]
                  and point['source_id']==raw.get('id') and point['source_device']==raw['device']
                  and point['source_pose']['rotation']==raw['pose']['rotation'] for point,raw in zip(normalized['points'],raw_points))
        if not exact:raise ValueError('Point normalization changed identity/pose')
        # Historical same-SHA Room8 comparison only; NOT a new asset configuration.
        clipped=clip_mesh(mesh,expected['polygon_raw_xy'])
        check_hashes()
        report={'scope':'offline_same_source_room8_compatibility_not_import','source_files':[{'file':name,'size_bytes':(source/name).stat().st_size,'sha256':digest((source/name).read_bytes())} for name in REQUIRED],
            'vertices':len(mesh['vertices']),'faces':len(mesh['faces']),'non_triangle_faces':sum(len(f['corners'])!=3 for f in mesh['faces']),
            'material_libraries':appearance['libraries'],'textures':appearance['textures'],'uv_corner_count':appearance['uv_corner_count'],
            'uv_complete':appearance['uv_complete'],'material_issues':appearance['issues'],
            'point_count':len(normalized['points']),'point_schema':normalized['source_schema'],
            'id_xyz_rotation_preserved':exact,'point_adapter_version':normalized['adapter_version'],
            'historical_clipping_comparison':{'comparison_only':True,'triangles':clipped['triangle_count'],
                'expected_triangles':expected['geometry']['triangle_count'],'matches':clipped['triangle_count']==expected['geometry']['triangle_count']},
            'source_unchanged':True,'units_detected':False,'units_note':'OBJ has no authoritative unit; historical metre convention is reference only',
            'new_asset_registered':False,'new_asset_ignition':None,'new_asset_roof_z':None,
            'production_imported':False,'blender_started':False,'gpu_rendered':False}
        (folder/'compatibility.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        return {'report':str(folder/'compatibility.json'),'source_unchanged':True,'points_preserved':exact,
                'historical_geometry_matches':report['historical_clipping_comparison']['matches'],'asset_registered':False,'blender_started':False}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--inspect-remote-source',action='store_true')
    parser.add_argument('--download-readonly-source',action='store_true')
    parser.add_argument('--offline-source',type=Path)
    parser.add_argument('--request',type=Path);parser.add_argument('--request-sha');args=parser.parse_args()
    if args.offline_source:
        result=offline_check(args.offline_source)
    elif args.inspect_remote_source or args.download_readonly_source:
        if not args.request or not args.request_sha:parser.error('Request and SHA required')
        result=download_source(args.request,args.request_sha) if args.download_readonly_source else inspect_source(args.request,args.request_sha)
    else:result=prepare()
    print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':main()
