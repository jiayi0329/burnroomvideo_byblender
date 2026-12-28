import tempfile
from pathlib import Path
import unittest
from tools.integration.scene_import_release_materials import prepare


class MaterialsTests(unittest.TestCase):
    def test_changed_candidate_stops_without_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'candidate.json';source.write_bytes(b'{}')
            output=Path(tmp)/'output'
            with self.assertRaises(ValueError): prepare(source,'wrong',source,'wrong',output)
            self.assertFalse(output.exists())
