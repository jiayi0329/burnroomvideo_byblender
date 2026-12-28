import unittest
from unittest.mock import patch
from tools.integration.scene_import_backup_adapter import backup


class BackupTests(unittest.TestCase):
    @patch('subprocess.run')
    def test_unapproved_backup_no_files_or_commands(self,command):
        with self.assertRaises(ValueError):backup({}, {}, 'fixture',lambda:True,0)
        command.assert_not_called()

    def test_backup_module_import_does_not_require_linux(self):
        from tools.integration.scene_import_backup_adapter import digest
        self.assertTrue(callable(digest))
