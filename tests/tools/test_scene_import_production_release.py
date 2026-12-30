import ast
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from tools.integration.scene_import_production_release import execute,BOOTSTRAP,verify_staged_imports


class ReleaseTests(unittest.TestCase):
    def test_isolated_import_catches_missing_dependency(self):
        sources={name:b'' for name in ('tools/__init__.py','tools/integration/__init__.py','render_engine/__init__.py')}
        sources['tools/integration/scene_import_production_host.py']=b'from render_engine.paths import project_root\ndef coordinate(): pass\n'
        with self.assertRaises(ValueError):verify_staged_imports(sources)
        sources['render_engine/paths.py']=b'def project_root(): pass\n'
        verify_staged_imports(sources)

    def test_bootstrap_python310(self):ast.parse(BOOTSTRAP,feature_version=(3,10))

    @patch('subprocess.run')
    def test_default_refuses_before_ssh(self,command):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'plan.json';path.write_bytes(b'{}')
            with self.assertRaises(ValueError):execute(path,'wrong')
            self.assertFalse((path.parent/'execution-requested.json').exists())
        command.assert_not_called()
