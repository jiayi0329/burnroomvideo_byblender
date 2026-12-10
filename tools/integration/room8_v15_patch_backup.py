"""Execute only the approved six-Compose backup; never build or deploy.

Default validates the pinned materials locally. SSH requires both execution
and paused-submission flags. One persistent marker prevents blind reruns.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import uuid

from render_engine.jobs.operation_logging import bind_context, current_context, JsonlSink, stage
from tools.integration import room8_v15_patch_materials as materials

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'release/out/v15-release-review'
BUNDLE=BASE/'launch-fix-materials-197e07e2958e482b8a4b65fae1fedf95'
REVIEW_SHA='668f55cef4204683be6b7f3104e17403458d0d6ea9b63faef4cefe3d20ac7012'

def sha(raw):return hashlib.sha256(raw).hexdigest()

def configuration():
    raw=(BUNDLE/'materials-review.json').read_bytes()
    if sha(raw)!=REVIEW_SHA:raise ValueError('Approved backup materials changed')
    review=json.loads(raw)
    for name,digest in review['files_sha256'].items():
        path=BUNDLE/name
        if path.resolve()!=path or not path.resolve().is_relative_to(BUNDLE.resolve()) or sha(path.read_bytes())!=digest:
            raise ValueError('Material file changed')
    if sha(Path(materials.__file__).read_bytes())!=review['generator_sha256']:
        raise ValueError('Material generator changed')
    receipt,previous,manifest,helper=materials.configuration()
    cfg=json.loads((BUNDLE/'backup-request.review.json').read_text(encoding='utf-8'))
    if (cfg['expected_runtime']!=receipt['actual_runtime'] or cfg['compose_sha256']!=receipt['compose_sha256']
            or cfg['files']!=previous['manifest']['evidence_hashes'] or cfg['python']!='/usr/bin/python3'
            or cfg['failed_jobs']!=list(materials.FAILED_JOBS)):
        raise ValueError('Backup request differs from reviewed runtime')
    host=(BUNDLE/'backup-host.review.py').read_text(encoding='utf-8')
    compile(host,'approved-backup-host','exec')
    return cfg,host

def validate_receipt(result):
    if (not isinstance(result,dict) or not all(result.get(k) is True for k in (
            'backup_complete','database_dump_format_checked','running_image_unchanged','compose_unchanged','original_inputs_unchanged'))
            or not all(result.get(k) is False for k in ('deployment_approved','gpu_used','production_rebuilt','database_restore_tested','full_data_volume_backup','full_image_export'))
            or type(result.get('protected_files')) is not int or result['protected_files']<25):
        raise ValueError('Backup receipt incomplete; no retry')
    if not re.fullmatch(r'/data/zhaojy/burnroom-data/deploy-backups/[A-Za-z0-9_-]+',result.get('backup_directory','')):
        raise ValueError('Backup directory outside approved root')
    if not re.fullmatch(r'burnroom-app:rollback-[A-Za-z0-9_-]+',result.get('rollback_image','')):
        raise ValueError('Unexpected rollback tag')
    hashes=result.get('sha256',{})
    required={*(f'compose-{i}.yml' for i in range(1,7)),'database.dump','package.tar.gz',
        'room8-protected-selected.tar.gz','rollback-image.override.yml','ROLLBACK_REVIEW_ONLY.txt','image-tag.txt'}
    if not required.issubset(hashes) or any(not re.fullmatch(r'[a-f0-9]{64}',h) for h in hashes.values()):
        raise ValueError('Backup artifact hashes incomplete')

def execute(cfg,host):
    request_id=uuid.uuid4().hex
    out=BASE/('launch-fix-backup-'+request_id);out.mkdir(parents=True,exist_ok=False)
    # Never remove this marker automatically, even on authentication failure.
    # A prior unknown/failed execution must be investigated before a new plan.
    with (BUNDLE/'backup-execution-requested.json').open('x',encoding='utf-8') as stream:
        json.dump({'request_id':request_id,'report_directory':str(out),'materials_sha256':REVIEW_SHA,
            'executor_sha256':sha(Path(__file__).read_bytes())},stream,indent=2)
    cfg={**cfg,'trace_id':current_context().get('trace_id') or 'v15-patch-backup-'+request_id}
    (out/'request.json').write_text(json.dumps(cfg,indent=2),encoding='utf-8')
    def unknown(kind):
        (out/'outcome-unknown.json').write_text(json.dumps({'outcome':'unknown','error_type':kind,'retry':False}),encoding='utf-8')
    with stage('room.v15.patch_backup','approved_backup_ssh'):
        try:
            reply=subprocess.run(['ssh','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-p','7777',
                'zhaojy@172.25.76.201','python3 -B -c '+shlex.quote(host)],input=json.dumps(cfg),
                text=True,encoding='utf-8',stdout=subprocess.PIPE,timeout=1800)
        except (subprocess.TimeoutExpired,OSError) as exc:
            unknown(type(exc).__name__)
            raise RuntimeError('Backup outcome unknown; inspect '+str(out)+'; no retry') from None
        try:result=json.loads(reply.stdout)
        except ValueError:
            unknown('InvalidJSON')
            raise RuntimeError('Backup outcome unknown; inspect '+str(out)+'; no retry') from None
        receipt=out/'backup-receipt.json';receipt.write_text(json.dumps(result,indent=2),encoding='utf-8')
        if reply.returncode:
            safe={k:result[k] for k in ('failed_stage','exception_type','command_exit_code','backup_complete') if k in result}
            raise RuntimeError('Backup stopped: '+json.dumps(safe)+'; inspect '+str(receipt)+'; no retry')
        validate_receipt(result)
        if result.get('trace_id')!=cfg['trace_id'] or any(result['sha256'][f'compose-{i}.yml']!=cfg['compose_sha256'][name]
                for i,name in enumerate(cfg['expected_runtime']['compose_files'].split(','),1)):
            raise ValueError('Backup trace or actual six-Compose hashes differ; no retry')
    return {'report':str(receipt),'receipt_sha256':sha(receipt.read_bytes()),**result}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-approved-backup',action='store_true')
    parser.add_argument('--submissions-paused',action='store_true')
    args=parser.parse_args(argv)
    if args.execute_approved_backup and not args.submissions_paused:
        parser.error('Paused submissions confirmation required; no SSH started')
    with bind_context(trace_id='v15-patch-backup-'+uuid.uuid4().hex,sink=JsonlSink(ROOT/'data/logs/v15-patch-backup')):
        with stage('room.v15.patch_backup','validate_materials'):
            cfg,host=configuration()
        if args.execute_approved_backup:result=execute(cfg,host)
        else:result={'mode':'review_only','materials_sha256':REVIEW_SHA,'compose_files':len(cfg['compose_sha256']),
            'backup_executed':False,'deployed':False,'gpu_used':False}
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
    return result

if __name__=='__main__':main()
