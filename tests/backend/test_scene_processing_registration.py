"""Synthetic filesystem and ASGI tests; no vendor, database, MinIO or Blender."""
from copy import deepcopy
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.scene_imports import router
from backend.services import scene_import_service as service
from backend.services import scene_processing_registration as registration
from backend.services import model_assets as assets, room_job_service
from render_engine.jobs import operation_logging as logging
from tests.backend.test_model_assets import bundle


class Registration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        for item in (patch.object(room_job_service, 'DATA_ROOT', self.root), patch.dict(os.environ, {'DK_CLOUD_V2_ENABLED': '1', 'SCENE_PROCESSING_REGISTER_ENABLED': '1'})):
            item.start(); self.addCleanup(item.stop)
        self.import_id = 'import-' + 'a' * 32
        self.version = 'scan-' + 'b' * 32
        self.source_root = self.root / 'TEST' / 'scan_imports' / self.import_id / 'files'
        self.source_root.mkdir(parents=True)
        archive = zipfile.ZipFile(io.BytesIO(bundle()))
        inventory = []
        for name in archive.namelist():
            path = self.source_root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            raw = archive.read(name); path.write_bytes(raw)
            inventory.append({'path': name, 'size_bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
        raw = json.dumps({'scene_code': 'TEST', 'import_id': self.import_id, 'files': inventory}).encode()
        (self.source_root / 'manifest.json').write_bytes(raw)
        self.sha = hashlib.sha256(raw).hexdigest()
        inventory.append({'path': 'manifest.json', 'size_bytes': len(raw), 'sha256': self.sha})
        self.source = {'import_id': self.import_id, 'scene_code': 'TEST', 'state': 'completed',
            'result': {'version_id': self.version, 'manifest_sha256': self.sha},
            'files': [{'relative_path': f['path'], 'size_bytes': f['size_bytes'], 'sha256': f['sha256'],
                'download_status': 'completed', 'validation_status': 'passed', 'storage_status': 'verified'} for f in inventory]}
        self.before = {p.name: assets.sha256(p) for p in self.source_root.iterdir()}
        app = FastAPI(); app.include_router(router); self.client = TestClient(app)
        self.url = f'/api/vendor-cloud/v2/imports/{self.import_id}/processing-target'
        self.body = {'version_id': self.version, 'manifest_sha256': self.sha, 'confirmed': True}

    def execute(self, **kwargs):
        return registration.register(kwargs.get('source', self.source), kwargs.get('version', self.version), self.sha, 'original-registration-key')

    def test_real_bundle_registered_once_sources_preserved(self):
        first = self.execute(); path = assets.directory(first['asset_id'])
        record = assets.read(first['asset_id']); snapshot = (path / 'record.json').read_bytes()
        self.assertFalse(first['reused']); self.assertFalse(first['render_enabled'])
        self.assertEqual(record['summary']['coordinate_system'], 'not_assigned')
        self.assertIsNone(record['summary']['ignition_point'])
        self.assertEqual(record['source_import']['version_id'], self.version)
        self.assertTrue(self.execute()['reused'])
        self.assertEqual((path / 'record.json').read_bytes(), snapshot)
        self.assertEqual(self.before, {p.name: assets.sha256(p) for p in self.source_root.iterdir()})
        self.assertFalse((path / 'scene_builds').exists())
        with patch.object(service, 'read', return_value=self.source):
            self.assertEqual(service.processing_target(self.import_id)['asset_id'], first['asset_id'])

    def test_closed_gate_and_changed_version_do_not_register(self):
        with patch.dict(os.environ, {'SCENE_PROCESSING_REGISTER_ENABLED': '0'}):
            with self.assertRaisesRegex(assets.AssetError, 'registration_disabled'): self.execute()
        with self.assertRaisesRegex(assets.AssetError, 'source_changed'): self.execute(version='scan-' + 'c' * 32)
        self.assertFalse(any(assets.root().glob('asset-*')))

    def test_changed_file_and_unverified_storage_do_not_publish(self):
        (self.source_root / 'mesh.obj').write_bytes(b'changed')
        with self.assertRaisesRegex(assets.AssetError, 'source_changed'): self.execute()
        self.assertFalse(any(assets.root().glob('asset-*')))
        changed = deepcopy(self.source); changed['files'][0]['storage_status'] = 'pending'
        with self.assertRaisesRegex(assets.AssetError, 'source_invalid'): self.execute(source=changed)

    def test_traversal_and_manifest_changes_rejected(self):
        changed = deepcopy(self.source); changed['files'][0]['relative_path'] = '../mesh.obj'
        with self.assertRaises(ValueError): self.execute(source=changed)
        (self.source_root / 'manifest.json').write_bytes(b'{}')
        with self.assertRaisesRegex(assets.AssetError, 'manifest_mismatch'): self.execute()
        self.assertFalse(any(assets.root().glob('asset-*')))

    def test_active_lock_blocks_no_retry(self):
        asset_id, _ = registration.binding(self.import_id, self.version, self.sha)
        assets.root().mkdir()
        (assets.root() / ('.' + asset_id + '.registration-lock')).write_text('active')
        with self.assertRaisesRegex(assets.AssetError, 'registration_active'): self.execute()

    def test_http_confirmation_and_operation_logs(self):
        events = []
        def capture(event, **fields): events.append({**logging.current_context(), **fields, 'event': event})
        with patch.object(service, 'read', return_value=self.source), patch.object(logging, 'emit', side_effect=capture):
            bad = self.client.post(self.url, json={**self.body, 'confirmed': False}, headers={'Idempotency-Key': 'original-registration-key'})
            self.assertEqual(bad.status_code, 422)
            response = self.client.post(self.url, json=self.body, headers={'Idempotency-Key': 'original-registration-key'})
            self.assertEqual(response.status_code, 201, response.text)
            read = self.client.get(self.url)
            self.assertEqual(read.json()['state'], 'ready')
            self.assertEqual(self.client.post(self.url, json={**self.body, 'confirmed': 'true'}, headers={'Idempotency-Key': 'original-registration-key'}).status_code, 422)
        terminal = [e for e in events if e.get('stage') == 'register_existing_source' and e['event'] == 'success']
        self.assertTrue(terminal)
        self.assertGreaterEqual(terminal[0]['duration_ms'], 0)
        self.assertNotIn('original-registration-key', json.dumps(events))
        self.assertFalse(response.json()['creates_render_task'])
