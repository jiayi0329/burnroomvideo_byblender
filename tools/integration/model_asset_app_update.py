"""Prepare or explicitly execute one app-only update and guarded application rollback."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import shlex
import subprocess
import uuid

from render_engine.jobs.operation_logging import bind_context, JsonlSink, stage
from tools.integration.model_asset_batch import configuration as trial_configuration
from tools.integration.model_asset_release_review import GATES, ROOT
from tools.integration.model_asset_update_payload import HOST, ACTIVITY

SOURCES=('tools/integration/model_asset_app_update.py','tools/integration/model_asset_update_payload.py',
         'tools/integration/v15_deploy_payload.py','tools/integration/v15_backup_payload.py')


def sha(raw):return hashlib.sha256(raw).hexdigest()


def override(image):
    if not re.fullmatch(r'burnroom-app:[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}',image):
        raise ValueError('Reviewed local image tag required')
    return 'services:\n  app-server:\n    image: '+image+'\n    environment:\n'+''.join('      '+n+': "0"\n' for n in GATES)


def validate_cpu(receipt,plan):
    if not all(receipt.get(n) is True for n in ('backup_complete','backup_reused','candidate_reused','cpu_trial_complete','runtime_unchanged')):
        raise ValueError('Successful reused-image CPU trial required')
    if not all(receipt.get(n) is False for n in ('deployed','production_rebuilt','gpu_used','database_modified','render_started')):
        raise ValueError('CPU trial scope differs')
    if receipt['candidate_image_id']!=plan['existing_image_id'] or receipt['candidate_image']!=plan['candidate_image']:
        raise ValueError('Candidate identity differs')
    if receipt['backup_receipt_sha256']!=plan['reuse_backup_receipt_sha256']:raise ValueError('Backup binding differs')
    trial=receipt['trial']
    if not trial['main_application_imported'] or trial['real_outputs_verified']!=2 or trial['frozen_source_files']!=75:
        raise ValueError('Actual candidate/real files/frozen sources not verified')
    if not all(trial.get(n) is False for n in ('blender_build_started','gpu_used','database_accessed','production_modified')):
        raise ValueError('CPU trial execution boundary differs')


def remote_cpu(receipt):
    # Linux saves before appending the remote_receipt field to its SSH reply.
    content={k:v for k,v in receipt.items() if k!='remote_receipt'}
    return content,sha(json.dumps(content,indent=2).encode())


def prepare(cpu_path,cpu_sha,trial_plan,trial_sha,output_root=None):
    raw=Path(cpu_path).read_bytes()
    if sha(raw)!=cpu_sha:raise ValueError('CPU receipt SHA differs')
    _,old_plan,old_cfg=trial_configuration(trial_plan,trial_sha)
    receipt=json.loads(raw);validate_cpu(receipt,old_plan)
    content,remote_sha=remote_cpu(receipt)
    sources={n.removeprefix('install/'):h for n,h in old_cfg['context_files'].items() if n.startswith('install/')}
    if set(sources)!=set(old_cfg['base_sources']):raise ValueError('Source set differs')
    runtime={**old_cfg['runtime'],'compose_files':','.join(old_cfg['runtime']['compose_files'])}
    m={'runtime':runtime,'compose_sha256':old_cfg['compose_sha256'],'image':receipt['candidate_image'],
       'image_id':receipt['candidate_image_id'],'base_image_id':runtime['image_id'],
       'base_image_tag':receipt['backup']['rollback_image'],'backup_directory':receipt['backup']['backup_directory'],
       'backup':receipt['backup'],'evidence_hashes':old_cfg['backup_request']['files'],
       'old_sources':old_cfg['base_sources'],'sources':sources}
    cfg={'scope':'model_asset_app_update_and_guarded_rollback','manifest':m,'gates':list(GATES),
         'python':'/usr/bin/python3','activity_probe':ACTIVITY,'lock_inode':old_cfg['original_lock']['inode'],
         'override':override(m['image']),'rollback_override':override(m['base_image_tag']),
         'cpu_receipt_sha256':cpu_sha,'remote_cpu_receipt':receipt['remote_receipt'],
         'remote_cpu_content':content,'remote_cpu_receipt_sha256':remote_sha,
         'backup_receipt_sha256':receipt['backup_receipt_sha256']}
    folder=Path(output_root or ROOT/'release/out/model-asset-release-review')/('app-update-review-'+uuid.uuid4().hex)
    folder.mkdir(parents=True)
    with bind_context(sink=JsonlSink(folder/'operations')),stage('model.asset.update','prepare_only'):
        (folder/'config.json').write_text(json.dumps(cfg,sort_keys=True,indent=2),encoding='utf-8')
        (folder/'host.py').write_text(HOST,encoding='utf-8')
        plan={'scope':cfg['scope'],'materials':{n:sha((folder/n).read_bytes()) for n in ('config.json','host.py')},
              'executor_sources':{n:sha((ROOT/n).read_bytes()) for n in SOURCES},
              'candidate_image':m['image'],'candidate_image_id':m['image_id'],
              'cpu_receipt_sha256':cpu_sha,'backup_receipt_sha256':receipt['backup_receipt_sha256'],
              'expected_runtime':runtime,'compose_sha256':m['compose_sha256'],
              'closed_gates':list(GATES),'rollback_scope':'application_only_if_idle_and_identity_matches',
              'execution_approved':False,'deployment_approved':False,'build_authorized':False,
              'gpu_authorized':False,'new_asset_import_authorized':False,'database_restore_authorized':False}
        output=folder/'plan.json';output.write_text(json.dumps(plan,sort_keys=True,indent=2),encoding='utf-8')
        return {'plan':str(output),'plan_sha256':sha(output.read_bytes()),'candidate_image_id':m['image_id'],
                'compose_files':len(m['compose_sha256']),'deployment_approved':False}


def configuration(path,expected_sha):
    path=Path(path).resolve();raw=path.read_bytes()
    if sha(raw)!=expected_sha:raise ValueError('Plan SHA mismatch; no SSH')
    plan=json.loads(raw)
    if plan['scope']!='model_asset_app_update_and_guarded_rollback' or set(plan['materials'])!={'config.json','host.py'}:
        raise ValueError('Plan scope differs')
    if any(plan.get(n) is not False for n in ('build_authorized','gpu_authorized','new_asset_import_authorized','database_restore_authorized')):
        raise ValueError('Unexpected extra authorization')
    for name,h in plan['materials'].items():
        if Path(name).name!=name or sha((path.parent/name).read_bytes())!=h:raise ValueError('Material changed')
    if set(plan['executor_sources'])!=set(SOURCES):raise ValueError('Executor binding incomplete')
    for name,h in plan['executor_sources'].items():
        if sha((ROOT/name).read_bytes())!=h:raise ValueError('Executor source changed')
    cfg=json.loads((path.parent/'config.json').read_text(encoding='utf-8'));m=cfg['manifest']
    if (cfg['scope']!=plan['scope'] or m['runtime']!=plan['expected_runtime'] or m['compose_sha256']!=plan['compose_sha256']
            or m['image_id']!=plan['candidate_image_id'] or m['image']!=plan['candidate_image'] or cfg['gates']!=list(GATES)
            or cfg['cpu_receipt_sha256']!=plan['cpu_receipt_sha256'] or cfg['backup_receipt_sha256']!=plan['backup_receipt_sha256']
            or cfg['override']!=override(m['image']) or cfg['rollback_override']!=override(m['base_image_tag'])):
        raise ValueError('Reviewed image/Compose/closed gate binding differs')
    return path,plan,cfg


def execute(path,expected_sha):
    path,plan,cfg=configuration(path,expected_sha)
    marker=path.parent/'execution-requested.json'
    if marker.exists():raise RuntimeError('Execution already requested; inspect '+str(marker)+'; no SSH or retry')
    out=path.parent/('execution-'+uuid.uuid4().hex);out.mkdir()
    with marker.open('x',encoding='utf-8') as stream:json.dump({'plan_sha256':expected_sha,'report_directory':str(out)},stream)
    cfg={**cfg,'trace_id':'asset-update-'+uuid.uuid4().hex,'request_id':uuid.uuid4().hex}
    with bind_context(sink=JsonlSink(out/'operations')),stage('model.asset.update','approved_app_only_switch'):
        try:
            reply=subprocess.run(['ssh','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-p','7777','zhaojy@172.25.76.201',
                                  'python3 -B -c '+shlex.quote((path.parent/'host.py').read_text(encoding='utf-8'))],
                                 input=json.dumps(cfg),stdout=subprocess.PIPE,text=True,encoding='utf-8',timeout=900)
            result=json.loads(reply.stdout)
        except (OSError,ValueError,subprocess.TimeoutExpired) as exc:
            (out/'outcome-unknown.json').write_text(json.dumps({'outcome':'unknown','exception_type':type(exc).__name__,'retry':False}),encoding='utf-8')
            raise RuntimeError('Application update outcome unknown; inspect '+str(out)+'; no retry') from None
        receipt=out/'deployment-receipt.json';receipt.write_text(json.dumps(result,indent=2),encoding='utf-8')
        if (reply.returncode or result.get('deployed') is not True or result.get('readonly_acceptance_passed') is not True
                or result.get('image_id')!=plan['candidate_image_id'] or result.get('trace_id')!=cfg['trace_id']
                or any(result.get(n) is not False for n in ('gpu_used','database_modified','render_started','new_asset_imported'))):
            raise RuntimeError('App update stopped; inspect '+str(receipt)+' and rollback state; no retry')
        return {'report':str(receipt),'receipt_sha256':sha(receipt.read_bytes()),**result}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prepare',action='store_true');p.add_argument('--execute-approved-app-update',action='store_true')
    p.add_argument('--cpu-receipt',type=Path);p.add_argument('--cpu-sha');p.add_argument('--trial-plan',type=Path);p.add_argument('--trial-sha')
    p.add_argument('--plan',type=Path);p.add_argument('--plan-sha');p.add_argument('--submissions-paused',action='store_true');args=p.parse_args()
    if args.prepare==args.execute_approved_app_update:p.error('Choose prepare or approved execution')
    if args.prepare:
        if not all((args.cpu_receipt,args.cpu_sha,args.trial_plan,args.trial_sha)):p.error('CPU evidence and pinned trial plan required')
        result=prepare(args.cpu_receipt,args.cpu_sha,args.trial_plan,args.trial_sha)
    else:
        if not(args.plan and args.plan_sha and args.submissions_paused):p.error('Pinned approved plan and paused submissions required; no SSH')
        result=execute(args.plan,args.plan_sha)
    print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':main()
