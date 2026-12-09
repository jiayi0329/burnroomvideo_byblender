"""Boundary downwash geometry and shader inputs; not visual acceptance."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock
from experiments.continuous_field import field_from_config
from experiments.edge_smoke import controls,roles,build_map,growth,bounds,local_floor,sample_map
from experiments.blender_edge_smoke import material
from render_engine.jobs.operation_logging import bind_context,JsonlSink

ROOT=Path(__file__).resolve().parents[2]

class EdgeSmokeTests(unittest.TestCase):
 def setUp(self):
  self.config=json.loads((ROOT/'configs/experiments/room8_continuous_a_v09_edge_smoke.json').read_text(encoding='utf-8'))
  self.ring=[[-3,-2],[3,-2],[3,2],[-3,2]]
  self.field=field_from_config(self.config,self.ring,[0,0])
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  ctx=bind_context(trace_id='edge-smoke-offline',sink=JsonlSink(Path(self.tmp.name)))
  ctx.__enter__();self.addCleanup(ctx.__exit__,None,None,None)

 def test_preserves_all_existing_optics_fire_and_camera_parameters(self):
  old=json.loads((ROOT/'configs/experiments/room8_continuous_a_v09_full_ceiling_smoke.json').read_text(encoding='utf-8'))
  new=deepcopy(self.config);new.pop('edge_smoke')
  for c in (old,new):c.pop('experiment_id');c.pop('implementation_status')
  self.assertEqual(old,new);self.assertFalse(new['render_authorized'])

 def test_front_and_both_ends_selected_for_either_winding(self):
  for ring in (self.ring,list(reversed(self.ring))):
   edges=roles(ring,self.config)
   ends=[e for e in edges if e['end']]
   self.assertEqual(len(ends),2)
   self.assertTrue(any(e['front'] and e['a'][1]==e['b'][1]==-2 for e in edges))

 def test_inner_room_not_filled_with_low_smoke(self):
  data=build_map(self.field,self.ring,self.config)
  self.assertEqual(sample_map(data,[0,0])[2],0)
  self.assertGreater(sample_map(data,[0,-1.8])[2],.5)
  self.assertGreater(sample_map(data,[-2.8,0])[2],.5)
  self.assertGreater(sample_map(data,[2.8,0])[2],.5)

 def test_edge_lower_envelope_joins_ceiling_but_stays_above_floor(self):
  data=build_map(self.field,self.ring,self.config)
  ceiling_low=1.18;low,high=bounds(self.config)
  self.assertLess(low,ceiling_low);self.assertGreater(high,ceiling_low)
  self.assertGreater(low,self.config['seed']['proposed_base_z_m']+.3)
  for i,w in enumerate(data['edge_weight']):
   if w:
    self.assertGreaterEqual(local_floor(data,self.config,i,9),low-1e-9)
    self.assertLessEqual(local_floor(data,self.config,i,9),ceiling_low+1e-9)

 def test_continuous_absolute_time_and_roof_mode_independent(self):
  data=build_map(self.field,self.ring,self.config)
  self.assertEqual(growth(self.config,3),0)
  self.assertEqual(growth(self.config,9),1)
  self.assertLess(abs(growth(self.config,6.001)-growth(self.config,6)),.01)
  for mode in ('full','cutaway','outline'):
   c=deepcopy(self.config);c['visual']['roof_mode']=mode
   self.assertEqual(data,build_map(self.field,self.ring,c))

 def test_concave_mask_and_bounded_data(self):
  ring=[[-2,-2],[2,-2],[2,0],[.6,0],[.6,2],[-2,2]]
  field=field_from_config(self.config,ring,[-1,0]);data=build_map(field,ring,self.config)
  for i,allowed in enumerate(data['mask']):
   self.assertTrue(0<=data['edge_weight'][i]<=1)
   if not allowed:self.assertEqual(data['edge_weight'][i],0);self.assertEqual(data['drop_m'][i],0)

 def test_invalid_controls_fail_closed_and_trace_context_kept(self):
  for k,v in [('width_m',4),('front_drop_m',float('nan')),('full_s',2)]:
   c=deepcopy(self.config);c['edge_smoke'][k]=v
   with self.assertRaises(ValueError):controls(c)
  build_map(self.field,self.ring,self.config)
  events=[json.loads(s) for p in Path(self.tmp.name).glob('*.jsonl') for s in p.read_text(encoding='utf-8').splitlines()]
  self.assertTrue(any(e.get('trace_id')=='edge-smoke-offline' and e.get('stage')=='edge_downwash_map' for e in events))

 def test_new_nodes_use_drop_band_world_height_and_original_optics(self):
  bpy=MagicMock();mat=MagicMock();bpy.data.materials.new.return_value=mat;nodes=[]
  def make(code):
   n=MagicMock();n.bl_idname=code;inputs={};outputs={}
   n.inputs.__getitem__.side_effect=lambda k:inputs.setdefault(k,MagicMock())
   n.outputs.__getitem__.side_effect=lambda k:outputs.setdefault(k,MagicMock())
   nodes.append(n);return n
  mat.node_tree.nodes.new.side_effect=make;image=MagicMock();material(bpy,self.config,image)
  names={n.name:n for n in nodes}
  self.assertIs(names['EdgeArrivalDropBand'].image,image)
  self.assertEqual(names['EdgeScatter'].inputs['Color'].default_value,self.config['billowing_smoke']['color'])
  self.assertAlmostEqual(names['AbsorptionDensity'].inputs[1].default_value,1.1*.45)
  self.assertAlmostEqual(names['ScatterDensity'].inputs[1].default_value,.65*.45)
  for key in ('WorldXYZ','LocalFloor','EdgeGrowth','EdgeTime','EdgeOutput'):self.assertIn(key,names)

if __name__=='__main__':unittest.main()
