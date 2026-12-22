import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools.integration.controlled_v15_review import prepare, inspect_runtime
from render_engine.controlled_v15.contract import validate_snapshot


class ReviewTests(unittest.TestCase):
    def test_wrong_hash_stops_before_ssh(self):
        with tempfile.TemporaryDirectory() as directory:
            report = prepare(directory)
            with patch('subprocess.run', side_effect=AssertionError('SSH forbidden')):
                with self.assertRaisesRegex(ValueError, 'SHA mismatch'):
                    inspect_runtime(report['review'], '0' * 64)

    def test_runtime_probe_reused_without_claiming_asset_or_execution_readiness(self):
        with tempfile.TemporaryDirectory() as directory:
            report = prepare(directory)
            with patch('tools.integration.model_scene_build_review.inspect_runtime', return_value={'blockers': [], 'execution_approved': False}) as probe:
                result = inspect_runtime(report['review'], report['review_sha256'])
            probe.assert_called_once()
            self.assertFalse(result['asset_binding_complete'])
            self.assertFalse(result['cpu_execution_ready'])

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
