"""Upper V09 quantity controls, geometry and adapter; no real GPU execution."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from experiments.continuous_field import field_from_config
from experiments.smoke_billows import packets,clearance
from experiments.upper_smoke import controls,additional_packets,report
from experiments.blender_upper_smoke import attach
from render_engine.jobs.operation_logging import bind_context,JsonlSink

ROOT=Path(__file__).resolve().parents[2]

class UpperSmokeTests(unittest.TestCase):
 def setUp(self):
  self.config=json.loads((ROOT/'configs/experiments/room8_continuous_a_v09_upper_smoke_4x.json').read_text(encoding='utf-8'))
  self.ring=[[-2,-2],[2,-2],[2,0],[.6,0],[.6,2],[-2,2]]
  self.field=field_from_config(self.config,self.ring,[-1,0])
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  ctx=bind_context(trace_id='upper-smoke-offline',sink=JsonlSink(Path(self.tmp.name)))
  ctx.__enter__();self.addCleanup(ctx.__exit__,None,None,None)

 def test_only_new_opt_in_controls_fire_and_v09_style_unchanged(self):
  old=json.loads((ROOT/'configs/experiments/room8_continuous_a_v09_billow_smoke.json').read_text(encoding='utf-8'))
  new=deepcopy(self.config);new.pop('upper_smoke')
  for c in (new,old):c.pop('experiment_id');c.pop('implementation_status')
  self.assertEqual(new,old);self.assertFalse(new['render_authorized'])
  self.assertEqual(packets(self.field,self.ring,new,9),packets(self.field,self.ring,old,9))

 def test_extra_smoke_only_after_original_reaches_roof(self):
  for t in (0,1,3,6,9):
   base=packets(self.field,self.ring,self.config,t)
   extra=additional_packets(self.field,self.ring,self.config,t,base)
   self.assertEqual(len(extra),sum(p['ceiling'] for p in base)*5)
   ids={p['id']:p for p in base}
   self.assertTrue(all(ids[p['parent_id']]['ceiling'] for p in extra))
  self.assertFalse(additional_packets(self.field,self.ring,self.config,1))

 def test_upper_band_and_complete_footprints_in_bounds(self):
  for t in (3,6,9,12):
   for p in additional_packets(self.field,self.ring,self.config,t):
    x,y,z=p['position'];rx,ry,rz=p['scale']
    self.assertGreaterEqual(z-rz,1.05)
    self.assertLessEqual(z+rz,1.85+1e-9)
    self.assertLessEqual(max(rx,ry),clearance((x,y),self.ring)+1e-9)
    self.assertLessEqual(p['alpha'],.65)

 def test_deterministic_absolute_time_and_quantity_report(self):
  a=additional_packets(self.field,self.ring,self.config,9)
  additional_packets(self.field,self.ring,self.config,3)
  self.assertEqual(a,additional_packets(self.field,self.ring,self.config,9))
  b=packets(self.field,self.ring,self.config,9);r=report(self.config,b,a)
  self.assertEqual(r['total_packets'],len(b)+len(a))

 def test_limits_fail_closed_without_changing_v09_budget(self):
  for key,value in [('copies_per_upper_packet',6),('max_additional_packets',841),('max_additional_packets',1),('opacity_gain',float('nan'))]:
   c=deepcopy(self.config);c['upper_smoke'][key]=value
   with self.assertRaises(ValueError):controls(c)

 def test_no_extra_smoke_in_fire_only(self):
  c=deepcopy(self.config);c['visual']['mode']='flame'
  self.assertFalse(additional_packets(self.field,self.ring,c,9))

 def test_adapter_reuses_v09_mesh_material_and_records_count(self):
  base=packets(self.field,self.ring,self.config,9);scene={};created=[]
  mesh=SimpleNamespace(materials=[SimpleNamespace(name='original-v09-smoke')])
  def create(name,data):
   obj=SimpleNamespace(name=name,data=data);created.append(obj);return obj
  bpy=SimpleNamespace(data=SimpleNamespace(objects=SimpleNamespace(new=create)))
  class Objects(dict):
   def link(self,obj):self[obj.name]=obj
  collection=SimpleNamespace(objects=Objects({'A2_Billow_000':SimpleNamespace(data=mesh)}))
  def base_update(t):scene['a2_billow_smoke_json']=json.dumps({'packets':base})
  with patch('experiments.blender_upper_smoke.attach_base',return_value=base_update):
   update=attach(bpy,collection,scene,self.field,self.ring,self.config);update(9)
  self.assertEqual(len(created),840);self.assertTrue(all(obj.data is mesh for obj in created))
  result=json.loads(scene['a2_billow_smoke_json'])['upper_smoke']
  self.assertEqual(result['material'],'original-v09-smoke')
  self.assertEqual(sum(not obj.hide_render for obj in created),result['additional_upper_packets'])
  events=[json.loads(s) for p in Path(self.tmp.name).glob('*.jsonl') for s in p.read_text(encoding='utf-8').splitlines()]
  self.assertTrue(any(e.get('trace_id')=='upper-smoke-offline' and e.get('stage')=='extra_upper_packets' for e in events))

if __name__=='__main__':unittest.main()
