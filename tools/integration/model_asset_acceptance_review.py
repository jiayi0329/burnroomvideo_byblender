"""Prepare fixed inputs and inspect a limited asset window; never opens gates or builds."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import shlex
import subprocess
import uuid
import zipfile

from render_engine.jobs.operation_logging import bind_context, JsonlSink, stage
from tools.integration.model_asset_release_review import ROOT, GATES
from tools.integration.model_scene_build_review import remote_probe
from tools.integration.model_asset_update_payload import ACTIVITY

BASE = ROOT / 'release/out/model-asset-acceptance'
DEPLOYMENT = ROOT / 'release/out/model-asset-release-review/app-update-review-10fb3ebf370e491c9af1912aa2571c3d/execution-2bf8c246151f4377b4c1ae8166508625/deployment-receipt.json'
DEPLOYMENT_SHA = 'ef5f791514087d9d7afdbcbf22a533da32b418217f58eb37ab1e989f16c1d9fa'
UPDATE_CONFIG = DEPLOYMENT.parent.parent / 'config.json'
SOURCE = ROOT / 'data/real-src/250e2ed5/original'
SOURCE_RECEIPT = SOURCE.parent / 'download-receipt.json'
CPU_RECEIPT = ROOT / 'data/cpu/d1c222a5/download-receipt.json'
SOURCE_HASHES = {
    'mesh.obj': 'f4c7c438b07b54a3566c13de34ba21636898c1be43d0699d684b67b56fcb9aff',
    'mesh.mtl': '78513f11bb2d001203a7765d0fc9257609015586b7aad5360a5ecd4e28f9cec1',
    'texture1.jpg': 'ecdff59f4cc44c2b72e4d064e64388726913c3a09d44a29b26a538345ee4cd26',
    'points.json': '32e8702cf959ce07caf29e0c45eb07d731766999020c77e7cb0078197188dbfe',
}
GLB_SHA = '3b76655d1c1a973207b195222a0c942c8ac47bc0cbd1842e7b9f9930e12fb183'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def checked(path, expected):
    path = Path(path)
    if path.is_symlink() or digest(path.read_bytes()) != expected:
        raise ValueError('Reviewed evidence changed')
    return json.loads(path.read_text(encoding='utf-8'))


def scan_zip(source, hashes):
    if set(hashes) != {'mesh.obj', 'mesh.mtl', 'texture1.jpg', 'points.json'}:
        raise ValueError('Exactly four reviewed scan files required')
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, expected in sorted(hashes.items()):
            path = source / name
            if path.is_symlink() or path.resolve(strict=True).parent != source.resolve(strict=True):
                raise ValueError('Source path redirected')
            raw = path.read_bytes()
            if digest(raw) != expected:
                raise ValueError('Original scan SHA differs')
            item = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            item.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(item, raw)
    return output.getvalue()


def spatial_candidate(source):
    """Offline proposal for one small test ROI, never a default for uploaded assets."""
    from backend.services.model_point_adapter import adapt
    from backend.services.model_spatial_review import surface_projection
    from backend.services.model_assets import AssetError
    from render_engine.geometry.room_source_io import read_obj
    from render_engine.geometry.room_clip_geometry import clip_mesh
    mesh = read_obj(source/'mesh.obj')
    points = adapt(json.loads((source/'points.json').read_text(encoding='utf-8-sig')))['points']
    heights = sorted({round(v[2], 1) for v in mesh['vertices']})
    for point in sorted(points, key=lambda p: p['id']):
        x, y, scan_z = point['position']
        for floor in (z for z in heights if z < scan_z-.2):
            try:
                z = surface_projection(mesh, [x, y], floor)
                polygon = [[x-1, y-1], [x+1, y-1], [x+1, y+1], [x-1, y+1]]
                clipped = clip_mesh(mesh, polygon)
            except (AssetError, ValueError):
                continue
            return {'scope': 'geometry_based_test_roi_not_room_recognition',
                    'requires_user_confirmation': True, 'coordinate_basis': 'raw_obj_xy',
                    'units': 'metres', 'polygon': polygon, 'reference_point_id': point['id'],
                    'floor_z_m': z, 'roof_z_m': z+2.5, 'boundary_tolerance_m': .02,
                    'roof_basis': 'explicit_2.5m_test_clearance_not_measurement',
                    'surface_xyz': [x,y,z], 'candidate_root_xyz': [x,y,z+.03],
                    'source_triangles': len(mesh['faces']), 'clipped_triangles': clipped['triangle_count'],
                    'spatial_approved': False, 'full_mesh_collision_proven': False}
    raise ValueError('No supported local test ROI found; manual spatial selection required')


def prepare(output_root=BASE):
    deployed = checked(DEPLOYMENT, DEPLOYMENT_SHA)
    if not deployed.get('deployed') or not deployed.get('readonly_acceptance_passed') or deployed.get('rollback_performed'):
        raise ValueError('Successful deployment receipt required')
    config = json.loads(UPDATE_CONFIG.read_text(encoding='utf-8'))
    if deployed['image_id'] != config['manifest']['image_id']:
        raise ValueError('Deployed candidate differs')
    source_receipt = json.loads(SOURCE_RECEIPT.read_text(encoding='utf-8'))
    if source_receipt.get('all_sha_verified') is not True or source_receipt.get('source_sha256') != SOURCE_HASHES:
        raise ValueError('Verified source receipt required')
    zipped = scan_zip(SOURCE, source_receipt['source_sha256'])
    spatial = spatial_candidate(SOURCE)
    cpu = json.loads(CPU_RECEIPT.read_text(encoding='utf-8'))
    if cpu.get('artifact_sha_verified') is not True or cpu.get('new_build_started') is not False:
        raise ValueError('Verified existing CPU download required')
    glb = Path(cpu['glb']).resolve(strict=True)
    if not glb.is_relative_to((ROOT/'data/cpu').resolve()) or glb.is_symlink():
        raise ValueError('Existing CPU evidence root required')
    entry = next(x for x in cpu['outputs'] if x['file'] == 'scene.glb')
    glb_raw = glb.read_bytes()
    if digest(glb_raw) != GLB_SHA or entry['sha256'] != GLB_SHA or len(glb_raw) != entry['size_bytes']:
        raise ValueError('Existing GLB changed')
    folder = Path(output_root)/('review-'+uuid.uuid4().hex)
    folder.mkdir(parents=True)
    with bind_context(sink=JsonlSink(folder/'operations')), stage('model.asset.acceptance', 'prepare_fixed_inputs_no_remote_write'):
        (folder/'scan-compatibility.zip').write_bytes(zipped)
        (folder/'preview-only.glb').write_bytes(glb_raw)
        compose = dict(config['manifest']['compose_sha256'])
        latest = deployed['compose_files'].split(',')[-1]
        compose[latest] = digest(config['override'].encode())
        runtime = {**config['manifest']['runtime'], 'image': deployed['image'], 'image_id': deployed['image_id'], 'compose_files': deployed['compose_files'].split(',')}
        if set(compose) != set(runtime['compose_files']):
            raise ValueError('Complete actual Compose binding required')
        review = {
            'schema_version': 1, 'scope': 'prepare_limited_asset_window_no_execution',
            'inputs': {name: {'sha256': digest(raw), 'size_bytes': len(raw)} for name, raw in [('scan-compatibility.zip', zipped), ('preview-only.glb', glb_raw)]},
            'original_files': source_receipt['source_sha256'], 'compatibility_source_only': True,
            'deployment_receipt_sha256': DEPLOYMENT_SHA, 'expected_runtime': runtime,
            'compose_sha256': compose, 'required_closed_gates': list(GATES),
            'proposed_window_gates': {n: n.startswith('MODEL_') for n in GATES},
            'proposed_limits': {'scan_zip_assets': 1, 'preview_glb_assets': 1, 'spatial_previews': 1, 'spatial_versions': 1, 'spatial_reviews': 1, 'cpu_builds': 1, 'render_frames': 0, 'delete_only_new_preview_glb': True},
            'cpu_budget': json.loads((ROOT/'configs/processing/model_scene_build_v1.json').read_text(encoding='utf-8')),
            'spatial_configuration': spatial, 'units_confirmation_required': True,
            'proposed_sequence': ['open_reviewed_environment_window', 'upload_zip_and_glb_with_separate_ids', 'verify_preview_and_original_downloads', 'review_asset_specific_boundary_and_engineering_height', 'one_spatial_preview_and_version_and_review', 'one_room_derived_cpu_build', 'verify_blend_glb_report_downloads_and_refresh', 'remove_only_new_preview_glb', 'close_window_when_no_active_tasks', 'verify_original_inputs_and_closed_gates'],
            'blockers': ['fresh_runtime_inspection_required', 'test_roi_and_engineering_height_confirmation_required', 'guarded_window_executor_and_browser_scope_binding_required', 'explicit_execution_approval_required'],
            'runtime_bound': False, 'execution_approved': False, 'remote_files_written': False,
            'asset_imported': False, 'blender_started': False, 'render_started': False,
            'inspector_sources': {n: digest((ROOT/n).read_bytes()) for n in ('tools/integration/model_asset_acceptance_review.py', 'tools/integration/model_scene_build_review.py', 'tools/integration/model_asset_update_payload.py')},
        }
        request = {'review': review, 'readonly_probe': remote_probe(), 'activity_probe': ACTIVITY,
                   'protected_inputs': config['manifest']['evidence_hashes'], 'sources': config['manifest']['sources'],
                   'lock_inode': config['lock_inode']}
        (folder/'inspect-request.json').write_text(json.dumps(request, sort_keys=True, indent=2), encoding='utf-8')
        review['inspect_request_sha256'] = digest((folder/'inspect-request.json').read_bytes())
        target = folder/'review.json'
        target.write_text(json.dumps(review, sort_keys=True, indent=2), encoding='utf-8')
        return {'review': str(target), 'review_sha256': digest(target.read_bytes()), 'inputs': review['inputs'], 'blockers': review['blockers'], 'execution_approved': False}


HOST = r'''
import base64,contextlib,fcntl,hashlib,io,json,os,subprocess,sys
from pathlib import Path
cfg=json.load(sys.stdin);phase='readonly_runtime_probe'
def require(value):
 if not value:raise ValueError('asset_window_readonly_guard_rejected')
def run(args):return subprocess.check_output(args,text=True,stderr=subprocess.PIPE,timeout=90).strip()
try:
 output=io.StringIO()
 with contextlib.redirect_stdout(output):exec(cfg['readonly_probe'],{})
 observed=json.loads(output.getvalue());review=cfg['review']
 require(observed['actual_runtime']==review['expected_runtime'])
 require(observed['compose_sha256']==review['compose_sha256'])
 phase='original_lock_and_model_activity'
 require(observed['lock']['inode']==cfg['lock_inode'])
 lock=Path(observed['app_data_mount']['Source'])/'.room_animation_gpu.lock'
 with lock.open('r') as stream:
  require(os.fstat(stream.fileno()).st_ino==cfg['lock_inode'])
  fcntl.flock(stream.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
 ids=run(['docker','ps','-q','--filter','label=com.docker.compose.service=app-server']).split();require(len(ids)==1)
 encoded=base64.b64encode(json.dumps(cfg['protected_inputs']).encode()).decode()
 activity=json.loads(run(['docker','exec',ids[0],'/usr/bin/python3','-B','-c',cfg['activity_probe'],encoded]))
 require(activity['evidence_hashes']==cfg['protected_inputs'])
 phase='sources_gates_and_upload_activity'
 code='import hashlib,json,os;from pathlib import Path;print(json.dumps({"gates":{n:os.getenv(n)=="1" for n in '+repr(review['required_closed_gates'])+'},"sources":{n:hashlib.sha256((Path("/app")/n).read_bytes()).hexdigest() for n in '+repr(list(cfg['sources']))+'},"pending_uploads":[p.parent.name for p in Path("/app/data/uploaded_assets").glob("asset-*/record.json") if json.loads(p.read_text()).get("status") in ("uploading","validating")]}))'
 extra=json.loads(run(['docker','exec',ids[0],'/usr/bin/python3','-B','-c',code]))
 require(extra['sources']==cfg['sources'] and not any(extra['gates'].values()))
 a=activity['activity'];budget=review['cpu_budget'];blockers=[]
 if a['active_tasks'] or a['invalid_status_files'] or a['render_processes']:blockers.append('active_or_invalid_project_tasks')
 if extra['pending_uploads']:blockers.append('active_uploads')
 if observed['gpu_pids'] or not observed['gpu_query_ok']:blockers.append('gpu_busy_or_probe_failed')
 if observed['free_bytes']<budget['minimum_free_bytes']:blockers.append('insufficient_disk')
 if observed['memory'].get('available_bytes',0)<budget['memory_limit_bytes']+2*1024**3:blockers.append('insufficient_available_memory')
 if not observed['lock_writable_in_container']:blockers.append('cpu_lock_not_writable_in_container')
 if not observed['blender'].startswith('Blender 4.2.'):blockers.append('blender_version_differs')
 result={'readonly':True,'runtime_verified':True,'sources_verified':True,'closed_gates_verified':True,'protected_inputs_verified':True,'activity':a,'runtime':observed,'blockers':blockers,'remote_files_written':False,'asset_imported':False,'blender_started':False,'render_started':False}
 print(json.dumps(result),flush=True)
except BaseException as exc:
 print(json.dumps({'readonly':True,'failed_stage':phase,'exception_type':type(exc).__name__,'command_exit_code':getattr(exc,'returncode',None),'remote_files_written':False,'render_started':False}),flush=True);sys.exit(2)
'''


def configuration(path, expected):
    review = checked(path, expected)
    for name, entry in review['inputs'].items():
        if Path(name).name != name:
            raise ValueError('Invalid input path')
        raw = (Path(path).parent/name).read_bytes()
        if digest(raw) != entry['sha256'] or len(raw) != entry['size_bytes']:
            raise ValueError('Acceptance input changed')
    for name, expected_sha in review['inspector_sources'].items():
        if digest((ROOT/name).read_bytes()) != expected_sha:
            raise ValueError('Inspector source changed')
    return review, checked(Path(path).parent/'inspect-request.json', review['inspect_request_sha256'])


def inspect(path, expected):
    review, request = configuration(path, expected)
    if request['review'] != {k: v for k, v in review.items() if k != 'inspect_request_sha256'}:
        raise ValueError('Inspection binding differs')
    folder = Path(path).parent/('inspect-'+uuid.uuid4().hex);folder.mkdir()
    with bind_context(sink=JsonlSink(folder/'operations')), stage('model.asset.acceptance', 'readonly_runtime_inspection'):
        reply = subprocess.run(['ssh','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-p','7777','zhaojy@172.25.76.201','python3 -B -c '+shlex.quote(HOST)], input=json.dumps(request), stdout=subprocess.PIPE, text=True, encoding='utf-8', timeout=180)
        try: result = json.loads(reply.stdout)
        except ValueError: result = {'readonly': True, 'outcome': 'unknown', 'remote_files_written': False}
        target = folder/'runtime.json';target.write_text(json.dumps(result, indent=2), encoding='utf-8')
        if reply.returncode or result.get('runtime_verified') is not True:
            raise RuntimeError('Read-only inspection stopped; inspect '+str(target)+'; no automatic retry')
        return {'report': str(target), 'runtime_sha256': digest(target.read_bytes()), 'runtime_blockers': result['blockers'], 'review_sha256': expected, 'execution_approved': False, 'remote_files_written': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--prepare', action='store_true');group.add_argument('--inspect-runtime', action='store_true')
    parser.add_argument('--review', type=Path);parser.add_argument('--review-sha')
    args = parser.parse_args()
    if args.inspect_runtime and not (args.review and args.review_sha):parser.error('Pinned review required')
    print(json.dumps(prepare() if args.prepare else inspect(args.review,args.review_sha), indent=2), flush=True)


if __name__ == '__main__':main()
