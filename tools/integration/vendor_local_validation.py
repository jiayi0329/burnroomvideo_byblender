"""Prepare or perform one selected-scene local source validation, never formal import."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import getpass
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import sys
import uuid

from backend.services import vendor_cloud as cloud, model_assets as assets
from render_engine.jobs.operation_logging import JsonlSink, bind_context, stage
from tools.integration.vendor_cloud_probe import readonly_environment

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ('tools/integration/vendor_local_validation.py','tools/integration/vendor_cloud_probe.py',
           'backend/services/vendor_cloud.py','backend/services/model_assets.py',
           'backend/services/model_point_adapter.py','render_engine/geometry/room_source_io.py',
           'render_engine/jobs/operation_logging.py')
PROBE = ROOT/'release/out/vendor-cloud-probe/probe-53164134a175480eb702b393e4c1b351/readonly-report.json'
PROBE_SHA = '724712a34795790653e7cfe56408e61454c35db504f308d481a8e0f5e44e3cd3'
PREVIEW = ROOT/'release/out/vendor-scene-preview/preview-c69236b5e6bb40b49dd9fb11854130ce/preview-report.json'


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))


def prepare(output_root=ROOT/'release/out/vendor-local-validation'):
    if digest(PROBE) != PROBE_SHA:raise ValueError('Original metadata proof changed')
    probe, preview = read(PROBE), read(PREVIEW)
    expected = {'scene_code':'KK-Y1RwtQm8g89','files':['mesh.mtl','mesh.obj','texture1.jpg'],
                'point_count':3,'point_schema':'scanner_pose_device_v1','download_hosts':['4dkk.4dage.com']}
    if not probe.get('probe_passed') or any(probe['scene'].get(k) != v for k,v in expected.items()):
        raise ValueError('Selected source metadata differs')
    if preview.get('scene_code') != expected['scene_code'] or not preview.get('preview_ready'):
        raise ValueError('Selected preview proof differs')
    evidence={str(PROBE):PROBE_SHA,str(PREVIEW):digest(PREVIEW)}
    for image in preview['images']:
        if Path(image['file']).name != image['file']:raise ValueError('Unexpected image path')
        path=PREVIEW.parent/image['file']
        if digest(path) != image['sha256']:raise ValueError('Selected preview image changed')
        evidence[str(path)]=image['sha256']
    return write_selected_plan(expected,evidence,output_root)


def write_selected_plan(expected,evidence,output_root,expected_obj_sha=None):
    folder=Path(output_root).resolve()/('review-'+uuid.uuid4().hex);folder.mkdir(parents=True)
    with bind_context(sink=JsonlSink(folder/'operations')),stage('vendor.local_validation','prepare_selected_scene'):
        plan={'scope':'single_scene_local_download_and_validation_only','scene':expected,
            'metadata_query_sequence':['/scene/getSceneList','/scene/getSceneObj','/scene/getScenePointInfo'],
            'maximum_model_link_queries':1,
            'scene_selected_by_user':True,'sources':{n:digest(ROOT/n) for n in SOURCES},
            'evidence_sha256':evidence,'maximum_model_bytes':cloud.MAX_TOTAL,'minimum_free_bytes':8*cloud.MAX_TOTAL,
            'maximum_model_files':3,'maximum_download_attempts':1,
            'asset_registration_authorized':False,'cpu_build_authorized':False,'gpu_authorized':False,
            'production_change_authorized':False,'automatic_retry':False}
        if expected_obj_sha:plan['expected_obj_sha256']=expected_obj_sha
        path=folder/'plan.json';path.write_text(json.dumps(plan,indent=2),encoding='utf-8')
        return {'plan':str(path),'plan_sha256':digest(path),'scene_code':expected['scene_code'],'remote_files_written':False}


def prepare_selected(selection_root,scene_code,output_root=ROOT/'release/out/vendor-local-validation'):
    root=Path(selection_root).resolve();cloud.scene_code(scene_code)
    metadata=root/'selected-metadata.json';comparison=root/'comparison.json'
    selected=read(metadata);rows=read(comparison)
    if len(rows)!=1 or rows[0].get('scene_code')!=scene_code or selected.get('scene_code')!=scene_code:
        raise ValueError('Explicit selected scene differs')
    expected={key:selected[key] for key in ('scene_code','files','point_count','point_schema','download_hosts')}
    if (sorted(expected['files'])!=['mesh.mtl','mesh.obj','texture1.jpg'] or expected['download_hosts']!=['4dkk.4dage.com']
        or type(expected['point_count']) is not int or expected['point_count']<1 or expected['point_schema']!='scanner_pose_device_v1'):
        raise ValueError('Selected source scope unsupported')
    obj=root/(scene_code+'.obj');obj_sha=digest(obj)
    if obj_sha!=rows[0].get('obj_sha256'):raise ValueError('Selected OBJ changed')
    preview_path=(root/rows[0]['gallery']).parent/'preview-report.json'
    if not preview_path.resolve().is_relative_to(root):raise ValueError('Preview outside selected root')
    preview=read(preview_path)
    if preview.get('scene_code')!=scene_code or preview.get('preview_ready') is not True:raise ValueError('Preview not verified')
    evidence={str(p):digest(p) for p in (metadata,comparison,obj,preview_path)}
    for image in preview['images']:
        if Path(image['file']).name!=image['file']:raise ValueError('Unsafe preview filename')
        image_path=preview_path.parent/image['file']
        if digest(image_path)!=image['sha256']:raise ValueError('Selected preview changed')
        evidence[str(image_path)]=image['sha256']
    return write_selected_plan(expected,evidence,output_root,obj_sha)


def configuration(path, expected_sha):
    path=Path(path).resolve()
    if digest(path) != expected_sha:raise ValueError('Plan changed')
    plan=read(path)
    if 'expected_obj_sha256' in plan and not re.fullmatch('[a-f0-9]{64}',plan['expected_obj_sha256']):raise ValueError('Invalid selected OBJ fingerprint')
    expected_sequence=['/scene/getSceneList','/scene/getSceneObj','/scene/getScenePointInfo']
    if plan.get('target_recovery'):
        evidence=plan['target_recovery'];diagnostic=read(evidence['diagnostic_report'])
        if (plan['evidence_sha256'].get(evidence['diagnostic_report'])!=digest(evidence['diagnostic_report'])
            or diagnostic.get('query_scope')!='selected_scene_metadata_only'
            or diagnostic.get('scene_code')!=plan['scene']['scene_code']
            or diagnostic.get('all_read_apis_accepted') is not True
            or [x['endpoint'] for x in diagnostic.get('checks',[])]!=['/scene/getSceneObj','/scene/getScenePointInfo']
            or any(x.get('accepted') is not True for x in diagnostic['checks'])):
            raise ValueError('Selected-scene diagnostic binding invalid')
        expected_sequence=expected_sequence[1:]
    if (plan.get('scope') != 'single_scene_local_download_and_validation_only' or plan.get('maximum_download_attempts') != 1
            or plan.get('maximum_model_files') != 3 or plan.get('maximum_model_bytes') != cloud.MAX_TOTAL
            or plan.get('minimum_free_bytes') != 8*cloud.MAX_TOTAL or plan.get('scene_selected_by_user') is not True
            or plan.get('metadata_query_sequence') != expected_sequence
            or plan.get('maximum_model_link_queries') != 1
            or plan.get('automatic_retry') is not False or set(plan['sources']) != set(SOURCES)
            or any(plan.get(n) is not False for n in ('asset_registration_authorized','cpu_build_authorized','gpu_authorized','production_change_authorized'))):
        raise ValueError('Local-only scope changed')
    for name,sha in plan['sources'].items():
        if digest(ROOT/name) != sha:raise ValueError('Source changed')
    for name,sha in plan['evidence_sha256'].items():
        if digest(name) != sha:raise ValueError('Selected scene evidence changed')
    if (path.parent/'execution-requested.json').exists():raise ValueError('Already attempted; inspect original report, no retry')
    return path,plan


def prepare_selected_recovery(selection_root,scene,failed_path,failed_sha,diagnostic_path,diagnostic_sha,
                              output_root=ROOT/'release/out/vendor-local-validation'):
    failure=Path(failed_path).resolve();diagnostic=Path(diagnostic_path).resolve()
    if digest(failure)!=failed_sha or digest(diagnostic)!=diagnostic_sha:raise ValueError('Recovery evidence changed')
    failed=read(failure);checked=read(diagnostic)
    original=failure.parent.parent/'plan.json';marker=original.parent/'execution-requested.json'
    if (failure!=original.parent/'candidate/validation-report.json' or failed.get('scene_code')!=scene
        or failed.get('plan_sha256')!=digest(original) or read(marker).get('plan_sha256')!=digest(original)
        or failed.get('error_code')!='vendor_request_failed' or failed.get('validation_passed') is not False
        or failed.get('downloaded_source_files')!=[] or failed.get('model_downloaded') is not False
        or any(failed.get(k) is not False for k in ('asset_registered','blender_started','render_started','production_modified'))):
        raise ValueError('Only proven no-download request failure eligible')
    if (failure.parent/'source').exists() or (failure.parent/'scan.zip').exists():raise ValueError('Source already exists')
    if checked.get('scene_code')!=scene or checked.get('query_scope')!='selected_scene_metadata_only' or checked.get('all_read_apis_accepted') is not True:
        raise ValueError('Successful exact-scene diagnosis required')
    result=prepare_selected(selection_root,scene,output_root)
    path=Path(result['plan']);plan=read(path)
    if plan['scene']!=read(original)['scene'] or plan.get('expected_obj_sha256')!=read(original).get('expected_obj_sha256'):
        raise ValueError('Original selected scope differs')
    plan['metadata_query_sequence']=['/scene/getSceneObj','/scene/getScenePointInfo']
    plan['target_recovery']={'diagnostic_report':str(diagnostic),'original_marker_preserved':True,'reason':'selected_scene_apis_verified_list_preflight_failed'}
    plan['evidence_sha256'].update({str(p):digest(p) for p in (failure,diagnostic,original,marker)})
    path.write_text(json.dumps(plan,indent=2),encoding='utf-8')
    configuration(path,digest(path))
    return {**result,'plan_sha256':digest(path),'automatic_retry':False,'original_marker_preserved':True}


def prepare_recovery(failed_report,failed_sha,diagnostic_report,diagnostic_sha,output_root=ROOT/'release/out/vendor-local-validation'):
    """New manually invoked attempt only after a proven no-download failure and read diagnosis."""
    failed_report=Path(failed_report).resolve();diagnostic_report=Path(diagnostic_report).resolve()
    if digest(failed_report) != failed_sha or digest(diagnostic_report) != diagnostic_sha:
        raise ValueError('Recovery evidence SHA differs')
    failed,diagnostic=read(failed_report),read(diagnostic_report)
    original=failed_report.parent.parent/'plan.json';marker=original.parent/'execution-requested.json'
    if failed_report != original.parent/'candidate/validation-report.json':raise ValueError('Owned failure report required')
    original_sha=digest(original);old=read(original)
    aligned_sequence=['/scene/getSceneList','/scene/getSceneObj','/scene/getScenePointInfo']
    if (failed.get('vendor_diagnostic',{}).get('vendor_code') == 1003
            and old.get('metadata_query_sequence') == aligned_sequence):
        raise ValueError('Aligned sequence already rejected with 1003; stop for vendor review')
    if (failed.get('plan_sha256') != original_sha or read(marker).get('plan_sha256') != original_sha
            or failed.get('validation_passed') is not False or failed.get('error_code') != 'vendor_api_rejected'
            or failed.get('downloaded_source_files') != [] or failed.get('model_downloaded') is not False
            or any(failed.get(k) is not False for k in ('asset_registered','blender_started','render_started','production_modified'))):
        raise ValueError('Only proven no-download vendor rejection is eligible')
    if (failed_report.parent/'source').exists() or (failed_report.parent/'scan.zip').exists():
        raise ValueError('Source files already exist; inspect before a new attempt')
    endpoints=['/scene/getSceneList','/scene/getSceneObj','/scene/getScenePointInfo']
    checks=diagnostic.get('checks',[])
    if (diagnostic.get('scope') != 'vendor_api_readonly_diagnosis' or diagnostic.get('all_read_apis_accepted') is not True
            or diagnostic.get('scene_code') != failed.get('scene_code') or diagnostic.get('scene_code') != old['scene']['scene_code']
            or [x.get('endpoint') for x in checks] != endpoints
            or any(x.get('accepted') is not True or x.get('http_status') != 200 for x in checks)
            or any(diagnostic.get(k) is not False for k in ('model_downloaded','asset_registered','production_modified','render_started'))):
        raise ValueError('Matching successful read-only diagnosis required')
    report=prepare(output_root);target=Path(report['plan']);plan=read(target)
    with bind_context(sink=JsonlSink(target.parent/'operations')),stage('vendor.local_validation','bind_manual_recovery_evidence'):
        for key in ('scope','scene','maximum_model_bytes','minimum_free_bytes','maximum_model_files','maximum_download_attempts',
                    'asset_registration_authorized','cpu_build_authorized','gpu_authorized','production_change_authorized','automatic_retry'):
            if plan[key] != old.get(key):raise ValueError('Recovery scope differs')
        plan['recovery']={'scope':'manual_new_attempt_after_no_download_rejection',
            'original_plan_sha256':original_sha,'failure_report_sha256':failed_sha,
            'diagnostic_report_sha256':diagnostic_sha,'original_marker_preserved':True,
            'previous_root_cause_confirmed':False,
            'sequence_alignment_experiment':old.get('metadata_query_sequence') != plan['metadata_query_sequence']}
        plan['evidence_sha256'].update({str(original):original_sha,str(marker):digest(marker),
                                       str(failed_report):failed_sha,str(diagnostic_report):diagnostic_sha})
        target.write_text(json.dumps(plan,indent=2),encoding='utf-8')
        configuration(target,digest(target))
        return {**report,'plan_sha256':digest(target),'original_marker_preserved':True,'same_scope':True,'automatic_retry':False}


@contextmanager
def selected_host(hosts):
    old=os.environ.get('DK_DOWNLOAD_HOSTS')
    try:
        os.environ['DK_DOWNLOAD_HOSTS']=','.join(hosts)
        yield
    finally:
        if old is None:os.environ.pop('DK_DOWNLOAD_HOSTS',None)
        else:os.environ['DK_DOWNLOAD_HOSTS']=old


def verify_read_preflight():
    """Match the diagnostic's first read; this is not a retry or a claimed vendor workaround."""
    value=cloud.vendor_json('/scene/getSceneList',{'pageNum':1,'pageSize':1})
    cloud.require(isinstance(value,dict) and isinstance(value.get('list'),list), 'vendor_response_invalid',502)
    return {'endpoint':'/scene/getSceneList','accepted':True,'http_status':200}


def execute(path,expected_sha,secret):
    path,plan=configuration(path,expected_sha)
    cloud.require(isinstance(secret,str) and bool(secret.strip()) and not any(c in secret for c in '\r\n'), 'vendor_authorization_invalid')
    if shutil.disk_usage(path.parent).free < plan['minimum_free_bytes']:raise ValueError('Insufficient local disk')
    with (path.parent/'execution-requested.json').open('x',encoding='utf-8') as stream:
        json.dump({'scope':plan['scope'],'plan_sha256':expected_sha,'automatic_retry':False},stream)
    folder=path.parent/'candidate';folder.mkdir()
    result={'scope':plan['scope'],'scene_code':plan['scene']['scene_code'],'model_downloaded':False,
            'asset_registered':False,'blender_started':False,'render_started':False,'production_modified':False,
            'automatic_retry':False,'plan_sha256':expected_sha}
    trace='vendor-candidate-'+uuid.uuid4().hex;result['trace_id']=trace
    with readonly_environment(secret),selected_host(plan['scene']['download_hosts']), \
         bind_context(trace_id=trace,sink=JsonlSink(folder/'operations')):
        try:
            with stage('vendor.local_validation','same_authorization_read_preflight'):
                if plan.get('target_recovery'):
                    result['read_preflight']={'scope':'prior_selected_scene_diagnostic_only','live_list_query':False}
                else:result['read_preflight']=verify_read_preflight()
            bundle, inventory=cloud.fetch_scan_bundle(plan['scene']['scene_code'],folder,expected=plan['scene'])
            result['model_downloaded']=True
            if plan.get('expected_obj_sha256'):
                obj_entry=next(item for item in inventory if item['path'].lower().endswith('.obj'))
                if obj_entry['sha256']!=plan['expected_obj_sha256']:raise ValueError('Selected OBJ bytes changed since preview')
            with stage('vendor.local_validation','validate_actual_source_bundle'):
                validation=folder/'validation';validation.mkdir()
                files,summary=assets.validate_zip(bundle,validation)
                points=read(validation/'files/points.json')
                mapped=cloud.adapt(points)
                cloud.require(len(mapped['points']) == plan['scene']['point_count'] and mapped['source_schema'] == plan['scene']['point_schema'],
                              'vendor_source_metadata_changed',409)
                for item in files:
                    if digest(validation/'files'/item['path']) != item['sha256']:raise ValueError('Extracted source changed')
                result.update(validation_passed=True,source_inventory=inventory,validated_files=files,
                    summary=summary,point_count=len(mapped['points']),point_schema=mapped['source_schema'],
                    bundle={'path':str(bundle),'sha256':digest(bundle),'bytes':bundle.stat().st_size},
                    source_directory=str(folder/'source'),units_verified=False,spatial_approved=False)
        except Exception as error:
            result.update(validation_passed=False,error_code=error.code if isinstance(error,assets.AssetError) else 'vendor_local_validation_failed',
                          exception_type=type(error).__name__)
            if isinstance(error,(cloud.VendorResponseError,cloud.VendorRequestError)):result['vendor_diagnostic']=error.diagnostic
    result['downloaded_source_files']=[{'file':p.name,'bytes':p.stat().st_size} for p in sorted((folder/'source').glob('*')) if p.is_file()]
    target=folder/'validation-report.json';target.write_text(json.dumps(result,indent=2),encoding='utf-8')
    return {'report':str(target),'report_sha256':digest(target),**result}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--prepare',action='store_true');mode.add_argument('--execute-local-validation',action='store_true')
    mode.add_argument('--prepare-selected',action='store_true')
    mode.add_argument('--prepare-selected-recovery',action='store_true')
    mode.add_argument('--prepare-recovery',action='store_true')
    parser.add_argument('--allow-network',action='store_true')
    parser.add_argument('--plan',type=Path);parser.add_argument('--plan-sha')
    parser.add_argument('--selection-root',type=Path);parser.add_argument('--scene-code')
    parser.add_argument('--failed-report',type=Path);parser.add_argument('--failed-sha')
    parser.add_argument('--diagnostic-report',type=Path);parser.add_argument('--diagnostic-sha')
    args=parser.parse_args(argv)
    if args.prepare_selected_recovery:
        if not all((args.selection_root,args.scene_code,args.failed_report,args.failed_sha,args.diagnostic_report,args.diagnostic_sha)):
            parser.error('Selected source, original failure and exact-scene diagnostic required')
        print(json.dumps(prepare_selected_recovery(args.selection_root,args.scene_code,args.failed_report,args.failed_sha,
                         args.diagnostic_report,args.diagnostic_sha),indent=2),flush=True);return 0
    if args.prepare_selected:
        if not args.selection_root or not args.scene_code:parser.error('Explicit selected evidence and scene required')
        print(json.dumps(prepare_selected(args.selection_root,args.scene_code),indent=2),flush=True);return 0
    if args.prepare:
        print(json.dumps(prepare(),indent=2),flush=True);return 0
    if args.prepare_recovery:
        if not all((args.failed_report,args.failed_sha,args.diagnostic_report,args.diagnostic_sha)):
            parser.error('Pinned original failure and successful diagnosis required')
        print(json.dumps(prepare_recovery(args.failed_report,args.failed_sha,args.diagnostic_report,args.diagnostic_sha),indent=2),flush=True);return 0
    if not (args.allow_network and args.plan and args.plan_sha):parser.error('Pinned plan and --allow-network required')
    try:
        configuration(args.plan,args.plan_sha)
        if not sys.stdin.isatty():raise ValueError('Interactive terminal required')
        secret=getpass.getpass('Authorization code (hidden; Enter cancels): ')
        if not secret:
            print(json.dumps({'cancelled':True,'request_sent':False}),flush=True);return 0
        result=execute(args.plan,args.plan_sha,secret)
        print(json.dumps(result,indent=2,ensure_ascii=True),flush=True)
        return 0 if result['validation_passed'] else 2
    except (Exception,KeyboardInterrupt):
        print(json.dumps({'error_code':'vendor_local_validation_stopped','automatic_retry':False}),flush=True);return 2


if __name__=='__main__':sys.exit(main())
