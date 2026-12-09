"""Offline dual-clock, transport and independent video contract checks."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from experiments.story18_clock import interpolate,motion_time,motion_clock,smoke_packets,story_from
from experiments.blender_story18 import variants,release_legacy_motion_curves
from experiments.story18_contract import requests,verify_video
from render_engine.jobs.operation_logging import bind_context,JsonlSink

ROOT=Path(__file__).resolve().parents[2]

class Story18Tests(unittest.TestCase):
    def test_clock_inverse_and_cut(self):
        for t in [0,.5,2,4.9583333333,5,8,12,15,18]:self.assertAlmostEqual(interpolate(interpolate(t),True),t)
        self.assertEqual(interpolate(12),8);self.assertEqual(interpolate(18),12)
        r=requests();self.assertEqual(len(r),432);self.assertEqual(r[120]['seconds'],5)
        self.assertEqual(r[119]['camera'],'ignition');self.assertEqual(r[120]['camera'],'overview')
        self.assertEqual(r[-1]['effect_frame'],216);self.assertEqual(r[-1]['effect_subframe'],.5)
        with self.assertRaises(ValueError):interpolate(18.1)

    def test_context_restored_on_failure(self):
        with self.assertRaises(RuntimeError):
            with motion_clock(15):
                self.assertEqual(motion_time(10),15);raise RuntimeError()
        self.assertEqual(motion_time(10),10)

    def test_only_source_onset_retimed_not_packet_rise(self):
        from experiments.smoke_billows import packets
        cfg=json.loads((ROOT/'configs/experiments/room8_continuous_a_v09_edge_smoke.json').read_text(encoding='utf-8'))
        ring=[[-5,-5],[5,-5],[5,5],[-5,5]]
        emitter={'id':0,'xy':[0,0],'anchor':[0,0],'phase':.2,'arrival_s':4}
        before=deepcopy(emitter)
        with tempfile.TemporaryDirectory() as tmp,bind_context(trace_id='story18-smoke-offline',sink=JsonlSink(Path(tmp)/'logs')):
            for t in (5.5,9,13,17.9):
                p=interpolate(t)
                with motion_clock(t):actual=smoke_packets(packets,None,ring,cfg,p,[emitter])
                # Compare against original advection at a legal translated time:
                # source starts at video5, so first packet at5.5 has age .5.
                if t==5.5:
                    expected=packets(None,ring,cfg,.5,[dict(emitter,arrival_s=0)])
                    self.assertEqual(len(actual),len(expected))
                    for a,b in zip(actual,expected):self.assertEqual(a['position'],b['position']);self.assertAlmostEqual(a['age_s'],b['age_s'])
                for a in actual:self.assertAlmostEqual(a['age_s'],t-a['emitted_at_s'])
        self.assertEqual(emitter,before)

    def test_derived_motion_functions_real_time_and_same_at_identity(self):
        from experiments.conflagration import body_height
        cfg=json.loads((ROOT/'configs/experiments/room8_continuous_a_v09_edge_smoke.json').read_text(encoding='utf-8'))
        height,evaluate,composition=variants()
        self.assertEqual(height(cfg,[1,2],6,0),body_height(cfg,[1,2],6,0))
        with motion_clock(10):self.assertNotEqual(height(cfg,[1,2],6,0),body_height(cfg,[1,2],6,0))
        self.assertIsNot(evaluate.__wrapped__.__globals__,__import__('experiments.r3_front_fire',fromlist=['evaluate']).__dict__)

    def test_closed_config_and_story_no_mutation(self):
        c=json.loads((ROOT/'configs/experiments/room8_story18_v15.json').read_text(encoding='utf-8'))
        parent={'output':{},'timeline':{}};before=deepcopy(parent);story=story_from(parent,c)
        self.assertEqual(story['timeline']['fire_start_s'],2);self.assertEqual(story['timeline']['spread_complete_by_s'],12)
        self.assertEqual(parent,before)
        with self.assertRaises(ValueError):story_from(parent,dict(c,render_authorized=True))

    def test_video_gate(self):
        s={'codec_name':'h264','width':1280,'height':720,'pix_fmt':'yuv420p','avg_frame_rate':'24/1','nb_read_frames':'432','duration':'18'}
        self.assertEqual(verify_video({'streams':[s]})['frames'],432)
        for k,v in [('duration','12'),('nb_read_frames','288'),('width',960)]:
            with self.assertRaises(ValueError):verify_video({'streams':[dict(s,**{k:v})]})

    def test_remove_only_legacy_motion_curves_in_isolated_scene(self):
        class Socket:
            def __init__(self,path):self.path=path
            def path_from_id(self,property):return self.path
        class Tree:
            def __init__(self,path):
                self.nodes={'EffectFlow':SimpleNamespace(inputs={1:Socket('flow')}),
                    'EffectNoise':SimpleNamespace(inputs={'W':Socket('noise')})}
                self.animation_data=SimpleNamespace(action=SimpleNamespace(fcurves=[SimpleNamespace(data_path=path)]))
            def animation_data_clear(self):self.animation_data=None
        valid=SimpleNamespace(name='A2_R3_tongue',use_nodes=True,node_tree=Tree('flow'))
        self.assertEqual(release_legacy_motion_curves([valid]),['A2_R3_tongue'])
        invalid=SimpleNamespace(name='A2_R3_tongue',use_nodes=True,node_tree=Tree('density'))
        with self.assertRaises(ValueError):release_legacy_motion_curves([invalid])
        self.assertIsNotNone(invalid.node_tree.animation_data)

    def test_progress_continuous_monotonic_and_motion_not_slowed(self):
        for seam in (2,5,12):
            self.assertLess(abs(interpolate(seam-1e-7)-interpolate(seam+1e-7)),3e-7)
        t=[i/24 for i in range(433)];p=[interpolate(x) for x in t]
        self.assertTrue(all(a<b for a,b in zip(p,p[1:])))
        with motion_clock(15):
            self.assertEqual(motion_time(interpolate(15)),15)
            self.assertNotEqual(motion_time(interpolate(15)),interpolate(15))

    def test_construct_captures_local_composition_and_restores_bindings(self):
        from experiments import blender_story18 as adapter,visual_composition,conflagration,blender_smoke_billows
        from experiments.shortfilm_contract import sha
        path=ROOT/'configs/experiments/room8_story18_v15.json'
        snapshot={'guards':{str(path.resolve()):sha(path)},'config':{}}
        captured=[];evaluations=[];scene={};handlers=[]
        original_composition=visual_composition.composition
        original_height=conflagration.body_height;original_packets=blender_smoke_billows.packets
        def derived(*args):pass
        def fake_construct(*args):
            # Match the real frozen constructor's LOCAL import and closure.
            from experiments.visual_composition import composition
            captured.append(composition)
            def original(progress):
                evaluations.append((progress,motion_time(progress),composition,conflagration.body_height))
                scene['a2_billow_smoke_json']=json.dumps({'seconds':progress,'packets':[]})
            def frame_change(current,*args):original(0)
            frame_change.__module__='experiments.blender_visual';handlers.append(frame_change)
            return scene,original
        fake_bpy=SimpleNamespace(data=SimpleNamespace(materials=[]),app=SimpleNamespace(handlers=SimpleNamespace(frame_change_pre=handlers)))
        with tempfile.TemporaryDirectory() as tmp,bind_context(trace_id='story18-construction-regression',sink=JsonlSink(Path(tmp)/'logs')):
            with patch.dict('sys.modules',{'bpy':fake_bpy}),patch.object(adapter,'guided_construct',side_effect=fake_construct),patch.object(adapter,'variants',return_value=(derived,derived,derived)),patch.object(adapter,'update_motion_materials',return_value=['offline-material']):
                result,apply=adapter.construct(snapshot,None,None,None,None,path)
                for t in (9,18,0,5):apply(t)
                self.assertEqual(captured,[derived])
                self.assertTrue(all(e[2] is derived and e[3] is derived for e in evaluations))
                self.assertEqual([v[:2] for v in evaluations],[(0,0),(interpolate(9),9),(12,18),(0,0),(4,5)])
                self.assertEqual(len(handlers),1)
            self.assertIs(visual_composition.composition,original_composition)
            self.assertIs(conflagration.body_height,original_height)
            self.assertIs(blender_smoke_billows.packets,original_packets)

    def test_construction_exception_restores_original_composition(self):
        from experiments import blender_story18 as adapter,visual_composition
        from experiments.shortfilm_contract import sha
        path=ROOT/'configs/experiments/room8_story18_v15.json'
        snapshot={'guards':{str(path.resolve()):sha(path)}};before=visual_composition.composition
        def fail(*args):raise RuntimeError('offline construction failure')
        with tempfile.TemporaryDirectory() as tmp,bind_context(trace_id='story18-failure-regression',sink=JsonlSink(Path(tmp)/'logs')):
            with patch.object(adapter,'guided_construct',side_effect=fail):
                with self.assertRaisesRegex(RuntimeError,'offline construction failure'):adapter.construct(snapshot,None,None,None,None,path)
            self.assertIs(visual_composition.composition,before)
            events=[json.loads(line) for p in (Path(tmp)/'logs').glob('*.jsonl') for line in p.read_text(encoding='utf-8').splitlines()]
            self.assertTrue(any(e.get('event')=='failure' and e.get('trace_id')=='story18-failure-regression' for e in events))
