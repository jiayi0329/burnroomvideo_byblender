"""Offline app-only update guards; no actual Docker, SSH, DB or rendering."""
import ast
import contextlib
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.integration import model_asset_app_update as update
from tools.integration import model_asset_update_payload as payload


def function(name,source,namespace):
    node=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name==name)
    exec(compile(ast.Module(body=[node],type_ignores=[]),'reviewed-helper','exec'),namespace)
    return namespace[name]


class AppUpdate(unittest.TestCase):
    def test_payload_compiles_and_overrides_only_image_and_closed_environment(self):
        ast.parse(payload.HOST,feature_version=(3,10));ast.parse(payload.ACTIVITY,feature_version=(3,10))
        text=update.override('burnroom-app:rollback-20261216T031417Z-1356131')
        self.assertEqual(text.count('app-server:'),1)
        self.assertNotIn('volumes:',text);self.assertNotIn('ports:',text)
        for gate in update.GATES:self.assertIn(gate+': "0"',text)
        with self.assertRaises(ValueError):update.override('foreign:image')

    def test_compose_keeps_every_original_file_and_changes_only_app(self):
        ns={'m':{'runtime':{'working_dir':'/review/app','project':'review','compose_files':'/a.yml,/b.yml,/c.yml'}}}
        compose=function('compose',payload.HELPERS,ns)
        args=compose('/review/override.yml')
        self.assertEqual(args[-1],'app-server');self.assertIn('--no-deps',args);self.assertIn('--no-build',args)
        self.assertEqual([args[i+1] for i,v in enumerate(args) if v=='-f'],['/a.yml','/b.yml','/c.yml','/review/override.yml'])
        self.assertEqual(args[args.index('--pull')+1],'never')

    def simulate_failed_switch(self,folder,block=None):
        folder=folder.resolve()
        data=folder/'data';data.mkdir();lock=data/'.room_animation_gpu.lock';lock.write_bytes(b'original')
        (folder/'app').mkdir()
        runtime={'image':'burnroom-app:base','image_id':'sha256:base','compose_files':'/base.yml',
                 'project':'review','working_dir':str(folder/'app')}
        m={'runtime':runtime,'image':'burnroom-app:candidate','image_id':'sha256:candidate',
           'base_image_id':'sha256:base','base_image_tag':'burnroom-app:rollback','old_sources':{},'sources':{}}
        cfg={'scope':'model_asset_app_update_and_guarded_rollback','request_id':'a'*32,
             'lock_inode':lock.stat().st_ino,'override':update.override(m['image']),
             'rollback_override':update.override(m['base_image_tag'])}
        results=[];commands=[];ns={}
        def require(ok):
            if not ok:raise ValueError('guard')
        def inspect_app(stopped=False):
            if stopped:
                actual={**runtime,'image':m['image'],'image_id':'foreign' if block=='identity' else m['image_id'],
                        'compose_files':runtime['compose_files']+','+str(ns['target']/'app-image.override.yml')}
            elif len(commands)>1:
                actual={**runtime,'image':m['base_image_tag'],'compose_files':runtime['compose_files']+','+str(ns['target']/'rollback-image.override.yml')}
            else:actual=runtime.copy()
            return 'test-container',actual,str(data),True
        def activity(container):
            if commands and block=='active':raise ValueError('active task')
        def command(args,timeout=90):
            commands.append(args)
            if len(commands)==1:raise RuntimeError('simulated switch failure')
        ns.update(cfg=cfg,m=m,phase='configuration',transition=False,target=None,lock=None,
                  data_mount=None,http_operation=None,require=require,Path=Path,os=os,re=re,sys=sys,
                  fcntl=SimpleNamespace(LOCK_EX=1,LOCK_NB=2,flock=lambda *args:None),inspect_app=inspect_app,
                  activity=activity,command=command,evidence=lambda:None,closed_gates=lambda c:None,
                  compose_files_unchanged=lambda:None,verify_sources=lambda *a:None,old_http=lambda:None,
                  close_stage=lambda outcome:None,
                  new_http=lambda:None,finish=lambda result:results.append(result))
        ns['note']=lambda name:ns.update(phase=name)
        function('compose',payload.HELPERS,ns);function('identity_allowed',payload.PREFIX,ns)
        tree=next(n for n in ast.parse(payload.BODY).body if isinstance(n,ast.Try))
        with self.assertRaises(SystemExit):exec(compile(ast.Module(body=[tree],type_ignores=[]),'mocked-update','exec'),ns)
        self.assertEqual(lock.read_bytes(),b'original')
        return results[-1],commands

    def test_active_task_blocks_rollback_without_second_compose_command(self):
        with tempfile.TemporaryDirectory() as temporary:
            result,commands=self.simulate_failed_switch(Path(temporary),'active')
            self.assertEqual(len(commands),1);self.assertTrue(result['rollback_requires_review'])
            self.assertFalse(result['rollback_performed'])

    def test_foreign_image_blocks_rollback_without_second_compose_command(self):
        with tempfile.TemporaryDirectory() as temporary:
            result,commands=self.simulate_failed_switch(Path(temporary),'identity')
            self.assertEqual(len(commands),1);self.assertTrue(result['rollback_requires_review'])

    def test_idle_expected_candidate_can_roll_back_only_app(self):
        with tempfile.TemporaryDirectory() as temporary:
            result,commands=self.simulate_failed_switch(Path(temporary))
            self.assertTrue(result['rollback_performed']);self.assertTrue(result['rollback_verified'])
            self.assertEqual(len(commands),2)
            self.assertTrue(all(args[-1]=='app-server' and '--no-build' in args for args in commands))

    def test_new_api_readonly_acceptance_requires_all_write_gates_closed(self):
        options={'upload_enabled':False,'delete_enabled':False,'cpu_obj_processing_enabled':False,'render_enabled':False,
                 'scene_build':{'api_available':True,'static_scan_available':True,'submission_enabled':False}}
        def require(ok):
            if not ok:raise ValueError('gate')
        ns={'get':lambda path,label:options if path.endswith('/options') else {'assets':[]},'require':require}
        accept=function('new_http',payload.PREFIX,ns);accept()
        options['upload_enabled']=True
        with self.assertRaises(ValueError):accept()

    def test_old_contract_keeps_optional_controlled_profile_optional_and_video_stable(self):
        options={'render_enabled':False,'direct_final_enabled':False,'profiles':{'v15':{'enabled':False}}}
        video={'technical':{'status':'passed'},'video':{'status':'verified','sha256':'a'*64}}
        values={'closed_render_options':options,'sources':{'sources':[{'scene_code':'KK-EEz16cmU14','room_id':'Room8','asset_version':'20261102T025550Z-7f677509'}]},
                'v1_job':{'technical_complete':True,'video_available':True,'total_frames':576},'v1_report':video,
                'spatial_context':{'verified':True,'boundary':{'polygon_raw_xy':[0]*11},'members':{'interior':[0]*13,'boundary':[32]},'ignition':{'device':22}},
                'history':{'jobs':[{'style_preset':'v15','technical_complete':True,'video_available':True,'total_frames':432,'job_id':'real-id-from-response'}]},
                'v15_job':{'technical_complete':True,'video_available':True,'total_frames':432},'v15_report':video}
        def require(ok):
            if not ok:raise ValueError('contract')
        checks=[]
        ns={'cfg':{},'wait_api':lambda:None,'get':lambda path,label:values[label],'require':require,'re':re,
            'range_check':lambda *a:None,'video_head':lambda path:checks.append({'operation':'head'}),'http_checks':checks}
        accept=function('old_http',payload.PREFIX,ns);accept()
        self.assertEqual(ns['cfg']['v15_job_id'],'real-id-from-response')
        options['profiles']['v15_controlled']={'enabled':True}
        with self.assertRaises(ValueError):accept()
        options['profiles'].pop('v15_controlled');video['video']['sha256']='b'*64
        with self.assertRaises(ValueError):accept()

    def test_plan_sha_rejection_and_repeat_execution_do_not_ssh(self):
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'plan.json';path.write_text('{}')
            with patch.object(update.subprocess,'run') as run:
                with self.assertRaisesRegex(ValueError,'SHA mismatch'):update.execute(path,'0'*64)
                marker=path.parent/'execution-requested.json';marker.write_text('existing')
                with patch.object(update,'configuration',return_value=(path,{},{})):
                    with self.assertRaisesRegex(RuntimeError,'already requested'):update.execute(path,'reviewed')
                run.assert_not_called();self.assertEqual(marker.read_text(),'existing')

    def test_remote_receipt_binding_excludes_only_added_transport_path(self):
        content,h=update.remote_cpu({'cpu_trial_complete':True,'remote_receipt':'/private/receipt'})
        self.assertEqual(content,{'cpu_trial_complete':True})
        self.assertEqual(h,update.sha(json.dumps(content,indent=2).encode()))

    def test_missing_approval_arguments_stop_before_execution(self):
        with patch.object(sys,'argv',['update','--execute-approved-app-update']),patch.object(update,'execute') as execute,contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):update.main()
            execute.assert_not_called()


if __name__=='__main__':unittest.main()
