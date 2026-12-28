"""Read-only reconciliation and guarded app rollback. No CLI or credentials."""
import hashlib
import json
from pathlib import Path
import subprocess
from render_engine.jobs.operation_logging import traced
from tools.integration.scene_import_release_guards import rollback_arguments


def query(args):
    return subprocess.check_output(args,text=True,stderr=subprocess.PIPE,timeout=30).strip()


def identity(container):
    value=json.loads(query(['docker','inspect','--format','{{json .}}',container]))
    labels=value['Config']['Labels']
    return {'image':value['Config']['Image'],'image_id':value['Image'],
            'compose_files':labels.get('com.docker.compose.project.config_files','').split(','),
            'working_dir':labels.get('com.docker.compose.project.working_dir'),
            'project':labels.get('com.docker.compose.project')}, value


@traced('scene.import.release','runtime_reconciliation')
def reconcile(runtime, candidate_image_id, candidate_tag, expected_override):
    ids=query(['docker','ps','-aq','--filter','label=com.docker.compose.service=app-server',
               '--filter','label=com.docker.compose.project='+runtime['project']]).split()
    if len(ids)!=1:return {'state':'ambiguous','verified':False,'app_count':len(ids)}
    actual,detail=identity(ids[0])
    original=actual==runtime
    expected={**runtime,'image':candidate_tag,'image_id':candidate_image_id,
              'compose_files':[*runtime['compose_files'],expected_override]}
    candidate=actual==expected
    mount=[m for m in detail.get('Mounts',[]) if m.get('Destination')=='/app/data']
    mount_ok=len(mount)==1 and mount[0].get('Type')=='bind' and mount[0].get('Source')=='/data/zhaojy/burnroom-data/app-data'
    return {'state':'original' if original else 'candidate' if candidate else 'unexpected',
            'running':detail['State']['Running'] is True,'mount_verified':mount_ok,
            'verified':(original or candidate) and mount_ok and detail['State']['Running'] is True,
            'container_id':ids[0],'actual_runtime':actual}


@traced('scene.import.release','safe_app_rollback')
def rollback(runtime, override, expected_sha, rollback_tag, verify_safe, save, *, authorized=False):
    if authorized is not True:raise ValueError('Rollback not authorized')
    args=rollback_arguments(runtime,override)
    path=Path(override)
    if path.resolve()!=path or path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=expected_sha:
        raise ValueError('Rollback file changed')
    if verify_safe() is not True:raise ValueError('Activity or runtime unknown; rollback blocked')
    actual=query(['docker','image','inspect','--format','{{.Id}}',rollback_tag])
    if actual!=runtime['image_id']:raise ValueError('Rollback tag changed')
    config=json.loads(query(args[:args.index('up')]+['config','--format','json']))
    app=config['services']['app-server']
    if app['image']!=rollback_tag:raise ValueError('Effective rollback image differs')
    from tools.integration.scene_import_candidate_trial import GATES
    if any(str(app.get('environment',{}).get(k,'0'))!='0' for k in GATES):
        raise ValueError('Rollback gates must remain closed')
    if verify_safe() is not True:raise ValueError('Final rollback preconditions failed')
    save({'pending_stage':'rollback_app','runtime_unknown':True})
    subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,timeout=120)
    # Verify actual tag, original image ID, exact Compose chain plus rollback, mount and state.
    result=reconcile(runtime,runtime['image_id'],rollback_tag,override)
    if result['state']!='candidate' or result.get('verified') is not True:
        raise ValueError('Rollback command completed but runtime not verified')
    return {'verified':True,'database_restored':False,'objects_deleted':False,'actual_runtime':result['actual_runtime']}
