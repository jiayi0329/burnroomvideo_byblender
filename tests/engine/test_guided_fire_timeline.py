"""Shared timing, connectivity and rollback; no Blender/GPU/remote calls."""
from copy import deepcopy
import json
import hashlib
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch,MagicMock
from experiments.continuous_field import field_from_config
from experiments.guided_fire_timeline import build,sample
from experiments.blender_guided_timeline import binding
from experiments.r3_front_fire import load_recipe
from experiments.visual_state import geometry
from experiments.blender_reference_fire import mesh_digest
from experiments.smoke_billows import packets
from render_engine.jobs.operation_logging import bind_context,JsonlSink
ROOT=Path(__file__).resolve().parents[2]

class GuidedTests(unittest.TestCase):
    def setUp(self):
        self.recipe,self.c=load_recipe(ROOT/'configs/experiments/room8_r3_front_fire_v11.json')
        self.p=json.loads((ROOT/'configs/experiments/room8_guided_timeline_v14.json').read_text(encoding='utf-8'))
        x,y=self.c['seed']['raw_camera_xyz_m'][:2];self.ring=[[x-2,y-2],[x+2,y-2],[x+2,y+2],[x-2,y+2]]
        self.f=field_from_config(self.c,self.ring,[x,y]);self.guides=[{'family':'reference','id':1,'xy':[x+.5,y+.5],'smoke_after_s':2,'fire_after_s':3},
            {'family':'reference','id':2,'xy':[x-.5,y-.5],'smoke_after_s':3,'fire_after_s':4}]
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        ctx=bind_context(trace_id='guided-offline',sink=JsonlSink(Path(self.temp.name)));ctx.__enter__();self.addCleanup(ctx.__exit__,None,None,None)

    def test_single_source_and_strictly_earlier_four_neighbour_parent(self):
        f=build(self.f,self.ring,self.c,self.p,self.guides)['fire_field']
        self.assertEqual(set(f.arrival_s),set(self.f.arrival_s))
        roots=set(f.arrival_s)-set(f.parent);self.assertEqual(len(roots),1)
        for cell,parent in f.parent.items():
            self.assertEqual(abs(cell[0]-parent[0])+abs(cell[1]-parent[1]),1)
            self.assertLess(f.arrival_s[parent],f.arrival_s[cell])
        self.assertAlmostEqual(max(f.arrival_s.values())+1,8)

    def test_ground_and_tongue_share_quad_ready_threshold(self):
        plan=build(self.f,self.ring,self.c,self.p,self.guides)
        for patch,row in zip(plan['guides'],plan['report']):
            self.assertEqual(patch['fire_after_s'],row['root_quad_ready_s'])
            self.assertGreaterEqual(row['root_quad_ready_s'],row['front_center_fire_s'])

    def test_seed_only_route_revisits_reported_not_reignited(self):
        g=deepcopy(self.guides);g.append(dict(g[0],id=3,fire_after_s=7))
        p=build(self.f,self.ring,self.c,self.p,g)
        self.assertTrue(p['report'][-1]['already_on_reached_route'])
        self.assertEqual(p['guides'][0]['fire_after_s'],p['guides'][-1]['fire_after_s'])

    def test_determinism_original_smoke_and_final_body_preserved(self):
        a=build(self.f,self.ring,self.c,self.p,self.guides);b=build(self.f,self.ring,self.c,self.p,self.guides)
        self.assertEqual(a['fire_field'].arrival_s,b['fire_field'].arrival_s)
        self.assertEqual(a['fire_field'].parent,b['fire_field'].parent)
        s=sample(a,self.ring,self.c,self.recipe,9)
        self.assertEqual(s['base_smoke'],packets(self.f,self.ring,self.c,9))
        self.assertEqual(s['ground_and_body']['body'],geometry(self.f,self.ring,self.c,9)['body'])

    def test_constructor_binding_restored_on_failure(self):
        module=SimpleNamespace(value='original')
        with self.assertRaises(RuntimeError):
            with binding(module,'value','temporary'):
                self.assertEqual(module.value,'temporary');raise RuntimeError('offline')
        self.assertEqual(module.value,'original')

    def test_adapter_keeps_smoke_original_and_restores_construction_bindings(self):
        from experiments.blender_guided_timeline import construct
        from experiments import continuous_field,blender_edge_smoke,front_fire_placement,visual_composition,blender_r3_front_fire
        profile=ROOT/'configs/experiments/room8_guided_timeline_v14.json'
        snapshot={'config':self.c,'polygon':self.ring,'seed_xy':self.c['seed']['raw_camera_xyz_m'][:2],
                  'guards':{str(profile.resolve()):hashlib.sha256(profile.read_bytes()).hexdigest()}}
        early=[dict(self.guides[0],family='early')]
        class Scene(dict):pass
        scene=Scene();smoke=MagicMock(return_value='original-smoke')
        previous=continuous_field.field_from_config
        def fake_reference(*args):
            f=continuous_field.field_from_config(self.c,self.ring,snapshot['seed_xy'])
            self.assertEqual(f.arrival_s,blender_r3_front_fire.field_from_config(self.c,self.ring,snapshot['seed_xy']).arrival_s)
            self.assertEqual(blender_edge_smoke.attach(None,None,scene,f,self.ring,self.c),'original-smoke')
            self.assertEqual(smoke.call_args.args[3].arrival_s,self.f.arrival_s)
            self.assertIsNot(smoke.call_args.args[3],f)
            self.assertTrue(all(p['family']=='reference' for p in visual_composition.patch_layout(f,self.c)))
            self.assertTrue(all(p['family']=='early' for p in front_fire_placement.load('placements','sha','recipe')))
            return scene,'apply'
        with patch.object(front_fire_placement,'load',return_value=early),patch.object(blender_edge_smoke,'attach',smoke),patch('experiments.blender_reference_fire.construct',side_effect=fake_reference):
            self.assertEqual(construct(snapshot,'recipe','placements','restore',profile),(scene,'apply'))
            self.assertIs(continuous_field.field_from_config,previous)
            self.assertIs(blender_edge_smoke.attach,smoke)

    def test_unreachable_guide_and_gpu_flag_fail_closed(self):
        bad=deepcopy(self.p);bad['render_authorized']=True
        with self.assertRaises(ValueError):build(self.f,self.ring,self.c,bad,self.guides)
        g=deepcopy(self.guides);g[0]['xy']=[100,100]
        with self.assertRaises(ValueError):build(self.f,self.ring,self.c,self.p,g)

    def test_logs_correlate(self):
        build(self.f,self.ring,self.c,self.p,self.guides)
        events=[json.loads(l) for p in Path(self.temp.name).glob('*.jsonl') for l in p.read_text(encoding='utf-8').splitlines()]
        self.assertTrue(any(e.get('trace_id')=='guided-offline' and e.get('event')=='success' for e in events))

if __name__=='__main__':unittest.main()
