"""4DKanKan scene reads and bounded one-shot imports into the independent registry."""
from __future__ import annotations

import hashlib
from contextlib import contextmanager, ExitStack
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import shutil
import sys
import time
from urllib.parse import unquote, urlsplit
import zipfile

import requests

from backend.services import model_assets as assets
from backend.services.model_point_adapter import adapt
from render_engine.jobs.operation_logging import stage, traced, bind_context, current_context

BASE = 'https://api.4dkankan.com'
SCENE = re.compile(r'^[A-Za-z0-9_-]{1,96}$')
IMPORT = re.compile(r'^import-[a-f0-9]{32}$')
MAX_JSON = 4 * 1024**2
MAX_FILES = 32
MAX_TOTAL = 128 * 1024**2
DEADLINE = 180


class VendorResponseError(assets.AssetError):
    """Safe diagnostic fields only: no upstream message, URLs or credential headers."""
    def __init__(self, path, status, value=None):
        super().__init__(502, 'vendor_api_rejected' if status == 200 else 'vendor_request_failed')
        raw_code = value.get('code') if isinstance(value, dict) else None
        code = raw_code if type(raw_code) is int else (
            int(raw_code) if isinstance(raw_code,str) and re.fullmatch(r'-?[0-9]{1,8}',raw_code) else None)
        message = value.get('message','') if isinstance(value,dict) else ''
        text = message.lower() if isinstance(message,str) else ''
        category = 'vendor_rejected'
        if status in (401,403) or any(word in text for word in ('授权','权限','认证','登录','appkey','token','unauthorized','forbidden')):
            category = 'authorization_or_permission'
        elif status == 429 or any(word in text for word in ('频繁','限流','too many requests','rate limit')):
            category = 'rate_limit'
        elif any(word in text for word in ('不存在','未找到','not found','无数据')):
            category = 'scene_or_asset_unavailable'
        elif any(word in text for word in ('处理中','未完成','not ready','processing')):
            category = 'source_not_ready'
        self.diagnostic = {'endpoint':path,'http_status':status,'vendor_code':code,
            'vendor_success':value.get('success') if isinstance(value,dict) and type(value.get('success')) is bool else None,
            'category_hint':category,'raw_vendor_message_saved':False}


def require(ok, code, status=422):
    if not ok:
        raise assets.AssetError(status, code)


def options():
    key = bool(os.getenv('DK_APPKEY', '').strip())
    read = key and os.getenv('DK_CLOUD_READ_ENABLED') == '1'
    hosts = bool(download_hosts())
    return {'api_available': True, 'credential_configured': key, 'read_enabled': read,
            'import_enabled': read and hosts and runtime_available() and assets.enabled() and os.getenv('DK_CLOUD_IMPORT_ENABLED') == '1',
            'runtime_available': runtime_available(),
            'download_hosts_configured': hosts, 'identifier': 'sceneCode', 'render_enabled': False,
            'limits': {'maximum_files': MAX_FILES, 'maximum_total_bytes': MAX_TOTAL, 'timeout_seconds': DEADLINE}}


def runtime_available():
    return sys.platform == 'linux'


def download_hosts():
    return {h.strip().lower() for h in os.getenv('DK_DOWNLOAD_HOSTS', '').split(',') if h.strip()}


def scene_code(code):
    require(isinstance(code, str) and SCENE.fullmatch(code), 'vendor_scene_code_invalid')
    return code


def new_session():
    session = requests.Session()
    session.trust_env = False
    return session


def bounded(response, maximum, deadline, progress=None):
    require(response.status_code == 200, 'vendor_request_failed', 502)
    size = response.headers.get('Content-Length')
    require(size is None or (size.isdigit() and int(size) <= maximum), 'vendor_payload_limit')
    result = bytearray()
    for chunk in response.iter_content(65536):
        require(time.monotonic() < deadline, 'vendor_import_timeout', 504)
        result.extend(chunk)
        require(len(result) <= maximum, 'vendor_payload_limit')
        if progress is not None:progress(len(result))
    return bytes(result)


class VendorRequestError(assets.AssetError):
    """Safe failure classification; never preserve transport message or request."""
    def __init__(self,path,phase,error):
        super().__init__(502,'vendor_request_failed')
        self.diagnostic={'endpoint':path,'phase':phase,'exception_type':type(error).__name__,
                         'http_status':None,'raw_error_saved':False}


def vendor_json(path, payload):
    require(options()['read_enabled'], 'vendor_read_disabled', 403)
    require(path in ('/scene/getSceneList', '/scene/getSceneObj', '/scene/getScenePointInfo', '/scene/getScenePanorama'), 'vendor_route_invalid')
    phase='request_or_body_read'
    try:
        with new_session() as session, session.post(BASE + path,
            headers={'Authorization': os.environ['DK_APPKEY'], 'Content-Type': 'application/json'},
            json=payload, timeout=(10, 20), allow_redirects=False, stream=True) as response:
            if response.status_code != 200:
                raise VendorResponseError(path,response.status_code)
            raw = bounded(response, MAX_JSON, time.monotonic() + 30)
        phase='decode_response'
        value = json.loads(raw, parse_constant=assets.no_constants)
        if not (isinstance(value, dict) and value.get('code') == 0 and value.get('success') is not False):
            raise VendorResponseError(path,200,value)
        return value.get('data')
    except assets.AssetError:
        raise
    except Exception as exc:
        # Never expose vendor bodies, credential headers, signed URLs or transport exceptions.
        raise VendorRequestError(path,phase,exc) from None


@traced('vendor.cloud', 'list_scenes')
def scenes(page=1):
    require(type(page) is int and 1 <= page <= 10000, 'vendor_page_invalid')
    value = vendor_json('/scene/getSceneList', {'pageNum': page, 'pageSize': 20})
    require(isinstance(value, dict) and isinstance(value.get('list'), list) and len(value['list']) <= 20,
            'vendor_response_invalid', 502)
    rows = []
    for row in value['list']:
        require(isinstance(row, dict), 'vendor_response_invalid', 502)
        code = scene_code(row.get('sceneCode'))
        name = row.get('sceneName')
        rows.append({'scene_code': code, 'name': name[:200] if isinstance(name, str) else code})
    return {'scenes': rows, 'page': page, 'page_size': 20}


def download_name(url, resolve=False, enforce_hosts=True):
    require(isinstance(url, str) and len(url) <= 8192, 'vendor_download_url_invalid')
    parsed = urlsplit(url)
    require(parsed.scheme == 'https' and bool(parsed.hostname) and (not enforce_hosts or parsed.hostname in download_hosts()) and parsed.port in (None, 443)
            and not parsed.username and not parsed.password and not parsed.fragment, 'vendor_download_host_rejected')
    try:
        ipaddress.ip_address(parsed.hostname)
    except ValueError:
        pass
    else:
        raise assets.AssetError(422, 'vendor_download_host_rejected')
    name = unquote(parsed.path.rsplit('/', 1)[-1])
    assets.safe_name(name)
    require('/' not in name and len(name) <= 160 and Path(name).suffix.lower() in ('.obj', '.mtl', '.png', '.jpg', '.jpeg'),
            'vendor_download_format_unsupported')
    if resolve:
        addresses = socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM)
        require(bool(addresses) and all(ipaddress.ip_address(a[4][0]).is_global for a in addresses),
                'vendor_download_host_rejected')
    return name


def source_files(code, enforce_hosts=True):
    links = vendor_json('/scene/getSceneObj', {'sceneCode': code})
    require(isinstance(links, list) and 1 <= len(links) <= MAX_FILES, 'vendor_model_files_invalid', 502)
    names = [download_name(url, enforce_hosts=enforce_hosts) for url in links]
    require(len({n.casefold() for n in names}) == len(names), 'vendor_duplicate_filename')
    require(sum(n.lower().endswith('.obj') for n in names) == 1 and
            sum(n.lower().endswith('.mtl') for n in names) == 1 and
            any(Path(n).suffix.lower() in ('.png', '.jpg', '.jpeg') for n in names), 'vendor_scan_inputs_incomplete')
    return links, names


@traced('vendor.cloud', 'inspect_scene')
def inspect_scene(code):
    code = scene_code(code)
    links, names = source_files(code, enforce_hosts=False)
    points = vendor_json('/scene/getScenePointInfo', {'sceneCode': code})
    mapped = adapt(points)
    return {'scene_code': code, 'files': names, 'point_count': len(mapped['points']),
            'point_schema': mapped['source_schema'], 'download_hosts': sorted({urlsplit(url).hostname for url in links}),
            'asset_registered': False, 'render_enabled': False}


def request_directory(import_id):
    require(IMPORT.fullmatch(import_id or ''), 'vendor_import_not_found', 404)
    path = assets.root().parent / 'vendor_imports' / import_id
    require(path.resolve() == path, 'vendor_import_storage_redirected', 409)
    return path


@contextmanager
def import_guard():
    from backend.services.room_job_service import DATA_ROOT, check_idle, JobError
    from render_engine.jobs.run_room_animation import gpu_lock
    try:
        with gpu_lock(DATA_ROOT):
            check_idle()
            require(shutil.disk_usage(DATA_ROOT).free >= 8 * MAX_TOTAL, 'vendor_insufficient_disk', 409)
            yield
    except (RuntimeError, JobError):
        raise assets.AssetError(409, 'vendor_resource_busy') from None


def read_receipt(import_id):
    path = request_directory(import_id)
    require(not (path/'request.json').is_symlink() and not (path/'receipt.json').is_symlink(),
            'vendor_import_storage_redirected', 409)
    require((path/'request.json').is_file(), 'vendor_import_not_found', 404)
    request = json.loads((path/'request.json').read_text(encoding='utf-8'))
    result = json.loads((path/'receipt.json').read_text(encoding='utf-8')) if (path/'receipt.json').is_file() else {
        'outcome': 'unconfirmed', 'automatic_retry': False}
    return {'import_id': import_id, 'scene_code': request['scene_code'], **result}


@traced('vendor.cloud', 'read_import')
def read_import(import_id):
    return read_receipt(import_id)


@traced('vendor.cloud', 'fetch_scan_bundle')
def fetch_scan_bundle(code, path, expected=None, progress=None):
    """Fetch source bytes into an owned new directory; no registry, GPU or DB calls."""
    code = scene_code(code)
    path = Path(path)
    require(path.is_dir() and path.resolve() == path, 'vendor_import_storage_redirected', 409)
    deadline = time.monotonic() + DEADLINE
    with stage('vendor.cloud', 'resolve_model_and_points'):
        links, names = source_files(code)
        points = vendor_json('/scene/getScenePointInfo', {'sceneCode': code})
        mapped = adapt(points)
        if expected is not None:
            require(code == expected['scene_code'] and set(names) == set(expected['files'])
                    and len(mapped['points']) == expected['point_count']
                    and mapped['source_schema'] == expected['point_schema']
                    and sorted({urlsplit(url).hostname for url in links}) == expected['download_hosts'],
                    'vendor_source_metadata_changed', 409)
    sources = path/'source'; sources.mkdir()
    inventory = []; total = 0
    def notify(name=None,done=None,count=None):
        if progress is not None:progress({'current_file':name,'completed_files':len(inventory) if count is None else count,
            'total_files':len(names)+1,'downloaded_bytes':total if done is None else done})
    notify()
    with stage('vendor.cloud', 'download_verified_host_files'), new_session() as session:
        for url, name in zip(links, names):
            notify(name)
            download_name(url, resolve=True)
            require(time.monotonic() < deadline, 'vendor_import_timeout', 504)
            with session.get(url, timeout=(10, 20), allow_redirects=False, stream=True) as response:
                if progress is None:raw = bounded(response, MAX_TOTAL-total, deadline)
                else:raw = bounded(response, MAX_TOTAL-total, deadline,lambda size:notify(name,total+size))
            total += len(raw); require(bool(raw), 'vendor_empty_file')
            with (sources/name).open('xb') as stream: stream.write(raw)
            inventory.append({'path': name, 'size_bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
            notify(name)
    (sources/'points.json').write_text(json.dumps(points, allow_nan=False), encoding='utf-8')
    notify('points.json',count=len(names)+1)
    with stage('vendor.cloud', 'package_source_bytes'):
        bundle = path/'scan.zip'
        with zipfile.ZipFile(bundle, 'x', compression=zipfile.ZIP_STORED) as archive:
            for source in sorted(sources.iterdir()): archive.write(source, source.name)
        require(bundle.stat().st_size <= assets.MAX_UPLOAD, 'vendor_payload_limit')
    return bundle, inventory


@traced('vendor.cloud', 'import_scene')
def import_scene(code, key, confirmed):
    code = scene_code(code)
    require(confirmed is True, 'vendor_confirmation_required')
    require(options()['import_enabled'], 'vendor_import_disabled', 403)
    require(re.fullmatch(r'[A-Za-z0-9_-]{16,96}', key or ''), 'vendor_import_key_required')
    import_id = 'import-' + hashlib.sha256(key.encode()).hexdigest()[:32]
    path = request_directory(import_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.mkdir()
    except FileExistsError:
        require((path/'request.json').is_file(), 'vendor_import_unconfirmed_no_retry', 409)
        old = json.loads((path/'request.json').read_text(encoding='utf-8'))
        require(old == {'scene_code': code}, 'vendor_import_key_conflict', 409)
        receipt = read_receipt(import_id)
        require(receipt.get('outcome') == 'completed', 'vendor_import_already_attempted', 409)
        return receipt
    with (path/'request.json').open('x', encoding='utf-8') as stream:
        json.dump({'scene_code': code}, stream)
    asset_id = None
    locks = ExitStack()
    try:
        locks.enter_context(bind_context(job_id=import_id))
        locks.enter_context(import_guard())
        bundle, inventory = fetch_scan_bundle(code, path)
        with stage('vendor.cloud', 'package_and_register_scan'):
            payload = {'filename': code+'.zip', 'kind': 'scan_zip', 'size_bytes': bundle.stat().st_size,
                       'sha256': assets.sha256(bundle)}
            registered = assets.reserve(payload, 'cloud-' + hashlib.sha256(key.encode()).hexdigest())
            asset_id = registered['asset_id']
            assets.begin_upload(asset_id)
            destination = assets.directory(asset_id)
            with bundle.open('rb') as source, (destination/'original.bin').open('xb') as output:
                while chunk := source.read(65536): output.write(chunk)
            record = assets.read(asset_id)
            record.update(status='validating', cloud_source={'provider': '4dkankan', 'scene_code': code,
                          'import_id': import_id}, cloud_files=inventory)
            assets.save(destination, record)
            result = assets.validate_received(asset_id)
        receipt = {'outcome': 'completed', 'asset_id': result['asset_id'], 'asset_status': result['status'],
                   'sha256': result['sha256'], 'automatic_retry': False, 'render_enabled': False,
                   **{k: v for k, v in current_context().items() if k in ('trace_id', 'request_id')}}
    except Exception as error:
        code = error.code if isinstance(error, assets.AssetError) else 'vendor_import_failed'
        if asset_id:
            record = assets.read(asset_id); record.update(status='validation_failed', validation='failed', error_code=code)
            assets.save(assets.directory(asset_id), record)
        receipt = {'outcome': 'failed', 'error_code': code, 'asset_id': asset_id, 'automatic_retry': False,
                   **{k: v for k, v in current_context().items() if k in ('trace_id', 'request_id')}}
        (path/'receipt.json').write_text(json.dumps(receipt), encoding='utf-8')
        raise assets.AssetError(422, code) from None
    finally:
        locks.close()
    (path/'receipt.json').write_text(json.dumps(receipt), encoding='utf-8')
    return {'import_id': import_id, 'scene_code': json.loads((path/'request.json').read_text())['scene_code'], **receipt}
