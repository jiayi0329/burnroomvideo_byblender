"""Read-only key SHA validation and blocked task drafts, no real SSH/API."""
import ast,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from tools.integration import room8_v15_pending_review as review

class PendingReview(unittest.TestCase):
    def setUp(self):
        self.payload={'scene_code':'fixture','room_id':'Room8','asset_version':'fixture-v','layout_version_id':7,
            'style_preset':'v15','preset':'story18','camera_mode':'storyboard','baseline_id':'room8-v15-18s-movie03','confirm_render':True}
        self.record={'schema_version':1,'scope':'room8_pending_submission_readonly','key_sha256':'a'*64,
            'payload':self.payload,'changes_storage':False,'creates_or_retries_task':False}

    def test_fingerprint_matches_backend_optional_null_contract(self):
        result=review.validate_record(self.record)
        from render_engine.jobs.room_animation_job import fingerprint
        self.assertEqual(result['request_fingerprint'],fingerprint({**self.payload,'approval_job_id':None}))
        self.assertNotIn('key',result)

    def test_raw_key_unsupported_payload_and_invalid_sha_rejected(self):
        for changes in ({'key':'raw-private-key'},{'raw_key':'raw-private-key'},{'key_sha256':'../index'},
            {'changes_storage':True},{'payload':{**self.payload,'fps':24}},
            {'payload':{**self.payload,'layout_version_id':True}}):
            with self.assertRaises(ValueError):review.validate_record({**self.record,**changes})

    def test_missing_invalid_or_blocked_browser_record_never_becomes_an_auditable_key(self):
        for state in ('missing','invalid_format','storage_unavailable'):
            with self.assertRaisesRegex(ValueError,'no verified old key'):
                review.validate_record({**self.record,'record_state':state})
        self.assertEqual(review.validate_record({**self.record,'record_state':'valid','browser_origin':'http://127.0.0.1:5173'})['key_sha256'],'a'*64)

    def test_default_draft_is_blocked_and_never_ssh_or_confirmed(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(review,'ROOT',Path(tmp)),patch.object(review,'BASE',Path(tmp)/'output'),\
             patch.object(review,'configuration',return_value={'runtime':{'image':'fixture'},'compose_sha256':{}}),\
             patch.object(review,'service',return_value={k:self.payload[k] for k in ('scene_code','room_id','asset_version','layout_version_id')}),\
             patch.object(review.subprocess,'run') as ssh:
            result=review.main([])
            self.assertFalse(result['old_key_record_available']);self.assertFalse(result['key_audit_complete'])
            self.assertFalse(result['task_draft']['confirm_render']);self.assertFalse(result['gpu_authorized'])
            ssh.assert_not_called()
            with self.assertRaises(SystemExit):review.main(['--inspect-key'])
            events=[json.loads(line) for p in (Path(tmp)/'data/logs/v15-pending-review').glob('*.jsonl') for line in p.read_text(encoding='utf-8').splitlines()]
            self.assertTrue(any(e.get('operation')=='room.v15.pending_review' and e.get('event')=='success' for e in events))

    def test_payload_is_readonly_and_never_imports_launcher_or_modifies_indexes(self):
        compile(review.HOST,'key-index-probe','exec')
        nested=[n.value.value for n in ast.walk(ast.parse(review.HOST)) if isinstance(n,ast.Assign)
                and any(isinstance(t,ast.Name) and t.id=='source' for t in n.targets) and isinstance(n.value,ast.Constant)]
        self.assertEqual(len(nested),1)
        compile(nested[0],'container-key-probe','exec')
        for text in ('write_text','write_bytes','unlink','chmod','Popen','POST','jobs.submit','index.open'):
            self.assertNotIn(text,review.HOST)
        self.assertIn("'/usr/bin/python3'",review.HOST)
        self.assertIn("'binding':'missing'",review.HOST)
