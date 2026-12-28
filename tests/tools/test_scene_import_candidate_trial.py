import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools.integration.scene_import_candidate_trial import verify_installation


class CandidateChecks(unittest.TestCase):
    def test_closed_and_exact_files(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {}, clear=True):
            name = 'backend/services/scene_processing_registration.py'
            path = Path(tmp)/name; path.parent.mkdir(parents=True); path.write_bytes(b'fixture')
            manifest = {name: hashlib.sha256(b'fixture').hexdigest()}
            verify_installation(tmp, manifest)
            path.write_bytes(b'changed')
            with self.assertRaises(ValueError): verify_installation(tmp, manifest)

    def test_open_gate_and_missing_module_rejected(self):
        with patch.dict(os.environ, {'SCENE_PROCESSING_REGISTER_ENABLED': '1'}):
            with self.assertRaises(ValueError): verify_installation('.', {})
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError): verify_installation('.', {})
