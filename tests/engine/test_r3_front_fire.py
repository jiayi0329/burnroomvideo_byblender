"""Offline geometry/source-isolation checks. Not visual acceptance."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from experiments.r3_front_fire import load_recipe,evaluate,layout,controls,ROOT,local_arrival
from experiments.continuous_field import field_from_config,inside
from render_engine.jobs.operation_logging import bind_context,JsonlSink

class FrontFireTests(unittest.TestCase):
    def setUp(self):
        self.recipe,self.c=load_recipe(ROOT/'configs/experiments/room8_r3_front_fire_v11.json')
        self.seed=self.c['seed']['raw_camera_xyz_m'][:2];x,y=self.seed
        self.ring=[[x-2,y-2],[x+2,y-2],[x+2,y+2],[x-2,y+2]]
        self.field=field_from_config(self.c,self.ring,self.seed)
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        ctx=bind_context(trace_id='front-fire-offline',sink=JsonlSink(Path(self.temp.name)))
        ctx.__enter__();self.addCleanup(ctx.__exit__,None,None,None)

    def test_closed_candidate_and_frozen_original(self):
        self.assertFalse(self.recipe['render_authorized'])
        self.assertEqual(hashlib.sha256((ROOT/self.recipe['base_config']).read_bytes()).hexdigest(),self.recipe['base_sha256'])
        bad=deepcopy(self.recipe);bad['render_authorized']=True
        with self.assertRaises(ValueError):controls(bad)
        bad=deepcopy(self.recipe);bad['fire']['unused']=1
        with self.assertRaises(ValueError):controls(bad)

    def test_smoke_first_and_exact_historical_seed(self):
        patches=layout(self.field,self.c,self.ring)
        self.assertEqual(patches[0]['historical_seed_xy'],self.seed)
        self.assertLessEqual(patches[0]['offset_m'],.4)
        for t in (0,1,1.5):self.assertFalse(evaluate(self.field,self.ring,self.c,self.recipe,t,patches)['tongues'])
        self.assertTrue(evaluate(self.field,self.ring,self.c,self.recipe,3,patches)['tongues'])

    def test_connector_low_lobes_tall_and_anchored(self):
        state=evaluate(self.field,self.ring,self.c,self.recipe,3)
        base=self.c['seed']['proposed_base_z_m']
        self.assertLessEqual(max(v[2]-base for v in state['connector']['vertices']),.074)
        seed=next(g for g in state['tongues'] if g['id']==10000)
        self.assertGreater(max(v[2]-base for v in seed['mesh']['vertices']),.7)
        self.assertAlmostEqual(min(v[2] for v in seed['mesh']['vertices']),base+.015)

    def test_roots_require_active_support_tips_stay_in_room(self):
        for t in (3,4,6,9,12):
            state=evaluate(self.field,self.ring,self.c,self.recipe,t)
            for g in state['tongues']:
                mesh=g['mesh']
                self.assertGreaterEqual(mesh['xy_fit_scale'],.35)
                self.assertTrue(all(inside(v[:2],self.ring) and v[2]<1.85 for v in mesh['vertices']))
                self.assertTrue(all(local_arrival(self.field,q)+self.c['visual']['smoke_lead_s']<t for q in mesh['root_points']))

    def test_absolute_jump_frames_and_no_late_extinction(self):
        a=evaluate(self.field,self.ring,self.c,self.recipe,9)
        evaluate(self.field,self.ring,self.c,self.recipe,1)
        self.assertEqual(a,evaluate(self.field,self.ring,self.c,self.recipe,9))
        b=evaluate(self.field,self.ring,self.c,self.recipe,12)
        self.assertTrue(b['tongues']);self.assertNotEqual(a['tongues'][0]['mesh'],b['tongues'][0]['mesh'])
        self.assertFalse(b['smoke_modified'])

    def test_parameters_actually_change_geometry_and_logs(self):
        a=evaluate(self.field,self.ring,self.c,self.recipe,3)
        p=deepcopy(self.recipe);p['fire']['early_height_m']=1.2
        b=evaluate(self.field,self.ring,self.c,p,3)
        self.assertNotEqual(a['tongues'],b['tongues'])
        p=deepcopy(self.recipe);p['fire']['connector_height_m']=.04
        self.assertNotEqual(a['connector'],evaluate(self.field,self.ring,self.c,p,3)['connector'])
        events=[json.loads(l) for f in Path(self.temp.name).glob('*.jsonl') for l in f.read_text(encoding='utf-8').splitlines()]
        self.assertTrue(any(e.get('event')=='success' and e.get('trace_id')=='front-fire-offline' for e in events))

    def test_adapter_rejects_smoke_changes_before_scene_construction(self):
        from experiments.blender_r3_front_fire import construct
        c=deepcopy(self.c);c['billowing_smoke']['absorption_density']*=2
        with patch('experiments.blender_visual.construct') as build:
            with self.assertRaises(ValueError):construct({'config':c},ROOT/'configs/experiments/room8_r3_front_fire_v11.json')
            build.assert_not_called()

    def test_adapter_delegates_frozen_scene_then_attaches_fire_only(self):
        from experiments.blender_r3_front_fire import construct
        placement=Path(self.temp.name)/'placements.json';placement.write_text('{}',encoding='utf-8')
        snapshot={'config':self.c,'guards':{str(placement.resolve()):hashlib.sha256(placement.read_bytes()).hexdigest()}}
        scene=object();apply=object();replacement=object()
        with patch('experiments.blender_visual.construct',return_value=(scene,apply)) as build,patch('experiments.blender_r3_front_fire.attach',return_value=replacement) as attach,patch('experiments.front_fire_placement.load',return_value=[]):
            self.assertEqual(construct(snapshot,ROOT/'configs/experiments/room8_r3_front_fire_v11.json',placement),(scene,replacement))
            build.assert_called_once_with(snapshot);self.assertIs(attach.call_args.args[1],apply)

    def test_real_room8_early_flame_regression_if_private_evidence_present(self):
        path=ROOT/'release/out/room8-shortfilm-render/movie-02/download/movie-output/a2-d5d41beb95c8435aabcd72ed3fc8a977/snapshot.json'
        if not path.exists():self.skipTest('Private Room8 evidence not included in repository')
        s=json.loads(path.read_text(encoding='utf-8'))
        field=field_from_config(self.c,s['polygon'],s['seed_xy'])
        state=evaluate(field,s['polygon'],self.c,self.recipe,3)
        self.assertTrue(state['tongues'],'Real 3s frame must contain R3 lobes, not connector alone')
        self.assertTrue(any(g['id']==10000 for g in state['tongues']))

if __name__=='__main__':unittest.main()
