import ast
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools.integration.controlled_v15_cpu import HOST,execute


class ExecutorTests(unittest.TestCase):
    def test_remote_script_compiles_and_enforces_container_limits(self):
        compile(HOST,'<cpu-host>','exec')
        self.assertIn("'--network','none'",HOST)
        self.assertIn("'--memory','8g','--memory-swap','8g'",HOST)
        self.assertIn("'--runtime','runc'",HOST)
        self.assertIn("'--read-only'",HOST)
        self.assertIn("NVIDIA_VISIBLE_DEVICES=void",HOST)
        self.assertIn("runtime['compose_sha256']!=plan['compose_sha256']",HOST)
        self.assertIn('process.wait(timeout=780)',HOST)
        self.assertIn("target=/app/data,readonly",HOST)

    def test_changed_plan_stops_before_ssh_or_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan=Path(tmp)/'plan.json';plan.write_text('{}',encoding='utf-8')
            with patch('subprocess.run',side_effect=AssertionError('SSH forbidden')):
                with self.assertRaisesRegex(ValueError,'Plan changed'):execute(plan,'0'*64,'0'*64)
            self.assertFalse((plan.parent/'execution-requested.json').exists())

    def test_changed_executor_stops_before_ssh(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan=Path(tmp)/'plan.json';plan.write_text('{}',encoding='utf-8')
            meta=plan.parent/'execution.json'
            meta.write_text(json.dumps({'host_executor_sha256':'0'*64}),encoding='utf-8')
            with patch('subprocess.run',side_effect=AssertionError('SSH forbidden')):
                with self.assertRaisesRegex(ValueError,'Host executor changed'):
                    execute(plan,hashlib.sha256(plan.read_bytes()).hexdigest(),hashlib.sha256(meta.read_bytes()).hexdigest())

    def test_driver_keeps_movie_approval_off_and_original_lock(self):
        root=Path(__file__).resolve().parents[2]
        source=(root/'tools/integration/controlled_v15_cpu_driver.py').read_text(encoding='utf-8')
        tree=ast.parse(source)
        calls=[ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n,ast.Call)]
        self.assertNotIn('bpy.ops.render.render',calls)
        self.assertIn("with gpu_lock(Path('/app/data')) as fd",source)
        self.assertIn('pass_fds=(fd,)',source)
        self.assertIn('process.kill()',source)
        probe=(root/'render_engine/controlled_v15/cpu_probe.py').read_text(encoding='utf-8')
        self.assertIn("control.get('approved') is not False",probe)
