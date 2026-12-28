import hashlib
import unittest
from unittest.mock import MagicMock
from backend.paths import BASELINE_MIGRATION_SHA256
from tools.integration.scene_import_migration_step import apply_002


class MigrationStepTests(unittest.TestCase):
    def connection(self, rows):
        conn = MagicMock()
        conn.execute.return_value.fetchall.return_value = rows
        conn.execute.return_value.fetchone.return_value = {'exists': 1}
        return conn

    def test_bad_sha_stops_before_sql(self):
        conn = MagicMock()
        with self.assertRaises(ValueError): apply_002(conn, b'-- fixture', 'wrong', 'app')
        conn.execute.assert_not_called()

    def test_changed_inventory_blocks_migration(self):
        conn = self.connection([])
        raw = b'-- synthetic migration'
        with self.assertRaises(ValueError): apply_002(conn, raw, hashlib.sha256(raw).hexdigest(), 'app')
        self.assertFalse(any(call.args[0] == raw.decode() for call in conn.execute.call_args_list))

    def test_additive_only_caller_owns_commit(self):
        conn = self.connection([{'version': '001_rooms.sql', 'sha256': BASELINE_MIGRATION_SHA256}])
        raw = b'-- synthetic migration'
        result = apply_002(conn, raw, hashlib.sha256(raw).hexdigest(), 'app')
        self.assertFalse(result['transaction_committed'])
        conn.commit.assert_not_called()
        self.assertFalse(any('ALTER ROLE' in str(call) for call in conn.execute.call_args_list))
        self.assertEqual(len(conn.execute.call_args_list), 9)
