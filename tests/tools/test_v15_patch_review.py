"""Offline one-file patch packaging and closed-runtime protection; no SSH."""
from copy import deepcopy
import io
import json
import base64
from contextlib import redirect_stdout
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from tools.integration import room8_v15_patch_review as review

class PatchReview(unittest.TestCase):
    def setUp(self):
        paths=['/fixture/compose-'+str(i)+'.yml' for i in range(5)]+['/fixture/window/close.yml']
        self.receipt={'mode':'close','window_configured':True,'render_enabled':False,
            'gpu_task_submitted':False,'database_modified':False,
            'base_compose_files':paths[:-1],'compose_sha256':dict.fromkeys(paths,'a'*64),
            'actual_runtime':{'image':'burnroom-app:v15-web-359bb469cd08','image_id':review.BASE_IMAGE_ID,
                'compose_files':','.join(paths),'project':'fixture','working_dir':'/fixture'}}
        self.source=b'"""Synthetic patch fixture, not production code."""\nvalue=1\n'
        self.sources={review.MODULE:'0'*64,'frozen.py':'f'*64}

    def test_only_one_backend_file_and_closed_gates_no_install_or_render(self):
        manifest,raw=review.candidate(self.source,self.receipt,self.sources)
        with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as archive:
            self.assertEqual(set(archive.getnames()),{'Dockerfile.review','install/'+review.MODULE,'patch-manifest.json'})
            dockerfile=archive.extractfile('Dockerfile.review').read().decode()
            self.assertNotIn('RUN ',dockerfile);self.assertNotIn('pip ',dockerfile)
            self.assertIn('ROOM_JOB_RENDER_ENABLED=0 ROOM_JOB_V15_ENABLED=0',dockerfile)
            self.assertEqual(archive.extractfile('install/'+review.MODULE).read(),self.source)
        self.assertEqual(manifest['expected_installation_sha256']['frozen.py'],'f'*64)
        self.assertEqual(list(manifest['changed_files']),[review.MODULE])
        self.assertFalse(manifest['deployment_approved']);self.assertFalse(manifest['render_authorized'])

    def test_identical_input_produces_identical_archive(self):
        self.assertEqual(review.candidate(self.source,self.receipt,self.sources),
                         review.candidate(self.source,self.receipt,self.sources))

    def test_open_wrong_image_or_missing_compose_receipt_rejected(self):
        for key,value in [('render_enabled',True),('mode','enable'),('database_modified',True),('gpu_task_submitted',True)]:
            r={**self.receipt,key:value}
            with self.assertRaises(ValueError):review.candidate(self.source,r,self.sources)
        for key,value in [('image_id','wrong'),('compose_files','one,two')]:
            r=deepcopy(self.receipt);r['actual_runtime'][key]=value
            with self.assertRaises(ValueError):review.candidate(self.source,r,self.sources)

    def test_invalid_code_and_unchanged_module_rejected(self):
        with self.assertRaises(SyntaxError):review.candidate(b'def broken(',self.receipt,self.sources)
        with self.assertRaises(ValueError):review.candidate(self.source,self.receipt,{review.MODULE:review.digest(self.source)})

    def test_default_only_prepares_and_emits_operation_log(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(review,'ROOT',Path(tmp)),\
             patch.object(review,'prepare',return_value={'render_started':False}) as prepare,\
             patch.object(review,'inspect_runtime') as inspect,patch.object(review.subprocess,'run') as run:
            self.assertFalse(review.main([])['render_started'])
            prepare.assert_called_once();inspect.assert_not_called();run.assert_not_called()
            events=[json.loads(line) for p in (Path(tmp)/'data/logs/v15-launch-fix').glob('*.jsonl')
                    for line in p.read_text(encoding='utf-8').splitlines()]
            self.assertTrue(any(e.get('operation')=='room.v15.launch_fix' and e.get('event')=='success' for e in events))

    def test_failure_logged_and_no_automatic_retry(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(review,'ROOT',Path(tmp)),\
             patch.object(review,'inspect_runtime',side_effect=RuntimeError('fixture failure')) as inspect:
            with self.assertRaises(RuntimeError):review.main(['--inspect-runtime'])
            inspect.assert_called_once()
            events=[json.loads(line) for p in (Path(tmp)/'data/logs/v15-launch-fix').glob('*.jsonl')
                    for line in p.read_text(encoding='utf-8').splitlines()]
            self.assertTrue(any(e.get('event')=='failure' for e in events))

    def test_readonly_payload_compiles_and_has_no_mutation_or_job_post(self):
        compile(review.READONLY_HOST,'readonly-payload','exec')
        for text in ('docker compose','docker build','write_text','write_bytes','POST','unlink','chmod','gpu_lock'):
            self.assertNotIn(text,review.READONLY_HOST)
        self.assertIn("'runtime_changed'",review.READONLY_HOST)
        self.assertIn("'not_idle'",review.READONLY_HOST)

    def run_host(self, *, runtime_changed=False, probe_failure=None, probe_exit=2, active=False):
        cfg={'runtime':self.receipt['actual_runtime'],'compose_sha256':dict.fromkeys(self.receipt['compose_sha256'],review.digest(b'compose')),
            'files':{'fixture/input.json':'a'*64},'activity_probe':'existing_probe_fixture'}
        runtime=cfg['runtime']
        labels={'com.docker.compose.project.config_files':runtime['compose_files'],
            'com.docker.compose.project.working_dir':runtime['working_dir'],
            'com.docker.compose.project':runtime['project']}
        inspect='|'.join((json.dumps(labels),runtime['image'],'wrong' if runtime_changed else runtime['image_id']))
        activity={'activity':{'active_tasks':['fixture-job'] if active else [],'invalid_status_files':0,'render_processes':0},
            'evidence_hashes':cfg['files'],'free_bytes':1000000}
        def run(args,**kwargs):
            self.assertEqual(args[:2],['docker','exec'])
            self.assertEqual(args[3],'/usr/bin/python3')
            self.assertNotIn('-i',args)
            self.assertEqual(json.loads(base64.b64decode(args[-1])),cfg['files'])
            self.assertEqual(args[-2],cfg['activity_probe'])
            self.assertNotIn('input',kwargs)
            return SimpleNamespace(returncode=probe_exit if probe_failure else 0,
                stdout=json.dumps(probe_failure or activity),stderr='sensitive fixture, must not be printed')
        output=io.StringIO()
        with patch('sys.stdin',io.StringIO(json.dumps(cfg))),redirect_stdout(output),\
             patch('subprocess.check_output',side_effect=['container-fixture',inspect]),\
             patch('subprocess.run',side_effect=run) as runner,\
             patch('builtins.open',side_effect=lambda *a,**k:io.BytesIO(b'compose')):
            try:exec(compile(review.READONLY_HOST,'readonly-probe','exec'),{})
            except SystemExit as exc:self.assertEqual(exc.code,2)
        self.assertNotIn('sensitive',output.getvalue())
        return json.loads(output.getvalue()),runner.call_count

    def test_payload_passes_existing_probe_base64_argv_and_succeeds(self):
        result,calls=self.run_host()
        self.assertTrue(result['runtime_verified']);self.assertEqual(calls,1)
        self.assertEqual(result['verified_inputs'],1)

    def test_payload_runtime_drift_stops_before_container_probe(self):
        result,calls=self.run_host(runtime_changed=True)
        self.assertEqual(result['error_code'],'runtime_changed')
        self.assertEqual(result['failed_stage'],'runtime_identity')
        self.assertEqual(result['mismatch_fields'],['image_id']);self.assertEqual(calls,0)

    def test_payload_probe_error_and_exit_are_sanitized_without_retry(self):
        result,calls=self.run_host(probe_failure={'error_code':'evidence_changed','private':'sensitive'})
        self.assertEqual(result['error_code'],'activity_probe_failed')
        self.assertEqual(result['failed_stage'],'container_activity_and_inputs')
        self.assertEqual(result['command_exit_code'],2)
        self.assertEqual(result['probe_error_code'],'evidence_changed');self.assertEqual(calls,1)

    def test_payload_active_task_still_rejects(self):
        result,calls=self.run_host(active=True)
        self.assertEqual(result['error_code'],'not_idle')
        self.assertEqual(result['failed_stage'],'idle_gate');self.assertEqual(calls,1)

    def test_payload_command_not_found_reports_127_without_fallback_or_retry(self):
        result,calls=self.run_host(probe_failure={'error_code':'unknown'},probe_exit=127)
        self.assertEqual(result['command_exit_code'],127)
        self.assertEqual(result['probe_error_code'],'container_command_not_found')
        self.assertEqual(result['failed_stage'],'container_activity_and_inputs')
        self.assertEqual(calls,1)
