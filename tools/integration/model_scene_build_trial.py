"""Single synthetic ASGI->Blender CPU trial inside the reviewed disposable container.

Not a host executor. No Docker/SSH commands, no public listener, no rendering.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-approved-isolated-cpu', action='store_true')
    parser.add_argument('--review-sha', required=True)
    args = parser.parse_args()
    root = Path('/work')
    raw = (root/'review.json').read_bytes()
    if not args.execute_approved_isolated_cpu or hashlib.sha256(raw).hexdigest() != args.review_sha:
        raise RuntimeError('Reviewed scope/hash and explicit execution approval required')
    review = json.loads(raw)
    if not Path('/.dockerenv').is_file() or list(Path('/dev').glob('nvidia*')) or not os.path.ismount('/app/data'):
        raise RuntimeError('Disposable no-GPU container with independent data mount required')
    if Path('/app/data/uploaded_assets').exists():
        raise RuntimeError('Fresh trial data required; no reuse or automatic retry')
    for name in ('MODEL_ASSET_UPLOAD_ENABLED','MODEL_SPATIAL_PROCESS_ENABLED','MODEL_SCENE_BUILD_ENABLED'):
        if os.getenv(name) != '1': raise RuntimeError('Isolated API gate missing')
    if any(os.getenv(name) == '1' for name in ('ROOM_JOB_RENDER_ENABLED','ROOM_JOB_V15_ENABLED','ROOM_JOB_V15_CONTROLLED_ENABLED')):
        raise RuntimeError('Render gates must remain closed')
    for name, sha in review['files'].items():
        path = root/name
        if path.resolve() != path or hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            raise RuntimeError('Reviewed trial package changed')
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend.api.model_assets import router
    from backend.services.request_logging import OperationLoggingMiddleware
    from render_engine.jobs.operation_logging import bind_context, default_sink, stage
    from backend.services import model_build as builds
    app = FastAPI(); app.add_middleware(OperationLoggingMiddleware); app.include_router(router)
    client = TestClient(app)
    trace = 'cpu-trial-'+review['review_id']
    def request(method, path, **kwargs):
        response = client.request(method, path, headers={'X-Trace-ID':trace, **kwargs.pop('headers',{})}, **kwargs)
        if response.status_code not in (200,201,202):
            raise RuntimeError('Trial API rejected: HTTP '+str(response.status_code))
        return response.json()
    started = time.monotonic()
    with bind_context(sink=default_sink(), trace_id=trace), stage('model.build.trial','single_real_cpu_trial'):
        raw_zip = (root/'synthetic-scan.zip').read_bytes()
        asset = request('POST','/api/model-assets',headers={'Idempotency-Key':trace+'-asset'},json={
            'filename':'synthetic-scan.zip','kind':'scan_zip','size_bytes':len(raw_zip),
            'sha256':hashlib.sha256(raw_zip).hexdigest()})['asset_id']
        request('PUT',f'/api/model-assets/{asset}/content',content=raw_zip)
        version = request('POST',f'/api/model-assets/{asset}/spatial-versions',
            headers={'Idempotency-Key':trace+'-spatial'},json=review['spatial_configuration'])['version']
        context = request('POST',f'/api/model-assets/{asset}/spatial-versions/{version}/reviews',
            headers={'Idempotency-Key':trace+'-context'},json=review['context_configuration'])['review_id']
        job = request('POST',f'/api/model-assets/{asset}/scene-builds',headers={'Idempotency-Key':trace+'-build'},
            json={'version':version,'review_id':context,'confirmed':True})
        while job['state'] in ('created','preparing'):
            if time.monotonic()-started > 720: raise RuntimeError('Trial total deadline; no retry')
            time.sleep(1)
            job = request('GET',f'/api/model-assets/{asset}/scene-builds/{job["job_id"]}')
        if job['state'] != 'awaiting_visual_review' or not job['technical_complete']:
            raise RuntimeError('CPU trial failed; preserve task and private logs: '+str(job.get('error_code')))
        report = request('GET',f'/api/model-assets/{asset}/scene-builds/{job["job_id"]}/report')
        result = {'scope':'one_real_synthetic_cpu_build_no_render', 'asset_id':asset, 'version':version,
                  'review_id':context,'job_id':job['job_id'],'technical_complete':True,'visual_approved':False,
                  'elapsed_seconds':time.monotonic()-started,'outputs':report['outputs'],
                  'trace_id':trace,'gpu_render_used':False,'production_deployed':False}
        Path('/app/data/trial-receipt.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        # Allow the supervisor to exit cleanly before the disposable container exits.
        pid = builds.document(builds.directory(asset,job['job_id']),'launch.json')['pid']
        for _ in range(50):
            if not Path(f'/proc/{pid}').exists(): break
            time.sleep(.1)
        else: raise RuntimeError('Supervisor has not exited; preserve trial for review')
        print(json.dumps(result,indent=2),flush=True)


if __name__ == '__main__': main()
