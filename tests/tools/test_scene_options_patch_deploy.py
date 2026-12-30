import ast
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from tools.integration.scene_options_patch_deploy import execute,BOOT
from tools.integration.scene_options_patch_host import coordinate


class OptionsPatchTests(unittest.TestCase):
    def test_bootstrap_syntax(self):ast.parse(BOOT,feature_version=(3,10))

    @patch('subprocess.run')
    def test_missing_authorization_never_ssh(self,command):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'plan.json';path.write_bytes(b'{}')
            with self.assertRaises(ValueError):execute(path,'wrong')
            self.assertFalse((path.parent/'execution-requested.json').exists())
        command.assert_not_called()

    def test_host_default_does_not_execute(self):
        with self.assertRaises(ValueError):coordinate({},'.')

    def test_host_contains_no_storage_mutation_adapter(self):
        source=(Path(__file__).resolve().parents[2]/'tools/integration/scene_options_patch_host.py').read_text(encoding='utf-8')
        for name in ('configure_storage','make_bucket','apply_002','pg_dump','storage_bridge'):
            self.assertNotIn(name,source)
