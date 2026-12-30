"""Bind the successful storage trial to a closed candidate. No execution tools."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import tarfile
import uuid
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage


def sha(raw):return hashlib.sha256(raw).hexdigest()


def require_trial(receipt):
    for name in ('trial_complete','migrations_verified','object_readback_verified','rollback_verified',
                 'idempotency_and_alias_verified','recent_five_verified','application_role_verified',
                 'production_runtime_unchanged','cleanup_complete'):
        if receipt.get(name) is not True:raise ValueError('Incomplete storage trial: '+name)
    if receipt.get('cleanup_errors') or any(receipt.get(name) is not False for name in
            ('vendor_contacted','worker_executed','gpu_used','production_modified')):
        raise ValueError('Trial scope differs')


def prepare(review_path,receipt_path,output_root):
    review_path=Path(review_path).resolve();receipt_path=Path(receipt_path).resolve()
    review_raw=review_path.read_bytes();review=json.loads(review_raw)
    receipt_raw=receipt_path.read_bytes();receipt=json.loads(receipt_raw);require_trial(receipt)
    trial_raw=(receipt_path.parent/'plan.json').read_bytes();trial=json.loads(trial_raw)
    if sha(trial_raw)!=receipt['plan_sha256'] or trial['source_review_sha256']!=sha(review_raw):raise ValueError('Trial source binding differs')
    raw=(review_path.parent/'sources.tar.gz').read_bytes()
    if sha(raw)!=review['bundle_sha256']:raise ValueError('Source bundle differs')
    install={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as archive:
        for member in archive:
            if not member.isfile() or not member.name.startswith('source/'):raise ValueError('Unexpected source archive')
            relative=member.name[len('source/'):]
            if '..' in Path(relative).parts or relative.startswith('/'):raise ValueError('Unsafe source path')
            if relative.startswith(('backend/','configs/processing/','render_engine/controlled_v15/')):
                data=archive.extractfile(member).read()
                if sha(data)!=review['source_sha256'][relative]:raise ValueError('Source SHA differs')
                install['install/'+relative]=data
    base=trial['expected_runtime']
    if not base['image'].startswith('burnroom-app:') or any(c.isspace() for c in base['image']):raise ValueError('Unexpected base tag')
    source_sha={name[len('install/'):]:sha(data) for name,data in install.items()}
    fingerprint=sha(json.dumps({'base':base['image_id'],'sources':source_sha},sort_keys=True).encode())
    candidate='burnroom-app:scene-import-v2-'+fingerprint[:12]
    dockerfile=('FROM '+base['image']+'\nWORKDIR /app\nCOPY install/backend/ /app/backend/\n'
        'COPY install/configs/processing/ /app/configs/processing/\n'
        'COPY install/render_engine/controlled_v15/ /app/render_engine/controlled_v15/\n'
        'ENV DK_CLOUD_V2_ENABLED=0 DK_CLOUD_IMPORT_ENABLED=0 MODEL_ASSET_UPLOAD_ENABLED=0 '
        'MODEL_ASSET_DELETE_ENABLED=0 MODEL_SPATIAL_PROCESS_ENABLED=0 MODEL_SCENE_BUILD_ENABLED=0 '
        'ROOM_JOB_RENDER_ENABLED=0 ROOM_JOB_V15_ENABLED=0 ROOM_JOB_V15_CONTROLLED_ENABLED=0\n')
    install['Dockerfile.review']=dockerfile.encode()
    folder=Path(output_root)/('candidate-'+uuid.uuid4().hex[:12]);folder.mkdir(parents=True,exist_ok=False)
    with bind_context(sink=JsonlSink(folder/'operations')),stage('scene.import.release','bind_verified_trial_candidate'):
        buffer=io.BytesIO()
        with tarfile.open(fileobj=buffer,mode='w:gz') as archive:
            for name,data in sorted(install.items()):
                info=tarfile.TarInfo(name);info.size=len(data);info.mode=0o644
                archive.addfile(info,io.BytesIO(data))
        (folder/'candidate-context.tar.gz').write_bytes(buffer.getvalue())
        plan={'scope':'closed_candidate_review_only_no_build_or_deploy','candidate_image':candidate,
            'expected_runtime':base,'compose_sha256':trial['compose_sha256'],'expected_mount':trial['expected_mount'],
            'source_review_sha256':sha(review_raw),'storage_trial_receipt_sha256':sha(receipt_raw),
            'storage_trial_plan_sha256':receipt['plan_sha256'],'candidate_context_sha256':sha(buffer.getvalue()),
            'installation_sha256':source_sha,'base_tag_must_resolve_to':base['image_id'],
            'storage_trial_verified':True,'vendor_worker_verified':False,
            'fresh_backup_complete':False,'candidate_built':False,'production_migrated':False,
            'private_bucket_created':False,'deployment_approved':False,'real_import_approved':False,
            'blockers':['fresh_backup_required','candidate_build_and_api_import_check_required',
                        'additive_production_migration_executor_required','private_bucket_provision_executor_required',
                        'app_only_switch_and_rollback_executor_required','explicit_production_write_approval_required'],
            'migration_policy':'002_only_preserve_existing_roles_passwords_and_001',
            'rollback_policy':'close_gates_stop_worker_revert_app_preserve_tables_and_objects',
            'worker_policy':'disabled_until_separate_single_scene_import_approval'}
        target=folder/'candidate-review.json';target.write_text(json.dumps(plan,indent=2),encoding='utf-8')
        return {'review':str(target),'review_sha256':sha(target.read_bytes()),'candidate_image':candidate,
                'storage_trial_verified':True,'build_started':False,'deployment_approved':False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--review',type=Path,required=True);parser.add_argument('--receipt',type=Path,required=True)
    parser.add_argument('--output-root',type=Path,default=Path(__file__).resolve().parents[2]/'release/out/scene-import-release')
    args=parser.parse_args();print(json.dumps(prepare(args.review,args.receipt,args.output_root),indent=2),flush=True)


if __name__=='__main__':main()
