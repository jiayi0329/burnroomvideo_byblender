"""Local read-only verification server contracts; no production or Blender."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from fastapi.responses import FileResponse
from backend.services import room_job_service
from tools.integration.model_asset_readonly import create_app


class ReadonlyAssetServer(unittest.TestCase):
    def test_root_write_rejection_and_correlated_logs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            data = root / 'data/cpu/existing'
            (data / 'uploaded_assets').mkdir(parents=True)
            with patch('backend.paths.project_root', return_value=root), patch.dict(os.environ, {
                'OPERATION_LOG_ROOT': str(root / 'logs'),
                'MODEL_ASSET_UPLOAD_ENABLED': '1',
            }), patch.object(room_job_service, 'DATA_ROOT', room_job_service.DATA_ROOT):
                with self.assertRaises(ValueError):
                    create_app(root)
                app = create_app(data)
                sample = root / 'sample.bin'
                sample.write_bytes(b'local-head-test')

                @app.head('/test-head')
                def file_head():
                    return FileResponse(sample)

                client = TestClient(app)
                head = client.head('/test-head')
                self.assertEqual(head.status_code, 200)
                self.assertEqual(head.content, b'')
                self.assertEqual(head.headers['content-length'], str(sample.stat().st_size))
                result = client.get('/api/model-assets')
                self.assertEqual(result.json()['assets'], [])
                denied = client.post('/api/model-assets', json={})
                self.assertEqual(denied.status_code, 403)
                self.assertEqual(denied.json()['detail']['code'], 'local_evidence_readonly')
                self.assertEqual(list((data / 'uploaded_assets').iterdir()), [])
                for response in (result, denied, head):
                    self.assertTrue(response.headers['x-trace-id'])
                    self.assertTrue(response.headers['x-request-id'])
                events = [json.loads(line) for p in (root / 'logs').rglob('*.jsonl') for line in p.read_text(encoding='utf-8').splitlines()]
                for response, outcome in ((result, 'success'), (denied, 'failure'), (head, 'success')):
                    self.assertTrue(any(e.get('request_id') == response.headers['x-request-id'] and e.get('event') == outcome and e.get('duration_ms', -1) >= 0 for e in events))


if __name__ == '__main__':
    unittest.main()
