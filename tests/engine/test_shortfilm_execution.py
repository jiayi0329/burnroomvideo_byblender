"""Offline movie safety, encoding contracts and correlated logs; no GPU/SSH."""
from copy import deepcopy
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch,MagicMock

from experiments.shortfilm_contract import LIMITS,validate,verify_camera,verify_frames,verify_video,sha
from experiments.shortfilm_plan import frame_request
from experiments.run_shortfilm import resource_violation,supervise,tool
from render_engine.jobs.operation_logging import bind_context,JsonlSink

ROOT=Path(__file__).resolve().parents[2]


class MovieTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        context=bind_context(trace_id='movie-offline',sink=JsonlSink(self.root/'operations'))
        context.__enter__();self.addCleanup(context.__exit__,None,None,None)
        frozen=json.loads((ROOT/'configs/experiments/room8_shortfilm_v01.json').read_text(encoding='utf-8'))
        story=deepcopy(frozen);story['authorization']={'gpu_preview':False,'full_video':True}
        (self.root/'approved-first3.json').write_text(json.dumps({'fps':12,'key_times_s':[3,6],'render_authorized':True}),encoding='utf-8')
        self.control={'scope':'room8_shortfilm_12s_288frames','approved':True,'limits':deepcopy(LIMITS),
            'story':story,'frozen_story':frozen,'cameras':{'ignition':{},'overview':{}},
            'files':{'approved-first3.json':sha(self.root/'approved-first3.json')}}
        self.camera={'type':'ORTHO','position':[1.,2.,3.],'target':[0.,0.,0.],'lens':18.,
            'ortho_scale':13.7,'sensor_width':36.,'clip_start':.03,'clip_end':1000.,'sensor_fit':'AUTO','dof':False}

    def test_authorized_clock_cut_and_unique_subframes(self):
        schedule=validate(self.control,self.root)
        self.assertEqual(len(schedule),288)
        self.assertEqual(schedule[95]['camera'],'ignition')
        self.assertEqual(schedule[96]['camera'],'overview')
        self.assertEqual(schedule[96]['seconds'],4.)
        self.assertEqual(schedule[-1]['seconds'],287/24)
        self.assertEqual(len({(r['effect_frame'],r['effect_subframe']) for r in schedule}),288)

    def test_unapproved_or_expanded_scope_rejected(self):
        for key,value in [('approved',False),('scope','other')]:
            c=deepcopy(self.control);c[key]=value
            with self.assertRaises(ValueError):validate(c,self.root)
        for edit in ('limits','fps','camera','timeline'):
            c=deepcopy(self.control)
            if edit=='limits':c['limits']['threads']=8
            elif edit=='fps':c['story']['output']['fps']=30
            elif edit=='camera':c['story']['shots'][0]['camera']='overview'
            else:c['story']['timeline']['fire_start_s']=0
            with self.assertRaises(ValueError):validate(c,self.root)

    def test_input_drift_and_traversal_rejected(self):
        (self.root/'approved-first3.json').write_text('{}',encoding='utf-8')
        with self.assertRaises(ValueError):validate(self.control,self.root)
        c=deepcopy(self.control);c['files']={'../private':'ignored'}
        with self.assertRaises(ValueError):validate(c,self.root)

    def test_camera_identity_geometry_and_optics_checked(self):
        actual=dict(self.camera,object='Story_overview')
        verify_camera(actual,self.camera,'overview')
        for key,value in [('object','old'),('target',[0,0,.2]),('position',[float('nan'),2,3]),('dof',True),('sensor_fit','VERTICAL')]:
            with self.assertRaises(ValueError):verify_camera(dict(actual,**{key:value}),self.camera,'overview')

    def sequence(self):
        (self.root/'frames').mkdir()
        records=[];schedule=[frame_request(self.control['story'],i) for i in range(1,289)]
        for request in schedule:
            name=f"frames/frame_{request['output_frame']:06d}.png"
            # Deliberately just a header fixture; not a rendered/decodable image.
            p=self.root/name;p.write_bytes(b'\x89PNG\r\n\x1a\n'+b'\0'*4+b'IHDR'+struct.pack('>II',1280,720)+name.encode())
            records.append({'request':request,'file':name,'sha256':sha(p),
                'effective_camera':dict(self.camera,object='Story_'+request['camera'])})
        return records,schedule,{'ignition':self.camera,'overview':self.camera}

    def test_sequence_complete_then_missing_corrupt_or_clock_rejected(self):
        records,schedule,cameras=self.sequence()
        verify_frames(self.root,records,schedule,cameras)
        records[96]['request']=records[95]['request']
        with self.assertRaises(ValueError):verify_frames(self.root,records,schedule,cameras)
        records[96]['request']=schedule[96]
        p=self.root/records[-1]['file'];p.write_bytes(b'bad')
        with self.assertRaises(ValueError):verify_frames(self.root,records,schedule,cameras)
        p.unlink()
        with self.assertRaises(ValueError):verify_frames(self.root,records,schedule,cameras)

    def test_late_freeze_rejected_even_with_matching_hashes(self):
        records,schedule,cameras=self.sequence()
        a=self.root/records[-2]['file'];b=self.root/records[-1]['file'];b.write_bytes(a.read_bytes())
        records[-1]['sha256']=sha(b)
        with self.assertRaisesRegex(ValueError,'duplicate'):verify_frames(self.root,records,schedule,cameras)

    def test_video_requires_exact_spec_and_288_decoded_frames(self):
        s={'codec_name':'h264','width':1280,'height':720,'pix_fmt':'yuv420p',
           'avg_frame_rate':'24/1','nb_read_frames':'288','duration':'12.000000'}
        self.assertEqual(verify_video({'streams':[s]})['frames'],288)
        for key,value in [('nb_read_frames','287'),('duration','12.04'),('width',960),('codec_name','hevc')]:
            with self.assertRaises(ValueError):verify_video({'streams':[dict(s,**{key:value})]})

    def test_resource_stops_and_unknown_gpu_fail_closed(self):
        good={'rss_bytes':10,'output_bytes':10,'free_bytes':1024**3,
              'gpu':{'available':True,'gpus':[{'memory_used_mb':800,'temperature_c':40}]}}
        self.assertIsNone(resource_violation(good,10))
        for key,value in [('rss_bytes',9*1024**3),('output_bytes',6*1024**3),('free_bytes',0),('gpu',{'available':False})]:
            self.assertIsNotNone(resource_violation(dict(good,**{key:value}),10))
        self.assertIsNotNone(resource_violation(good,10800))
        for key,value in [('temperature_c',90),('memory_used_mb',4097)]:
            bad=deepcopy(good);bad['gpu']['gpus'][0][key]=value
            self.assertIsNotNone(resource_violation(bad,10))

    def test_monitor_failure_terminates_only_own_process(self):
        process=MagicMock();process.pid=123;process.poll.return_value=None
        with patch('experiments.run_shortfilm.process_usage',return_value={'rss_bytes':9*1024**3,'cpu_seconds':1}),\
             patch('experiments.run_shortfilm.gpu_sample',return_value={'available':False}),\
             patch('experiments.run_shortfilm.terminate') as stop:
            with self.assertRaises(RuntimeError):supervise(process,self.root,0)
            stop.assert_called_once_with(process)

    def test_encoding_hard_timeout_and_no_overwrite_log(self):
        with patch('experiments.run_shortfilm.time.monotonic',return_value=10801),patch('experiments.run_shortfilm.subprocess.run') as run:
            with self.assertRaises(RuntimeError):tool(['ffmpeg'],self.root/'encode.log',0)
            run.assert_not_called()

    def test_validation_success_failure_logs_correlate(self):
        validate(self.control,self.root)
        self.control['approved']=False
        with self.assertRaises(ValueError):validate(self.control,self.root)
        events=[json.loads(line) for p in (self.root/'operations').glob('*.jsonl') for line in p.read_text(encoding='utf-8').splitlines()]
        self.assertTrue(any(e.get('event')=='success' and e.get('trace_id')=='movie-offline' for e in events))
        self.assertTrue(any(e.get('event')=='failure' and e.get('trace_id')=='movie-offline' for e in events))


if __name__=='__main__':unittest.main()
