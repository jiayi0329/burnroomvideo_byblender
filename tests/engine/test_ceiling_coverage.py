"""Full-roof smoke coverage, not rendered visibility or physical simulation."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock
from experiments.continuous_field import field_from_config
from experiments.ceiling_coverage import controls,arrival_map,activation,report
from experiments.blender_covered_smoke import material
from experiments.smoke_volume_field import carrier_mesh
from render_engine.jobs.operation_logging import bind_context,JsonlSink

ROOT=Path(__file__).resolve().parents[2]

class CeilingCoverageTests(unittest.TestCase):
 def setUp(self):
  self.config=json.loads((ROOT/'configs/experiments/room8_continuous_a_v09_full_ceiling_smoke.json').read_text(encoding='utf-8'))
  self.ring=[[-2,-2],[2,-2],[2,0],[.6,0],[.6,2],[-2,2]]
  self.field=field_from_config(self.config,self.ring,[-1,0])
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  ctx=bind_context(trace_id='roof-coverage-offline',sink=JsonlSink(Path(self.tmp.name)))
  ctx.__enter__();self.addCleanup(ctx.__exit__,None,None,None)

 def test_only_opt_in_layer_added_v09_fire_and_smoke_unchanged(self):
  old=json.loads((ROOT/'configs/experiments/room8_continuous_a_v09_upper_smoke_4x.json').read_text(encoding='utf-8'))
  new=deepcopy(self.config);new.pop('ceiling_coverage')
  for c in (new,old):c.pop('experiment_id');c.pop('implementation_status')
  self.assertEqual(new,old);self.assertFalse(new['render_authorized'])

 def test_entire_valid_roof_map_activated_by_nine_seconds(self):
  data=arrival_map(self.field,self.ring,self.config)
  end=report(data,self.config,9)
  self.assertEqual(end['fully_active_samples'],end['valid_samples'])
  self.assertEqual(end['fully_active_sample_fraction'],1)
  self.assertLess(report(data,self.config,6)['fully_active_sample_fraction'],1)

 def test_start_time_monotone_fade_and_fire_only_disabled(self):
  for v in (0,.3,1):
   times=[activation(v,self.config,t) for t in (0,2,3,4,6,9,12)]
   self.assertEqual(times,sorted(times));self.assertEqual(times[0],0)
   self.assertLess(abs(activation(v,self.config,6.001)-activation(v,self.config,6)),.01)
  c=deepcopy(self.config);c['visual']['mode']='flame'
  self.assertEqual(activation(.3,c,9),0)

 def test_unreachable_or_disconnected_roof_fails_closed(self):
  invalid=replace(self.field,allowed=self.field.allowed|{(100,100)})
  with self.assertRaisesRegex(ValueError,'Unreachable'):arrival_map(invalid,self.ring,self.config)

 def test_exact_polygon_carrier_area_and_closed_edges(self):
  data=arrival_map(self.field,self.ring,self.config)
  mesh=carrier_mesh(self.ring,[[-2,-2,1.18],[2,2,1.83]])
  top_area=0.;edges={}
  for face in mesh['faces']:
   for a,b in zip(face,face[1:]+face[:1]):
    key=tuple(sorted((a,b)));edges[key]=edges.get(key,0)+1
   points=[mesh['vertices'][i] for i in face]
   if len(points)==3 and all(p[2]==1.83 for p in points):
    a,b,c=points;top_area+=abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/2
  self.assertAlmostEqual(top_area,data['polygon_area_m2'])
  self.assertTrue(all(v==2 for v in edges.values()))

 def test_deterministic_roof_mode_independent_and_trace_logged(self):
  expected=arrival_map(self.field,self.ring,self.config)
  for mode in ('full','cutaway','outline'):
   c=deepcopy(self.config);c['visual']['roof_mode']=mode
   self.assertEqual(expected,arrival_map(self.field,self.ring,c))
  events=[json.loads(s) for p in Path(self.tmp.name).glob('*.jsonl') for s in p.read_text(encoding='utf-8').splitlines()]
  self.assertTrue(any(e.get('trace_id')=='roof-coverage-offline' and e.get('stage')=='ceiling_coverage_map' for e in events))

 def test_invalid_budgets_and_early_roof_activation_rejected(self):
  for k,v in [('max_texels',1),('start_s',2.),('density_gain',float('nan')),('depth_m',3)]:
   c=deepcopy(self.config);c['ceiling_coverage'][k]=v
   with self.assertRaises(ValueError):arrival_map(self.field,self.ring,c)

 def test_real_node_inputs_use_map_time_style_and_vertical_fade(self):
  bpy=MagicMock();mat=MagicMock();bpy.data.materials.new.return_value=mat;nodes=[]
  def make(code):
   n=MagicMock();n.bl_idname=code;inputs={};outputs={}
   n.inputs.__getitem__.side_effect=lambda k:inputs.setdefault(k,MagicMock())
   n.outputs.__getitem__.side_effect=lambda k:outputs.setdefault(k,MagicMock())
   nodes.append(n);return n
  mat.node_tree.nodes.new.side_effect=make;image=MagicMock()
  material(bpy,self.config,image);named={n.name:n for n in nodes}
  self.assertIs(named['CeilingArrival'].image,image)
  self.assertEqual(named['CloudBody'].inputs[0].default_value,.35)
  self.assertAlmostEqual(named['CeilingScatterDensity'].inputs[1].default_value,.65*.45)
  self.assertAlmostEqual(named['CeilingAbsorptionDensity'].inputs[1].default_value,1.1*.45)
  self.assertEqual(named['CeilingScatter'].inputs['Color'].default_value,self.config['billowing_smoke']['color'])
  self.assertTrue(named['BottomFade'].use_clamp);self.assertTrue(named['TopFade'].use_clamp)
  self.assertIn('CeilingTime',named)

if __name__=='__main__':unittest.main()
