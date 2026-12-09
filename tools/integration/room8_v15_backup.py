"""Pinned backup plan; explicit execution requires separate backup approval.

No deployment, service restart, rendering or database restoration command.
SSH authentication stays in the user's terminal. No password is accepted here.
"""
import argparse,base64,hashlib,json,shlex,subprocess,uuid
from pathlib import Path
from tools.integration.v15_backup_payload import HOST,ACTIVITY_PROBE
from tools.integration.room8_v15_release import BASE_IMAGE_ID,PRIVATE_ROOT
from render_engine.jobs.operation_logging import bind_context,stage,JsonlSink

ROOT=Path(__file__).resolve().parents[2]
PREFLIGHT=ROOT/'release/out/v15-release-review/remote-inspect-61bf200723b547a3b765b5d45debf418/runtime-preflight.json'
PREFLIGHT_SHA='580f56cecba8045ee7c3b790c8123740ccafc3fe547609bc7adcf84fa5a17f04'
HELPER_SHA='9d2fe6a0c6239b5a14e530fbbf434de8fde676b70b16c3469b8e633e567698cb'

def configuration():
    if hashlib.sha256(PREFLIGHT.read_bytes()).hexdigest()!=PREFLIGHT_SHA:raise ValueError('Pinned preflight changed')
    p=json.loads(PREFLIGHT.read_text(encoding='utf-8'))
    names=p['compose_files'].split(',')
    if (p.get('_test_fixture') or p.get('readonly') is not True or p['image_id']!=BASE_IMAGE_ID
        or p['active_project_tasks'] or p['invalid_status_files'] or len(names)!=4
        or set(names)!=set(p['compose_sha256']) or p['postgres_service_count']!=1
        or not p['pg_dump_version'].startswith('pg_dump (PostgreSQL) 16.')
        or not all(p[k] is True for k in ('private_inputs_verified','asset_inputs_verified','candidate_verified'))):
        raise ValueError('Backup preflight is incomplete or inconsistent')
    helper=(ROOT/'deploy/scripts/prepare_deploy.sh').read_bytes()
    if hashlib.sha256(helper).hexdigest()!=HELPER_SHA or b'\r' in helper:raise ValueError('Reviewed backup helper changed')
    m=json.loads((ROOT/'configs/experiments/room8_v15_baseline.json').read_text(encoding='utf-8'))
    scene='KK-EEz16cmU14';room=scene+'/rooms/Room8/20261102T025550Z-7f677509'
    files={scene+'/points.json' if n=='points.json' else room+'/asset/'+n:h for n,h in m['asset_binding'].items()}
    files[room+'/candidate.json']=m['candidate_sha256']
    private=PRIVATE_ROOT.removeprefix('/app/data/')
    if private==PRIVATE_ROOT:raise ValueError('Private root outside data')
    files.update({private+'/'+n:h for n,h in m['private_inputs'].items()})
    return {'expected_runtime':{k:p[k] for k in ('image','image_id','compose_files','working_dir','project')},
        'compose_sha256':p['compose_sha256'],'python':'/usr/bin/python3','files':files,
        'activity_probe':ACTIVITY_PROBE,'backup_helper':base64.b64encode(helper).decode(),
        'backup_helper_sha256':HELPER_SHA,'trace_id':'v15-backup-'+uuid.uuid4().hex}

def execute(cfg):
    root=ROOT/'release/out/v15-release-review'/('backup-request-'+uuid.uuid4().hex)
    root.mkdir(parents=True,exist_ok=False)
    (root/'request.json').write_text(json.dumps({k:cfg[k] for k in ('expected_runtime','compose_sha256','files','trace_id')},indent=2),encoding='utf-8')
    with stage('room.v15.backup','ssh_backup_only'):
        reply=subprocess.run(['ssh','-o','ConnectTimeout=10','-o','StrictHostKeyChecking=yes','-p','7777',
            'zhaojy@172.25.76.201','python3 -B -c '+shlex.quote(HOST)],input=json.dumps(cfg),text=True,
            encoding='utf-8',stdout=subprocess.PIPE,timeout=1800)
        try:result=json.loads(reply.stdout)
        except ValueError:raise RuntimeError('Backup response unknown; preserve request, no retry') from None
        (root/'backup-receipt.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        if reply.returncode or result.get('backup_complete') is not True:
            raise RuntimeError('Backup failed; inspect receipt, no retry')
    return {'report':str(root/'backup-receipt.json'),**result}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-approved-backup',action='store_true')
    parser.add_argument('--submissions-paused',action='store_true')
    args=parser.parse_args(argv)
    if args.execute_approved_backup and not args.submissions_paused:parser.error('Confirm project submissions paused; no SSH started')
    cfg=configuration()
    if not args.execute_approved_backup:
        result={'mode':'plan_only','expected_runtime':cfg['expected_runtime'],'compose_sha256':cfg['compose_sha256'],
            'protected_input_files':len(cfg['files']),'database_dump':'custom format; format checked; no restore',
            'backup_executed':False,'deployed':False,'gpu_used':False}
    else:
        with bind_context(trace_id=cfg['trace_id'],sink=JsonlSink(ROOT/'data/logs/v15-backup')):
            result=execute(cfg)
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
    return result

if __name__=='__main__':main()
