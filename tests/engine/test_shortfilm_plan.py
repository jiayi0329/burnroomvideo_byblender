"""Storyboard clocks, sustained state, and mock camera adapter. No GPU."""
from copy import deepcopy
from fractions import Fraction
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock,patch
from experiments.shortfilm_plan import validate,frame_request,camera_at,state_report,preview_html,main
from experiments.blender_shortfilm import attach
from render_engine.jobs.operation_logging import bind_context,JsonlSink

ROOT=Path(__file__).resolve().parents[2]

class ShortfilmTests(unittest.TestCase):
 def setUp(self):
  self.plan=json.loads((ROOT/'configs/experiments/room8_shortfilm_v01.json').read_text(encoding='utf-8'))
  self.effect=json.loads((ROOT/self.plan['effect_config']).read_text(encoding='utf-8'))
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  ctx=bind_context(trace_id='storyboard-offline',sink=JsonlSink(Path(self.tmp.name)))
  ctx.__enter__();self.addCleanup(ctx.__exit__,None,None,None)

 def test_frozen_effect_and_authorizations_fail_closed(self):
  validate(self.plan,self.effect)
  c=deepcopy(self.effect);c['conflagration']['body_density']*=2
  with self.assertRaises(ValueError):validate(self.plan,c)
  p=deepcopy(self.plan);p['authorization']['full_video']=True
  with self.assertRaises(ValueError):validate(p,self.effect)

 def test_frame_count_unique_subframe_times_no_duplicated_frame_sampling(self):
  frames=[frame_request(self.plan,i) for i in range(1,289)]
  self.assertEqual(len({v['seconds_fraction'] for v in frames}),288)
  self.assertEqual(len({(v['effect_frame'],v['effect_subframe']) for v in frames}),288)
  self.assertEqual(frames[0]['seconds'],0)
  self.assertEqual(frames[-1]['seconds'],287/24)
  for i in (0,289):
   with self.assertRaises(ValueError):frame_request(self.plan,i)

 def test_precise_four_second_cut_and_twelve_second_diagnostic(self):
  self.assertEqual(frame_request(self.plan,95)['seconds_fraction'],str(Fraction(47,12)))
  self.assertEqual(frame_request(self.plan,96)['seconds'],95/24)
  self.assertEqual(frame_request(self.plan,96)['camera'],'ignition')
  self.assertEqual(frame_request(self.plan,97)['camera'],'overview')
  self.assertEqual(frame_request(self.plan,97)['seconds'],4)
  self.assertEqual(camera_at(self.plan,12),'overview')
  self.assertEqual(camera_at(self.plan,9),'overview')

 def test_underlying_fcurve_clock_matches_selected_still_at_nine(self):
  request=frame_request(self.plan,217)
  self.assertEqual(request['seconds'],9)
  self.assertEqual(request['effect_frame'],109)
  self.assertEqual(request['effect_subframe'],0)
  self.assertEqual(frame_request(self.plan,96)['effect_subframe'],.5)

 def test_shot_data_cannot_disagree_with_execution_clock(self):
  p=deepcopy(self.plan);p['shots'][1]['start_s']=3
  with self.assertRaises(ValueError):validate(p,self.effect)

 def test_sustained_fire_and_smoke_change_through_twelve(self):
  snapshot={'config':self.effect,'polygon':[[-1,-1],[1,-1],[1,1],[-1,1]],'seed_xy':[0,0]}
  report=state_report(self.plan,snapshot)
  self.assertFalse(report['mantaflow_cache_required']);self.assertEqual(report['cache_manifest'],[])
  self.assertTrue(report['support_monotone_all_288_samples'])
  late=[v for v in report['samples'] if v['seconds']>=9]
  self.assertTrue(all(v['body']['support_fraction']==1 for v in late))
  self.assertEqual(len({v['body_geometry_sha256'] for v in late}),len(late))
  self.assertEqual(len({v['smoke_packet_state_sha256'] for v in late}),len(late))
  self.assertEqual(report['old_R3_fire_curve'][-1],[8,0])
  events=[json.loads(s) for p in Path(self.tmp.name).glob('*.jsonl') for s in p.read_text(encoding='utf-8').splitlines()]
  self.assertTrue(any(e.get('trace_id')=='storyboard-offline' and e.get('stage')=='sustained_absolute_timeline' for e in events))

 def test_adapter_only_changes_cameras_and_resolution_retains_effect_clock(self):
  scene=SimpleNamespace(render=SimpleNamespace(fps=12,resolution_x=960,resolution_y=540,resolution_percentage=100),frame_set=MagicMock(),camera=None)
  cameras={'ignition':{'type':'PERSP','position':[0,-5,2],'target':[0,0,0],'ortho_scale':10,'lens':32,'sensor_width':36,'sensor_fit':'HORIZONTAL','clip_start':.03,'clip_end':1000},
   'overview':{'type':'ORTHO','position':[3,-7,4],'target':[0,0,0],'ortho_scale':13.75,'lens':18,'sensor_width':36,'sensor_fit':'AUTO','clip_start':.03,'clip_end':1000}}
  made={}
  def create(scene,name,*args):
   result=SimpleNamespace(name=name,data=SimpleNamespace(dof=SimpleNamespace(use_dof=True)));made[name]=result;return result
  effect=MagicMock()
  with patch.dict(sys.modules,{'render_engine.blender.F8_room_animation':SimpleNamespace(independent_camera=create)}):
   apply,frame=attach(scene,effect,self.plan,cameras)
  frame(96);scene.frame_set.assert_called_with(48,subframe=.5)
  self.assertIs(scene.camera,made['Story_ignition'])
  frame(97);self.assertIs(scene.camera,made['Story_overview']);effect.assert_called_with(4)
  frame(217);scene.frame_set.assert_called_with(109,subframe=0.)
  self.assertEqual(scene.render.fps,12)
  self.assertEqual((scene.render.resolution_x,scene.render.resolution_y),(1280,720))

 def test_no_render_cli_exists(self):
  with self.assertRaises(SystemExit):main(['--render-full'])

if __name__=='__main__':unittest.main()
