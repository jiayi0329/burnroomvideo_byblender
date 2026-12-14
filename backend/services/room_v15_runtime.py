"""API-reserved V15 coordinator, reusing the frozen locked engine subprocess.

Adapts actual engine records to the existing job state/manifest contract. No
alternate GPU path, resume, database schema or synthetic progress is introduced.
"""
from __future__ import annotations
import json,os,signal,subprocess,sys,time,shutil,tempfile
from pathlib import Path
from backend.paths import project_root
from backend.services.room_registration import inside
from backend.services.room_v15_service import directory
from render_engine.jobs import room_animation_job as contract
from render_engine.jobs.operation_logging import child_environment,emit,stage,traced,bind_context,JsonlSink,current_context,valid_id


def package_code(job,spec):
    code=directory(job,job/spec['v15']['package_code'])
    if code.name!='code' or code.parent.parent!=job/'packages':raise ValueError('Unexpected isolated V15 package')
    control=inside(job,code/'movie-control.json')
    if contract.digest(control)!=spec['v15']['control_sha256']:raise ValueError('Package control changed')
    value=contract.read_json(control)
    from experiments.story18_contract import validate
    validate(value,code)
    if 'controlled_parameters' in spec['v15']:
        from render_engine.controlled_v15.contract import validate_control
        if validate_control(value,code)!=spec['v15']['controlled_parameters']:raise ValueError('Parameter control differs')
    if value['asset']!=spec['inputs']['asset'] or value['points']!=spec['inputs']['points']:raise ValueError('Package source binding differs')
    return code


def engine_output(job,code):
    root=directory(job,code.parent/'movie-output',required=False)
    if not root.exists():return None
    children=list(root.iterdir())
    if len(children)!=1 or not children[0].is_dir() or children[0].is_symlink():raise ValueError('Unexpected engine outputs')
    return directory(job,children[0])


@traced('room.api.v15','prepare_external_execution')
def prepare_execution(job,spec,code):
    """Persistent, fresh engine workspace outside every source scene.

    Frozen runner bytes and its sibling-output requirement stay unchanged.
    Keep failed workspaces for diagnosis; never resume or reuse them.
    """
    from backend.services import room_job_service as jobs
    data=jobs.DATA_ROOT.resolve(strict=True)
    root=directory(data,data/'v15-executions',required=False)
    for source in (Path(spec['inputs']['asset']).parent,Path(spec['inputs']['points']).parent):
        source=source.resolve(strict=True)
        if root.is_relative_to(source) or source.is_relative_to(root):
            raise ValueError('Execution root overlaps source scene data')
    if not job.resolve().is_relative_to(data):raise ValueError('Job outside data root')
    # The exclusive receipt also prevents an interrupted preparation being reused.
    with (job/'v15_execution.json').open('x',encoding='utf-8') as receipt:
        root.mkdir(mode=0o700,exist_ok=True)
        workspace=Path(tempfile.mkdtemp(prefix='execution-',dir=root))
        json.dump({'schema_version':1,'job_id':job.name,'snapshot_signature':spec['signature'],
            'workspace':str(workspace),'control_sha256':spec['v15']['control_sha256'],
            'trace_id':current_context().get('trace_id')},receipt)
    target=workspace/'code'
    for path in code.rglob('*'):
        if path.is_symlink() or (not path.is_file() and not path.is_dir()):
            raise ValueError('Redirected or special package input')
    shutil.copytree(code,target)
    for path in code.rglob('*'):
        if path.is_file() and contract.digest(path)!=contract.digest(target/path.relative_to(code)):
            raise ValueError('Execution package copy differs')
    if contract.digest(target/'movie-control.json')!=spec['v15']['control_sha256']:
        raise ValueError('Execution control changed')
    from experiments.story18_contract import validate
    validate(contract.read_json(target/'movie-control.json'),target)
    return target


@traced('room.api.v15','collect_engine_evidence')
def collect_execution(job,execution_code,publication_code,*,complete=False):
    """Copy committed frame records into the job before publishing progress.

    Running logs may contain a partial last line. Only complete, hash-checked
    frames are exposed. Terminal collection retains all engine logs/evidence.
    No links or external file paths become public task artifacts.
    """
    source=engine_output(execution_code.parent,execution_code)
    if source is None:return None
    root=directory(job,publication_code.parent/'movie-output',required=False)
    root.mkdir(exist_ok=True)
    target=directory(job,root/source.name,required=False)
    target.mkdir(exist_ok=True)

    def copy_file(path):
        relative=path.relative_to(source)
        resolved=inside(source,path)
        if resolved!=path or path.is_symlink():raise ValueError('Redirected engine evidence')
        dest=target/relative
        directory(job,dest.parent,required=False).mkdir(parents=True,exist_ok=True)
        if dest.exists() or dest.is_symlink():
            if inside(job,dest)!=dest or contract.digest(dest)!=contract.digest(path):
                raise ValueError('Previously collected engine evidence changed')
        else:
            with path.open('rb') as incoming,dest.open('xb') as outgoing:
                shutil.copyfileobj(incoming,outgoing,1024*1024)

    log=source/'frames.jsonl'
    if log.exists():
        text=inside(source,log).read_text(encoding='utf-8')
        lines=text.splitlines(keepends=True);committed=[]
        published=target/'frames.jsonl'
        previous=''
        if published.exists():
            if inside(job,published)!=published:raise ValueError('Redirected collected frame records')
            previous=published.read_text(encoding='utf-8')
        if not text.startswith(previous):raise ValueError('Engine frame records regressed')
        retained=len(previous.splitlines())
        from experiments.story18_contract import requests
        schedule=requests()
        for line in lines:
            if not line.endswith('\n'):break
            row=json.loads(line);i=len(committed)
            if i>=432 or row['request']!=schedule[i] or row['file']!=f'frames/frame_{i+1:06d}.png':
                raise ValueError('Collected engine frame clock/path differs')
            if i>=retained:
                path=inside(source,source/row['file'])
                if contract.digest(path)!=row['sha256']:raise ValueError('Collected engine frame changed')
                copy_file(path)
            committed.append(line)
        value=''.join(committed)
        if not published.exists() or value!=previous:
            temporary=target/'frames.jsonl.pending'
            with temporary.open('x',encoding='utf-8',newline='\n') as stream:stream.write(value)
            os.replace(temporary,published)
    if complete:
        for path in source.rglob('*'):
            if path.is_symlink():raise ValueError('Redirected engine output')
            if path.is_file() and path!=log:copy_file(path)
            elif not path.is_dir() and path!=log:raise ValueError('Special engine output')
    return engine_output(job,publication_code)


@traced('room.api.v15','read_real_frame_progress')
def progress(job,spec,out):
    from experiments.story18_contract import requests
    schedule=requests();records=[]
    if out is None or not (out/'frames.jsonl').exists():return records
    raw=inside(job,out/'frames.jsonl').read_text(encoding='utf-8')
    for line in raw.splitlines(keepends=True):
        if not line.endswith('\n'):break  # A writer may still be flushing its last line.
        row=json.loads(line);i=len(records)
        if 'controlled_parameters' in spec['v15'] and row.get('story18_clock',{}).get('controlled_parameters')!=spec['v15']['controlled_parameters']:
            raise ValueError('Rendered parameters differ from signed request')
        if i>=432 or row['request']!=schedule[i] or row['file']!=f'frames/frame_{i+1:06d}.png':raise ValueError('Engine progress clock/path differs')
        contract.verify_nvidia_renderer(row['renderer'])
        path=inside(job,out/row['file'])
        records.append({'kind':'video','camera':'storyboard','frame':i+1,'path':path.relative_to(job).as_posix(),
            'sha256':row['sha256'],'render_seconds':row['render_seconds']})
    return records


def publish_progress(job,spec,records,elapsed):
    state='encoding' if len(records)==432 else 'rendering' if records else 'preparing'
    contract.write_json(job/'render_manifest.json',{'signature':spec['signature'],'frames':records,
        'technical_complete':False,'worker_complete':False,'guarded_files_unchanged':False})
    phase={'encoding':'video_encoding','rendering':'frame_rendering','preparing':'engine_preparation'}[state]
    contract.write_json(job/'status.json',{'state':state,'phase':phase,'run_id':job.name})
    contract.write_json(job/'timing_report.json',{'elapsed_seconds_this_attempt':elapsed})


@traced('room.api.v15','verify_and_publish_result')
def finish(job,spec,out,elapsed):
    if out is None:raise ValueError('Engine output missing')
    from experiments.story18_contract import requests,verify_frames,verify_video
    m=contract.read_json(inside(job,out/'render-manifest.json'))
    snapshot=contract.read_json(inside(job,out/'snapshot.json'))
    c=contract.read_json(inside(job,job/spec['v15']['package_code']/'movie-control.json'))
    if m.get('worker_complete') is not True or m.get('signature')!=snapshot.get('signature'):raise ValueError('Engine manifest incomplete')
    if contract.fingerprint({k:v for k,v in snapshot.items() if k!='signature'})!=snapshot['signature']:raise ValueError('Engine snapshot changed')
    if snapshot['config']!=contract.read_json(inside(job,job/spec['v15']['package_code']/'approved-first3.json')):raise ValueError('Engine config differs')
    contract.check_guards(snapshot)
    if 'controlled_parameters' in spec['v15']:
        from render_engine.controlled_v15.effects import verify_frames as controlled_frames
        controlled_frames(spec['v15']['controlled_parameters'],out,m['frames'],requests(),c['cameras'])
    else:verify_frames(out,m['frames'],requests(),c['cameras'])
    verify_video(contract.read_json(inside(job,out/'ffprobe.json')))
    r=contract.read_json(inside(job,out/'video-receipt.json'))
    if any(r.get(k)!=v for k,v in {'scope':'room8_v15_18s_432frames','rendered':True,'full_decode_passed':True,
        'inputs_unchanged':True,'file':'room8_story18.mp4','frames':432,'fps':24,'duration_s':18,'resolution':[1280,720]}.items()):
        raise ValueError('Engine video receipt incomplete')
    if r.get('config_sha256')!=spec['v15']['control_sha256']:raise ValueError('Engine used another package control')
    if inside(job,out/'decode.log').read_bytes()!=b'':raise ValueError('Decode errors present')
    source=inside(job,out/'room8_story18.mp4')
    from backend.services.room_video import verify_bytes
    verify_bytes(source,r['sha256'],r['bytes'])
    target=job/'room8_story18.mp4'
    import shutil
    with source.open('rb') as incoming,target.open('xb') as outgoing:shutil.copyfileobj(incoming,outgoing,1024*1024)
    verify_bytes(target,r['sha256'],r['bytes'])
    video={'file':target.name,'frames':432,'fps':24,'duration_seconds':18,'resolution':[1280,720],
        'codec':'h264','pixel_format':'yuv420p','full_decode_passed':True,'sha256':r['sha256'],'bytes':r['bytes']}
    records=progress(job,spec,out)
    if len(records)!=432:raise ValueError('Complete frame progress missing')
    contract.write_json(job/'video_receipt.json',video)
    contract.write_json(job/'render_manifest.json',{'signature':spec['signature'],'engine_signature':snapshot['signature'],
        'frames':records,'technical_complete':True,'worker_complete':True,'guarded_files_unchanged':True,'video':video})
    # Record checks actually completed above, separate from human acceptance.
    from backend.services.room_job_report import CHECKS,resource_summary
    resources=(contract.read_json(inside(job,out/'resource-summary.json')) if (out/'resource-summary.json').exists() else None)
    contract.write_json(job/'validation_report.json',{'schema_version':1,'snapshot_signature':spec['signature'],
        'checks':{name:True for name in CHECKS},'resources':resource_summary(resources)})
    contract.write_json(job/'timing_report.json',{'total_seconds_this_attempt':elapsed})
    contract.write_json(job/'status.json',{'state':'awaiting_visual_review','phase':'result_ready','run_id':job.name})


def run_reserved(job,scene_code,record,spec):
    with bind_context(sink=JsonlSink(job/'operations'),job_id=job.name,scene_code=scene_code,room_id='Room8'):
        return _run_reserved(job,scene_code,record,spec)


class V15Failure(RuntimeError):
    def __init__(self,code):self.code=code;super().__init__(code)


@traced('room.api.v15','reserved_engine_execution')
def _run_reserved(job,scene_code,record,spec):
    from backend.services import room_job_service as jobs,room_v15_service as service
    # No implicit resume/relaunch of an active or terminal reservation. Keep
    # its original status/video intact even if this internal CLI is repeated.
    if jobs.read_document(job,'status.json')['state']!='created':raise ValueError('V15 reservation already consumed')
    process=None;started=time.monotonic();phase='parent_handoff'
    previous_signal=signal.getsignal(signal.SIGTERM)
    def interrupted(signum,frame):raise SystemExit('V15 coordinator interrupted')
    signal.signal(signal.SIGTERM,interrupted)
    try:
        if sys.stdin.readline()!='go\n':raise ValueError('Missing parent handoff')
        if jobs.read_document(job,'api_launch.json')['pid']!=os.getpid():raise ValueError('Launcher PID differs')
        if not service.policy_for_spec(spec)['enabled']:raise V15Failure('v15_policy_withdrawn')
        phase='input_verification'
        contract.write_json(job/'status.json',{'state':'preparing','phase':phase,'run_id':job.name})
        service.validate_spec(spec)
        if record.get('baseline_id')!=service.BASELINE:raise ValueError('V15 reservation baseline differs')
        if spec['v15']['manifest_sha256']!=contract.digest(service.runtime_source_root()/service.MANIFEST):raise ValueError('V15 baseline code changed')
        contract.check_guards(spec['inputs'])
        code=package_code(job,spec)
        execution_code=prepare_execution(job,spec,code)
        env=dict(os.environ);env.update(child_environment());env['PYTHONPATH']=str(execution_code);env['PYTHONDONTWRITEBYTECODE']='1'
        entry='controlled_v15.runner' if 'controlled_parameters' in spec['v15'] else 'experiments.story18_runner'
        command=[sys.executable,'-B','-m',entry,'--control',str(execution_code/'movie-control.json'),
            '--output-root',str(execution_code.parent/'movie-output'),'--execute-approved-story18']
        phase='engine_launch'
        contract.write_json(job/'status.json',{'state':'preparing','phase':phase,'run_id':job.name})
        with stage('room.api.v15','guarded_engine_process'),(job/'v15_engine.log').open('xb') as log:
            process=subprocess.Popen(command,cwd=execution_code,env=env,stdin=subprocess.DEVNULL,stdout=log,
                stderr=subprocess.STDOUT,start_new_session=True,close_fds=True)
            previous=-1
            while process.poll() is None:
                if time.monotonic()-started>10920:raise V15Failure('v15_timeout')
                out=collect_execution(job,execution_code,code);rows=progress(job,spec,out)
                publish_progress(job,spec,rows,time.monotonic()-started)
                phase='video_encoding' if len(rows)==432 else 'frame_rendering' if rows else 'engine_preparation'
                if len(rows)!=previous:
                    emit('progress',operation='room.api.v15',stage='engine_frames',completed_outputs=len(rows));previous=len(rows)
                time.sleep(1)
            if process.returncode:raise V15Failure('v15_execution_failed')
        phase='result_verification'
        contract.write_json(job/'status.json',{'state':'encoding','phase':phase,'run_id':job.name})
        contract.check_guards(spec['inputs']);package_code(job,spec)
        out=collect_execution(job,execution_code,code,complete=True)
        finish(job,spec,out,time.monotonic()-started)
    except BaseException as exc:
        if process is not None:
            try:jobs.launcher.stop_child(process)
            except Exception:emit('failure',operation='room.api.v15',stage='engine_cleanup',error_code='engine_termination_unconfirmed')
        state='interrupted' if isinstance(exc,(KeyboardInterrupt,SystemExit)) else 'failed'
        defaults={'parent_handoff':'v15_handoff_failed','input_verification':'v15_input_verification_failed',
                  'engine_launch':'v15_engine_start_failed','result_verification':'v15_result_invalid'}
        code='v15_interrupted' if state=='interrupted' else exc.code if isinstance(exc,V15Failure) else defaults.get(phase,'v15_execution_failed')
        contract.write_json(job/'status.json',{'state':state,'phase':phase,'run_id':job.name,'frames_retained':True,'error_code':code})
        failure={'error_code':code,'phase':phase,'error_type':type(exc).__name__,'job_id':job.name}
        for name in ('trace_id','request_id'):
            if valid_id(current_context().get(name)):failure[name]=current_context()[name]
        contract.write_json(job/'api_failure.json',failure)
        contract.write_json(job/'timing_report.json',{'elapsed_seconds_this_attempt':time.monotonic()-started})
        raise
    finally:
        signal.signal(signal.SIGTERM,previous_signal)
        try:jobs.repository.sync(scene_code,job.name,spec['signature'],jobs.read_document(job,'status.json')['state'])
        except Exception:emit('failure',operation='room.api.v15',stage='summary_sync',error_code='catalog_sync_failed')
