import ast
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from tools.integration.scene_import_production_release import execute,BOOTSTRAP


class ReleaseTests(unittest.TestCase):
    def test_bootstrap_python310(self):ast.parse(BOOTSTRAP,feature_version=(3,10))

    @patch('subprocess.run')
    def test_default_refuses_before_ssh(self,command):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'plan.json';path.write_bytes(b'{}')
            with self.assertRaises(ValueError):execute(path,'wrong')
            self.assertFalse((path.parent/'execution-requested.json').exists())
        command.assert_not_called()
