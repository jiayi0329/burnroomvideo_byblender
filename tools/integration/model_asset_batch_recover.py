"""Read-only recovery of a failed batch's backup receipt and build log. No retry."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import uuid

from render_engine.jobs.operation_logging import bind_context, JsonlSink, stage


HOST=r'''
import contextlib,hashlib,io,json,subprocess,sys,tarfile
from pathlib import Path
cfg=json.load(sys.stdin);phase='read_existing_backup'
def digest(path):
 h=hashlib.sha256()
 with path.open('rb') as source:
  for chunk in iter(lambda:source.read(1048576),b''):h.update(chunk)
 return h.hexdigest()
def require(ok):
 if not ok:raise ValueError('readonly_recovery_rejected')
try:
 root=Path(cfg['backup_directory']);require(root.resolve(strict=True)==root)
 receipt=root/'backup-receipt.json';backup=json.loads(receipt.read_text())
 require(backup['backup_complete'] and backup['database_dump_format_checked'])
 require(backup['trace_id']==cfg['backup_trace_id'])
 require(all(backup[n] is True for n in ('running_image_unchanged','compose_unchanged','original_inputs_unchanged')))
 for name,sha in backup['sha256'].items():
  require(Path(name).name==name and (root/name).resolve(strict=True)==root/name)
  require(digest(root/name)==sha)
 for i,name in enumerate(cfg['runtime']['compose_files'],1):
  require(backup['sha256']['compose-'+str(i)+'.yml']==cfg['compose_sha256'][name])
 phase='verify_existing_selected_input_archive'
 with tarfile.open(root/'room8-protected-selected.tar.gz') as archive:
  members=archive.getmembers();require(all(m.isfile() for m in members))
  for name,sha in cfg['protected_inputs'].items():
   h=hashlib.sha256()
   with archive.extractfile(name) as source:
    for chunk in iter(lambda:source.read(1048576),b''):h.update(chunk)
   require(h.hexdigest()==sha)
 phase='verify_rollback_image'
 actual_id=subprocess.check_output(['docker','image','inspect','--format','{{.Id}}',backup['rollback_image']],text=True,stderr=subprocess.PIPE,timeout=30).strip()
 require(actual_id==cfg['runtime']['image_id'])
 phase='read_failed_build_log'
 directory=Path(cfg['remote_directory']);require(directory.resolve(strict=True)==directory)
 log=directory/'build.log';require(log.resolve(strict=True)==log and log.stat().st_size<=1048576)
 text=log.read_text(errors='replace')
 phase='readonly_runtime_recheck'
 stream=io.StringIO()
 with contextlib.redirect_stdout(stream):exec(cfg['readonly_probe'],{})
 observed=json.loads(stream.getvalue())
 result={'scope':'readonly_existing_batch_recovery','readonly':True,'remote_files_written':False,
  'backup':backup,'backup_receipt_sha256':digest(receipt),'backup_artifacts_verified':True,
  'protected_inputs_verified':len(cfg['protected_inputs']),
  'build_log_tail':'\n'.join(text.splitlines()[-80:]),'runtime':observed,
  'runtime_unchanged':observed['actual_runtime']==cfg['runtime'] and observed['compose_sha256']==cfg['compose_sha256'],
  'candidate_image':cfg['candidate_image'],'candidate_image_id':None,'candidate_user':None,
  'candidate_layers_match_base':False,'staging_permissions':[],
  'deployed':False,'render_started':False}
 ids=subprocess.run(['docker','image','inspect','--format','{{.Id}}',cfg['candidate_image']],capture_output=True,text=True,timeout=30)
 if ids.returncode==0:
  result['candidate_image_id']=ids.stdout.strip()
  result['candidate_user']=subprocess.check_output(['docker','image','inspect','--format','{{.Config.User}}',cfg['candidate_image']],text=True,stderr=subprocess.PIPE,timeout=30).strip()
  def layers(image):return json.loads(subprocess.check_output(['docker','image','inspect','--format','{{json .RootFS.Layers}}',image],text=True,stderr=subprocess.PIPE,timeout=30))
  base=layers(cfg['runtime']['image_id']);result['candidate_layers_match_base']=layers(result['candidate_image_id'])[:len(base)]==base
 for name in ('review','review/driver.py','review/trial.json','trial-data'):
  p=directory/name
  if p.exists():
   require(p.resolve(strict=True)==p);s=p.stat()
   result['staging_permissions'].append({'path':name,'uid':s.st_uid,'gid':s.st_gid,'mode':oct(s.st_mode & 0o777)})
 error=directory/'cpu-stderr.log'
 if error.is_file():
  require(error.resolve(strict=True)==error and error.stat().st_size<=1048576)
  result['cpu_stderr_tail']='\n'.join(error.read_text(errors='replace').splitlines()[-100:])
 print(json.dumps(result))
except BaseException as exc:
 print(json.dumps({'error_code':'readonly_batch_recovery_failed','failed_stage':phase,'exception_type':type(exc).__name__,'command_exit_code':getattr(exc,'returncode',None),'remote_files_written':False}));sys.exit(2)
'''


def digest(raw):return hashlib.sha256(raw).hexdigest()


def request(plan_path,expected_sha,failure_path):
    path=Path(plan_path).resolve();raw=path.read_bytes()
    if digest(raw)!=expected_sha:raise ValueError('Original plan SHA mismatch')
    plan=json.loads(raw)
    if plan['scope'] not in ('backup_build_cpu_trial_no_switch','resume_candidate_build_cpu_trial'):raise ValueError('Unexpected failed plan')
    # Read immutable old materials; do not load or execute the old executor.
    for name,sha in plan['materials'].items():
        if Path(name).name!=name or digest((path.parent/name).read_bytes())!=sha:raise ValueError('Old plan material changed')
    marker=json.loads((path.parent/'execution-requested.json').read_text(encoding='utf-8'))
    if marker['plan_sha256']!=expected_sha:raise ValueError('Execution marker plan SHA differs')
    failure_path=Path(failure_path).resolve()
    if Path(marker['report_directory']).resolve()!=failure_path.parent or failure_path.name!='batch-receipt.json':
        raise ValueError('Failure receipt not bound to original execution')
    failure=json.loads(failure_path.read_text(encoding='utf-8'))
    if (failure.get('failed_stage') not in ('build_candidate_no_network_no_install','isolated_cpu_api_trial_no_blender') or failure.get('backup_complete') is not True
            or failure.get('deployed') is not False or failure.get('render_started') is not False):
        raise ValueError('Only pre-trial build failure recovery supported')
    cfg=json.loads((path.parent/'batch-config.json').read_text(encoding='utf-8'))
    # Remote paths are POSIX: use their literal slash-delimited parent.
    root=cfg['runtime']['working_dir'].rsplit('/',1)[0]
    if not re.fullmatch(re.escape(root)+r'/model-asset-batch-[a-f0-9]{32}',failure['remote_directory']):
        raise ValueError('Unexpected failed batch directory')
    if not re.fullmatch(r'/data/zhaojy/burnroom-data/deploy-backups/[0-9]{8}T[0-9]{6}Z-[0-9]+',failure['backup_directory']):
        raise ValueError('Unexpected backup directory')
    return path,{'runtime':cfg['runtime'],'compose_sha256':cfg['compose_sha256'],
                 'readonly_probe':cfg['readonly_probe'],'candidate_image':cfg['candidate_image'],
                 'backup_directory':failure['backup_directory'],'remote_directory':failure['remote_directory'],
                 'backup_trace_id':cfg.get('reuse_backup',{}).get('receipt',{}).get('trace_id',cfg['backup_request']['trace_id']),
                 'protected_inputs':cfg['backup_request']['files']}


def inspect(plan,sha,failure):
    path,cfg=request(plan,sha,failure)
    folder=path.parent/('recovery-'+uuid.uuid4().hex);folder.mkdir()
    with bind_context(sink=JsonlSink(folder/'operations')),stage('model.asset.batch','readonly_failure_recovery'):
        reply=subprocess.run(['ssh','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-p','7777','zhaojy@172.25.76.201',
                              'python3 -B -c '+shlex.quote(HOST)],input=json.dumps(cfg),stdout=subprocess.PIPE,
                             text=True,encoding='utf-8',timeout=240)
        result=json.loads(reply.stdout)
        output=folder/'recovery.json';output.write_text(json.dumps(result,indent=2),encoding='utf-8')
        if reply.returncode:raise RuntimeError('Read-only recovery stopped; inspect '+str(output)+'; no retry')
        return {'report':str(output),'recovery_sha256':digest(output.read_bytes()),
                'backup_receipt_sha256':result['backup_receipt_sha256'],
                'backup_artifacts_verified':result['backup_artifacts_verified'],'runtime_unchanged':result['runtime_unchanged'],
                'candidate_image_id':result['candidate_image_id'],'candidate_user':result['candidate_user'],
                'candidate_layers_match_base':result['candidate_layers_match_base'],
                'staging_permissions':result['staging_permissions'],'readonly':True,'remote_files_written':False}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--plan-sha',required=True);p.add_argument('--failure',type=Path,required=True);args=p.parse_args()
    print(json.dumps(inspect(args.plan,args.plan_sha,args.failure),indent=2),flush=True)


if __name__=='__main__':main()
