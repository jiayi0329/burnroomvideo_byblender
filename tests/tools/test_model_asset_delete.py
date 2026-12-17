import ast
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest

from tools.integration import model_asset_delete_payload as payload
from tests.tools import test_model_asset_window as window_tests


class DeleteExecutorTests(unittest.TestCase):
    def test_complete_payload_has_no_missing_global_dependencies(self):
        self.assertEqual(window_tests.AssetWindowTests().payload_undefined_globals(payload.EXECUTE), set())
        compile(payload.INSPECT, 'readonly-probe', 'exec')

    def test_inspection_body_has_no_write_or_compose(self):
        body = next(n for n in ast.parse(payload.INSPECT).body if isinstance(n, ast.Try))
        source = ast.unparse(body)
        for forbidden in ('mkdir', 'write_text', 'write_bytes', 'compose(', 'urlopen', "'DELETE'"):
            self.assertNotIn(forbidden, source)

    def run_fixture(self, failure=None):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve(); data = root/'data'; data.mkdir()
            lock = data/'.room_animation_gpu.lock'; lock.write_bytes(b'lock')
            app = root/'app'; app.mkdir(); target = root/('model-asset-window-'+'a'*32)
            runtime = {'working_dir':str(app), 'project':'fixture', 'image':'burnroom-app:test',
                       'image_id':'sha256:fixture', 'compose_files':'/original.yml'}
            cfg = {'approval_scope':'approved_limited_asset_environment_window',
                'scope':'approved_single_preview_registration_delete', 'mode':'open', 'python':'python',
                'gates':['MODEL_ASSET_DELETE_ENABLED'], 'delete_asset_id':'asset-'+'b'*32,
                'overrides':{'open.yml':'open', 'close.yml':'close'}, 'lock_inode':lock.stat().st_ino,
                'budget':{'minimum_free_bytes':1, 'memory_limit_bytes':1}, 'trace_id':'fixture',
                'v15_job_id':'original', 'v15_video_sha':'original-sha', 'window_id':'a'*32, 'plan_sha256':'sha'}
            calls=[]; results=[]; checks=[]; ns={}
            def require(ok):
                if not ok: raise ValueError('fixture rejection')
            def inspect_app(stopped=False):
                actual=runtime.copy()
                if calls: actual['compose_files']+=','+str(target/('close.yml' if len(calls)>1 else 'open.yml'))
                if stopped and failure=='foreign':actual['image_id']='foreign'
                return 'container',actual,str(data),True
            def activity(container):
                if calls and failure=='active':raise ValueError('new active task')
            def command(args,timeout=60):
                if args[:2]==['docker','compose']:calls.append(args);return ''
                if args[:3]==['docker','image','inspect']:return runtime['image_id']
                if args[0]=='nvidia-smi':return ''
                return json.dumps({'free':10**12, 'memory':10**12})
            def urlopen(request,timeout=15):
                checks.append(request.method)
                if failure in ('delete','foreign'):raise TimeoutError('unknown response')
                class Response(io.BytesIO):
                    status=200
                    headers={'X-Trace-ID':'fixture','X-Request-ID':'request'}
                return Response(json.dumps({'asset_id':cfg['delete_asset_id'],'status':'deleted'}).encode())
            ns.update(cfg=cfg,m={'runtime':runtime,'sources':{}},target=target,Path=Path,re=re,sys=sys,os=os,json=json,time=time,
                data_mount=None,transition=False,lock=None,owned=False,phase='initial',http_checks=[],
                fcntl=SimpleNamespace(LOCK_EX=1,LOCK_NB=2,flock=lambda *a:None),
                urllib=SimpleNamespace(request=SimpleNamespace(Request=__import__('urllib.request',fromlist=['Request']).Request,urlopen=urlopen)),
                require=require,inspect_app=inspect_app,activity=activity,uploads_idle=lambda c:None,
                command=command,compose_files_unchanged=lambda:None,verify_sources=lambda *a:None,
                verify_gates=lambda *a:None,verify_api=lambda *a:None,end_stage=lambda *a:None,
                finish=lambda r:results.append(r),check_asset=lambda *a:None,preserved=lambda:None)
            ns['note']=lambda name:ns.update(phase=name)
            for name in ('compose','identity','owned_files'):window_tests.function(name,payload.EXECUTE,ns)
            body=next(n for n in ast.parse(payload.EXECUTE).body if isinstance(n,ast.Try))
            try: exec(compile(ast.Module(body=[body],type_ignores=[]),'full-delete-flow','exec'),ns)
            except SystemExit:pass
            self.assertEqual(lock.read_bytes(),b'lock')
            self.assertTrue(all(c[-1]=='app-server' and '--no-build' in c and '--pull' in c for c in calls))
            return results[-1],calls,checks

    def test_success_single_delete_then_closes(self):
        result,calls,checks=self.run_fixture()
        self.assertTrue(result['delete_verified']);self.assertTrue(result['closed_verified'])
        self.assertEqual(checks,['DELETE']);self.assertEqual(len(calls),2)

    def test_unknown_delete_result_is_not_retried_and_recloses(self):
        result,calls,checks=self.run_fixture('delete')
        self.assertTrue(result['rollback_to_closed'])
        self.assertEqual(checks,['DELETE']);self.assertEqual(len(calls),2)
        self.assertNotIn('delete_verified',result)

    def test_new_task_blocks_automatic_close(self):
        result,calls,checks=self.run_fixture('active')
        self.assertTrue(result['manual_review_required']);self.assertEqual(len(calls),1)
        self.assertFalse(checks)

    def test_foreign_identity_blocks_reclose(self):
        result,calls,checks=self.run_fixture('foreign')
        self.assertTrue(result['manual_review_required']);self.assertEqual(len(calls),1)
        self.assertEqual(checks,['DELETE'])


if __name__=='__main__':unittest.main()
