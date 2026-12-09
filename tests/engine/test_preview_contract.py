"""Offline short preview contract tests; no renderer or video encoding."""
import json
from pathlib import Path
import struct
import tempfile
import unittest
from experiments.preview_contract import requests,verify_frames,verify_video
from experiments.shortfilm_contract import sha
from render_engine.jobs.operation_logging import bind_context,JsonlSink

class PreviewTests(unittest.TestCase):
    def test_global_clock_not_retimed_or_frozen(self):
        r=requests();self.assertEqual(len(r),48)
        self.assertEqual(r[0]['seconds'],4);self.assertEqual(r[-1]['seconds'],95/12)
        self.assertEqual(r[18]['seconds'],5.5);self.assertEqual(r[36]['seconds'],7)
        self.assertEqual(len({q['effect_frame'] for q in r}),48)
        self.assertTrue(all(q['camera']=='overview' for q in r))

    def test_video_contract_rejects_duration_resolution_or_duplicate_count(self):
        s={'codec_name':'h264','width':960,'height':540,'pix_fmt':'yuv420p','avg_frame_rate':'12/1','nb_read_frames':'48','duration':'4'}
        self.assertEqual(verify_video({'streams':[s]})['global_start_s'],4)
        for k,v in [('duration','12'),('nb_read_frames','47'),('width',1280),('avg_frame_rate','24/1')]:
            with self.assertRaises(ValueError):verify_video({'streams':[dict(s,**{k:v})]})

    def test_sequence_hashes_clock_and_late_freeze(self):
        with tempfile.TemporaryDirectory() as tmp,bind_context(trace_id='preview-offline',sink=JsonlSink(Path(tmp)/'operations')):
            out=Path(tmp);(out/'frames').mkdir();records=[]
            c={'type':'ORTHO','position':[1,2,3],'target':[0,0,0],'lens':18,'ortho_scale':13,
               'sensor_width':36,'clip_start':.03,'clip_end':1000,'sensor_fit':'AUTO','dof':False}
            for q in requests():
                relative=f"frames/frame_{q['output_frame']:06d}.png";p=out/relative
                p.write_bytes(b'\x89PNG\r\n\x1a\n'+b'\0'*4+b'IHDR'+struct.pack('>II',960,540)+relative.encode())
                records.append({'request':q,'file':relative,'sha256':sha(p),
                    'effective_camera':dict(c,object='Story_overview'),'guided':{'smoke_uses_original_field':True,'completion_fire_s':8}})
            verify_frames(out,records,requests(),{'overview':c})
            records[-1]['request']=records[-2]['request']
            with self.assertRaises(ValueError):verify_frames(out,records,requests(),{'overview':c})
