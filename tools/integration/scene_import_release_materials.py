"""Bind current evidence and executor components. Local preparation only."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid
from render_engine.jobs.operation_logging import bind_context, JsonlSink, stage

ROOT = Path(__file__).resolve().parents[2]
COMPONENTS = ('scene_import_release_sequence.py', 'scene_import_release_guards.py',
              'scene_import_migration_step.py', 'scene_import_candidate_trial.py',
              'scene_import_local_candidate_check.py')


def sha(raw): return hashlib.sha256(raw).hexdigest()


def prepare(candidate, expected, local_receipt, local_sha, output):
    raw = Path(candidate).read_bytes()
    if sha(raw) != expected: raise ValueError('Candidate evidence changed')
    cfg = json.loads(raw)
    checked = Path(local_receipt).read_bytes()
    if sha(checked) != local_sha: raise ValueError('Local API evidence changed')
    result = json.loads(checked)
    if result.get('candidate_review_sha256') != expected or result.get('closed_api_verified') is not True:
        raise ValueError('API evidence binding differs')
    if result.get('scope') != 'local_source_check_not_candidate_container':
        raise ValueError('Unexpected evidence scope')
    context = Path(candidate).parent/'candidate-context.tar.gz'
    if sha(context.read_bytes()) != cfg['candidate_context_sha256']: raise ValueError('Candidate context changed')
    folder = Path(output)/('materials-'+uuid.uuid4().hex[:12]); folder.mkdir(parents=True)
    with bind_context(sink=JsonlSink(folder/'operations')), stage('scene.import.release','bind_execution_materials'):
        plan = {'scope':'release_materials_only_not_execution_plan', 'candidate_image':cfg['candidate_image'],
                'candidate_review_sha256':expected, 'local_api_receipt_sha256':local_sha,
                'expected_runtime':cfg['expected_runtime'], 'compose_sha256':cfg['compose_sha256'],
                'components_sha256':{n:sha((ROOT/'tools/integration'/n).read_bytes()) for n in COMPONENTS},
                'production_execution_ready':False, 'execution_approved':False,
                'blockers':['concrete_backup_adapter_missing','candidate_container_adapter_missing',
                            'maintenance_lock_lifetime_adapter_missing','storage_credentials_isolation_adapter_missing',
                            'app_switch_and_reconciliation_adapter_missing','fresh_backup_required'],
                'excludes':['vendor_download','gpu_render','new_asset_processing','git_commit'],
                'storage_changes_on_failure':'preserve_tables_and_objects_no_automatic_restore'}
        path = folder/'materials.json'; path.write_text(json.dumps(plan,indent=2),encoding='utf-8')
        return {'report':str(path), 'sha256':sha(path.read_bytes()), 'production_execution_ready':False}


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate',type=Path,required=True);p.add_argument('--candidate-sha',required=True)
    p.add_argument('--local-receipt',type=Path,required=True);p.add_argument('--local-sha',required=True)
    p.add_argument('--output',type=Path,default=ROOT/'release/out/scene-import-release')
    a=p.parse_args();print(json.dumps(prepare(a.candidate,a.candidate_sha,a.local_receipt,a.local_sha,a.output),indent=2),flush=True)
