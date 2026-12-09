"""CPU terrain/front invariants and mocked shader wiring; no visual claims."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock
from experiments.ground_fire import domain,evaluate,controls,local_arrival
from experiments.continuous_field import build_field,inside
from experiments.visual_state import mesh_components
from experiments.blender_ground_fire import material
from render_engine.jobs.operation_logging import bind_context,JsonlSink

ROOT=Path(__file__).resolve().parents[2]


class GroundFireTests(unittest.TestCase):
    def setUp(self):
        self.p=json.loads((ROOT/'configs/experiments/room8_ground_fire_v12.json').read_text(encoding='utf-8'))
        self.c=json.loads((ROOT/'configs/experiments/room8_continuous_a_v09_edge_smoke.json').read_text(encoding='utf-8'))
        self.ring=[[-1,-1],[1,-1],[1,1],[-1,1]]
        self.field=build_field(self.ring,[0,0],.2,.8)
        self.can={'polygon_raw_xy':self.ring,'geometry':{'faces':[
            {'corners':[[-1,-1,-1.35],[1,-1,-1.35],[1,1,-1.35]]},
            {'corners':[[-1,-1,-1.35],[1,1,-1.35],[-1,1,-1.35]]}]}}
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        ctx=bind_context(trace_id='v12-offline',sink=JsonlSink(Path(self.temp.name)));ctx.__enter__();self.addCleanup(ctx.__exit__,None,None,None)

    def test_single_source_arrivals_not_rewritten(self):
        d=domain(self.can,self.field,self.p)
        for cell,arrival in d['field'].arrival_s.items():self.assertEqual(arrival,self.field.arrival_s[cell])
        self.assertEqual(d['excluded_nodes'],0)
        self.assertEqual(self.field.arrival_s[min(self.field.arrival_s,key=self.field.arrival_s.get)],0)

    def test_missing_surface_and_vertical_walls_not_ground(self):
        bad=deepcopy(self.can);bad['geometry']['faces']=[{'corners':[[0,0,-1.3],[0,1,-1.3],[0,1,1]]}]
        with self.assertRaises(ValueError):domain(bad,self.field,self.p)

    def test_support_outside_configured_z_rejected(self):
        bad=deepcopy(self.can)
        for face in bad['geometry']['faces']:
            for v in face['corners']:v[2]=-.2
        with self.assertRaises(ValueError):domain(bad,self.field,self.p)

    def test_hidden_floor_below_scan_object_is_not_accepted(self):
        bad=deepcopy(self.can)
        cover=deepcopy(self.can['geometry']['faces'])
        for face in cover:
            for v in face['corners']:v[2]=-1.0
        bad['geometry']['faces']+=cover
        with self.assertRaisesRegex(ValueError,'seed'):domain(bad,self.field,self.p)

    def test_ground_carpet_and_bands_grow_without_extinguishing(self):
        d=domain(self.can,self.field,self.p)
        states=[evaluate(d,self.ring,self.c,self.p,t) for t in (0,1,3,6,9,12)]
        self.assertFalse(states[0]['carpet']['faces']);self.assertFalse(states[1]['carpet']['faces'])
        areas=[s['active_support_area_m2'] for s in states]
        self.assertEqual(areas,sorted(areas));self.assertGreater(areas[-1],3)
        self.assertEqual(areas[-1],areas[-2])
        self.assertNotEqual(states[-1]['ribbons'],states[-2]['ribbons'])

    def test_actual_closed_fire_geometry_with_room_and_roof_bounds(self):
        d=domain(self.can,self.field,self.p);s=evaluate(d,self.ring,self.c,self.p,9)
        self.assertEqual(mesh_components(s['carpet']),1)
        for payload in [s['carpet']]+[b['mesh'] for b in s['ribbons']]:
            self.assertTrue(all(inside(v[:2],self.ring) and v[2]<self.c['visual']['roof_z_m'] for v in payload['vertices']))
        self.assertGreater(sum(len(g['mesh']['faces']) for g in s['ribbons']),0)

    def test_closed_quad_boundary_interpolates_without_extrapolation(self):
        self.assertIsNotNone(local_arrival(self.field,[1,1]))
        self.assertIsNone(local_arrival(self.field,[1.01,1]))

    def test_absolute_time_determinism_and_parameters_affect_mesh(self):
        d=domain(self.can,self.field,self.p);a=evaluate(d,self.ring,self.c,self.p,6)
        evaluate(d,self.ring,self.c,self.p,1)
        self.assertEqual(a,evaluate(d,self.ring,self.c,self.p,6))
        for key in ('ground_height_m','band_half_width_m','late_band_height_m'):
            p=deepcopy(self.p);p[key]*=.8
            self.assertNotEqual(a,evaluate(d,self.ring,self.c,p,6))

    def test_no_gpu_authorization_or_high_filled_body(self):
        p=deepcopy(self.p);p['render_authorized']=True
        with self.assertRaises(ValueError):controls(p)
        p=deepcopy(self.p);p['ground_height_m']=2
        with self.assertRaises(ValueError):controls(p)
        p=deepcopy(self.p);p['unused']=1
        with self.assertRaises(ValueError):controls(p)

    def test_blender_adapter_fails_closed_before_unbound_inputs(self):
        from experiments.blender_ground_fire import construct
        with self.assertRaisesRegex(ValueError,'snapshot SHA'):
            construct({'guards':{}},'unused','unused',ROOT/'configs/experiments/room8_ground_fire_v12.json','unused')

    def test_shader_zero_floor_threshold_and_connected_volume(self):
        bpy=MagicMock();mat=MagicMock();bpy.data.materials.new.return_value=mat;created=[]
        def make(code):
            n=MagicMock();n.bl_idname=code;created.append(n);return n
        mat.node_tree.nodes.new.side_effect=make
        material(bpy,self.p)
        names={n.name:n for n in created}
        self.assertEqual(names['ZeroDensityThreshold'].inputs[1].default_value,self.p['noise_threshold'])
        self.assertEqual(names['BandDensity'].inputs[1].default_value,self.p['density'])
        self.assertEqual(names['BandEmission'].inputs[1].default_value,self.p['emission'])
        self.assertTrue(any(call.args[1] is names['BandOutput'].inputs['Volume'] for call in mat.node_tree.links.new.call_args_list))
        self.assertIn(('positive_density_floor',0),[call.args for call in mat.__setitem__.call_args_list])

    def test_operation_logs_have_context(self):
        domain(self.can,self.field,self.p)
        events=[json.loads(l) for p in Path(self.temp.name).glob('*.jsonl') for l in p.read_text(encoding='utf-8').splitlines()]
        self.assertTrue(any(e.get('trace_id')=='v12-offline' and e.get('event')=='success' for e in events))

    def test_real_room8_support_report_if_evidence_available(self):
        path=ROOT/'release/out/room8-readonly-acceptance/runs/20261117-174745-cb39b80c/data/KK-EEz16cmU14/rooms/Room8/20261102T025550Z-7f677509/candidate.json'
        if not path.exists():self.skipTest('Private scan not included in Git')
        from experiments.continuous_field import field_from_config
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),self.c['candidate_sha256'])
        can=json.loads(path.read_text(encoding='utf-8'));f=field_from_config(self.c,can['polygon_raw_xy'],self.c['seed']['raw_camera_xyz_m'][:2])
        d=domain(can,f,self.p);a=evaluate(d,can['polygon_raw_xy'],self.c,self.p,6);b=evaluate(d,can['polygon_raw_xy'],self.c,self.p,9)
        self.assertGreater(a['active_support_area_m2'],14)
        self.assertGreater(b['active_support_area_m2'],a['active_support_area_m2'])
        self.assertGreater(d['height_range_m'][1]-d['height_range_m'][0],.4)

if __name__=='__main__':unittest.main()
