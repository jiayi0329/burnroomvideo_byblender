"""Fixed placement binding and width/lobe controls, no rendering."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from experiments.front_fire_placement import load,SurfaceIndex
from experiments.r3_front_fire import fit_lobes
from unittest.mock import patch


class PlacementTests(unittest.TestCase):
    def test_blocked_or_mismatched_plan_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);recipe=root/'recipe.json';recipe.write_text('{}',encoding='utf-8')
            p=root/'placements.json';good={'complete':True,'blocked_ids':[],'candidate_sha256':'candidate',
                'recipe_sha256':hashlib.sha256(recipe.read_bytes()).hexdigest(),'patches':[{'id':1}]}
            p.write_text(json.dumps(good),encoding='utf-8')
            self.assertEqual(load(p,'candidate',recipe),[{'id':1}])
            with self.assertRaises(ValueError):load(p,'other',recipe)
            good['blocked_ids']=[25];p.write_text(json.dumps(good),encoding='utf-8')
            with self.assertRaises(ValueError):load(p,'candidate',recipe)

    def test_spatial_index_retains_exact_projection(self):
        can={'geometry':{'faces':[{'corners':[[-1,-1,-1],[1,-1,-1],[1,1,-1]]},
                                    {'corners':[[-1,-1,-1],[1,1,-1],[-1,1,-1]]}]}}
        index=SurfaceIndex(can,0)
        self.assertTrue(all(abs(v+1)<1e-9 for v in index.hits([0,.2])))
        self.assertFalse(index.hits([3,3]))

    def test_static_width_cap_cannot_restore_unsafe_full_footprint(self):
        # Three-sided fixture; returned XY remains bounded by explicit max scale.
        vertices=[[0,0,0],[1,0,0],[0,1,0],[0,0,1]];faces=[(0,1,2),(0,1,3),(1,2,3),(2,0,3)]
        with patch('experiments.r3_front_fire.local_arrival',return_value=0):
            mesh=fit_lobes(vertices,faces,[0,0],0,1,None,[[-2,-2],[2,-2],[2,2],[-2,2]],3,1,.35,.45)
        self.assertEqual(mesh['xy_fit_scale'],.45)

    def test_placement_plan_cannot_reuse_duplicate_identities(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);recipe=root/'recipe';recipe.write_bytes(b'{}');p=root/'plan'
            p.write_text(json.dumps({'complete':True,'blocked_ids':[],'candidate_sha256':'c',
                'recipe_sha256':hashlib.sha256(b'{}').hexdigest(),'patches':[{'id':1},{'id':1}]}),encoding='utf-8')
            with self.assertRaises(ValueError):load(p,'c',recipe)


if __name__=='__main__':unittest.main()
