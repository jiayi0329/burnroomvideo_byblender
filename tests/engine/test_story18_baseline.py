"""Baseline packaging/archival regressions. No SSH, Blender or database."""
import hashlib,json,inspect,io,tempfile,unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from experiments import story18_package as package,story18_prepare as planner
from experiments.shortfilm_contract import sha,read
from render_engine.jobs.operation_logging import bind_context,JsonlSink
from render_engine.jobs.room_animation_job import fingerprint
from tools.integration import room8_v15_archive as archive

ROOT=Path(__file__).resolve().parents[2]

class BaselineTests(unittest.TestCase):
    def test_frozen_sources_and_promoted_worker_provenance(self):
        with tempfile.TemporaryDirectory() as tmp,bind_context(trace_id='v15-freeze-test',sink=JsonlSink(Path(tmp)/'logs')):
            m=package.verify_sources(ROOT)
            self.assertEqual(m['video']['sha256'],archive.VIDEO_SHA)
            name='experiments/blender_story18_worker.py'
            # Compare the exact bytes actually staged by the package builder;
            # Windows checkout EOLs are not the deployed worker byte stream.
            deployed=package.source_bytes(ROOT/name,m['source_files'][name])
            self.assertEqual(hashlib.sha256(deployed).hexdigest(),m['executed_entry_sources'][name])
            self.assertNotEqual(sha(ROOT/'experiments/story18_runner.py'),m['executed_entry_sources']['experiments/story18_runner.py'])

    def test_checkout_eol_restores_only_exact_frozen_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'source.py';frozen=b'a=1\n';p.write_bytes(b'a=1\r\n')
            e={'sha256':hashlib.sha256(frozen).hexdigest(),'checkout_eol':'lf'}
            self.assertEqual(package.source_bytes(p,e),frozen);self.assertEqual(p.read_bytes(),b'a=1\r\n')
            p.write_bytes(b'a=2\r\n')
            with self.assertRaises(ValueError):package.source_bytes(p,e)
            sql=Path(tmp)/'migration.sql';sql.write_bytes(b'a=1\r\n')
            with self.assertRaises(ValueError):package.source_bytes(sql,e)

    def test_private_input_missing_or_corrupt_rejected_before_writes(self):
        with tempfile.TemporaryDirectory() as tmp,bind_context(trace_id='v15-input-test',sink=JsonlSink(Path(tmp)/'logs')):
            out=Path(tmp)/'out';inputs=Path(tmp)/'inputs';inputs.mkdir()
            with self.assertRaises(FileNotFoundError):package.prepare(ROOT,inputs,out,'/app/data/scene/asset','/app/data/scene/points.json')
            self.assertFalse(out.exists())
            m=read(ROOT/package.MANIFEST)
            for name in m['private_inputs']:
                p=inputs/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('{}',encoding='utf-8')
            with self.assertRaises(ValueError):package.prepare(ROOT,inputs,out,'/app/data/scene/asset','/app/data/scene/points.json')
            self.assertFalse(out.exists())

    def test_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ('../bad','/absolute','C:/absolute','a\\b'):
                with self.assertRaises(ValueError):package.confined(tmp,name)

    def test_prepare_preserves_guards_and_signs_before_launch(self):
        with tempfile.TemporaryDirectory() as tmp,bind_context(trace_id='v15-sign-test',sink=JsonlSink(Path(tmp)/'logs')):
            root=Path(tmp);run=root/'run';run.mkdir();(root/'configs/experiments').mkdir(parents=True)
            source=root/'frozen.json';source.write_text('{}',encoding='utf-8');h=sha(source)
            (root/package.MANIFEST).write_text(json.dumps({'prepare_guards':{'frozen.json':h}}),encoding='utf-8')
            snapshot={'guards':{str(source):h},'test_marker':'new snapshot only'};snapshot['signature']=fingerprint(snapshot)
            with patch.object(planner,'ROOT',root),patch.object(planner,'prepare_base',return_value=(run,snapshot)):
                _,actual=planner.prepare()
            signature=actual['signature'];unsigned=dict(actual);unsigned.pop('signature')
            self.assertEqual(fingerprint(unsigned),signature);self.assertEqual(actual['guards'][str(source)],h)
            self.assertEqual(read(run/'snapshot.json'),actual)

    def fixture_evidence(self,root):
        root.mkdir();raw=b'unit-test-binary-fixture';h=hashlib.sha256(raw).hexdigest();(root/'fixture.bin').write_bytes(raw)
        r={'rendered':True,'exit_code':0,'scope':'room8_v15_18s_432frames',
            'video':{'sha256':h,'full_decode_passed':True,'inputs_unchanged':True},'artifacts':{'fixture.bin':h}}
        (root/'execution-receipt.json').write_text(json.dumps(r),encoding='utf-8')
        return h

    def test_archive_copies_and_keeps_original_receipt_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp,bind_context(trace_id='v15-archive-test',sink=JsonlSink(Path(tmp)/'logs')):
            root=Path(tmp);src=root/'evidence';h=self.fixture_evidence(src);original=sha(src/'execution-receipt.json')
            with patch.object(archive,'VIDEO_SHA',h):result=archive.archive_local(src,root/'archives')
            target=Path(result['archive']);self.assertEqual(sha(target/'evidence/execution-receipt.json'),original)
            self.assertEqual(sha(src/'execution-receipt.json'),original)
            self.assertFalse(read(target/'user-acceptance.json')['full_frame_sequence_present'])
            (src/'fixture.bin').write_bytes(b'tampered')
            with patch.object(archive,'VIDEO_SHA',h),self.assertRaises(ValueError):archive.archive_local(src,root/'archives')
            events=[json.loads(line) for p in (root/'logs').glob('*.jsonl') for line in p.read_text(encoding='utf-8').splitlines()]
            self.assertTrue(any(e.get('event')=='failure' and e.get('trace_id')=='v15-archive-test' for e in events))

    def test_remote_script_is_self_contained_and_rejects_other_directories(self):
        namespace={};exec(compile(inspect.getsource(archive.remote_archive),'remote-archive','exec'),namespace)
        with self.assertRaises(ValueError):namespace['remote_archive']({'source':'/home/other/project'})
        compile(archive.REMOTE_HOST,'remote-host','exec')
        self.assertNotIn('docker-compose',archive.REMOTE_HOST)

    def test_remote_mount_mismatch_stops_before_exec(self):
        calls=[]
        def fake(command,**kwargs):
            calls.append(command)
            response='abc' if command[1]=='ps' else json.dumps([{'Image':'sha256:c009543fba4c67b0cd8e8d8594056fcbf24733c765197bb9c490c244254ed5ae','Mounts':[]}])
            return type('Reply',(),{'stdout':response})()
        with patch('sys.stdin',io.StringIO('{}')),patch('subprocess.run',side_effect=fake),self.assertRaisesRegex(RuntimeError,'Persistent mount'):
            exec(compile(archive.REMOTE_HOST,'remote-host','exec'),{})
        self.assertEqual(len(calls),2);self.assertTrue(all(c[1] in ('ps','inspect') for c in calls))

    def test_mount_inspection_is_readonly_and_records_trace(self):
        calls=[]
        def fake(command,**kwargs):
            calls.append(command)
            response='abc' if command[1]=='ps' else json.dumps([{'Image':'test-image','Mounts':[{'Type':'bind','Source':'/actual/data','Destination':'/app/data','RW':True}]}])
            return type('Reply',(),{'stdout':response})()
        result=io.StringIO()
        with patch('subprocess.run',side_effect=fake),redirect_stdout(result):exec(compile(archive.INSPECT_HOST,'inspect-host','exec'),{})
        report=json.loads(result.getvalue());self.assertTrue(report['readonly']);self.assertFalse(report['remote_files_written'])
        self.assertEqual([c[1] for c in calls],['ps','inspect'])
        with tempfile.TemporaryDirectory() as tmp,bind_context(trace_id='v15-inspection-test',sink=JsonlSink(Path(tmp)/'logs')):
            reply=type('Reply',(),{'stdout':json.dumps(report)})()
            with patch('subprocess.run',return_value=reply):observed=archive.inspect_runtime(Path(tmp)/'requests')
            self.assertEqual(read(observed['inspection'])['trace_id'],'v15-inspection-test')

    def test_only_observed_app_data_mount_can_start_archive(self):
        for source,allowed in [('/data/zhaojy/burnroom-data',False),('/data/zhaojy/burnroom-data/app-data',True)]:
            calls=[]
            def fake(command,**kwargs):
                calls.append(command)
                if command[1]=='ps':value='abc'
                elif command[1]=='inspect':value=json.dumps([{'Image':'sha256:c009543fba4c67b0cd8e8d8594056fcbf24733c765197bb9c490c244254ed5ae',
                    'Mounts':[{'Type':'bind','Source':source,'Destination':'/app/data','RW':True}]}])
                else:value=json.dumps({'archive_directory':'/app/data/archives/room8-v15-18s/offline-fixture'})
                return type('Reply',(),{'stdout':value,'stderr':'','returncode':0})()
            result=io.StringIO()
            with patch('sys.stdin',io.StringIO(json.dumps({'container_script':'# offline fixture'}))),patch('subprocess.run',side_effect=fake),redirect_stdout(result):
                if allowed:exec(compile(archive.REMOTE_HOST,'host','exec'),{})
                else:
                    with self.assertRaisesRegex(RuntimeError,'Persistent mount'):exec(compile(archive.REMOTE_HOST,'host','exec'),{})
            self.assertEqual(any(c[1]=='exec' for c in calls),allowed)
            if allowed:self.assertTrue(json.loads(result.getvalue())['host_archive_directory'].startswith(source+'/archives/'))
