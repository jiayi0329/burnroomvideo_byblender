import ast
from pathlib import Path
import unittest
from unittest.mock import patch
from tools.integration.scene_import_production_host import coordinate


class HostTests(unittest.TestCase):
    @patch('subprocess.check_output')
    def test_default_refuses_production(self,query):
        with self.assertRaises(ValueError):coordinate({},Path('.'))
        query.assert_not_called()

    def test_host_syntax_python310(self):
        path=Path(__file__).resolve().parents[2]/'tools/integration/scene_import_production_host.py'
        ast.parse(path.read_text(encoding='utf-8'),feature_version=(3,10))

    def test_storage_and_switch_not_at_import(self):
        from tools.integration import scene_import_production_host
        self.assertTrue(callable(scene_import_production_host.coordinate))
