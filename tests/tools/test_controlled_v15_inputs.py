import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.integration.controlled_v15_inputs import inspect, remote_source


class InputReviewTests(unittest.TestCase):
    def test_hash_mismatch_never_connects(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'request.json';path.write_text('{}',encoding='utf-8')
            with patch('subprocess.run',side_effect=AssertionError('SSH forbidden')):
                with self.assertRaisesRegex(ValueError,'SHA mismatch'):inspect(path,'0'*64)

    def test_readonly_result_and_logs_are_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'request.json'
            path.write_text(json.dumps({'scope':'controlled_v15_readonly_input_inventory'}),encoding='utf-8')
            response={'asset_inputs_verified':True,'verified_inputs':[{'path':'model','sha256':'a'*64}],
                      'blender_started':False,'remote_files_written':False}
            from types import SimpleNamespace
            with patch('subprocess.run',return_value=SimpleNamespace(returncode=0,stdout=json.dumps(response))) as run:
                result=inspect(path,hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(run.call_count,1)
            self.assertFalse(result['cpu_execution_ready'])
            self.assertEqual(result['verified_inputs'],1)
            logs=list(Path(tmp).rglob('*.jsonl'))
            self.assertTrue(logs)
            self.assertIn('room.controls.inputs',logs[0].read_text(encoding='utf-8'))

    def test_remote_program_compiles_without_execution(self):
        compile(remote_source({'inputs':{},'actual_runtime':{},'compose_sha256':{}}),'<readonly-probe>','exec')
