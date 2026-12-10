"""Temporary review output only; no network, submission or rendering."""
import json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from tools.integration import room8_v15_task_review as review
from render_engine.jobs.operation_logging import bind_context

class TaskReview(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        deployed=self.root/'deployment.json'
        deployed.write_text(json.dumps({'deployed':True,'production_endpoint_verified':True,'inputs_unchanged':True,
            'gpu_used':False,'database_modified':False,'gpu_tasks_authorized':False,'public_deployment_authorized':False,
            'rollback_performed':False,'image':'fixture-image','image_id':'fixture-image-id','source_sha256':{},'compose_files':'fixture-compose'}),encoding='utf-8')
        for attribute,value in [('DEPLOYMENT',deployed),('configuration',lambda:{'manifest':{'image':'fixture-image','source_sha256':{}}})]:
            patcher=patch.object(review,attribute,value);patcher.start();self.addCleanup(patcher.stop)
        self.source={'scene_code':'fixture','room_id':'Room8','asset_version':'fixture-version','layout_version_id':7}
        self.profile={'baseline_id':'room8-v15-18s-movie03','frame_count':432,'fps':24,'resolution':[1280,720],
            'duration_seconds':18,'camera_mode':'storyboard','preset':'story18','code_available':True,'enabled':False,'private_inputs_configured':False}
        self.options={'render_enabled':False,'profiles':{'v15':self.profile}}
        self.local={'v15_submit_enabled':False}

    def test_closed_plan_unconfirmed_draft_budget_and_log_without_gpu(self):
        events=[]
        with patch.object(review,'BASE',self.root),bind_context(trace_id='review-fixture',sink=SimpleNamespace(write=events.append)):
            result=review.prepare(self.source,self.options,self.local,self.root)
        value=json.loads((Path(result['directory'])/'task-review.json').read_text(encoding='utf-8'))
        self.assertFalse(value['submission_draft']['confirm_render'])
        self.assertFalse(value['gpu_authorized']);self.assertFalse(value['post_performed'])
        self.assertEqual(value['limits']['timeout_s'],10800)
        self.assertEqual(value['output']['frames'],432)
        self.assertTrue(any(e.get('event')=='success' and e.get('trace_id')=='review-fixture' for e in events))

    def test_changed_profile_or_open_gates_stop_preparation(self):
        for field,new in (('fps',12),('frame_count',288),('enabled',True),('code_available',False)):
            options={**self.options,'profiles':{'v15':{**self.profile,field:new}}}
            with patch.object(review,'BASE',self.root),self.assertRaises(ValueError):review.prepare(self.source,options,self.local,self.root)
        with self.assertRaises(ValueError):review.prepare(self.source,self.options,{'v15_submit_enabled':True},self.root)

    def test_unregistered_identity_is_not_accepted(self):
        for change in ({'room_id':'Room9'},{'layout_version_id':0},{'scene_code':'../private'}):
            with self.assertRaises(ValueError):review.prepare({**self.source,**change},self.options,self.local,self.root)

    def test_reader_rejects_submission_and_arbitrary_url_before_network(self):
        with patch.object(review.urllib.request,'urlopen') as network:
            for path in ('/api/render','/api/room-jobs','https://private.invalid'):
                with self.assertRaises(ValueError):review.read(path)
        network.assert_not_called()

if __name__=='__main__':unittest.main()
