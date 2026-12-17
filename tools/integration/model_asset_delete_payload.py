"""Inert deletion-only inspection and execution payloads, reusing maintained guards."""
from tools.integration.model_asset_window_payload import HOST as WINDOW_HOST


CHECKS = r'''
def check_asset(expected_status):
 value=get('/api/model-assets/'+cfg['delete_asset_id'],'preview_registration')
 require(value['asset_id']==cfg['delete_asset_id'] and value['kind']=='preview_glb' and value['sha256']==cfg['delete_sha256'] and value['status']==expected_status)
 if expected_status=='deleted':require(value['retention']=='original_bytes_retained_pending_cleanup')
 code='import hashlib,json;from pathlib import Path;p=Path("/app/data/uploaded_assets")/'+repr(cfg['delete_asset_id'])+'/"original.bin";assert p.resolve()==p and p.is_file();print(json.dumps({"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}))'
 require(json.loads(command(['docker','exec',container,cfg['python'],'-B','-c',code]))['sha256']==cfg['delete_sha256'])

def preserved():
 scan=get('/api/model-assets/'+cfg['scan_asset_id'],'preserved_scan')
 require(scan['kind']=='scan_zip' and scan['status']=='awaiting_spatial_configuration' and scan['sha256']==cfg['scan_sha256'])
 base='/api/model-assets/'+cfg['scan_asset_id']+'/scene-builds/'+cfg['build_id']
 job=get(base,'preserved_cpu_task');report=get(base+'/report','preserved_cpu_report')
 require(job['state']=='awaiting_visual_review' and job['technical_complete'] is True and job['outputs']==cfg['cpu_outputs'] and report['outputs']==cfg['cpu_outputs'])
 require(report['configuration_signature']==cfg['cpu_configuration_signature'] and report['gpu_render_used'] is False)
 for output in cfg['cpu_outputs']:
  require(output['file'] in ('scene.blend','scene.glb'))
 code='import hashlib,json;from pathlib import Path;p=Path("/app/data/uploaded_assets")/'+repr(cfg['scan_asset_id'])+'/"scene_builds"/'+repr(cfg['build_id'])+'/"output";print(json.dumps({n:{"sha256":hashlib.sha256((p/n).read_bytes()).hexdigest(),"size_bytes":(p/n).stat().st_size} for n in ["scene.blend","scene.glb"]}))'
 actual=json.loads(command(['docker','exec',container,cfg['python'],'-B','-c',code]))
 require(actual=={o['file']:{'sha256':o['sha256'],'size_bytes':o['size_bytes']} for o in cfg['cpu_outputs']})
'''


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError('Maintained window payload changed')
    return source.replace(old, new, 1)


def execution_payload():
    source = WINDOW_HOST
    source = replace_once(source, "events=[];http_checks=[];", "container=None;events=[];http_checks=[];")
    source = replace_once(source, "expected={n:opened and n.startswith('MODEL_') for n in cfg['gates']}",
                          "expected={n:opened and n=='MODEL_ASSET_DELETE_ENABLED' for n in cfg['gates']}")
    source = replace_once(source,
        "require(value['upload_enabled'] is opened and value['delete_enabled'] is opened and value['cpu_obj_processing_enabled'] is opened and value['render_enabled'] is False)",
        "require(value['upload_enabled'] is False and value['delete_enabled'] is opened and value['cpu_obj_processing_enabled'] is False and value['render_enabled'] is False)")
    source = replace_once(source, "value['scene_build']['submission_enabled'] is opened", "value['scene_build']['submission_enabled'] is False")
    source = replace_once(source, "try:\n require(cfg['approval_scope']", CHECKS + "\ntry:\n require(cfg['approval_scope']")
    source = replace_once(source, "require(cfg['mode'] in ('open','close'))", "require(cfg['mode']=='open' and cfg['scope']=='approved_single_preview_registration_delete')")
    source = replace_once(source, "verify_api(False)\n  note('create_separate_environment_overrides')",
                          "verify_api(False);check_asset('preview_only');preserved()\n  note('create_separate_environment_overrides')")
    source = replace_once(source, " note('verified')\n finish(", r'''
 note('verify_delete_identity_and_preserved_outputs')
 check_asset('preview_only');preserved();activity(container);uploads_idle(container)
 marker=target/'delete-requested.json'
 with marker.open('x') as stream:json.dump({'asset_id':cfg['delete_asset_id'],'automatic_retry':False,'trace_id':cfg['trace_id']},stream)
 note('single_delete_registration_no_retry')
 request=urllib.request.Request('http://127.0.0.1:8000/api/model-assets/'+cfg['delete_asset_id'],data=b'{"confirm_delete":true}',method='DELETE',headers={'Content-Type':'application/json','X-Trace-ID':cfg['trace_id']})
 with urllib.request.urlopen(request,timeout=15) as response:
  require(response.status==200 and response.headers.get('X-Trace-ID')==cfg['trace_id'] and bool(response.headers.get('X-Request-ID')))
  deleted=json.loads(response.read(1048577));require(deleted['asset_id']==cfg['delete_asset_id'] and deleted['status']=='deleted')
  http_checks.append({'operation':'delete_preview_registration','status':200,'trace_id':cfg['trace_id'],'request_id':response.headers['X-Request-ID']})
 check_asset('deleted');preserved()
 note('close_delete_gate_environment_only')
 container,actual,mount,running=inspect_app();require(running and identity(actual,mount,','+str(target/'open.yml')))
 compose_files_unchanged();owned_files();activity(container);uploads_idle(container)
 command(compose(target/'close.yml'),timeout=180);verify_api(False)
 container,actual,mount,running=inspect_app();require(running and identity(actual,mount,','+str(target/'close.yml')))
 verify_gates(container,False);compose_files_unchanged();verify_sources(container,m['sources']);activity(container);uploads_idle(container)
 check_asset('deleted');preserved()
 note('verified')
 finish(''')
    source = replace_once(source, "'window_configured':True,'actual_runtime':actual", "'window_configured':True,'delete_verified':True,'closed_verified':True,'original_bytes_retained':True,'actual_runtime':actual")
    return source


EXECUTE = execution_payload()
# The prefix defines helpers only. Inspection has no compose or write call.
INSPECT = EXECUTE.split("\ntry:\n require(cfg['approval_scope']", 1)[0] + r'''
try:
 note('readonly_runtime_sources_inputs_and_closed_gates')
 container,actual,data_mount,running=inspect_app();require(running and actual==m['runtime'])
 compose_files_unchanged();verify_sources(container,m['sources']);verify_gates(container,False)
 activity(container);uploads_idle(container)
 require(not command(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader,nounits']))
 path=Path(data_mount)/'.room_animation_gpu.lock';require(path.resolve(strict=True)==path and path.stat().st_ino==cfg['lock_inode'])
 lock=path.open('r');require(os.fstat(lock.fileno()).st_ino==cfg['lock_inode']);fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
 verify_api(False);check_asset('preview_only');preserved()
 print(json.dumps({'readonly':True,'runtime_verified':True,'blockers':[],'actual_runtime':actual,'compose_sha256':m['compose_sha256'],'inspected_at_epoch':time.time(),'remote_files_written':False,'render_started':False,'trace_id':cfg['trace_id'],'events':events,'http_checks':http_checks}),flush=True)
except Exception as exc:
 print(json.dumps({'readonly':True,'runtime_verified':False,'failed_stage':phase,'exception_type':type(exc).__name__,'command_exit_code':getattr(exc,'returncode',None),'remote_files_written':False,'render_started':False,'events':events,'http_checks':http_checks}),flush=True);sys.exit(2)
finally:
 if lock:lock.close()
'''
