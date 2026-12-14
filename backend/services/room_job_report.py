"""Read-only, allowlisted Room8 job report. No DB/GPU calls or raw log route.

Execution evidence, current video-byte checks and file-recorded human review
are distinct. Missing evidence never becomes an invented success or identity.
"""
from __future__ import annotations
from datetime import datetime
from pathlib import Path
import json,math
from render_engine.jobs import room_animation_job as contract
from render_engine.jobs.operation_logging import current_context,valid_id,traced

PHASES={'api_launch','parent_handoff','input_verification','engine_launch','engine_preparation',
        'frame_rendering','video_encoding','result_verification','result_ready'}
ERRORS={
    'api_launcher_failed':'任务启动失败，请保留任务编号并查看服务端记录。',
    'render_failed':'渲染未完成，请保留任务编号排查。',
    'render_interrupted':'渲染任务被中断，已有成果保留。',
    'v15_execution_failed':'V15引擎执行失败，已保留已有帧和日志。',
    'v15_handoff_failed':'后台交接失败，未确认安全启动。',
    'v15_policy_withdrawn':'服务端已关闭V15提交策略，任务已停止。',
    'v15_input_verification_failed':'V15配置、输入或指纹复核未通过。',
    'v15_engine_start_failed':'V15引擎进程未能启动。',
    'v15_timeout':'V15任务达到运行时间上限，已请求停止。',
    'v15_result_invalid':'V15成果证据校验未通过，不发布视频。',
    'v15_interrupted':'V15任务被中断，已有成果保留。',
    'engine_termination_unconfirmed':'后台进程停止状态未确认，请勿重复提交。',
    'catalog_sync_failed':'任务摘要同步失败，原视频和文件记录保留。',
    'video_evidence_invalid':'视频证据或文件校验未通过，暂不可播放。',
    'video_evidence_missing':'视频证据或文件缺失，暂不可播放。',
    'video_not_ready':'视频尚未通过交付校验。',
}
ERROR_TYPES={'ValueError','KeyError','TypeError','RuntimeError','OSError','FileNotFoundError','PermissionError',
             'TimeoutExpired','CalledProcessError','BrokenPipeError','SystemExit','KeyboardInterrupt','V15Failure'}
CHECKS=('worker_completed','protected_inputs','frame_sequence','video_metadata','full_decode_receipt','video_bytes')
LOG_STAGES={'reserved_engine_execution','guarded_engine_process','read_real_frame_progress','verify_and_publish_result',
            'engine_frames','engine_cleanup','summary_sync'}
EVENTS={'start','success','failure','cancel','accepted','progress'}
LOG_LIMIT=40


def number(value):
    return value if type(value) in (int,float) and math.isfinite(value) and 0<=value<1e12 else None


def timestamp(value):
    if not isinstance(value,str) or len(value)>40:return None
    try:parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
    except ValueError:return None
    return parsed.isoformat() if parsed.tzinfo is not None else None


def file_path(job,name):
    path=Path(job)/name;resolved=path.resolve(strict=True)
    if resolved!=path or not resolved.is_relative_to(job) or not resolved.is_file():raise ValueError('Unsafe report evidence')
    return resolved


def document(job,name,optional=False):
    if optional and not (job/name).exists():return None
    value=contract.read_json(file_path(job,name))
    if not isinstance(value,dict):raise ValueError('Invalid report document')
    return value


def identifiers(record):
    return {name:record[name] for name in ('trace_id','request_id') if valid_id(record.get(name))}


def failure_detail(job,state,status):
    if state not in ('failed','interrupted'):return None
    failure=document(job,'api_failure.json',True) or {}
    if failure.get('job_id',job.name)!=job.name:raise ValueError('Failure record belongs to another job')
    code=failure.get('error_code',status.get('error_code'))
    recorded=isinstance(code,str) and code in ERRORS
    if not recorded:code='render_interrupted' if state=='interrupted' else 'render_failed'
    result={'code':code,'message':ERRORS[code],'code_source':'recorded' if recorded else 'terminal_state_fallback'}
    if isinstance(failure.get('phase'),str) and failure['phase'] in PHASES:result['phase']=failure['phase']
    if isinstance(failure.get('error_type'),str) and failure['error_type'] in ERROR_TYPES:result['error_type']=failure['error_type']
    return result


def resource_summary(value):
    if not isinstance(value,dict):return {'status':'not_recorded'}
    result={k:v for k in ('samples','rss_max_bytes','cpu_seconds_max','gpu_used_mb_max') if (v:=number(value.get(k))) is not None}
    if not result:return {'status':'not_recorded'}
    return {'status':'recorded',**result,'sampled_not_instantaneous_peaks':True,
            'gpu_scope':'all_visible_device_totals_not_process_exclusive'}


def human_review(job,spec,media):
    if not (job/'visual_review.json').exists():
        return {'status':'unverified_record' if (job/'approval.json').exists() else 'not_recorded',
            'identity_authenticated':False,'legacy_approval_present':(job/'approval.json').exists(),
            'note':'历史审批和基线确认不自动视为本任务的视觉验收。'}
    try:
        before=contract.digest(file_path(job,'visual_review.json'))
        review=document(job,'visual_review.json')
        if (type(review.get('schema_version')) is not int or review['schema_version']!=1 or review.get('job_id')!=job.name or review.get('snapshot_signature')!=spec['signature']
            or media.get('status')!='verified' or review.get('video_sha256')!=media.get('sha256')
            or review.get('status') not in ('approved','rejected') or timestamp(review.get('reviewed_at')) is None
            or not isinstance(review.get('reviewer'),str) or not 1<=len(review['reviewer'].strip())<=96):raise ValueError('Review binding invalid')
        if before!=contract.digest(file_path(job,'visual_review.json')):raise ValueError('Review changed while reading')
        return {'status':review['status'],'source':'job_local_file','source_sha256':before,
            'reviewed_at':timestamp(review['reviewed_at']),'reviewer_recorded':True,'identity_authenticated':False,
            'note':'仅表示绑定本任务视频的文件记录，不代表账号认证或GPU任务授权。'}
    except (OSError,ValueError,KeyError,TypeError):
        return {'status':'invalid_record','identity_authenticated':False,'error_code':'visual_review_evidence_invalid'}


def operation_tail(job,scene_code):
    folder=job/'operations'
    if not folder.exists():return {'available':False,'events':[],'truncated':False,'limit':LOG_LIMIT}
    if folder.resolve()!=folder or not folder.is_dir():raise ValueError('Unsafe operations directory')
    files=sorted(folder.glob('*.jsonl'),key=lambda p:p.stat().st_mtime_ns)
    truncated=len(files)>8;result=[]
    for path in files[-8:]:
        path=file_path(job,path.relative_to(job));size=path.stat().st_size;truncated|=size>65536
        with path.open('rb') as stream:
            if size>65536:stream.seek(size-65536);stream.readline()
            raw=stream.read(65536)
        for line in raw.decode('utf-8',errors='replace').splitlines():
            try:row=json.loads(line)
            except ValueError:continue
            if not isinstance(row,dict) or row.get('job_id')!=job.name or row.get('scene_code')!=scene_code:continue
            if row.get('operation')!='room.api.v15' or not isinstance(row.get('stage'),str) or not isinstance(row.get('event'),str):continue
            if row['stage'] not in LOG_STAGES or row['event'] not in EVENTS:continue
            ts=timestamp(row.get('ts'))
            if ts is None:continue
            item={'ts':ts,'job_id':job.name,'event':row['event'],'operation':row['operation'],'stage':row['stage'],**identifiers(row)}
            for name in ('duration_ms','completed_outputs'):
                if (value:=number(row.get(name))) is not None:item[name]=value
            if isinstance(row.get('error_code'),str) and row['error_code'] in ERRORS:item['error_code']=row['error_code']
            if isinstance(row.get('error_type'),str) and row['error_type'] in ERROR_TYPES:item['error_type']=row['error_type']
            result.append(item)
    result.sort(key=lambda r:r['ts']);truncated|=len(result)>LOG_LIMIT
    return {'available':bool(result),'events':result[-LOG_LIMIT:],'truncated':truncated,'limit':LOG_LIMIT,
            'scope':'allowlisted_job_coordinator_events_not_complete_raw_logs'}


@traced('room.api.report','read_report')
def read_report(scene_code,job_id):
    from backend.services import room_job_service as jobs
    job=jobs.job_directory(scene_code,job_id);snapshot_path=file_path(job,'config_snapshot.json');before=contract.digest(snapshot_path)
    spec=jobs.snapshot(job,scene_code);summary=jobs.get_job(scene_code,job_id,verify_media=False)
    status=document(job,'status.json');manifest=document(job,'render_manifest.json',True) or {}
    if manifest and manifest.get('signature')!=spec['signature']:raise ValueError('Report manifest differs from snapshot')
    request=document(job,'api_request.json',True)
    if request is not None and (request.get('job_id')!=job_id or request.get('scene_code')!=scene_code
            or request.get('snapshot_signature')!=spec['signature']):raise ValueError('Submission record belongs to another job')
    config={k:summary[k] for k in ('style_preset','preset','camera_mode','fps','resolution','duration_seconds') if k in summary}
    config.update(configuration_sha256=spec['signature'],total_frames=summary['total_frames'])
    if spec.get('engine')=='room8_v15':config['baseline_id']=spec['v15']['baseline_id']
    if 'controlled_parameters' in spec.get('v15',{}):config['controlled_parameters']=spec['v15']['controlled_parameters']
    camera_check=spec['animation']['stage']=='camera_check'
    media={'status':'not_applicable' if camera_check else 'pending' if summary['runtime_state'] in jobs.ACTIVE else 'not_ready','url':None}
    if summary['technical_complete'] and spec['animation']['stage']!='camera_check':
        try:
            receipt_path=file_path(job,'video_receipt.json');receipt_before=contract.digest(receipt_path)
            path=jobs.verified_video(job,spec);receipt=document(job,'video_receipt.json')
            if receipt_before!=contract.digest(receipt_path):raise ValueError('Video receipt changed while reading')
            media={'status':'verified','url':f'/api/room-jobs/{job_id}/video?scene_code={scene_code}&room_id=Room8',
                'sha256':receipt['sha256'],'bytes':receipt['bytes'],'range_supported':True}
        except (jobs.JobError,OSError,ValueError,KeyError,TypeError) as exc:
            code='video_evidence_missing' if isinstance(exc,FileNotFoundError) else 'video_evidence_invalid'
            media={'status':'invalid','url':None,'error_code':code,'message':ERRORS[code]}
    validation=document(job,'validation_report.json',True)
    if validation is not None and (type(validation.get('schema_version')) is not int or validation['schema_version']!=1):raise ValueError('Unknown validation report schema')
    if validation is not None and validation.get('snapshot_signature')!=spec['signature']:raise ValueError('Validation report belongs to another job')
    if validation is not None and not isinstance(validation.get('checks',{}),dict):raise ValueError('Invalid validation checks')
    checks={'snapshot_signature':'passed',**{k:'not_recorded' for k in CHECKS}}
    for key,field in (('worker_completed','worker_complete'),('protected_inputs','guarded_files_unchanged')):
        if manifest.get(field) is True:checks[key]='passed'
    if validation:
        for name in CHECKS:
            if validation.get('checks',{}).get(name) is True:checks[name]='passed'
    if media['status']=='verified':
        checks.update(video_metadata='passed',full_decode_receipt='passed',video_bytes='passed')
    elif media['status']=='invalid':checks['video_bytes']='failed'
    elif camera_check:
        for name in ('video_metadata','full_decode_receipt','video_bytes'):checks[name]='not_applicable'
    resources=resource_summary(validation.get('resources') if validation else None)
    if not validation and isinstance((timing:=document(job,'timing_report.json',True)),dict) and isinstance(timing.get('gpu'),dict):
        gpu=timing['gpu'];metrics={}
        for a,b in (('peak_memory_mb','gpu_used_mb_max'),('sample_count','samples')):
            if (value:=number(gpu.get(a))) is not None:metrics[b]=value
        resources=resource_summary(metrics)
    technical={'status':'passed' if summary['technical_complete'] and (camera_check or media['status']=='verified') else 'not_completed',
        'recorded_complete':summary['technical_complete'],'checks':checks,
        'scope':'execution_records_and_current_video_bytes_no_rerender_or_full_png_recheck'}
    runtime={'state':summary['runtime_state'],'completed_frames':summary['completed_frames'],'total_frames':summary['total_frames'],
        'progress_percent':summary['progress_percent'],'elapsed_seconds':number(summary['total_seconds'])}
    if status.get('state')==runtime['state'] and isinstance(status.get('phase'),str) and status['phase'] in PHASES:runtime['phase']=status['phase']
    result={'schema_version':1,'identity':{'scene_code':scene_code,'room_id':'Room8','job_id':job_id,'asset_version':summary['asset_version']},
        'configuration':config,'runtime':runtime,'technical':technical,'human_review':human_review(job,spec,media),
        'video':media,'resources':resources,'failure':failure_detail(job,runtime['state'],status),
        'trace':{'job_id':job_id,'submission':identifiers(request or {}),'report_request':identifiers(current_context())},
        'operations':operation_tail(job,scene_code)}
    if request is not None and type(request.get('layout_version_id')) is int and request['layout_version_id']>0:
        result['identity']['layout_version_id']=request['layout_version_id']
    if before!=contract.digest(snapshot_path):raise ValueError('Snapshot changed while reading report')
    return result
