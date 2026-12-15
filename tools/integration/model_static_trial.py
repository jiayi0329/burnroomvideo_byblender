"""One approved static scan trial in a disposable no-network/no-GPU container."""
import argparse,hashlib,json,os,time,zipfile
from pathlib import Path


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-approved-isolated-cpu',action='store_true');parser.add_argument('--review-sha',required=True)
    args=parser.parse_args();root=Path('/work');raw=(root/'review.json').read_bytes()
    if not args.execute_approved_isolated_cpu or hashlib.sha256(raw).hexdigest()!=args.review_sha:raise ValueError('Explicit approved scope/hash required')
    review=json.loads(raw)
    if review['scope']!='one_real_static_scan_cpu_build_no_render':raise ValueError('Wrong scope')
    if not Path('/.dockerenv').is_file() or list(Path('/dev').glob('nvidia*')) or not os.path.ismount('/app/data') or Path('/app/data/uploaded_assets').exists():raise ValueError('Fresh isolated CPU data required')
    if any(os.getenv(k)=='1' for k in ('ROOM_JOB_RENDER_ENABLED','ROOM_JOB_V15_ENABLED','ROOM_JOB_V15_CONTROLLED_ENABLED')):raise ValueError('Render gates must be closed')
    for name,sha in review['files'].items():
        path=root/name
        if path.resolve()!=path or hashlib.sha256(path.read_bytes()).hexdigest()!=sha:raise ValueError('Package changed')
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend.api.model_assets import router
    from backend.services.request_logging import OperationLoggingMiddleware
    from backend.services import model_build as builds
    from render_engine.jobs.operation_logging import bind_context,default_sink,stage
    app=FastAPI();app.add_middleware(OperationLoggingMiddleware);app.include_router(router);client=TestClient(app)
    trace='static-trial-'+review['review_id']
    def request(method,path,**kwargs):
        response=client.request(method,path,headers={'X-Trace-ID':trace,**kwargs.pop('headers',{})},**kwargs)
        if response.status_code not in (200,201,202):raise RuntimeError('Trial API failed: '+str(response.status_code))
        return response.json()
    with bind_context(sink=default_sink(),trace_id=trace),stage('model.build.trial','single_real_static_scan'):
        started=time.monotonic();source=root/'source-scan.zip';data=source.read_bytes()
        asset=request('POST','/api/model-assets',headers={'Idempotency-Key':trace+'-asset'},json={
            'filename':'room8-source-copy.zip','kind':'scan_zip','size_bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})['asset_id']
        request('PUT',f'/api/model-assets/{asset}/content',content=data)
        points=request('GET',f'/api/model-assets/{asset}/spatial-points')
        with zipfile.ZipFile(source) as archive:
            original=json.loads(archive.read('points.json'))
        if len(points['points'])!=review['point_count']:raise ValueError('Point count changed')
        for point,raw_point in zip(points['points'],original):
            if point['source_device']!=raw_point['device'] or point['source_id']!=raw_point['id'] or point['position']!=[raw_point['pose']['translation'][k] for k in ('x','y','z')] or point['source_pose']['rotation']!=raw_point['pose']['rotation']:raise ValueError('Point identity/pose changed')
        job=request('POST',f'/api/model-assets/{asset}/scene-builds',headers={'Idempotency-Key':trace+'-build'},json=review['static_request'])
        while job['state'] in ('created','preparing'):
            if time.monotonic()-started>720:raise TimeoutError('Trial deadline; no retry')
            time.sleep(1);job=request('GET',f'/api/model-assets/{asset}/scene-builds/{job["job_id"]}')
        if job['state']!='awaiting_visual_review' or not job['technical_complete']:raise RuntimeError('Static build failed: '+str(job.get('error_code')))
        report=request('GET',f'/api/model-assets/{asset}/scene-builds/{job["job_id"]}/report')
        if report['mode']!='static_scan' or report['checks']['snapshot']['triangle_count']!=review['source_triangles'] or not report['checks'].get('static_no_engineering_objects') or not report['checks'].get('point_metadata_reloaded_identical'):raise ValueError('Static checks failed')
        result={'scope':review['scope'],'asset_id':asset,'version':None,'review_id':None,'job_id':job['job_id'],
            'technical_complete':True,'visual_approved':False,'point_count':len(points['points']),
            'elapsed_seconds':time.monotonic()-started,'outputs':report['outputs'],'trace_id':trace,
            'gpu_render_used':False,'production_deployed':False}
        Path('/app/data/trial-receipt.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        pid=builds.document(builds.directory(asset,job['job_id']),'launch.json')['pid']
        for _ in range(50):
            if not Path(f'/proc/{pid}').exists():break
            time.sleep(.1)
        else:raise RuntimeError('Supervisor not exited')
        print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':main()
