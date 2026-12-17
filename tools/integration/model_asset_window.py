"""Prepare or explicitly execute an environment-only asset window, never uploads."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shlex
import subprocess
import uuid
import os

from render_engine.jobs.operation_logging import bind_context, JsonlSink, stage
from tools.integration.model_asset_acceptance_review import configuration as review_configuration, checked, ROOT, GATES
from tools.integration.model_asset_window_payload import HOST

SOURCES = ('tools/integration/model_asset_window.py','tools/integration/model_asset_window_payload.py',
           'tools/integration/model_asset_acceptance_review.py','tools/integration/model_asset_update_payload.py',
           'tools/integration/v15_deploy_payload.py','tools/integration/v15_backup_payload.py',
           'frontend/local/asset-acceptance-guard.ts','frontend/vite.asset-acceptance.config.ts',
           'frontend/playwright.asset-acceptance.config.ts','frontend/acceptance-tests/model-asset-window.spec.ts',
           'frontend/tsconfig.acceptance.json',
           'frontend/local/model-asset-proxy.ts','frontend/local/readonly-proxy.ts',
           'frontend/src/features/resources/ModelAssetLibrary.tsx',
           'frontend/src/features/resources/SpatialConfiguration.tsx',
           'frontend/src/features/resources/SpatialReview.tsx','frontend/src/features/resources/SceneBuild.tsx',
           'frontend/src/features/resources/UploadedRoomProcessing.tsx','frontend/src/features/resources/modelAssets.ts')


def sha(raw):return hashlib.sha256(raw).hexdigest()


def overrides(image, opened):
    import re
    if not re.fullmatch(r'burnroom-app:[A-Za-z0-9_.-]+', image):raise ValueError('Invalid image tag')
    return 'services:\n  app-server:\n    image: '+image+'\n    environment:\n'+''.join('      '+name+': "'+('1' if opened and name.startswith('MODEL_') else '0')+'"\n' for name in GATES)


def identifier(prefix, key):return prefix+sha(key.encode())[:32]


def remote_directory(working_dir, window_id):
    path=PurePosixPath(working_dir)
    if not path.is_absolute() or '\\' in working_dir or len(window_id)!=32 or any(c not in '0123456789abcdef' for c in window_id):
        raise ValueError('Absolute POSIX runtime directory and window ID required')
    return str(path.parent/('model-asset-window-'+window_id))


def browser_scope(review, folder, window_id):
    keys={name:uuid.uuid4().hex for name in ('scan','glb','spatial','review','build')}
    ids={'scan':identifier('asset-',keys['scan']),'glb':identifier('asset-',keys['glb']),
         'spatial':identifier('spatial-',keys['spatial']),'review':identifier('review-',keys['review']),'build':identifier('build-',keys['build'])}
    inputs={name: {**entry,'path':str((folder.parent/name).resolve())} for name,entry in review['inputs'].items()}
    payloads={kind:{'filename':filename,'kind':'scan_zip' if kind=='scan' else 'preview_glb','size_bytes':inputs[filename]['size_bytes'],'sha256':inputs[filename]['sha256']} for kind,filename in [('scan','scan-compatibility.zip'),('glb','preview-only.glb')]}
    spatial=review['spatial_configuration']
    boundary={'polygon':spatial['polygon'],'coordinate_basis':'raw_obj_xy','units':'metres','confirmed':True}
    context={'confirmed':True,'height_basis':'engineering_assumption','floor_z_m':spatial['floor_z_m'],'roof_z_m':spatial['roof_z_m'],
             'boundary_tolerance_m':spatial['boundary_tolerance_m'],'ignition_point_id':spatial['reference_point_id']}
    build={'version':ids['spatial'],'review_id':ids['review'],'confirmed':True}
    base='/api/model-assets/'+ids['scan'];version=base+'/spatial-versions/'+ids['spatial']
    operations=[]
    for name in ('scan','glb'):
        operations += [{'id':name+'_reserve','method':'POST','path':'/api/model-assets','key':keys[name],'json':payloads[name],'response_id':ids[name],'response_field':'asset_id'},
                       {'id':name+'_upload','method':'PUT','path':'/api/model-assets/'+ids[name]+'/content','bytes_sha256':payloads[name]['sha256'],'size_bytes':payloads[name]['size_bytes'],'response_id':ids[name],'response_field':'asset_id'}]
    operations += [
        {'id':'spatial_preview','method':'POST','path':base+'/spatial-preview','json':boundary},
        {'id':'spatial_save','method':'POST','path':base+'/spatial-versions','key':keys['spatial'],'json':boundary,'response_id':ids['spatial'],'response_field':'version'},
        {'id':'spatial_review','method':'POST','path':version+'/reviews','key':keys['review'],'json':context,'response_id':ids['review'],'response_field':'review_id'},
        {'id':'cpu_build','method':'POST','path':base+'/scene-builds','key':keys['build'],'json':build,'response_id':ids['build'],'response_field':'job_id'},
        {'id':'glb_delete','method':'DELETE','path':'/api/model-assets/'+ids['glb'],'json':{'confirm_delete':True}}]
    return {'schema_version':1,'window_id':window_id,'api_target':'http://172.25.76.201:8000','origin':'http://127.0.0.1:5183',
            'expires_after_seconds':3600,'keys':keys,'ids':ids,'inputs':inputs,'payloads':payloads,
            'boundary':boundary,'context':context,'build':build,'operations':operations,
            'ledger_directory':str((folder/'browser-ledger').resolve()),'window_receipt':str((folder/'open-receipt.json').resolve()),
            'disabled_file':str((folder/'browser-disabled.json').resolve())}


def prepare(review_path, review_sha, runtime_path, runtime_sha):
    review,request=review_configuration(review_path,review_sha)
    observed=checked(runtime_path,runtime_sha)
    if not all(observed.get(n) is True for n in ('readonly','runtime_verified','sources_verified','closed_gates_verified','protected_inputs_verified')) or observed['blockers']:
        raise ValueError('Passed readonly runtime required')
    actual=observed['runtime']
    if actual['actual_runtime']!=review['expected_runtime'] or actual['compose_sha256']!=review['compose_sha256']:
        raise ValueError('Runtime/Compose differs')
    if not review['spatial_configuration']['requires_user_confirmation'] or review['cpu_budget']['render_frames']!=0:
        raise ValueError('Invalid spatial/render scope')
    window_id=uuid.uuid4().hex;folder=Path(review_path).parent/('window-review-'+window_id);folder.mkdir()
    with bind_context(sink=JsonlSink(folder/'operations')),stage('model.asset.window','prepare_bound_review_only'):
        runtime={**actual['actual_runtime'],'compose_files':','.join(actual['actual_runtime']['compose_files'])}
        scope=browser_scope(review,folder,window_id)
        cfg={'manifest':{'runtime':runtime,'compose_sha256':actual['compose_sha256'],'sources':request['sources'],
                         'evidence_hashes':request['protected_inputs'],'base_image_tag':runtime['image']},
             'window_id':window_id,'python':'/usr/bin/python3','gates':list(GATES),'activity_probe':request['activity_probe'],
             'budget':review['cpu_budget'],'lock_inode':actual['lock']['inode'],
             'remote_directory':remote_directory(runtime['working_dir'],window_id),
             'overrides':{'open.yml':overrides(runtime['image'],True),'close.yml':overrides(runtime['image'],False)}}
        for name,value in [('window-config.json',cfg),('browser-scope.json',scope)]:
            (folder/name).write_text(json.dumps(value,sort_keys=True,indent=2),encoding='utf-8')
        (folder/'host.py').write_text(HOST,encoding='utf-8')
        plan={'schema_version':1,'scope':'limited_model_asset_window_and_one_cpu_build',
              'window_id':window_id,'source_review_sha256':review_sha,'runtime_report_sha256':runtime_sha,
              'materials':{n:sha((folder/n).read_bytes()) for n in ('window-config.json','browser-scope.json','host.py')},
              'sources':{n:sha((ROOT/n).read_bytes()) for n in SOURCES},
              'limits':review['proposed_limits'],'spatial_configuration':review['spatial_configuration'],
              'expected_image_id':runtime['image_id'],'compose_files':runtime['compose_files'].split(','),
              'execution_approved':False,'gpu_authorized':False,'database_authorized':False,'build_image_authorized':False,
              'app_server_environment_recreation_required':True,'private_browser_origin':scope['origin']}
        target=folder/'plan.json';target.write_text(json.dumps(plan,sort_keys=True,indent=2),encoding='utf-8')
        return {'plan':str(target),'plan_sha256':sha(target.read_bytes()),'window_id':window_id,'execution_approved':False,'cpu_builds':1,'allowed_browser_writes':len(scope['operations'])}


def repair_initial_path_failure(path, expected, receipt_path, receipt_sha, kind='path'):
    """New one-shot envelope only; preserve already reviewed keys, IDs and operations."""
    path=Path(path).resolve();old=checked(path,expected);failure=checked(receipt_path,receipt_sha)
    if Path(receipt_path).resolve()!=path.parent/'open-receipt.json':raise ValueError('Owned opening failure receipt required')
    required_phase='initial' if kind=='path' else 'verify_actual_runtime_sources_and_inputs'
    events=failure.get('events')
    events_valid=events==[] if kind=='path' else isinstance(events,list) and len(events)==1 and events[0].get('stage')==required_phase and failure.get('exception_type')=='NameError'
    if kind not in ('path','import'):raise ValueError('Unsupported repair kind')
    if (failure.get('failed_stage')!=required_phase or failure.get('transition_attempted') is not False
        or failure.get('window_configured') is not False or not events_valid or failure.get('mode')!='open' or failure.get('http_checks') not in (None,[])
        or any(failure.get(n) is not False for n in ('gpu_used','render_started','asset_imported','cpu_build_started','database_modified'))):
        raise ValueError('Only a proven initial no-transition failure is eligible')
    if (path.parent/'browser-execution-requested.json').exists() or (path.parent/'close-execution-requested.json').exists():raise ValueError('Other execution already requested; inspect first')
    if old['scope']!='limited_model_asset_window_and_one_cpu_build' or set(old['sources'])!=set(SOURCES):raise ValueError('Original scope differs')
    for name,h in old['materials'].items():
        if Path(name).name!=name or sha((path.parent/name).read_bytes())!=h:raise ValueError('Original material changed')
    allowed={'tools/integration/model_asset_window.py'}
    if kind=='import':
        old_host=(path.parent/'host.py').read_text(encoding='utf-8')
        if old_host!=HOST.replace('import base64,fcntl,','import fcntl,',1):
            raise ValueError('Remote payload difference is not exactly the missing base64 import')
        allowed.add('tools/integration/model_asset_window_payload.py')
    for name,h in old['sources'].items():
        if name not in allowed and sha((ROOT/name).read_bytes())!=h:raise ValueError('Other reviewed source changed')
    cfg=json.loads((path.parent/'window-config.json').read_text(encoding='utf-8'))
    scope=json.loads((path.parent/'browser-scope.json').read_text(encoding='utf-8'))
    corrected=remote_directory(cfg['manifest']['runtime']['working_dir'],cfg['window_id'])
    if kind=='path' and ('\\' not in cfg['remote_directory'] or cfg['remote_directory'].replace('\\','/')!=corrected):
        raise ValueError('Failure is not the reviewed Windows separator defect')
    if kind=='import' and cfg['remote_directory']!=corrected:raise ValueError('Unreviewed remote directory difference')
    if Path(scope['ledger_directory']).exists() or Path(scope['disabled_file']).exists():raise ValueError('Browser state already exists; no envelope repair')
    for entry in scope['inputs'].values():
        raw=Path(entry['path']).read_bytes()
        if sha(raw)!=entry['sha256'] or len(raw)!=entry['size_bytes']:raise ValueError('Input changed')
    folder=path.parent.parent/('window-'+kind+'-repair-'+uuid.uuid4().hex);folder.mkdir()
    with bind_context(sink=JsonlSink(folder/'operations')),stage('model.asset.window','repair_pretransition_'+kind+'_only'):
        cfg['remote_directory']=corrected
        for field,name in [('ledger_directory','browser-ledger'),('window_receipt','open-receipt.json'),('disabled_file','browser-disabled.json')]:scope[field]=str(folder/name)
        for name,value in [('window-config.json',cfg),('browser-scope.json',scope)]:
            (folder/name).write_text(json.dumps(value,sort_keys=True,indent=2),encoding='utf-8')
        raw_host=(path.parent/'host.py').read_bytes()
        (folder/'host.py').write_bytes(raw_host.replace(b'import fcntl,',b'import base64,fcntl,',1) if kind=='import' else raw_host)
        plan={**old,'sources':{name:sha((ROOT/name).read_bytes()) for name in SOURCES},
              'materials':{name:sha((folder/name).read_bytes()) for name in old['materials']},
              'repair':{'scope':'pretransition_'+kind+'_only_no_new_keys_or_ids','failed_plan_sha256':expected,'failure_receipt_sha256':receipt_sha}}
        target=folder/'plan.json';target.write_text(json.dumps(plan,sort_keys=True,indent=2),encoding='utf-8')
        configuration(target,sha(target.read_bytes()))
        return {'plan':str(target),'plan_sha256':sha(target.read_bytes()),'window_id':plan['window_id'],
                'same_keys_and_asset_ids':True,'remote_directory':cfg['remote_directory'],'remote_files_written':False}


def configuration(path,expected):
    path=Path(path).resolve();plan=checked(path,expected)
    if plan['scope']!='limited_model_asset_window_and_one_cpu_build' or any(plan.get(n) is not False for n in ('gpu_authorized','database_authorized','build_image_authorized')):
        raise ValueError('Window scope changed')
    if set(plan['sources'])!=set(SOURCES) or set(plan['materials'])!={'window-config.json','browser-scope.json','host.py'}:
        raise ValueError('Window material set changed')
    for name,h in plan['sources'].items():
        if sha((ROOT/name).read_bytes())!=h:raise ValueError('Reviewed source changed')
    for name,h in plan['materials'].items():
        if sha((path.parent/name).read_bytes())!=h:raise ValueError('Reviewed material changed')
    cfg=json.loads((path.parent/'window-config.json').read_text(encoding='utf-8'))
    scope=json.loads((path.parent/'browser-scope.json').read_text(encoding='utf-8'))
    if cfg['window_id']!=plan['window_id'] or scope['window_id']!=plan['window_id'] or cfg['manifest']['runtime']['image_id']!=plan['expected_image_id']:
        raise ValueError('Window identity changed')
    for name,entry in scope['inputs'].items():
        raw=Path(entry['path']).read_bytes()
        if len(raw)!=entry['size_bytes'] or sha(raw)!=entry['sha256']:raise ValueError('Input bytes changed')
    return path,plan,cfg,scope


def execute(path,expected,mode):
    path,plan,cfg,scope=configuration(path,expected)
    marker=path.parent/(mode+'-execution-requested.json')
    if marker.exists():raise RuntimeError('Already requested; inspect evidence, no automatic retry')
    if mode=='close':
        receipt=json.loads((path.parent/'open-receipt.json').read_text(encoding='utf-8'))
        if receipt.get('window_configured') is not True or receipt.get('window_id')!=plan['window_id'] or receipt.get('plan_sha256')!=expected:
            raise ValueError('Successful owned open receipt required')
        remote={k:v for k,v in receipt.items() if k!='remote_receipt'}
        cfg.update(open_remote_receipt_sha256=sha(json.dumps(remote,indent=2).encode()),opened_at_epoch=receipt['opened_at_epoch'],
                   v15_job_id=receipt['v15_job_id'],v15_video_sha=receipt['v15_video_sha'])
        # Local writes stop before the environment is closed; existing GET/HEAD recovery remains available.
        disabled=Path(scope['disabled_file'])
        if not disabled.exists():disabled.write_text(json.dumps({'window_id':plan['window_id'],'disabled':True}),encoding='utf-8')
    with marker.open('x',encoding='utf-8') as stream:json.dump({'mode':mode,'plan_sha256':expected},stream)
    cfg.update(mode=mode,plan_sha256=expected,approval_scope='approved_limited_asset_environment_window',trace_id='asset-window-'+uuid.uuid4().hex)
    with bind_context(trace_id=cfg['trace_id'],sink=JsonlSink(path.parent/'operations')),stage('model.asset.window',mode+'_approved_environment_only'):
        try:
            reply=subprocess.run(['ssh','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-p','7777','zhaojy@172.25.76.201','python3 -B -c '+shlex.quote((path.parent/'host.py').read_text(encoding='utf-8'))],input=json.dumps(cfg),stdout=subprocess.PIPE,text=True,encoding='utf-8',timeout=900)
            result=json.loads(reply.stdout)
        except (ValueError,OSError,subprocess.TimeoutExpired) as exc:
            (path.parent/(mode+'-outcome-unknown.json')).write_text(json.dumps({'outcome':'unknown','exception_type':type(exc).__name__,'retry':False}),encoding='utf-8')
            raise RuntimeError('Window outcome unknown; preserve evidence, no retry') from None
        target=path.parent/(mode+'-receipt.json');target.write_text(json.dumps(result,indent=2),encoding='utf-8')
        if reply.returncode or result.get('window_configured') is not True or result.get('plan_sha256')!=expected or result.get('mode')!=mode:
            raise RuntimeError('Window stopped; inspect '+str(target)+' and rollback state; no retry')
        return {'report':str(target),'receipt_sha256':sha(target.read_bytes()),**result}


def browser(path, expected):
    path,plan,cfg,scope=configuration(path,expected)
    receipt=json.loads((path.parent/'open-receipt.json').read_text(encoding='utf-8'))
    if receipt.get('window_configured') is not True or receipt.get('window_id')!=plan['window_id'] or receipt.get('plan_sha256')!=expected:
        raise ValueError('Successful owned open window required')
    marker=path.parent/'browser-execution-requested.json'
    with marker.open('x',encoding='utf-8') as stream:json.dump({'plan_sha256':expected,'automatic_retry':False},stream)
    environment={**os.environ,'ASSET_ACCEPTANCE_PLAN':str(path),'ASSET_ACCEPTANCE_PLAN_SHA':expected}
    with bind_context(trace_id='asset-browser-'+plan['window_id'],sink=JsonlSink(path.parent/'operations')),stage('model.asset.window','approved_browser_acceptance'):
        reply=subprocess.run(['node','node_modules/@playwright/test/cli.js','test','--config','playwright.asset-acceptance.config.ts','--output',str(path.parent/'browser-output')],cwd=ROOT/'frontend',env=environment,timeout=1000)
        result_path=path.parent/'browser-receipt.json'
        if reply.returncode or not result_path.is_file():raise RuntimeError('Browser acceptance stopped; preserve original records, no retry')
        result=json.loads(result_path.read_text(encoding='utf-8'))
        if result.get('technical_workflow_passed') is not True or result.get('window_id')!=plan['window_id'] or result.get('plan_sha256')!=expected:
            raise ValueError('Browser receipt binding differs')
        return {'report':str(result_path),'technical_workflow_passed':True}


def batch(path,expected):
    opened=execute(path,expected,'open')
    browser_result=None;browser_error=None
    try:browser_result=browser(path,expected)
    except BaseException as exc:browser_error=type(exc).__name__
    # The approved close is attempted even after a browser failure, but its original
    # lock/activity guards will refuse to recreate an app with active work.
    closed=execute(path,expected,'close')
    output=Path(path).parent/'batch-receipt.json'
    result={'scope':'limited_asset_window_acceptance','open_receipt':opened['report'],
            'browser_receipt':browser_result,'browser_error_type':browser_error,
            'close_receipt':closed['report'],'window_closed':True,
            'technical_workflow_passed':bool(browser_result),'visual_approved':False,
            'render_started':False,'database_modified':False}
    output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    if browser_error:raise RuntimeError('Browser acceptance failed; window closed safely; inspect '+str(output)+'; no retry')
    return {'report':str(output),**result}


def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--prepare',action='store_true');g.add_argument('--repair-initial-path-failure',action='store_true');g.add_argument('--repair-missing-import-failure',action='store_true');g.add_argument('--execute-approved-open',action='store_true');g.add_argument('--execute-approved-close',action='store_true');g.add_argument('--execute-approved-batch',action='store_true')
    p.add_argument('--review',type=Path);p.add_argument('--review-sha');p.add_argument('--runtime',type=Path);p.add_argument('--runtime-sha')
    p.add_argument('--plan',type=Path);p.add_argument('--plan-sha');p.add_argument('--failure-receipt',type=Path);p.add_argument('--failure-sha');p.add_argument('--submissions-paused',action='store_true');a=p.parse_args()
    if a.prepare:
        if not all((a.review,a.review_sha,a.runtime,a.runtime_sha)):p.error('Pinned review and runtime evidence required')
        result=prepare(a.review,a.review_sha,a.runtime,a.runtime_sha)
    elif a.repair_initial_path_failure or a.repair_missing_import_failure:
        if not all((a.plan,a.plan_sha,a.failure_receipt,a.failure_sha)):p.error('Pinned failed plan and failure receipt required')
        result=repair_initial_path_failure(a.plan,a.plan_sha,a.failure_receipt,a.failure_sha,'import' if a.repair_missing_import_failure else 'path')
    else:
        if not(a.plan and a.plan_sha and a.submissions_paused):p.error('Reviewed scope approval and paused project submissions required')
        result=batch(a.plan,a.plan_sha) if a.execute_approved_batch else execute(a.plan,a.plan_sha,'open' if a.execute_approved_open else 'close')
    print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':main()
