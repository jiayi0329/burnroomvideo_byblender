"""Explicit, bounded local registration of existing v2 inputs. No network or DB writes."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import uuid
import zipfile

from backend.services import model_assets as assets
from render_engine.jobs.operation_logging import traced, stage


def binding(import_id, version, manifest_sha256):
    if (not re.fullmatch(r'import-[a-f0-9]{32}', import_id or '') or
        not re.fullmatch(r'scan-[a-f0-9]{32}', version or '') or
        not re.fullmatch(r'[a-f0-9]{64}', manifest_sha256 or '')):
        raise assets.AssetError(422, 'scene_processing_source_invalid')
    identity = {'import_id': import_id, 'version_id': version, 'manifest_sha256': manifest_sha256}
    asset_id = 'asset-' + hashlib.sha256(('scene-processing:' + import_id + ':' + manifest_sha256).encode()).hexdigest()[:32]
    return asset_id, identity


def checked_path(path):
    if path.resolve() != path or not path.is_file():
        raise assets.AssetError(409, 'scene_processing_source_unavailable')
    return path


@traced('scene.processing', 'register_existing_source')
def register(source, version, manifest_sha256, key):
    if os.getenv('SCENE_PROCESSING_REGISTER_ENABLED') != '1':
        raise assets.AssetError(403, 'scene_processing_registration_disabled')
    if not isinstance(key, str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,96}', key):
        raise assets.AssetError(422, 'scene_processing_key_required')
    import_id = source.get('import_id')
    asset_id, identity = binding(import_id, version, manifest_sha256)
    result = source.get('result') or {}
    if source.get('state') != 'completed' or any(result.get(k) != identity[k] for k in ('version_id', 'manifest_sha256')):
        raise assets.AssetError(409, 'scene_processing_source_changed')
    code = source.get('scene_code')
    if not isinstance(code, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,96}', code):
        raise assets.AssetError(409, 'scene_processing_source_invalid')
    destination = assets.directory(asset_id)
    destination.parent.mkdir(parents=True, exist_ok=True)
    lock = destination.parent / ('.' + asset_id + '.registration-lock')
    try:
        stream = lock.open('x', encoding='utf-8')
    except FileExistsError:
        raise assets.AssetError(409, 'scene_processing_registration_active') from None
    try:
        with stream:
            if destination.exists():
                record = assets.read(asset_id)
                if record.get('source_import') != identity or record.get('asset_id') != asset_id:
                    raise assets.AssetError(409, 'scene_processing_binding_mismatch')
                if record.get('kind') != 'scan_zip' or record.get('status') != 'awaiting_spatial_configuration':
                    raise assets.AssetError(409, 'scene_processing_asset_not_ready')
                # Reuse must still validate original bytes; it never rewrites an old registry entry.
                assets.file_for(asset_id)
                return {'asset_id': asset_id, 'state': 'ready', 'reused': True, 'render_enabled': False}
            from backend.services.room_job_service import DATA_ROOT
            root = Path(DATA_ROOT).resolve()
            source_root = root / code / 'scan_imports' / import_id / 'files'
            if source_root.resolve() != source_root or not source_root.is_dir():
                raise assets.AssetError(409, 'scene_processing_source_unavailable')
            entries = source.get('files')
            if not isinstance(entries, list) or not 2 <= len(entries) <= 2048:
                raise assets.AssetError(409, 'scene_processing_source_invalid')
            by_name = {}
            for entry in entries:
                name = entry.get('relative_path')
                if not isinstance(name, str):
                    raise assets.AssetError(409, 'scene_processing_source_invalid')
                assets.safe_name(name)
                size = entry.get('size_bytes')
                if (name.casefold() in by_name or type(size) is not int or not 0 < size <= 128 * 1024**2 or
                    not isinstance(entry.get('sha256'), str) or not re.fullmatch(r'[a-f0-9]{64}', entry['sha256']) or
                    (entry.get('download_status'), entry.get('validation_status'), entry.get('storage_status')) != ('completed', 'passed', 'verified')):
                    raise assets.AssetError(409, 'scene_processing_source_invalid')
                by_name[name.casefold()] = entry
            if sum(e['size_bytes'] for e in entries) > assets.MAX_UPLOAD - 1024**2:
                raise assets.AssetError(422, 'scene_processing_input_budget_exceeded')
            manifest_entry = by_name.get('manifest.json')
            if not manifest_entry or manifest_entry['relative_path'] != 'manifest.json' or manifest_entry['sha256'] != manifest_sha256:
                raise assets.AssetError(409, 'scene_processing_manifest_mismatch')
            manifest_path = checked_path(source_root / 'manifest.json')
            if manifest_path.stat().st_size > 8 * 1024**2:
                raise assets.AssetError(422, 'scene_processing_input_budget_exceeded')
            manifest_bytes = manifest_path.read_bytes()
            if len(manifest_bytes) != manifest_entry['size_bytes'] or hashlib.sha256(manifest_bytes).hexdigest() != manifest_sha256:
                raise assets.AssetError(409, 'scene_processing_manifest_mismatch')
            manifest = json.loads(manifest_bytes)
            source_inventory = [{ 'path': e['relative_path'], 'size_bytes': e['size_bytes'], 'sha256': e['sha256']} for e in entries if e['relative_path'] != 'manifest.json']
            if (manifest.get('import_id') != import_id or manifest.get('scene_code') != code or
                sorted(manifest.get('files', []), key=lambda e: e['path']) != sorted(source_inventory, key=lambda e: e['path'])):
                raise assets.AssetError(409, 'scene_processing_manifest_mismatch')
            # Keep failed staging evidence; never modify the source or an existing final asset.
            staging = destination.parent / ('.registration-' + uuid.uuid4().hex)
            staging.mkdir()
            archive_path = staging / 'original.bin'
            with stage('scene.processing', 'copy_verified_source'), zipfile.ZipFile(archive_path, 'x', compression=zipfile.ZIP_STORED) as archive:
                for entry in source_inventory:
                    path = checked_path(source_root / entry['path'])
                    if path.stat().st_size != entry['size_bytes']:
                        raise assets.AssetError(409, 'scene_processing_source_changed')
                    digest = hashlib.sha256(); count = 0
                    with path.open('rb') as original, archive.open(entry['path'], 'w') as output:
                        while chunk := original.read(1024**2):
                            count += len(chunk)
                            if count > entry['size_bytes']:
                                raise assets.AssetError(409, 'scene_processing_source_changed')
                            digest.update(chunk); output.write(chunk)
                    if count != entry['size_bytes'] or digest.hexdigest() != entry['sha256']:
                        raise assets.AssetError(409, 'scene_processing_source_changed')
            if archive_path.stat().st_size > assets.MAX_UPLOAD:
                raise assets.AssetError(422, 'scene_processing_input_budget_exceeded')
            with stage('scene.processing', 'validate_independent_bundle'):
                inventory, summary = assets.validate_zip(archive_path, staging)
                if sorted(inventory, key=lambda e: e['path']) != sorted(source_inventory, key=lambda e: e['path']):
                    raise assets.AssetError(409, 'scene_processing_source_changed')
            record = {'schema_version': 1, 'asset_id': asset_id, 'source_import': identity,
                'filename': code + '-scan.zip', 'kind': 'scan_zip', 'size_bytes': archive_path.stat().st_size,
                'sha256': assets.sha256(archive_path), 'created_at': datetime.now(timezone.utc).isoformat(),
                'status': 'awaiting_spatial_configuration', 'validation': 'passed', 'files': inventory, 'summary': summary,
                'request_fingerprint': hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest(),
                'registration_key_sha256': hashlib.sha256(key.encode()).hexdigest(),
                'postgres_registered': False, 'processing_enabled': False, 'render_enabled': False}
            with stage('scene.processing', 'publish_independent_registry'):
                assets.save(staging, record)
                staging.rename(destination)
            return {'asset_id': asset_id, 'state': 'ready', 'reused': False, 'render_enabled': False}
    finally:
        lock.unlink()
