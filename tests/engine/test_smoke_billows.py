"""CPU/mock checks only: smoke transport is not visually accepted by these."""
from copy import deepcopy
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock

from experiments.continuous_field import field_from_config, inside
from experiments.smoke_billows import controls, sources, packets, clearance
from experiments.blender_smoke_billows import material, attach
from render_engine.jobs.operation_logging import bind_context, JsonlSink

ROOT = Path(__file__).resolve().parents[2]


class BillowTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads((ROOT/'configs/experiments/room8_continuous_a_v09_billow_smoke.json').read_text())
        self.ring = [[-2,-2],[2,-2],[2,0],[.6,0],[.6,2],[-2,2]]
        self.field = field_from_config(self.config, self.ring, [-1,0])
        self.temp = tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        context = bind_context(trace_id='billow-offline', sink=JsonlSink(Path(self.temp.name)))
        context.__enter__();self.addCleanup(context.__exit__, None, None, None)

    def test_fire_camera_exposure_and_assets_unchanged(self):
        new = deepcopy(self.config)
        old = json.loads((ROOT/'configs/experiments/room8_continuous_a_v08_black_smoke.json').read_text())
        for c in (new, old):
            c.pop('experiment_id');c.pop('implementation_status')
        new.pop('billowing_smoke')
        self.assertEqual(new, old)
        self.assertFalse(new['render_authorized'])

    def test_single_seed_and_arrival_driven_sources(self):
        s = sources(self.field, self.ring, self.config)
        self.assertEqual(s[0]['xy'], self.field.xy((0,0)))
        times = {self.field.xy(c): t for c,t in self.field.arrival_s.items()}
        for emitter in s:self.assertEqual(emitter['arrival_s'], times[emitter['xy']])
        self.assertEqual({v['source_id'] for v in packets(self.field,self.ring,self.config,1)}, {0})

    def test_absolute_time_and_reordered_queries(self):
        first = packets(self.field,self.ring,self.config,9)
        packets(self.field,self.ring,self.config,3)
        self.assertEqual(first, packets(self.field,self.ring,self.config,9))

    def test_full_packet_extents_inside_concave_boundary_and_roof(self):
        for t in (0,1,3,6,9,12):
            for p in packets(self.field,self.ring,self.config,t):
                x,y,z = p['position'];rx,ry,rz = p['scale']
                self.assertLessEqual(max(rx,ry),self.config['billowing_smoke']['max_radius_m'])
                self.assertLessEqual(max(rx,ry),clearance((x,y),self.ring)+1e-9)
                self.assertLess(z+rz,self.config['visual']['roof_z_m'])
                self.assertGreater(z-rz,self.config['seed']['proposed_base_z_m'])
                for i in range(32):
                    angle = i*math.pi/16
                    self.assertTrue(inside((x+rx*math.cos(angle),y+ry*math.sin(angle)),self.ring))

    def test_smoke_first_no_smoke_in_fire_only(self):
        self.assertFalse(packets(self.field,self.ring,self.config,0))
        self.assertTrue(packets(self.field,self.ring,self.config,1))
        for mode in ('none','flame'):
            c=deepcopy(self.config);c['visual']['mode']=mode
            self.assertFalse(packets(self.field,self.ring,c,9))

    def test_rise_then_ceiling_spread_without_roof_mode_dependency(self):
        emitter = sources(self.field,self.ring,self.config)[0]
        def packet(t):return next(p for p in packets(self.field,self.ring,self.config,t,[emitter]) if p['id']=='0-0')
        early,late = packet(1),packet(4)
        self.assertGreater(late['position'][2],early['position'][2])
        self.assertTrue(late['ceiling'])
        self.assertGreater(math.dist(late['position'][:2],emitter['anchor']), .1)
        reference=packets(self.field,self.ring,self.config,9)
        for mode in ('full','cutaway','outline'):
            c=deepcopy(self.config);c['visual']['roof_mode']=mode
            self.assertEqual(reference,packets(self.field,self.ring,c,9))

    def test_packets_fade_and_move_continuously(self):
        a={p['id']:p for p in packets(self.field,self.ring,self.config,6)}
        b={p['id']:p for p in packets(self.field,self.ring,self.config,6.001)}
        for key in a.keys() & b.keys():
            self.assertLess(math.dist(a[key]['position'],b[key]['position']), .02)
            self.assertLess(abs(a[key]['alpha']-b[key]['alpha']), .01)
        for key in b.keys()-a.keys():self.assertLess(b[key]['alpha'],.001)

    def test_invalid_parameters_and_object_budget_fail_closed(self):
        for key,value in [('absorption_density',float('nan')),('rise_m_s',-1),('max_packets',1)]:
            c=deepcopy(self.config);c['billowing_smoke'][key]=value
            with self.assertRaises(ValueError):controls(c)

    def mock_bpy(self):
        bpy=MagicMock();mat=MagicMock();bpy.data.materials.new.return_value=mat;nodes=[]
        def make(code):
            n=MagicMock();n.bl_idname=code;sockets={};outputs={}
            n.inputs.__getitem__.side_effect=lambda key:sockets.setdefault(key,MagicMock())
            n.outputs.__getitem__.side_effect=lambda key:outputs.setdefault(key,MagicMock())
            nodes.append(n);return n
        mat.node_tree.nodes.new.side_effect=make
        mat.node_tree.nodes.__getitem__.side_effect=lambda key:next(n for n in nodes if n.name==key)
        return bpy,mat,nodes

    def test_density_zero_edge_lifetime_and_shared_noise_connected(self):
        bpy,mat,nodes=self.mock_bpy();material(bpy,self.config)
        named={n.name:n for n in nodes}
        self.assertEqual(named['SoftBoundary'].operation,'SUBTRACT')
        self.assertTrue(named['BoundaryWidth'].use_clamp)
        self.assertEqual(named['NoiseThreshold'].inputs[1].default_value,.25)
        self.assertEqual(named['ScatterDensity'].inputs[1].default_value,.65)
        self.assertEqual(named['AbsorptionDensity'].inputs[1].default_value,1.1)
        self.assertIn(unittest.mock.call(named['PacketLifetime'].outputs['Alpha'],named['LifetimeMask'].inputs[1]),mat.node_tree.links.new.call_args_list)
        self.assertNotIn('ShaderNodeEmission',[n.bl_idname for n in nodes])

    def test_closed_mesh_and_logged_transport(self):
        bpy,mat,nodes=self.mock_bpy();scene={}
        update=attach(bpy,MagicMock(),scene,self.field,self.ring,self.config)
        vertices,_,faces=bpy.data.meshes.new.return_value.from_pydata.call_args.args
        edges={}
        for f in faces:
            for a,b in zip(f,f[1:]+f[:1]):edges[tuple(sorted((a,b)))]=edges.get(tuple(sorted((a,b))),0)+1
        self.assertTrue(all(n==2 for n in edges.values()))
        update(9)
        self.assertGreater(len(json.loads(scene['a2_billow_smoke_json'])['packets']),0)
        lines=[json.loads(line) for path in Path(self.temp.name).glob('*.jsonl') for line in path.read_text().splitlines()]
        self.assertTrue(any(v.get('trace_id')=='billow-offline' and v.get('stage')=='advected_billows' for v in lines))


if __name__=='__main__':unittest.main()
