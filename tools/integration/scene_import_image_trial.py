"""Prepare candidate build/CPU trial; explicit execution only. Never deploys."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import uuid
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage
from tools.integration.model_scene_build_review import remote_probe
from tools.integration.scene_import_candidate_trial import GATES

ROOT=Path(__file__).resolve().parents[2]
HOST=ROOT/'tools/integration/scene_import_image_trial_host.py'
def sha(raw):return hashlib.sha256(raw).hexdigest()


def prepare(candidate, expected, recovery=None, recovery_sha=None):
    raw=Path(candidate).read_bytes()
    if sha(raw)!=expected:raise ValueError('Candidate changed')
    cfg=json.loads(raw)
    context=(Path(candidate).parent/'candidate-context.tar.gz').read_bytes()
    if sha(context)!=cfg['candidate_context_sha256']:raise ValueError('Context changed')
    recovered=None
    if recovery:
        recovered_raw=Path(recovery).read_bytes()
        if sha(recovered_raw)!=recovery_sha:raise ValueError('Recovery evidence changed')
        recovered=json.loads(recovered_raw)
        original=recovered['receipt']
        if recovered.get('readonly') is not True or recovered.get('trial_containers') or original.get('success') is not False or original.get('stage')!='isolated_api':
            raise ValueError('Unexpected recovery state')
        if original['candidate_image']!=cfg['candidate_image'] or original['image_id']!=recovered['image_id']:
            raise ValueError('Recovered image differs')
    driver=(ROOT/'tools/integration/scene_import_candidate_trial.py').read_text(encoding='utf-8')
    driver+='\nimport json\nprint(json.dumps(run("/app",'+repr(cfg['installation_sha256'])+')),flush=True)\n'
    folder=Path(candidate).parent/('image-trial-'+uuid.uuid4().hex[:12]);folder.mkdir()
    with bind_context(sink=JsonlSink(folder/'operations')),stage('scene.import.release','prepare_candidate_image_trial'):
        plan={'scope':'candidate_build_cpu_only_no_production_switch','request_id':uuid.uuid4().hex,
              'expected_runtime':cfg['expected_runtime'],'compose_sha256':cfg['compose_sha256'],
              'candidate_image':cfg['candidate_image'],'installation':cfg['installation_sha256'],
              'context_sha256':sha(context),'context':base64.b64encode(context).decode(),
              'probe':remote_probe(),'driver':driver,'gates':GATES,
              'host_sha256':sha(HOST.read_bytes()),'local_executor_sha256':sha(Path(__file__).read_bytes()),
              'execution_approved':False}
        if recovered:
            plan['existing_image_id']=recovered['image_id']
            plan['recovery_sha256']=recovery_sha
        target=folder/'plan.json';target.write_text(json.dumps(plan,indent=2),encoding='utf-8')
        return {'plan':str(target),'plan_sha256':sha(target.read_bytes()),'execution_approved':False}


def execute(path, expected):
    path=Path(path);raw=path.read_bytes()
    if sha(raw)!=expected:raise ValueError('Plan changed; no SSH')
    cfg=json.loads(raw)
    if cfg['scope']!='candidate_build_cpu_only_no_production_switch' or cfg['host_sha256']!=sha(HOST.read_bytes()) or cfg['local_executor_sha256']!=sha(Path(__file__).read_bytes()):
        raise ValueError('Executor changed')
    with bind_context(sink=JsonlSink(path.parent/'operations')),stage('scene.import.release','approved_candidate_image_trial'):
        with (path.parent/'execution-requested.json').open('x',encoding='utf-8') as marker:
            json.dump({'plan_sha256':expected},marker)
        reply=subprocess.run(['ssh','-p','7777','-o','ConnectTimeout=10','-o','ServerAliveInterval=15',
            '-o','ServerAliveCountMax=2','zhaojy@172.25.76.201','python3 -c '+shlex.quote(HOST.read_text(encoding='utf-8'))],
            input=raw.decode('utf-8'),stdout=subprocess.PIPE,text=True,timeout=900)
        (path.parent/'stdout.log').write_text(reply.stdout,encoding='utf-8')
        if reply.returncode:raise RuntimeError('Candidate trial stopped; preserve evidence; no retry')
        result=json.loads(reply.stdout)
        (path.parent/'receipt.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate',type=Path);p.add_argument('--candidate-sha')
    p.add_argument('--recovery',type=Path);p.add_argument('--recovery-sha')
    p.add_argument('--execute-approved-image-trial',action='store_true');p.add_argument('--plan',type=Path);p.add_argument('--plan-sha')
    a=p.parse_args()
    if a.execute_approved_image_trial:
        if not a.plan or not a.plan_sha:p.error('Pinned plan required')
        result=execute(a.plan,a.plan_sha)
    else:
        if not a.candidate or not a.candidate_sha:p.error('Pinned candidate required')
        result=prepare(a.candidate,a.candidate_sha,a.recovery,a.recovery_sha)
    print(json.dumps(result,indent=2),flush=True)
