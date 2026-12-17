import ast
import io
import json
from pathlib import Path
import tempfile
import unittest
import os
import re
import sys
import builtins
import dis
from types import CodeType
from types import SimpleNamespace
from unittest.mock import patch

from tools.integration import model_asset_window as window, model_asset_window_payload as payload


def function(name, source, namespace):
    node=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name==name)
    exec(compile(ast.Module(body=[node],type_ignores=[]),'tested-helper','exec'),namespace)
    return namespace[name]


class AssetWindowTests(unittest.TestCase):
    def payload_undefined_globals(self, source):
        tree=ast.parse(source);known=set(dir(builtins));functions=[]
        for node in tree.body:
            if isinstance(node,ast.Import):known.update(a.asname or a.name.split('.')[0] for a in node.names)
            elif isinstance(node,ast.ImportFrom):known.update(a.asname or a.name for a in node.names)
            elif isinstance(node,ast.Assign):
                for target in node.targets:known.update(n.id for n in ast.walk(target) if isinstance(n,ast.Name))
            elif isinstance(node,ast.FunctionDef):known.add(node.name);functions.append(node)
        missing=set()
        def inspect_code(code):
            for instruction in dis.get_instructions(code):
                if instruction.opname=='LOAD_GLOBAL' and instruction.argval not in known:missing.add(instruction.argval)
            for constant in code.co_consts:
                if isinstance(constant,CodeType):inspect_code(constant)
        for node in functions:
            ns={};exec(compile(ast.Module(body=[node],type_ignores=[]),'full-payload-function','exec'),ns)
            inspect_code(ns[node.name].__code__)
        return missing

    def test_complete_assembled_payload_has_all_imports_and_globals(self):
        self.assertEqual(self.payload_undefined_globals(payload.HOST),set())
        broken=payload.HOST.replace('import base64,fcntl,','import fcntl,',1)
        self.assertIn('base64',self.payload_undefined_globals(broken))

    def test_real_assembled_helpers_run_prechecks_with_only_docker_transport_stubbed(self):
        nodes=[]
        for node in ast.parse(payload.HOST).body:
            if isinstance(node,ast.Import):
                aliases=[a for a in node.names if a.name!='fcntl']
                if aliases:nodes.append(ast.Import(names=aliases))
            elif isinstance(node,(ast.ImportFrom,ast.FunctionDef)):nodes.append(node)
        ns={};exec(compile(ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[])),'assembled-prechecks','exec'),ns)
        runtime={'project':'fixture','working_dir':'/fixture/app','compose_files':'/fixture/base.yml','image':'burnroom-app:fixture','image_id':'sha256:fixture'}
        ns.update(cfg={'python':'python','activity_probe':'fixture_activity','gates':list(window.GATES)},m={'runtime':runtime,'compose_sha256':{},'evidence_hashes':{'/protected':'fixed'},'sources':{}},http_checks=[],data_mount='/data/zhaojy/burnroom-data/app-data')
        calls=[]
        def docker(args,**kwargs):
            calls.append(args)
            if args[:2]==['docker','ps']:return 'fixture-container\n'
            if args[:2]==['docker','inspect']:
                labels={'com.docker.compose.project':runtime['project'],'com.docker.compose.project.working_dir':runtime['working_dir'],'com.docker.compose.project.config_files':runtime['compose_files']}
                mounts=[{'Destination':'/app/data','Source':ns['data_mount'],'Type':'bind','RW':True}]
                return '|'.join([json.dumps(labels),runtime['image'],runtime['image_id'],json.dumps(mounts),'true'])
            if args[-2]=='fixture_activity':
                self.assertEqual(json.loads(ns['base64'].b64decode(args[-1])),ns['m']['evidence_hashes'])
                return json.dumps({'evidence_hashes':ns['m']['evidence_hashes'],'activity':{'status_files_checked':1,'active_tasks':[],'invalid_status_files':0,'render_processes':0}})
            code=args[-1]
            if 'os.getenv' in code:return json.dumps({n:False for n in window.GATES})
            if '"active"' in code:return '{"active":false}'
            return '{}'
        ns['subprocess']=SimpleNamespace(PIPE=-1,check_output=docker)
        container,actual,_,running=ns['inspect_app']()
        self.assertEqual(actual,runtime);self.assertTrue(running)
        ns['compose_files_unchanged']();ns['activity'](container);ns['uploads_idle'](container)
        ns['verify_sources'](container,{});ns['verify_gates'](container,False)
        self.assertTrue(all(c[:2]!=['docker','compose'] for c in calls))

    def test_linux_directory_serializes_with_forward_slashes_on_windows(self):
        actual=window.remote_directory('/home/zhaojy/burnroom-prod/burnroom-deploy-package','a'*32)
        self.assertEqual(actual,'/home/zhaojy/burnroom-prod/model-asset-window-'+'a'*32)
        self.assertNotIn('\\',actual)
        with self.assertRaises(ValueError):window.remote_directory('C:\\work','a'*32)
        with self.assertRaises(ValueError):window.remote_directory('/home/user','../escape')

    def test_path_repair_preserves_every_key_id_and_operation(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder=Path(temporary)/'failed';folder.mkdir();ident='a'*32
            cfg={'window_id':ident,'remote_directory':'\\review\\model-asset-window-'+ident,'manifest':{'runtime':{'working_dir':'/review/app','image_id':'sha256:fixture'}}}
            scope={'window_id':ident,'keys':{'scan':'original-key'},'ids':{'scan':'asset-original'},'operations':[{'id':'original_operation'}],
                   'inputs':{},'ledger_directory':str(folder/'ledger'),'disabled_file':str(folder/'disabled'),'window_receipt':str(folder/'open-receipt.json')}
            for name,value in [('window-config.json',cfg),('browser-scope.json',scope)]:
                (folder/name).write_text(json.dumps(value),encoding='utf-8')
            (folder/'host.py').write_bytes(b'# unchanged inert fixture')
            plan={'scope':'limited_model_asset_window_and_one_cpu_build','window_id':ident,'expected_image_id':'sha256:fixture',
                  'gpu_authorized':False,'database_authorized':False,'build_image_authorized':False,
                  'sources':{name:window.sha((window.ROOT/name).read_bytes()) for name in window.SOURCES},
                  'materials':{name:window.sha((folder/name).read_bytes()) for name in ('window-config.json','browser-scope.json','host.py')}}
            path=folder/'plan.json';path.write_text(json.dumps(plan),encoding='utf-8');plan_sha=window.sha(path.read_bytes())
            failure={'failed_stage':'initial','transition_attempted':False,'window_configured':False,'events':[],'mode':'open',
                     **{n:False for n in ('gpu_used','render_started','asset_imported','cpu_build_started','database_modified')}}
            receipt=folder/'open-receipt.json';receipt.write_text(json.dumps(failure),encoding='utf-8')
            marker=folder/'open-execution-requested.json';marker.write_text('preserve')
            with patch.object(window.subprocess,'run') as ssh:
                result=window.repair_initial_path_failure(path,plan_sha,receipt,window.sha(receipt.read_bytes()))
                ssh.assert_not_called()
            new_path,_,new_cfg,new_scope=window.configuration(result['plan'],result['plan_sha256'])
            self.assertNotEqual(new_path.parent,folder)
            self.assertEqual(new_scope['keys'],scope['keys']);self.assertEqual(new_scope['ids'],scope['ids'])
            self.assertEqual(new_scope['operations'],scope['operations'])
            self.assertEqual(new_cfg['remote_directory'],'/review/model-asset-window-'+ident)
            self.assertEqual((new_path.parent/'host.py').read_bytes(),(folder/'host.py').read_bytes())
            self.assertEqual(marker.read_text(),'preserve')
            failure['transition_attempted']=True;receipt.write_text(json.dumps(failure),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'initial no-transition'):
                window.repair_initial_path_failure(path,plan_sha,receipt,window.sha(receipt.read_bytes()))

    def test_overrides_only_environment_and_same_image_no_render_gates(self):
        for opened in (False,True):
            text=window.overrides('burnroom-app:reviewed',opened)
            self.assertNotIn('volumes:',text);self.assertNotIn('ports:',text)
            self.assertEqual(text.count('app-server:'),1)
            for gate in window.GATES:
                value='1' if opened and gate.startswith('MODEL_') else '0'
                self.assertIn(gate+': "'+value+'"',text)
        with self.assertRaises(ValueError):window.overrides('unreviewed/image:tag',True)

    def test_payload_python310_compiles_and_only_app_is_recreated(self):
        ast.parse(payload.HOST,feature_version=(3,10))
        ns={'m':{'runtime':{'working_dir':'/test','project':'test','compose_files':'/a.yml,/b.yml'}}}
        command=function('compose',payload.HELPERS,ns)('/new/open.yml')
        self.assertEqual(command[-1],'app-server')
        self.assertIn('--no-deps',command);self.assertIn('--no-build',command)
        self.assertEqual(command[command.index('--pull')+1],'never')
        self.assertEqual([command[i+1] for i,v in enumerate(command) if v=='-f'],['/a.yml','/b.yml','/new/open.yml'])

    def test_browser_scope_has_exactly_nine_writes_and_one_build(self):
        review={'inputs':{'scan-compatibility.zip':{'sha256':'a'*64,'size_bytes':10},'preview-only.glb':{'sha256':'b'*64,'size_bytes':20}},
                'spatial_configuration':{'polygon':[[0,0],[1,0],[0,1]],'floor_z_m':0,'roof_z_m':2,'boundary_tolerance_m':.02,'reference_point_id':'own-point'}}
        scope=window.browser_scope(review,Path('/private/review/window'),'a'*32)
        self.assertEqual(len(scope['operations']),9)
        self.assertEqual(len([o for o in scope['operations'] if o['path'].endswith('/scene-builds')]),1)
        self.assertEqual(len([o for o in scope['operations'] if o['method']=='DELETE']),1)
        deleted=next(o for o in scope['operations'] if o['method']=='DELETE')
        self.assertTrue(deleted['path'].endswith(scope['ids']['glb']))
        self.assertFalse(any('room-jobs' in o['path'] for o in scope['operations']))
        self.assertEqual(scope['context']['ignition_point_id'],'own-point')
        for name,prefix in [('scan','asset-'),('glb','asset-'),('spatial','spatial-'),('review','review-'),('build','build-')]:
            self.assertEqual(scope['ids'][name],window.identifier(prefix,scope['keys'][name]))

    def test_changed_plan_stops_before_ssh_or_marker(self):
        with tempfile.TemporaryDirectory() as temporary,patch.object(window.subprocess,'run') as run:
            path=Path(temporary)/'plan.json';path.write_text('{}')
            with self.assertRaises(ValueError):window.execute(path,'0'*64,'open')
            run.assert_not_called()
            self.assertFalse((path.parent/'open-execution-requested.json').exists())

    def test_failed_browser_attempts_only_preapproved_guarded_close(self):
        with tempfile.TemporaryDirectory() as temporary,patch.object(window,'execute') as execute,patch.object(window,'browser',side_effect=RuntimeError('fixture')):
            path=Path(temporary)/'plan.json'
            execute.side_effect=[{'report':'open'},{'report':'closed'}]
            with self.assertRaisesRegex(RuntimeError,'window closed safely'):window.batch(path,'reviewed')
            self.assertEqual([call.args[2] for call in execute.call_args_list],['open','close'])
            result=json.loads((path.parent/'batch-receipt.json').read_text())
            self.assertTrue(result['window_closed']);self.assertFalse(result['technical_workflow_passed'])

    def test_active_work_blocks_close_before_any_compose(self):
        node=next(n for n in ast.parse(payload.HOST).body if isinstance(n,ast.Try))
        runtime={'working_dir':'/review/app','compose_files':'/original.yml'}
        ns={'cfg':{'approval_scope':'approved_limited_asset_environment_window','mode':'close'},'m':{'runtime':runtime},
            'target':Path('/review/model-asset-window-'+'a'*32),'Path':Path,'re':__import__('re'),'sys':__import__('sys'),
            'transition':False,'lock':None,'phase':'initial','owned':False}
        results=[];commands=[]
        def require(ok):
            if not ok:raise ValueError('fixture guard')
        ns.update(require=require,note=lambda name:ns.update(phase=name),finish=lambda r:results.append(r),
                  inspect_app=lambda:('container',runtime,'mount',True),identity=lambda *a:True,
                  compose_files_unchanged=lambda:None,activity=lambda c:(_ for _ in ()).throw(ValueError('active task')),
                  command=lambda *a,**k:commands.append(a),end_stage=lambda outcome:None)
        with self.assertRaises(SystemExit):exec(compile(ast.Module(body=[node],type_ignores=[]),'guarded-window','exec'),ns)
        self.assertFalse(commands);self.assertFalse(results[-1]['transition_attempted'])

    def test_upload_probe_requires_no_active_upload_and_api_never_renders(self):
        ns={'cfg':{'python':'python'},'json':json,'require':lambda ok: None if ok else (_ for _ in ()).throw(ValueError('active upload')),
            'command':lambda *args:json.dumps({'active':True})}
        probe=function('uploads_idle',payload.HOST,ns)
        with self.assertRaises(ValueError):probe('container')
        self.assertNotIn('requests.post',payload.HOST)
        self.assertIn("value['render_enabled'] is False",payload.HOST)

    def failed_open(self, folder, block=None):
        folder=folder.resolve();data=folder/'data';data.mkdir()
        lock=data/'.room_animation_gpu.lock';lock.write_bytes(b'original lock')
        app=folder/'app';app.mkdir();target=folder/('model-asset-window-'+'a'*32)
        runtime={'working_dir':str(app),'project':'fixture','image':'burnroom-app:fixture',
                 'image_id':'sha256:fixture','compose_files':'/base.yml'}
        cfg={'mode':'open','approval_scope':'approved_limited_asset_environment_window','gates':list(window.GATES),
             'lock_inode':lock.stat().st_ino,'overrides':{'open.yml':window.overrides(runtime['image'],True),'close.yml':window.overrides(runtime['image'],False)},
             'budget':{'minimum_free_bytes':1,'memory_limit_bytes':1},'python':'python'}
        results=[];composes=[];ns={}
        def require(ok):
            if not ok:raise ValueError('fixture guard')
        def inspect_app(stopped=False):
            actual=runtime.copy()
            if composes:
                actual['compose_files']+=','+str(target/('close.yml' if len(composes)>1 else 'open.yml'))
            if stopped and block=='foreign':actual['image_id']='sha256:foreign'
            return 'fixture',actual,str(data),True
        def activity(container):
            if composes and block=='active':raise ValueError('active fixture task')
        def command(args,timeout=60):
            if args[:2]==['docker','compose']:
                composes.append(args)
                if len(composes)==1:raise RuntimeError('fixture recreate failed')
                return ''
            if args[:3]==['docker','image','inspect']:return runtime['image_id']
            if args[0]=='nvidia-smi':return ''
            return json.dumps({'free':10**12,'memory':10**12})
        ns.update(cfg=cfg,m={'runtime':runtime,'sources':{}},target=target,Path=Path,re=re,sys=sys,os=os,json=json,
                  data_mount=None,running=False,transition=False,lock=None,owned=False,phase='initial',
                  fcntl=SimpleNamespace(LOCK_EX=1,LOCK_NB=2,flock=lambda *a:None),
                  require=require,inspect_app=inspect_app,activity=activity,uploads_idle=lambda c:None,
                  command=command,compose_files_unchanged=lambda:None,verify_sources=lambda *a:None,
                  verify_gates=lambda *a:None,verify_api=lambda opened:None,end_stage=lambda outcome:None,
                  finish=lambda result:results.append(result))
        ns['note']=lambda name:ns.update(phase=name)
        function('compose',payload.HELPERS,ns)
        function('identity',payload.HOST,ns)
        function('owned_files',payload.HOST,ns)
        node=next(n for n in ast.parse(payload.HOST).body if isinstance(n,ast.Try))
        with self.assertRaises(SystemExit):exec(compile(ast.Module(body=[node],type_ignores=[]),'mocked-window','exec'),ns)
        self.assertEqual(lock.read_bytes(),b'original lock')
        return results[-1],composes

    def test_failed_open_recloses_only_expected_idle_app(self):
        with tempfile.TemporaryDirectory() as temporary:
            result,commands=self.failed_open(Path(temporary))
            self.assertTrue(result['rollback_to_closed']);self.assertEqual(len(commands),2)
            self.assertTrue(all(args[-1]=='app-server' for args in commands))

    def test_activity_after_failed_transition_blocks_reclose(self):
        with tempfile.TemporaryDirectory() as temporary:
            result,commands=self.failed_open(Path(temporary),'active')
            self.assertEqual(len(commands),1);self.assertTrue(result['manual_review_required'])
            self.assertFalse(result['rollback_to_closed'])

    def test_foreign_runtime_after_failure_blocks_reclose(self):
        with tempfile.TemporaryDirectory() as temporary:
            result,commands=self.failed_open(Path(temporary),'foreign')
            self.assertEqual(len(commands),1);self.assertTrue(result['manual_review_required'])


if __name__=='__main__':unittest.main()
