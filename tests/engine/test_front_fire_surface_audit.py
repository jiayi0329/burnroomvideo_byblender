"""Sampled surface rejection tests; no Blender, render or asset edits."""
import unittest
from unittest.mock import patch
from experiments.front_fire_surface_audit import root_clearance


class SurfaceAuditTests(unittest.TestCase):
    def probe(self,hits,z):
        with patch('experiments.front_fire_surface_audit.projection_hits',return_value=hits):
            return root_clearance({},[0,0],z,2)

    def test_missing_surface_fails_closed(self):
        self.assertEqual(self.probe([],0)['reason'],'no_projected_scan_surface')

    def test_highest_observed_surface_controls_clearance(self):
        q=self.probe([-1.35,-.86],-1.32)
        self.assertEqual(q['reason'],'below_scan_surface')
        self.assertAlmostEqual(q['clearance_m'],-.46)

    def test_low_surface_offset_passes_without_moving_geometry(self):
        self.assertIsNone(self.probe([-1.35],-1.32)['reason'])

    def test_floating_root_is_rejected(self):
        self.assertEqual(self.probe([-1.35],-.9)['reason'],'floating_above_surface')


if __name__=='__main__':unittest.main()
