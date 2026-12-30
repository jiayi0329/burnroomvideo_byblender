"""Diagnose only vendor read APIs; stop at the first rejection, never download."""
import argparse
import getpass
import hashlib
import json
from pathlib import Path
import sys
import uuid

from backend.services import vendor_cloud as cloud, model_assets as assets
from render_engine.jobs.operation_logging import JsonlSink, bind_context, stage
from tools.integration.vendor_cloud_probe import readonly_environment

ROOT=Path(__file__).resolve().parents[2]


def diagnose(secret,scene,output_root,scene_only=False):
    cloud.scene_code(scene)
    cloud.require(isinstance(secret,str) and bool(secret.strip()) and not any(c in secret for c in '\r\n'),'vendor_authorization_invalid')
    folder=Path(output_root).resolve()/('diagnose-'+uuid.uuid4().hex);folder.mkdir(parents=True)
    trace='vendor-diagnose-'+uuid.uuid4().hex
    result={'scope':'vendor_api_readonly_diagnosis','scene_code':scene,'trace_id':trace,'checks':[],
        'authorization_has_outer_whitespace':secret != secret.strip(),'model_downloaded':False,
        'asset_registered':False,'production_modified':False,'render_started':False,'automatic_retry':False}
    calls=[('/scene/getSceneList',{'pageNum':1,'pageSize':1}),
           ('/scene/getSceneObj',{'sceneCode':scene}),('/scene/getScenePointInfo',{'sceneCode':scene})]
    if scene_only:
        calls=calls[1:]
        result['query_scope']='selected_scene_metadata_only'
    with readonly_environment(secret),bind_context(trace_id=trace,sink=JsonlSink(folder/'operations')):
        for endpoint,body in calls:
            try:
                with stage('vendor.api.diagnose',endpoint.rsplit('/',1)[-1]):
                    value=cloud.vendor_json(endpoint,body)
                    result['checks'].append({'endpoint':endpoint,'accepted':True,'http_status':200,
                        'data_type':type(value).__name__})
            except Exception as error:
                check={'endpoint':endpoint,'accepted':False,'error_code':error.code if isinstance(error,assets.AssetError) else 'vendor_diagnose_failed'}
                if isinstance(error,(cloud.VendorResponseError,cloud.VendorRequestError)):check['diagnostic']=error.diagnostic
                result['checks'].append(check)
                result.update(all_read_apis_accepted=False,stopped_at=endpoint)
                break
        else:result['all_read_apis_accepted']=True
    path=folder/'diagnostic-report.json'
    path.write_text(json.dumps(result,indent=2,ensure_ascii=True),encoding='utf-8')
    return {'report':str(path),'report_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),**result}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-network',action='store_true');parser.add_argument('--scene-code',required=True)
    parser.add_argument('--scene-only',action='store_true',help='Diagnose only the explicitly selected scene, without listing the account')
    args=parser.parse_args(argv)
    if not args.allow_network:parser.error('No request made; --allow-network required')
    try:
        cloud.scene_code(args.scene_code)
        if not sys.stdin.isatty():raise ValueError('Interactive terminal required')
        secret=getpass.getpass('Authorization code (hidden; Enter cancels): ')
        if not secret:
            print(json.dumps({'cancelled':True,'request_sent':False}),flush=True);return 0
        result=diagnose(secret,args.scene_code,ROOT/'release/out/vendor-api-diagnose',args.scene_only)
        print(json.dumps(result,indent=2,ensure_ascii=True),flush=True)
        return 0 if result['all_read_apis_accepted'] else 2
    except (Exception,KeyboardInterrupt):
        print(json.dumps({'error_code':'vendor_diagnose_stopped','automatic_retry':False}),flush=True);return 2


if __name__=='__main__':sys.exit(main())
