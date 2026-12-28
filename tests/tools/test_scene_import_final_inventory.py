import ast
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools.integration.scene_import_final_inventory import HOST,execute


class FinalInventoryTests(unittest.TestCase):
    def test_remote_python310_syntax(self):ast.parse(HOST,feature_version=(3,10))

    @patch('subprocess.run')
    def test_bad_request_never_ssh(self,command):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'request.json';path.write_bytes(b'{}')
            with self.assertRaises(ValueError):execute(path,'wrong')
        command.assert_not_called()
