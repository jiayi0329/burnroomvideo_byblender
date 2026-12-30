"""Minimal source-only patch on deployed image; no DB/bucket operations."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import tarfile
import uuid
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage

ROOT=Path(__file__).resolve().parents[2]
NAMES=('__init__','contract','materials','runner','worker','effects')
def sha(raw):return hashlib.sha256(raw).hexdigest()


def prepare():
    release=ROOT/'release/out/scene-import-release/production-review-4986153f728f'
    receipt_raw=(release/'receipt.json').read_bytes();receipt=json.loads(receipt_raw)
    if sha(receipt_raw)!='977f5ee2e25967e871cffd8c816c0a194567a99eaa92810dd4c8080eda7ebe52' or receipt.get('success') is not True:
        raise ValueError('Verified release receipt required')
    previous=json.loads((release/'plan.json').read_text(encoding='utf-8'))
    runtime={**receipt['backup']['expected_runtime'],'image':previous['candidate_image'],
             'image_id':receipt['candidate_image_id'],
             'compose_files':[*receipt['backup']['expected_runtime']['compose_files'],receipt['override']]}
    sources={f'render_engine/controlled_v15/{name}.py':(ROOT/'render_engine/controlled_v15'/f'{name}.py').read_bytes() for name in NAMES}
    installed=json.loads((ROOT/'release/out/scene-import-release/candidate-983d2f33997b/candidate-review.json').read_text(encoding='utf-8'))['installation_sha256']
    installed.update({n:sha(b) for n,b in sources.items()})
    fingerprint=sha(json.dumps({n:sha(b) for n,b in sources.items()},sort_keys=True).encode())
    candidate='burnroom-app:scene-options-fix-'+fingerprint[:12]
    context={'install/'+n:b for n,b in sources.items()}
    context['Dockerfile.review']=('FROM '+runtime['image']+'\nWORKDIR /app\nCOPY install/render_engine/controlled_v15/ /app/render_engine/controlled_v15/\n').encode()
    folder=ROOT/'release/out/scene-import-release'/('options-patch-'+uuid.uuid4().hex[:12]);folder.mkdir()
    with bind_context(sink=JsonlSink(folder/'operations')),stage('scene.options.patch','prepare_only'):
        packed=io.BytesIO()
        with tarfile.open(fileobj=packed,mode='w:gz') as archive:
            for name,raw in context.items():
                info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o644;archive.addfile(info,io.BytesIO(raw))
        (folder/'candidate-context.tar.gz').write_bytes(packed.getvalue())
        review={'scope':'six_file_options_dependency_patch_review_only','candidate_image':candidate,
                'expected_runtime':runtime,'candidate_context_sha256':sha(packed.getvalue()),
                'installation_sha256':installed,
                'compose_sha256':{**previous['compose_sha256'],receipt['override']:previous['override_sha256']},
                'source_sha256':{n:sha(b) for n,b in sources.items()},'release_receipt_sha256':sha(receipt_raw),
                'database_changes':False,'bucket_changes':False,'render_authorized':False,'deployment_approved':False,
                'required_checks':['GET /api/room-jobs/options 200','closed gates','historical V1/V15 reports and video Range','real workbench initialization']}
        target=folder/'review.json';target.write_text(json.dumps(review,indent=2),encoding='utf-8')
        return {'review':str(target),'sha256':sha(target.read_bytes()),'candidate_image':candidate,'remote_files_written':False}


if __name__=='__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(prepare(),indent=2),flush=True)
