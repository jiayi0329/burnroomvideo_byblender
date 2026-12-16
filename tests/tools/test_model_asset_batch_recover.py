"""Read-only failed-build recovery checks; never contacts SSH or Docker."""
import ast
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools.integration import model_asset_batch_recover as recovery


class BatchRecovery(unittest.TestCase):
    def test_probe_is_read_only_and_server_compatible(self):
        ast.parse(recovery.HOST,feature_version=(3,10))
        self.assertNotIn('write_text',recovery.HOST)
        self.assertNotIn('write_bytes',recovery.HOST)
        self.assertNotIn("'build'",recovery.HOST)
        self.assertNotIn("'tag'",recovery.HOST)
        self.assertIn('backup_artifacts_verified',recovery.HOST)

    def test_bad_plan_sha_stops_before_ssh(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'plan.json';path.write_text('{}')
            with patch.object(recovery.subprocess,'run') as run:
                with self.assertRaisesRegex(ValueError,'plan SHA'):
                    recovery.inspect(path,'0'*64,path)
                run.assert_not_called()


if __name__=='__main__':unittest.main()
