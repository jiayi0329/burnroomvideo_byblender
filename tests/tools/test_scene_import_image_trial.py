import ast
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools.integration.scene_import_image_trial import prepare,execute,HOST


class ImageTrialTests(unittest.TestCase):
    def test_host_python310_syntax(self):
        ast.parse(HOST.read_text(encoding='utf-8'),feature_version=(3,10))

    def test_private_image_identity_without_host_mount(self):
        source=HOST.read_text(encoding='utf-8')
        self.assertIn("'--user','0:0'",source)
        self.assertNotIn("'--mount'",source)
        self.assertIn("'--cap-drop=ALL'",source)
        self.assertIn("'--read-only'",source)

    def test_bad_candidate_never_ssh(self):
        with tempfile.TemporaryDirectory() as tmp,patch('subprocess.run') as command:
            path=Path(tmp)/'review.json';path.write_bytes(b'{}')
            with self.assertRaises(ValueError):prepare(path,'wrong')
            command.assert_not_called()

    def test_bad_plan_never_creates_marker_or_ssh(self):
        with tempfile.TemporaryDirectory() as tmp,patch('subprocess.run') as command:
            path=Path(tmp)/'plan.json';path.write_bytes(b'{}')
            with self.assertRaises(ValueError):execute(path,'wrong')
            command.assert_not_called()
            self.assertFalse((Path(tmp)/'execution-requested.json').exists())
