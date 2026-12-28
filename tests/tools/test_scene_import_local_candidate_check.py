import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from tools.integration.scene_import_local_candidate_check import prepare_and_check


class LocalCandidateTests(unittest.TestCase):
    def test_bad_review_stops_before_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'review.json'; path.write_bytes(b'{}')
            with self.assertRaises(ValueError): prepare_and_check(path, 'wrong', Path(tmp)/'out')
            self.assertFalse((Path(tmp)/'out').exists())

    def test_bad_archive_stops_before_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'review.json'
            path.write_text(json.dumps({'candidate_context_sha256':'wrong'}), encoding='utf-8')
            (Path(tmp)/'candidate-context.tar.gz').write_bytes(b'changed')
            with self.assertRaises(ValueError):
                prepare_and_check(path, hashlib.sha256(path.read_bytes()).hexdigest(), Path(tmp)/'out')
            self.assertFalse((Path(tmp)/'out').exists())
