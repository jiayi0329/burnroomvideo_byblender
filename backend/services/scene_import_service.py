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
        'import_enabled':enabled() and old['import_enabled'] and configured,
        'credential_configured':old['credential_configured'],'progress_available':True,
        'history_scope':'controlled_workspace','history_limit':5,'render_enabled':False}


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
