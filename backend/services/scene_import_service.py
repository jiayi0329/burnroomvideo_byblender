"""V2 task contract. HTTP never executes a download or starts a worker."""
import hashlib
import json
import os
import re
from backend.adapters.postgres.database import connect
from backend.adapters.postgres import scene_import_repository as repository
from backend.services import vendor_cloud as cloud
from render_engine.jobs.operation_logging import traced,current_context


def enabled():return os.getenv('DK_CLOUD_V2_ENABLED')=='1'


def options():
    old=cloud.options()
    bucket=os.getenv('SCAN_IMPORT_BUCKET','')
    configured=bool(re.fullmatch(r'[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]',bucket)) and '..' not in bucket
    return {'schema_version':2,'read_enabled':enabled() and old['read_enabled'],
        # v2 persists its own DB/object records; it never uses legacy file upload.
        'import_enabled':enabled() and old['read_enabled'] and old['download_hosts_configured']
            and old['runtime_available'] and os.getenv('DK_CLOUD_IMPORT_ENABLED')=='1' and configured,
        'credential_configured':old['credential_configured'],'progress_available':True,
        'history_scope':'controlled_workspace','history_limit':5,'render_enabled':False,
        'processing_registration_enabled':enabled() and os.getenv('SCENE_PROCESSING_REGISTER_ENABLED')=='1'}


def require_read():
    if not enabled():raise cloud.assets.AssetError(403,'vendor_v2_disabled')


@traced('scene.import','submit')
def submit(code,key,confirmed):
    code=cloud.scene_code(code)
    if confirmed is not True:raise cloud.assets.AssetError(422,'vendor_confirmation_required')
    if not options()['import_enabled']:raise cloud.assets.AssetError(403,'vendor_v2_disabled')
    if not isinstance(key,str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,96}',key):raise cloud.assets.AssetError(422,'vendor_import_key_required')
    digest=lambda raw:hashlib.sha256(raw.encode()).hexdigest()
    request_hash=digest(json.dumps({'scene_code':code,'confirmed':True},sort_keys=True,separators=(',',':')))
    with connect() as conn:
        row=repository.reserve(conn,code,code,digest(key),request_hash,current_context().get('trace_id'))
    return {'schema_version':2,'import_id':row['import_id'],'scene_code':row['scene_code'],
        'state':row['state'],'reused':row.get('reused',False),
        'status_url':'/api/vendor-cloud/v2/imports/'+row['import_id'],'creates_render_task':False}


@traced('scene.import','read')
def read(import_id):
    require_read()
    with connect() as conn:return repository.read(conn,import_id)


@traced('scene.import','recent')
def recent(limit=5):
    require_read()
    with connect() as conn:return {'imports':repository.recent(conn,limit),'history_scope':'controlled_workspace'}


@traced('scene.import','recover_submission')
def recover(key_hash):
    require_read()
    with connect() as conn:return repository.by_key(conn,key_hash)


@traced('scene.import','resolve_processing_target')
def processing_target(import_id):
    """Resolve only an explicitly provenance-bound registry entry; never register on GET."""
    source=read(import_id)
    result=source.get('result')
    base={'import_id':import_id,'asset_id':None,'render_enabled':False,'creates_asset':False,
          'registration_enabled':enabled() and os.getenv('SCENE_PROCESSING_REGISTER_ENABLED')=='1'}
    if source.get('state')!='completed':return {**base,'state':'import_not_completed'}
    if not isinstance(result,dict) or not re.fullmatch(r'scan-[a-f0-9]{32}',result.get('version_id','')):
        raise cloud.assets.AssetError(409,'scene_processing_source_invalid')
    manifest=result.get('manifest_sha256')
    if not isinstance(manifest,str) or not re.fullmatch(r'[a-f0-9]{64}',manifest):
        raise cloud.assets.AssetError(409,'scene_processing_source_invalid')
    base.update(version_id=result['version_id'],manifest_sha256=manifest)
    # A database numeric file asset ID is not an independent model asset ID.
    asset_id='asset-'+hashlib.sha256(('scene-processing:'+import_id+':'+manifest).encode()).hexdigest()[:32]
    try:record=cloud.assets.read(asset_id)
    except cloud.assets.AssetError as exc:
        if exc.code=='asset_not_found':return {**base,'state':'registration_required'}
        raise
    expected={'import_id':import_id,'version_id':result['version_id'],'manifest_sha256':manifest}
    if record.get('source_import')!=expected or record.get('asset_id')!=asset_id:
        raise cloud.assets.AssetError(409,'scene_processing_binding_mismatch')
    if record.get('kind')!='scan_zip' or record.get('status')!='awaiting_spatial_configuration':
        return {**base,'state':'asset_not_ready'}
    return {**base,'state':'ready','asset_id':asset_id}


@traced('scene.import','register_processing_target')
def register_processing_target(import_id,version_id,manifest_sha256,key,confirmed):
    require_read()
    if confirmed is not True:raise cloud.assets.AssetError(422,'scene_processing_confirmation_required')
    if os.getenv('SCENE_PROCESSING_REGISTER_ENABLED')!='1':raise cloud.assets.AssetError(403,'scene_processing_registration_disabled')
    if not isinstance(key,str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,96}',key):raise cloud.assets.AssetError(422,'scene_processing_key_required')
    from backend.services.scene_processing_registration import register
    source=read(import_id)
    return {**register(source,version_id,manifest_sha256,key),'import_id':import_id,
            'version_id':version_id,'manifest_sha256':manifest_sha256,'creates_render_task':False}
