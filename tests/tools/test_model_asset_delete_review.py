import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.integration import model_asset_delete_review as review


class DeleteReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.previous, self.evidence, self.output = root/'previous', root/'evidence', root/'output'
        self.previous.mkdir(); self.evidence.mkdir(); (self.previous/'browser-ledger').mkdir()
        self.runtime = {'image': 'burnroom-app:test', 'image_id': 'sha256:'+'a'*64,
                        'compose_files': '/home/user/compose.yml', 'working_dir': '/home/user/app', 'project': 'app'}
        self.save(self.previous/'browser-scope.json', {'ids': {'glb': review.ASSET}, 'operations': [
            {'id': 'glb_delete', 'method': 'DELETE', 'path': '/api/model-assets/'+review.ASSET, 'json': {'confirm_delete': True}}]})
        self.save(self.previous/'window-config.json', {'manifest': {'runtime': self.runtime, 'compose_sha256': {}},
            'remote_directory': '/home/user/window', 'overrides': {'close.yml': 'closed'},
            'gates': ['MODEL_ASSET_DELETE_ENABLED', 'MODEL_ASSET_UPLOAD_ENABLED', 'ROOM_RENDER_ENABLED']})
        (self.previous/'host.py').write_text('# inert', encoding='utf-8')
        self.save(self.previous/'plan.json', {'window_id': 'old', 'materials': {
            name: review.digest(self.previous/name) for name in ('browser-scope.json', 'window-config.json', 'host.py')}})
        self.plan_sha = review.digest(self.previous/'plan.json')
        self.save(self.previous/'close-receipt.json', {'window_configured': True, 'mode': 'close',
            'plan_sha256': self.plan_sha, 'window_id': 'old', 'actual_runtime': {
                **self.runtime, 'compose_files': self.runtime['compose_files']+',/home/user/window/close.yml'}})
        for name in review.EXPECTED_OPERATIONS:
            self.save(self.previous/'browser-ledger'/f'{name}.json', {'operation': name})
        self.save(self.evidence/'options.json', {**{n: False for n in (
            'delete_enabled', 'upload_enabled', 'cpu_obj_processing_enabled', 'render_enabled')},
            'scene_build': {'submission_enabled': False}})
        self.save(self.evidence/'preview-asset.json', {'asset_id': review.ASSET, 'kind': 'preview_glb',
            'status': 'preview_only', 'sha256': review.GLB_SHA})

    def save(self, path, value):
        path.write_text(json.dumps(value), encoding='utf-8')

    def run_prepare(self):
        with patch.object(review, 'OLD_PLAN_SHA', self.plan_sha):
            return review.prepare(self.previous, self.evidence, self.output)

    def test_only_delete_gate_and_no_execution(self):
        result = self.run_prepare()
        self.assertFalse(result['execution_ready'])
        text = (self.output/'delete-only-open.yml').read_text()
        self.assertIn('MODEL_ASSET_DELETE_ENABLED: "1"', text)
        self.assertIn('MODEL_ASSET_UPLOAD_ENABLED: "0"', text)
        self.assertIn('ROOM_RENDER_ENABLED: "0"', text)
        self.assertFalse((self.previous/'browser-ledger/glb_delete.json').exists())
        events = [json.loads(line) for path in (self.output/'operations').glob('*.jsonl') for line in path.read_text().splitlines()]
        self.assertTrue(any(e.get('event') == 'success' for e in events))

    def test_prior_delete_attempt_blocks_and_logs_failure(self):
        self.save(self.previous/'browser-ledger/glb_delete.json', {'operation': 'glb_delete'})
        with self.assertRaises(ValueError): self.run_prepare()
        events = [json.loads(line) for path in (self.output/'operations').glob('*.jsonl') for line in path.read_text().splitlines()]
        self.assertTrue(any(e.get('event') == 'failure' for e in events))

    def test_other_asset_cannot_be_substituted(self):
        self.save(self.evidence/'preview-asset.json', {'asset_id': 'asset-'+'f'*32})
        with self.assertRaises(ValueError): self.run_prepare()

    def test_changed_material_stops(self):
        (self.previous/'host.py').write_text('changed', encoding='utf-8')
        with self.assertRaises(ValueError): self.run_prepare()

    def test_open_gate_stops(self):
        options = review.document(self.evidence/'options.json'); options['upload_enabled'] = True
        self.save(self.evidence/'options.json', options)
        with self.assertRaises(ValueError): self.run_prepare()

    def test_foreign_runtime_stops(self):
        closed = review.document(self.previous/'close-receipt.json'); closed['actual_runtime']['image'] = 'other'
        self.save(self.previous/'close-receipt.json', closed)
        with self.assertRaises(ValueError): self.run_prepare()


if __name__ == '__main__':
    unittest.main()
