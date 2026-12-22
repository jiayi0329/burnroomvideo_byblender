"""Static isolation checks only; these do not run or validate Blender APIs."""
import ast
from pathlib import Path
import unittest


class CPUProbeTests(unittest.TestCase):
    def test_probe_has_no_render_bake_save_or_network_calls(self):
        path=Path(__file__).resolve().parents[2]/'render_engine/controlled_v15/cpu_probe.py'
        source=path.read_text(encoding='utf-8');tree=ast.parse(source)
        calls=[ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n,ast.Call)]
        self.assertFalse(any('render.render' in n or 'bake' in n or 'save_as_mainfile' in n for n in calls))
        self.assertNotIn('subprocess',source)
        self.assertIn('Inherited original maintenance lock required',source)
        self.assertIn('Separate CPU execution approval required',source)
        self.assertIn("NVIDIA_VISIBLE_DEVICES",source)
