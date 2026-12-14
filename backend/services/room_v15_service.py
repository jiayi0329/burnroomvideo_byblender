"""Fixed V15 profile on the existing Room8 reservation and idempotency system.

No bpy imports. Gates are closed by default; source/private evidence is verified
before asynchronous handoff. R3 specs, launchers and approval rules stay intact.
"""
from __future__ import annotations
from datetime import datetime,timezone
from pathlib import Path
import json,os,shutil,subprocess,sys,tempfile
from backend.paths import project_root
from backend.services.room_registration import inside
from render_engine.jobs import room_animation_job as contract
from render_engine.jobs.operation_logging import bind_context,current_context,child_environment,emit,stage,traced

BASELINE='room8-v15-18s-movie03'
MANIFEST='configs/experiments/room8_v15_baseline.json'
ANIMATION={'stage':'story18','preset':'story18','style_preset':'v15','camera_mode':'storyboard',
           'fps':24,'resolution':[1280,720],'duration_seconds':18,'frame_count':432}


def runtime_source_root():
    """Keep frozen V15 bytes separate from canonical R3/SQL installation bytes."""
    root=project_root().resolve();candidate=root/'v15-runtime'
    if candidate.exists() or candidate.is_symlink():
        if candidate.resolve()!=candidate or not candidate.is_dir():raise ValueError('Unsafe V15 runtime root')
        return candidate
    return root  # Existing source-checkout development layout.


def capability():
    configured=bool(os.getenv('ROOM_JOB_V15_INPUT_ROOT'))
    try:code_available=(runtime_source_root()/MANIFEST).is_file()
    except (ValueError,OSError):code_available=False
    enabled=(os.getenv('ROOM_JOB_RENDER_ENABLED')=='1' and os.getenv('ROOM_JOB_V15_ENABLED')=='1'
             and configured and code_available)
    return {'enabled':enabled,'baseline_id':BASELINE,'preset':'story18','camera_mode':'storyboard',
        'duration_seconds':18,'fps':24,'resolution':[1280,720],'frame_count':432,'cut_seconds':5,
        'private_inputs_configured':configured,'code_available':code_available,'custom_parameters_enabled':False,
        'requires_confirmation':True,'requires_idempotency_key':True}


def controlled_capability():
    from render_engine.controlled_v15.contract import PROFILE,SCHEMA
    base=capability()
    available=all((project_root()/'render_engine/controlled_v15'/n).is_file() for n in
        ('__init__.py','contract.py','materials.py','runner.py','worker.py','effects.py'))
    return {**base,'enabled':os.getenv('ROOM_JOB_RENDER_ENABLED')=='1' and os.getenv('ROOM_JOB_V15_CONTROLLED_ENABLED')=='1'
        and base['private_inputs_configured'] and base['code_available'] and available,
        'code_available':base['code_available'] and available,'profile_id':PROFILE,'parameters_schema':SCHEMA,
        'custom_parameters_enabled':True,'independent_from_fixed_v15':True}


def policy_for_spec(spec):
    return controlled_capability() if spec['animation'].get('style_preset')=='v15_controlled' else capability()


@traced('room.api.v15_controlled','configuration_preflight')
def controlled_preflight(payload):
    from render_engine.controlled_v15.contract import snapshot
    validate_payload({**payload,'confirm_render':True})
    return {'schema_version':1,'scope':'configuration_only_not_asset_or_gpu_preflight',
        'parameter_snapshot':snapshot(payload['parameters']),'output':{**ANIMATION,'style_preset':'v15_controlled'},
        'submission_enabled':controlled_capability()['enabled'],'creates_task':False,
        'historical_elapsed_seconds':4696.622229332104,'required_free_bytes':12*1024**3,
        'note':'Actual asset, GPU, lock and approval checks still run at submission.'}


def validate_payload(payload):
    if payload.get('confirm_render') is not True:raise ValueError('Explicit confirmation required')
    style=payload.get('style_preset')
    if style not in ('v15','v15_controlled') or (payload.get('preset'),payload.get('camera_mode'),payload.get('baseline_id'),
        payload.get('room_id'),payload.get('confirm_render'))!=('story18','storyboard',BASELINE,'Room8',True):
        raise ValueError('Invalid V15 fixed profile')
    if payload.get('approval_job_id') is not None:raise ValueError('R3 approval cannot authorize V15')
    if style=='v15_controlled':
        from render_engine.controlled_v15.contract import parameters
        parameters(payload.get('parameters'))
    elif 'parameters' in payload:raise ValueError('Fixed V15 cannot accept parameters')


def validate_spec(spec):
    controlled=spec['animation'].get('style_preset')=='v15_controlled'
    expected={**ANIMATION,'style_preset':'v15_controlled'} if controlled else ANIMATION
    if spec.get('engine')!='room8_v15' or spec['animation']!=expected or spec['v15']['baseline_id']!=BASELINE:
        raise ValueError('Invalid signed V15 profile')
    if controlled:
        from render_engine.controlled_v15.contract import validate_snapshot
        validate_snapshot(spec['v15']['controlled_parameters'])
    elif 'controlled_parameters' in spec['v15']:raise ValueError('Fixed V15 snapshot cannot accept controls')


def directory(job,path,required=True):
    """Directory equivalent of the existing file-only publication guard."""
    job=Path(job).resolve();path=Path(path)
    resolved=path.resolve(strict=required)
    if resolved!=path or not resolved.is_relative_to(job) or resolved==job or (required and not resolved.is_dir()):
        raise ValueError('V15 directory escapes reserved job or redirects')
    return resolved


def private_root():
    from backend.services import room_job_service as jobs
    raw=os.getenv('ROOM_JOB_V15_INPUT_ROOT','')
    if not raw:raise jobs.JobError(503,'v15_private_inputs_not_configured')
    p=Path(raw)
    if not p.is_absolute() or p.resolve()!=p or not p.is_relative_to(jobs.DATA_ROOT.resolve()):
        raise jobs.JobError(409,'v15_private_input_path_invalid')
    return p


@traced('room.api.v15','verify_profile_inputs')
def verify_inputs(source):
    from experiments.story18_package import verify_sources,confined
    from backend.services import room_job_service as jobs
    root=private_root();manifest=verify_sources(runtime_source_root())
    for name,h in manifest['private_inputs'].items():
        if contract.digest(confined(root,name))!=h:raise jobs.JobError(409,'v15_private_inputs_changed')
    for name,h in manifest['asset_binding'].items():
        p=source.scene/'points.json' if name=='points.json' else source.asset/name
        if contract.digest(p)!=h:raise jobs.JobError(409,'v15_source_does_not_match_baseline')
    if contract.digest(source.asset.parent/'candidate.json')!=manifest['candidate_sha256']:
        raise jobs.JobError(409,'v15_room_boundary_changed')
    return root


@traced('room.api.v15','assemble_reserved_package')
def assemble(source,job,inputs_root,*,parameters=None):
    from experiments.story18_package import prepare
    from backend.services import room_job_service as jobs
    # The frozen packager forbids output beneath the scene containing points.
    # Assemble in an isolated CPU staging directory, then publish a NEW package
    # into the already reserved job. Never relax that input/output safety gate.
    with tempfile.TemporaryDirectory(prefix='v15-api-package-') as staging:
        result=prepare(runtime_source_root(),inputs_root,Path(staging)/'packages',str(source.asset),str(source.scene/'points.json'))
        staged=Path(result['code_root'])
        directory(Path(staging),staged)
        packages=directory(job,job/'packages',required=False)
        packages.mkdir(exist_ok=False)
        target=packages/staged.parent.name
        shutil.copytree(staged.parent,target)
        result={**result,'code_root':str(target/'code')}
    code=directory(job,Path(result['code_root']));control_path=inside(job,code/'movie-control.json')
    control=contract.read_json(control_path)
    policy=controlled_capability() if parameters is not None else capability()
    if control.get('approved') is not False or not policy['enabled']:raise jobs.JobError(503,'v15_submission_disabled')
    # Only this server policy + fixed confirmed API request authorizes a NEW
    # package. Never edit historical snapshots or accept a client file path.
    control.update(approved=True,trace_id=current_context()['trace_id'])
    if parameters is not None:
        from render_engine.controlled_v15.contract import snapshot,validate_control
        addon=project_root()/'render_engine/controlled_v15';target=code/'controlled_v15';target.mkdir(exist_ok=False)
        for name in ('__init__.py','contract.py','materials.py','runner.py','worker.py','effects.py'):
            path=addon/name
            if path.resolve()!=path:raise ValueError('Unsafe controlled source')
            shutil.copyfile(path,target/name);control['files']['controlled_v15/'+name]=contract.digest(target/name)
        control['controlled_parameters']=snapshot(parameters)
        validate_control(control,code)
    contract.write_json(control_path,control)
    from experiments.story18_contract import validate
    validate(control,code)
    return code,contract.digest(control_path)


@traced('room.api.v15','submit')
def submit(payload,key):
    from backend.services import room_job_service as jobs
    validate_payload(payload)
    request_hash=contract.fingerprint(payload);index=jobs.index_path(key)
    old=jobs.existing_submission(index,payload,request_hash)
    if old:return old
    controlled=payload['style_preset']=='v15_controlled'
    if not (controlled_capability() if controlled else capability())['enabled']:
        raise jobs.JobError(503,'v15_controlled_submission_disabled' if controlled else 'v15_submission_disabled')
    job=process=None;released=False;spec=None
    try:
        with jobs.launcher.gpu_lock(jobs.DATA_ROOT):
            old=jobs.existing_submission(index,payload,request_hash)
            if old:return old
            jobs.check_idle()
            if any(not shutil.which(n) for n in ('blender','ffmpeg','ffprobe')):raise jobs.JobError(503,'render_tools_unavailable')
            try:source=jobs.repository.resolve(jobs.DATA_ROOT,payload['scene_code'],payload['asset_version'],payload['layout_version_id'])
            except LookupError:raise jobs.JobError(404,'registered_source_not_found') from None
            except jobs.repository.CatalogUnavailable:raise jobs.JobError(503,'catalog_unavailable') from None
            except (ValueError,OSError,KeyError,TypeError):raise jobs.JobError(409,'registered_source_invalid') from None
            except Exception:raise jobs.JobError(503,'catalog_unavailable') from None
            inputs_root=verify_inputs(source)
            inputs=contract.preflight(source.asset,source.scene/'points.json',project_root()/'configs/render/room_fire_round3.json',
                project_root(),reference_manifest=source.reference,require_reference=True)
            spec={'schema_version':1,'engine':'room8_v15','inputs':inputs,'animation':dict(ANIMATION),
                  'v15':{'baseline_id':BASELINE,'manifest_sha256':contract.digest(runtime_source_root()/MANIFEST)}}
            if controlled:
                from render_engine.controlled_v15.contract import snapshot
                spec['animation']['style_preset']='v15_controlled'
                spec['v15']['controlled_parameters']=snapshot(payload['parameters'])
            spec['signature']=contract.fingerprint(spec)
            with bind_context(scene_code=source.scene.name,room_id='Room8',asset_version=source.asset_version),stage('room.api.v15','reserve_and_assemble'):
                root=source.asset.parent.parent/'render_jobs'
                if root.resolve()!=root:raise jobs.JobError(409,'unsafe_job_path')
                job=contract.create_job(root,spec)
                with bind_context(job_id=job.name):
                    # Reserve the key BEFORE assembly can fail. Reusing a key
                    # must return this failed task, never create another one.
                    record={'schema_version':1,'source':'room_job_api','job_id':job.name,'scene_code':source.scene.name,
                        'request_fingerprint':request_hash,'snapshot_signature':spec['signature'],'trace_id':current_context()['trace_id'],
                        'database_job_id':None,'approval_job_id':None,'baseline_id':BASELINE,
                        'layout_version_id':source.layout_version_id}
                    if current_context().get('request_id'):record['request_id']=current_context()['request_id']
                    contract.write_json(job/'api_request.json',record)
                    index.parent.mkdir(mode=0o700,exist_ok=True)
                    with index.open('x',encoding='utf-8') as output:json.dump(record,output)
                    code,control_sha=(assemble(source,job,inputs_root,parameters=payload['parameters']) if controlled else assemble(source,job,inputs_root))
                    spec.pop('signature');spec['v15'].update(package_code=code.relative_to(job).as_posix(),control_sha256=control_sha)
                    spec['signature']=contract.fingerprint(spec)
                    contract.write_json(job/'config_snapshot.json',spec)
                    database_id=jobs.repository.create_summary(source,job,spec)
                    record={'schema_version':1,'source':'room_job_api','job_id':job.name,'scene_code':source.scene.name,
                        'request_fingerprint':request_hash,'snapshot_signature':spec['signature'],'trace_id':current_context()['trace_id'],
                        'database_job_id':database_id,'approval_job_id':None,'baseline_id':BASELINE}
                    if current_context().get('request_id'):record['request_id']=current_context()['request_id']
                    record['layout_version_id']=source.layout_version_id
                    contract.write_json(job/'api_request.json',record)
                    index.parent.mkdir(mode=0o700,exist_ok=True)
                    contract.write_json(index,record)
                    env=dict(os.environ);env.update(child_environment())
                    with (job/'api_launcher.log').open('xb') as output:
                        process=subprocess.Popen([sys.executable,'-u','-m','backend.cli.run_room_job','--job',str(job)],cwd=project_root(),
                            stdin=subprocess.PIPE,stdout=output,stderr=subprocess.STDOUT,env=env,start_new_session=True,close_fds=True)
                    contract.write_json(job/'api_launch.json',{'pid':process.pid,'at':datetime.now(timezone.utc).isoformat()})
        process.stdin.write(b'go\n');process.stdin.flush();process.stdin.close();released=True
        with bind_context(scene_code=payload['scene_code'],room_id='Room8',job_id=job.name):jobs.start_reaper(process)
        emit('accepted',operation='room.api.v15',stage='launcher_handoff',job_id=job.name,scene_code=payload['scene_code'],room_id='Room8')
        return {**jobs.get_job(payload['scene_code'],job.name),'reused':False,'database_job_id':database_id,'submission_trace_id':record['trace_id']}
    except BaseException as exc:
        if process is not None and not released and process.stdin is not None:
            process.stdin.close()
            with bind_context(job_id=job.name,scene_code=payload['scene_code']):jobs.start_reaper(process)
        if job is not None and not released:
            jobs.mark_submission_failed(job,type(exc).__name__)
            try:jobs.repository.sync(payload['scene_code'],job.name,spec['signature'],'failed')
            except Exception:pass
        raise


def get_job(job,spec,scene_code,*,verify_media=True):
    from backend.services import room_job_service as jobs
    validate_spec(spec);state=jobs.read_document(job,'status.json')['state']
    if state not in jobs.ACTIVE|jobs.TERMINAL:raise ValueError('Unknown V15 runtime state')
    manifest=jobs.read_document(job,'render_manifest.json') if (job/'render_manifest.json').exists() else {}
    if manifest and manifest.get('signature')!=spec['signature']:raise ValueError('V15 manifest signature differs')
    frames=manifest.get('frames',[])
    completed=len({r['frame'] for r in frames if r.get('kind')=='video' and r.get('camera')=='storyboard'
        and type(r.get('frame')) is int and 1<=r['frame']<=432})
    technical=state=='awaiting_visual_review' and all(manifest.get(k) is True for k in ('technical_complete','worker_complete','guarded_files_unchanged'))
    timing=jobs.read_document(job,'timing_report.json') if (job/'timing_report.json').exists() else {}
    seconds=timing.get('total_seconds_this_attempt',timing.get('elapsed_seconds_this_attempt'))
    if isinstance(seconds,bool) or not isinstance(seconds,(int,float)) or not 0<=seconds<1e12:seconds=None
    available=bool(verify_media and technical and verified_video(job,spec))
    error=jobs.read_document(job,'api_failure.json').get('error_code','render_failed') if state in ('failed','interrupted') and (job/'api_failure.json').exists() else ('render_failed' if state in ('failed','interrupted') else None)
    return {'scene_code':scene_code,'room_id':'Room8','job_id':job.name,
        'asset_version':Path(spec['inputs']['asset'].replace('\\','/')).parent.name,'runtime_state':state,
        'technical_complete':technical,'human_acceptance':'not_recorded',**{k:spec['animation'][k] for k in ('preset','style_preset','camera_mode','fps','resolution','duration_seconds')},
        'baseline_id':BASELINE,'configuration_sha256':spec['signature'],
        'total_frames':432,'completed_frames':completed,'progress_percent':round(100*completed/432,2),
        'total_seconds':seconds,'video_available':available,
        'video_url':f'/api/room-jobs/{job.name}/video?scene_code={scene_code}&room_id=Room8' if available else None,'error_code':error,
        **({'controlled_parameters':spec['v15']['controlled_parameters']} if 'controlled_parameters' in spec['v15'] else {})}


def verified_video(job,spec):
    from backend.services import room_job_service as jobs
    validate_spec(spec);r=jobs.read_document(job,'video_receipt.json');m=jobs.read_document(job,'render_manifest.json')
    if (jobs.read_document(job,'status.json')['state']!='awaiting_visual_review' or m.get('signature')!=spec['signature']
            or not all(m.get(k) is True for k in ('technical_complete','worker_complete','guarded_files_unchanged'))):
        raise jobs.JobError(409,'video_not_ready')
    expected={'file':'room8_story18.mp4','frames':432,'fps':24,'duration_seconds':18,'resolution':[1280,720],
              'codec':'h264','pixel_format':'yuv420p','full_decode_passed':True}
    if any(r.get(k)!=v for k,v in expected.items()) or m.get('video')!=r:raise jobs.JobError(409,'video_evidence_invalid')
    path=inside(job,job/r['file'])
    from backend.services.room_video import verify_bytes
    verify_bytes(path,r['sha256'],r['bytes']);return path
