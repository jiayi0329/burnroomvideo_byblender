"""Read-only binding must not turn database file IDs into model asset IDs."""
import hashlib
import unittest
from unittest.mock import patch
from backend.services import scene_import_service as service

IMPORT = 'import-' + 'a' * 32
VERSION = 'scan-' + 'b' * 32
SHA = 'c' * 64
SOURCE = {'state': 'completed', 'result': {'version_id': VERSION, 'manifest_sha256': SHA}}


class Binding(unittest.TestCase):
    def test_missing_registration_is_readonly(self):
        with patch.object(service, 'read', return_value=SOURCE), patch.object(service.cloud.assets, 'read', side_effect=service.cloud.assets.AssetError(404, 'asset_not_found')), patch.object(service.cloud.assets, 'save') as save:
            result = service.processing_target(IMPORT)
        self.assertEqual(result['state'], 'registration_required')
        self.assertIsNone(result['asset_id'])
        self.assertFalse(result['creates_asset'])
        save.assert_not_called()

    def test_binding_matches_all_source_evidence(self):
        asset_id = 'asset-' + hashlib.sha256(('scene-processing:' + IMPORT + ':' + SHA).encode()).hexdigest()[:32]
        record = {'asset_id': asset_id, 'kind': 'scan_zip', 'status': 'awaiting_spatial_configuration', 'source_import': {'import_id': IMPORT, 'version_id': VERSION, 'manifest_sha256': SHA}}
        with patch.object(service, 'read', return_value=SOURCE), patch.object(service.cloud.assets, 'read', return_value=record):
            result = service.processing_target(IMPORT)
        self.assertEqual(result['asset_id'], asset_id)
        self.assertEqual(result['state'], 'ready')
        self.assertFalse(result['render_enabled'])
        record['source_import']['version_id'] = 'scan-' + 'd' * 32
        with patch.object(service, 'read', return_value=SOURCE), patch.object(service.cloud.assets, 'read', return_value=record):
            with self.assertRaisesRegex(service.cloud.assets.AssetError, 'binding_mismatch'):
                service.processing_target(IMPORT)

    def test_unfinished_import_does_not_read_asset(self):
        with patch.object(service, 'read', return_value={'state': 'running'}), patch.object(service.cloud.assets, 'read') as read:
            self.assertEqual(service.processing_target(IMPORT)['state'], 'import_not_completed')
        read.assert_not_called()

    def test_existing_guard_errors_are_not_hidden_as_missing(self):
        with patch.object(service, 'read', return_value=SOURCE), patch.object(service.cloud.assets, 'read', side_effect=service.cloud.assets.AssetError(409, 'asset_storage_redirected')):
            with self.assertRaisesRegex(service.cloud.assets.AssetError, 'storage_redirected'):
                service.processing_target(IMPORT)
