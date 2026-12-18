import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools.integration.controlled_v15_review import prepare
from render_engine.controlled_v15.contract import validate_snapshot


class ReviewTests(unittest.TestCase):
    def test_preparation_is_isolated_and_never_executes(self):
        with tempfile.TemporaryDirectory() as directory, patch('subprocess.Popen', side_effect=AssertionError('execution forbidden')):
            a = prepare(directory)
            b = prepare(directory)
            self.assertNotEqual(a['review'], b['review'])
            review = json.loads(Path(a['review']).read_text(encoding='utf-8'))
            self.assertFalse(review['execution_approved'])
            self.assertEqual(review['proposed_limits']['render_frames'], 0)
            self.assertEqual(len(review['cases']), 11)
            for case in review['cases']:
                validate_snapshot(case['snapshot'])
            self.assertEqual(len(review['source_sha256']), 6)
            events = list(Path(a['review']).parent.rglob('*.jsonl'))
            self.assertTrue(events)
            content = ''.join(p.read_text(encoding='utf-8') for p in events)
            self.assertIn('room.controls.review', content)
            self.assertIn('success', content)
