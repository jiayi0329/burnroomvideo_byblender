"""Prepare or explicitly execute one backup/build/CPU batch; never deploys."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import shlex
import subprocess
import tarfile
import uuid

from render_engine.jobs.operation_logging import bind_context, JsonlSink, stage
from tools.integration.model_asset_release_review import FILES, GATES, ROOT, inspection_code
from tools.integration.model_asset_batch_payload import HOST
from tools.integration.model_scene_build_review import fixture
from tools.integration.room8_v15_patch_review import archive_bytes
from tools.integration.v15_backup_payload import HOST as BACKUP_HOST, ACTIVITY_PROBE
from tools.integration.room8_v15_backup import HELPER_SHA
from tools.integration.room8_v15_release import PRIVATE_ROOT

BASE=ROOT/'release/out/model-asset-release-review'
SOURCES=('tools/integration/model_asset_batch.py','tools/integration/model_asset_batch_payload.py',
         'tools/integration/model_asset_batch_trial.py','tools/integration/model_asset_release_review.py',
         'tools/integration/v15_backup_payload.py','tools/integration/model_scene_build_review.py')


def sha(raw):return hashlib.sha256(raw).hexdigest()


def archive_files(raw):
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as archive:
        entries=archive.getmembers()
        if len(entries)!=len({p.name for p in entries}) or any(not p.isfile() or p.name.startswith('/') or '..' in Path(p.name).parts for p in entries):
            raise ValueError('Unsafe archive')
        return {p.name:sha(archive.extractfile(p).read()) for p in entries}


def prepare(candidate_path,expected_sha,output_root=BASE):
    candidate_path=Path(candidate_path).resolve();raw=candidate_path.read_bytes()
    if sha(raw)!=expected_sha:raise ValueError('Candidate review SHA differs')
    candidate=json.loads(raw)
    if candidate['scope']!='app_only_candidate_review_no_execution' or set(candidate['files'])!=set(FILES):
        raise ValueError('Candidate scope differs')
    for name,digest in candidate['files'].items():
        if sha((ROOT/name).read_bytes())!=digest:raise ValueError('Candidate source changed')
    context=(candidate_path.parent/'candidate-context.tar.gz').read_bytes()
    if sha(context)!=candidate['candidate_context_sha256']:raise ValueError('Candidate context changed')
    folder=Path(output_root)/('batch-review-'+uuid.uuid4().hex);folder.mkdir(parents=True)
    with bind_context(sink=JsonlSink(folder/'operations')),stage('model.asset.batch','prepare_only'):
        receipt=json.loads((ROOT/'data/cpu/d1c222a5/download-receipt.json').read_text(encoding='utf-8'))
        report=json.loads(Path(receipt['build_report']).read_text(encoding='utf-8'))
        job_root=Path(receipt['glb']).parent.parent
        asset_root=job_root.parent.parent
        if not asset_root.resolve().is_relative_to((ROOT/'data/cpu').resolve()):raise ValueError('Real fixture outside evidence root')
        payload={}
        for path in asset_root.rglob('*'):
            if path.is_symlink():raise ValueError('Fixture symlink')
            if path.is_file():payload['existing/uploaded_assets/'+asset_root.name+'/'+path.relative_to(asset_root).as_posix()]=path.read_bytes()
        for item in receipt['outputs']:
            if sha((job_root/'output'/item['file']).read_bytes())!=item['sha256']:raise ValueError('Real output changed')
        if report['outputs']!=receipt['outputs']:raise ValueError('Real report differs')
        synthetic,_=fixture();payload['synthetic.zip']=synthetic
        payload['driver.py']=(ROOT/'tools/integration/model_asset_batch_trial.py').read_bytes()
        trial_cfg={'installation':candidate['files'],'gates':list(GATES),'existing_asset':asset_root.name,'existing_job':job_root.name,
                   'glb_fixture':'existing/'+Path(receipt['glb']).relative_to(asset_root.parent.parent).as_posix(),
                   'record_file':'uploaded_assets/'+asset_root.name+'/record.json',
                   'fixtures':{n:sha(b) for n,b in payload.items() if n!='driver.py'},
                   'spatial':{'coordinate_basis':'raw_obj_xy','units':'metres','confirmed':True,'polygon':[[0,0],[4,0],[4,3],[0,3]]},
                   'trace_id':'model-asset-trial-'+uuid.uuid4().hex}
        payload['trial.json']=json.dumps(trial_cfg,sort_keys=True).encode()
        trial=archive_bytes(payload)
        if len(trial)>32*1024**2:raise ValueError('Trial package exceeds reviewed budget')
        baseline=json.loads((ROOT/'configs/experiments/room8_v15_baseline.json').read_text(encoding='utf-8'))
        room='KK-EEz16cmU14/rooms/Room8/20261102T025550Z-7f677509'
        protected={'KK-EEz16cmU14/points.json' if n=='points.json' else room+'/asset/'+n:h for n,h in baseline['asset_binding'].items()}
        protected[room+'/candidate.json']=baseline['candidate_sha256']
        private=PRIVATE_ROOT.removeprefix('/app/data/')
        if private==PRIVATE_ROOT:raise ValueError('Private root outside production data')
        protected.update({private+'/'+n:h for n,h in baseline['private_inputs'].items()})
        helper=(ROOT/'deploy/scripts/prepare_deploy.sh').read_bytes()
        if sha(helper)!=HELPER_SHA or b'\r' in helper:raise ValueError('Reviewed backup helper changed')
        runtime={**candidate['expected_runtime'],'compose_files':','.join(candidate['expected_runtime']['compose_files'])}
        backup={'expected_runtime':runtime,'compose_sha256':candidate['compose_sha256'],'files':protected,
                'python':'/usr/bin/python3','activity_probe':ACTIVITY_PROBE,'backup_helper':base64.b64encode(helper).decode(),
                'backup_helper_sha256':HELPER_SHA,'trace_id':trial_cfg['trace_id']}
        review=json.loads((ROOT/'release/out/model-asset-release-review/review-c7f40156b4ec47e2baccd13f6a2c4632/inspect-1f2b6fb59b2540ef91fcd904d93e87fd/runtime.json').read_text(encoding='utf-8'))
        # Bind exact evidence bytes, not a re-serialized approximation.
        runtime_file=ROOT/'release/out/model-asset-release-review/review-c7f40156b4ec47e2baccd13f6a2c4632/inspect-1f2b6fb59b2540ef91fcd904d93e87fd/runtime.json'
        if sha(runtime_file.read_bytes())!=candidate['runtime_sha256']:raise ValueError('Runtime evidence changed')
        cfg={'scope':'backup_build_cpu_trial_no_switch','runtime':candidate['expected_runtime'],
             'compose_sha256':candidate['compose_sha256'],'app_data_mount':candidate['app_data_mount'],
             'base_sources':review['source_sha256'],'gates':list(GATES),'readonly_probe':inspection_code(FILES),
             'original_launcher_sha256':review['original_launcher_sha256'],
             'original_lock':review['lock'],
             'candidate_image':'burnroom-app:model-assets-'+candidate['candidate_context_sha256'][:12],
             'candidate_sha256':sha(context),'context_files':archive_files(context),
             'trial_sha256':sha(trial),'trial_files':archive_files(trial),'backup_request':backup}
        (folder/'candidate-context.tar.gz').write_bytes(context);(folder/'trial-package.tar.gz').write_bytes(trial)
        (folder/'batch-config.json').write_text(json.dumps(cfg,sort_keys=True,indent=2),encoding='utf-8')
        (folder/'host.py').write_text(HOST,encoding='utf-8');(folder/'backup-host.py').write_text(BACKUP_HOST,encoding='utf-8')
        materials={n:sha((folder/n).read_bytes()) for n in ('candidate-context.tar.gz','trial-package.tar.gz','batch-config.json','host.py','backup-host.py')}
        plan={'scope':cfg['scope'],'candidate_review_sha256':expected_sha,'materials':materials,
              'executor_sources':{n:sha((ROOT/n).read_bytes()) for n in SOURCES},
              'expected_runtime':cfg['runtime'],'compose_sha256':cfg['compose_sha256'],
              'candidate_image':cfg['candidate_image'],'resources':{'cpu_cores':4,'memory_bytes':8*1024**3,
              'pids':256,'cpu_timeout_seconds':120,'image_build_timeout_seconds':180,'trial_output_bytes':2*1024**3},
              'protected_inputs':len(protected),'private_real_fixture_files':len(trial_cfg['fixtures'])-1,
              'production_switch_authorized':False,'gpu_authorized':False,'blender_build_authorized':False,
              'execution_approved':False,'backup_complete':False,'cpu_trial_complete':False}
        plan_raw=json.dumps(plan,sort_keys=True,indent=2).encode();(folder/'plan.json').write_bytes(plan_raw)
        return {'plan':str(folder/'plan.json'),'plan_sha256':sha(plan_raw),'candidate_image':cfg['candidate_image'],
                'trial_package_bytes':len(trial),'protected_inputs':len(protected),'execution_approved':False}


def configuration(plan_path,expected_sha):
    path=Path(plan_path).resolve();raw=path.read_bytes()
    if sha(raw)!=expected_sha:raise ValueError('Plan SHA mismatch; no SSH')
    plan=json.loads(raw)
    if plan['scope']!='backup_build_cpu_trial_no_switch' or any(plan.get(n) is not False for n in ('production_switch_authorized','gpu_authorized','blender_build_authorized')):
        raise ValueError('Plan scope differs')
    if set(plan['materials'])!={'candidate-context.tar.gz','trial-package.tar.gz','batch-config.json','host.py','backup-host.py'}:
        raise ValueError('Incomplete material binding')
    for name,digest in plan['materials'].items():
        if Path(name).name!=name or sha((path.parent/name).read_bytes())!=digest:raise ValueError('Reviewed material changed')
    for name,digest in plan['executor_sources'].items():
        if name not in SOURCES or sha((ROOT/name).read_bytes())!=digest:raise ValueError('Executor source changed')
    if set(plan['executor_sources'])!=set(SOURCES):raise ValueError('Incomplete executor binding')
    cfg=json.loads((path.parent/'batch-config.json').read_text(encoding='utf-8'))
    if cfg['runtime']!=plan['expected_runtime'] or cfg['compose_sha256']!=plan['compose_sha256']:
        raise ValueError('Runtime binding differs')
    return path,plan,cfg


def execute(plan_path,expected_sha):
    path,plan,cfg=configuration(plan_path,expected_sha)
    marker=path.parent/'execution-requested.json'
    if marker.exists():
        raise RuntimeError('This plan already has an execution request; inspect '+str(marker)+'; no SSH or automatic retry')
    out=path.parent/('execution-'+uuid.uuid4().hex);out.mkdir()
    with marker.open('x',encoding='utf-8') as stream:json.dump({'plan_sha256':expected_sha,'report_directory':str(out)},stream)
    cfg={**cfg,'request_id':uuid.uuid4().hex,
         'candidate':base64.b64encode((path.parent/'candidate-context.tar.gz').read_bytes()).decode(),
         'trial':base64.b64encode((path.parent/'trial-package.tar.gz').read_bytes()).decode(),
         'backup_host':(path.parent/'backup-host.py').read_text(encoding='utf-8')}
    with bind_context(sink=JsonlSink(out/'operations')),stage('model.asset.batch','approved_batch_ssh'):
        try:
            reply=subprocess.run(['ssh','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-p','7777','zhaojy@172.25.76.201',
                                  'python3 -B -c '+shlex.quote((path.parent/'host.py').read_text(encoding='utf-8'))],
                                 input=json.dumps(cfg),stdout=subprocess.PIPE,text=True,encoding='utf-8',timeout=1800)
            receipt=json.loads(reply.stdout)
        except (OSError,ValueError,subprocess.TimeoutExpired) as exc:
            (out/'outcome-unknown.json').write_text(json.dumps({'outcome':'unknown','exception_type':type(exc).__name__,'retry':False}),encoding='utf-8')
            raise RuntimeError('Batch outcome unknown; preserve evidence, no retry') from None
        (out/'batch-receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
        if (reply.returncode or not receipt.get('cpu_trial_complete') or not receipt.get('backup_complete')
                or receipt.get('runtime_unchanged') is not True or receipt.get('candidate_image')!=cfg['candidate_image']
                or not str(receipt.get('candidate_image_id','')).startswith('sha256:')
                or any(receipt.get(n) is not False for n in ('deployed','production_rebuilt','gpu_used','database_modified','render_started'))):
            raise RuntimeError('Batch stopped; inspect '+str(out/'batch-receipt.json')+'; no retry')
        return {'report':str(out/'batch-receipt.json'),'receipt_sha256':sha((out/'batch-receipt.json').read_bytes()),**receipt}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prepare',action='store_true');p.add_argument('--candidate',type=Path);p.add_argument('--candidate-sha')
    p.add_argument('--execute-approved-batch',action='store_true');p.add_argument('--submissions-paused',action='store_true')
    p.add_argument('--plan',type=Path);p.add_argument('--plan-sha');args=p.parse_args()
    if args.prepare==args.execute_approved_batch:p.error('Choose prepare or explicitly approved execution')
    if args.prepare:
        if not args.candidate or not args.candidate_sha:p.error('Candidate review and SHA required')
        result=prepare(args.candidate,args.candidate_sha)
    else:
        if not args.plan or not args.plan_sha or not args.submissions_paused:p.error('Pinned plan/SHA and paused submissions required; no SSH')
        result=execute(args.plan,args.plan_sha)
    print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':main()
