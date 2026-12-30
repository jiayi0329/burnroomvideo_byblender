"""App-only switch adapter. No automatic entry point or broad Compose up."""
import re
import subprocess
import hashlib
from pathlib import Path
from tools.integration.scene_import_release_guards import rollback_arguments
from render_engine.jobs.operation_logging import traced


@traced('scene.import.release','app_only_switch')
def switch_app(runtime, override, *, expected_image_id, candidate_tag, verify_current,
               verify_idle_and_closed, save, authorized=False, override_sha256=None):
    if authorized is not True: raise ValueError('Application switch not approved')
    if not re.fullmatch(r'sha256:[a-f0-9]{64}',expected_image_id):raise ValueError('Image ID invalid')
    if not re.fullmatch(r'burnroom-app:scene-(?:import-v2|options-fix)-[a-f0-9]{12}',candidate_tag):raise ValueError('Candidate tag invalid')
    if verify_current() is not True or verify_idle_and_closed() is not True:raise ValueError('Runtime preconditions failed')
    actual=subprocess.check_output(['docker','image','inspect','--format','{{.Id}}',candidate_tag],text=True,timeout=30).strip()
    if actual!=expected_image_id:raise ValueError('Candidate tag changed')
    args=rollback_arguments(runtime,override)
    path=Path(override)
    if not override_sha256 or path.resolve()!=path or path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=override_sha256:
        raise ValueError('Approved override bytes differ')
    # Approval binds override bytes elsewhere; also require the effective service image.
    effective=subprocess.check_output(args[:args.index('up')]+['config','--format','json'],text=True,timeout=30)
    import json
    config=json.loads(effective)
    app=config['services']['app-server']
    if app['image']!=candidate_tag:raise ValueError('Effective service image differs')
    protected=('DK_CLOUD_V2_ENABLED','DK_CLOUD_IMPORT_ENABLED','SCENE_PROCESSING_REGISTER_ENABLED',
               'MODEL_ASSET_UPLOAD_ENABLED','MODEL_ASSET_DELETE_ENABLED','MODEL_SPATIAL_PROCESS_ENABLED',
               'MODEL_SCENE_BUILD_ENABLED','ROOM_JOB_RENDER_ENABLED','ROOM_JOB_V15_ENABLED','ROOM_JOB_V15_CONTROLLED_ENABLED')
    if any(str(app.get('environment',{}).get(key,'0'))!='0' for key in protected):
        raise ValueError('Effective gates not closed')
    if verify_current() is not True or verify_idle_and_closed() is not True:raise ValueError('Final preconditions failed')
    save({'pending_stage':'switch_app','candidate_image_id':expected_image_id,'runtime_unknown':True})
    # Caller must capture/reconcile failures; no blind retries or database rollback.
    subprocess.run(args,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
    return {'switch_command_completed':True,'verified':False,'runtime_reconciliation_required':True}
