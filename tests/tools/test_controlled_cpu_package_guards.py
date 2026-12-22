import hashlib
from pathlib import Path
import tempfile
import unittest
from tools.integration.controlled_v15_cpu_driver import bind_package_guards
from render_engine.jobs.room_animation_job import fingerprint


class PackageGuardTests(unittest.TestCase):
    def test_actual_package_guard_is_added_before_resigning(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();p=root/'story.json';p.write_bytes(b'{}')
            expected=hashlib.sha256(p.read_bytes()).hexdigest()
            snapshot={'guards':{},'scope':'cpu'};snapshot['signature']=fingerprint(snapshot)
            before=snapshot['signature']
            bind_package_guards(snapshot,{'files':{'story.json':expected}},root)
            self.assertEqual(snapshot['guards'][str(p)],expected)
            self.assertNotEqual(snapshot['signature'],before)
            body={k:v for k,v in snapshot.items() if k!='signature'}
            self.assertEqual(fingerprint(body),snapshot['signature'])

    def test_changed_file_and_conflicting_guard_are_not_relaxed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();p=root/'story.json';p.write_bytes(b'{}')
            expected=hashlib.sha256(p.read_bytes()).hexdigest()
            with self.assertRaisesRegex(ValueError,'input differs'):
                bind_package_guards({'guards':{},'signature':'old'},{'files':{'story.json':'0'*64}},root)
            with self.assertRaisesRegex(ValueError,'Conflicting'):
                bind_package_guards({'guards':{str(p):'0'*64},'signature':'old'},{'files':{'story.json':expected}},root)
