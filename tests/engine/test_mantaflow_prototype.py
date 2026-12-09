"""Offline only; fixtures do not prove Mantaflow cache or visual success."""
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from contextlib import ExitStack,redirect_stdout

from experiments.continuous_field import build_field,inside
from experiments.mantaflow_plan import (check_cache,cache_inventory,dynamic_emitter,frame_at,plan,source_state,validate)
from experiments.blender_mantaflow import assign,dormant_fluid,activate_fluid_for_bake,checked_cache_path
from experiments.run_mantaflow import ROOT,authorize,execute,load_snapshot,main,prepare,write_new
from render_engine.jobs.operation_logging import JsonlSink,bind_context


class MantaflowPrototypeTests(unittest.TestCase):
    def setUp(self):
        self.c=json.loads((ROOT/'configs/experiments/mantaflow_prototype_v01.json').read_text())
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/'release/out');self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.ctx=bind_context(trace_id='mf-offline-test',sink=JsonlSink(self.root/'operations'))
        self.ctx.__enter__();self.addCleanup(self.ctx.__exit__,None,None,None)

    def make_run(self):
        p=self.root/'config.json';write_new(p,self.c)
        return prepare(p,self.root/'outputs',self.root/'data')

    def test_bounded_plan_no_success_claims(self):
        p=plan(self.c)
        self.assertEqual(p['cache_frames'],[1,73]);self.assertEqual(p['frame_intervals'],72)
        self.assertEqual(p['render_frames'],[13,37,73]);self.assertEqual(p['nominal_voxels_xyz'],[64,64,58])
        for name in ('build_completed','simulation_completed','cache_reload_verified','render_completed','visual_approved'):
            self.assertFalse(p[name])

    def test_smoke_precedes_fire(self):
        self.assertFalse(source_state(self.c,0)['use_inflow'])
        self.assertEqual(source_state(self.c,.25)['fuel_amount'],0)
        self.assertGreater(source_state(self.c,.25)['density'],0)
        self.assertGreater(source_state(self.c,.75)['fuel_amount'],0)

    def test_no_room8_or_stage_two_execution(self):
        for stage in ('Room8','dynamic_emission'):
            c=deepcopy(self.c);c['stage']=stage
            with self.assertRaises(ValueError):validate(c)

    def test_resource_expansion_rejected(self):
        for group,key,value in [('domain','resolution',128),('simulation','duration_s',9),('simulation','noise_enabled',True),
                                ('simulation','cache_type','REPLAY'),('budget','cache_limit_mb',8192),('simulation','threads',16)]:
            with self.subTest(key=key):
                c=deepcopy(self.c);c[group][key]=value
                with self.assertRaises(ValueError):validate(c)

    def test_unresolved_roof_or_emitter_rejected(self):
        for group,key,value in [('domain','roof_thickness_m',.01),('source','thickness_m',.01),('source','center_xy_m',[3,0])]:
            c=deepcopy(self.c);c[group][key]=value
            with self.assertRaises(ValueError):validate(c)

    def test_nonfinite_and_frame_rounding_rejected(self):
        c=deepcopy(self.c);c['source']['fuel_amount']=float('nan')
        with self.assertRaises(ValueError):validate(c)
        with self.assertRaises(ValueError):frame_at(.13,12)

    def test_boundary_and_vent_validation(self):
        c=deepcopy(self.c);c['domain']['open_sides']=['top']
        with self.assertRaises(ValueError):validate(c)
        c=deepcopy(self.c);c['render']['key_times_s']=[6,1]
        with self.assertRaises(ValueError):validate(c)

    def test_plan_does_not_start_blender(self):
        with patch('experiments.run_mantaflow.subprocess.Popen',side_effect=AssertionError('No subprocess permitted')):
            run,s=self.make_run();self.assertEqual(load_snapshot(run/'snapshot.json'),s)
            self.assertFalse((run/'prototype.blend').exists());self.assertFalse((run/'cache').exists())

    def test_default_cli_only_plans(self):
        out=io.StringIO()
        with patch('experiments.run_mantaflow.subprocess.Popen',side_effect=AssertionError('No Blender')),redirect_stdout(out):
            self.assertEqual(main(['--output-root',str(self.root/'cli'),'--data-root',str(self.root/'data')]),0)
        self.assertFalse(json.loads(out.getvalue())['simulation_completed'])

    def test_snapshot_tamper_and_config_change_rejected(self):
        run,s=self.make_run();p=run/'snapshot.json';s['config']['domain']['resolution']=32;p.write_text(json.dumps(s))
        with self.assertRaises(ValueError):load_snapshot(p)
        # A separate valid snapshot catches source-config mismatch through guards.
        run2,_=prepare(self.root/'config.json',self.root/'outputs',self.root/'data')
        (self.root/'config.json').write_text('{}')
        with self.assertRaises((ValueError,RuntimeError)):load_snapshot(run2/'snapshot.json')

    def test_authorization_requires_all_three_gates(self):
        run,s=self.make_run();p=run/'snapshot.json'
        for action in ('bake','render'):
            with self.assertRaises(ValueError):authorize(s,action,None,False,p)
            with self.assertRaises(ValueError):authorize(s,action,'wrong',True,p)
            from experiments.mantaflow_plan import file_sha
            with self.assertRaises(ValueError):authorize(s,action,file_sha(p),True,p)

    def test_unique_outputs_and_no_overwrite(self):
        run,s=self.make_run();run2,_=prepare(self.root/'config.json',self.root/'outputs',self.root/'data')
        self.assertNotEqual(run,run2)
        with self.assertRaises(FileExistsError):write_new(run/'snapshot.json',s)

    def test_refused_execution_logged_without_starting_process(self):
        run,_=self.make_run()
        with patch('experiments.run_mantaflow.subprocess.Popen',side_effect=AssertionError('Must not launch')):
            with self.assertRaises(ValueError):execute(run/'snapshot.json','bake','blender')
        events=[json.loads(line) for p in (run/'operations').glob('*.jsonl') for line in p.read_text().splitlines()]
        self.assertTrue(any(e['stage']=='execute_bake' and e['event']=='failure' for e in events))

    def test_existing_gpu_work_blocks_even_cpu_build(self):
        run,s=self.make_run();Path(s['data_root']).mkdir()
        with ExitStack() as stack:
            stack.enter_context(patch('experiments.run_mantaflow.sys.platform','linux'))
            stack.enter_context(patch('experiments.run_mantaflow.shutil.disk_usage',return_value=type('Disk',(),{'free':20*1024**3})()))
            stack.enter_context(patch('render_engine.jobs.run_room_animation.gpu_lock'))
            stack.enter_context(patch('render_engine.jobs.run_room_animation.busy_processes',side_effect=RuntimeError('GPU occupied')))
            launch=stack.enter_context(patch('experiments.run_mantaflow.subprocess.Popen'))
            with self.assertRaisesRegex(RuntimeError,'occupied'):execute(run/'snapshot.json','build','blender')
            launch.assert_not_called()

    def test_memory_limit_terminates_only_child_group_and_records_failure(self):
        run,s=self.make_run();Path(s['data_root']).mkdir()
        class Process:
            pid=12345;returncode=None
            def poll(self):return self.returncode
            def wait(self,timeout=None):self.returncode=-15;return -15
        process=Process()
        with ExitStack() as stack:
            stack.enter_context(patch('experiments.run_mantaflow.sys.platform','linux'))
            stack.enter_context(patch('experiments.run_mantaflow.shutil.disk_usage',return_value=type('Disk',(),{'free':20*1024**3})()))
            stack.enter_context(patch('render_engine.jobs.run_room_animation.gpu_lock'))
            stack.enter_context(patch('render_engine.jobs.run_room_animation.busy_processes',return_value={'probe':{'available':True}}))
            stack.enter_context(patch('experiments.run_mantaflow.subprocess.Popen',return_value=process))
            stack.enter_context(patch('experiments.run_mantaflow.process_usage',return_value=9*1024**3))
            kill=stack.enter_context(patch('experiments.run_mantaflow.os.killpg',create=True))
            with self.assertRaisesRegex(RuntimeError,'rss_limit'):execute(run/'snapshot.json','build','blender')
            self.assertEqual(kill.call_args.args[0],12345)
        record=json.loads((run/'build-resources.json').read_text())
        self.assertEqual(record['limit_stop'],'rss_limit');self.assertEqual(record['exit_code'],-15)

    def test_cache_binding_integrity_and_partial_rejection(self):
        # Synthetic files test integrity only; this is not a simulation cache.
        cache=self.root/'cache';cache.mkdir();(cache/'test.vdb').write_bytes(b'offline fixture')
        write_new(self.root/'cache-receipt.json',{'binding':'test','simulation_completed':True,'files':cache_inventory(cache)})
        self.assertEqual(check_cache(self.root,'test')['binding'],'test')
        with self.assertRaises(ValueError):check_cache(self.root,'different-config')
        (cache/'test.vdb').write_bytes(b'changed')
        with self.assertRaises(ValueError):check_cache(self.root,'test')

    def test_empty_cache_file_rejected(self):
        self.root.joinpath('empty').mkdir();self.root.joinpath('empty/zero').touch()
        with self.assertRaises(ValueError):cache_inventory(self.root/'empty')

    def test_dynamic_single_seed_monotone_continuous_slab(self):
        ring=[[-1,-1],[1,-1],[1,1],[-1,1]];field=build_field(ring,[0,0],.2,.5)
        meshes=[dynamic_emitter(field,ring,t,.1,.15,.25) for t in (0,.5,1,2,3)]
        self.assertFalse(meshes[0]['faces'])
        from experiments.visual_state import mesh_components
        for mesh in meshes[1:]:
            self.assertEqual(mesh_components(mesh),1)
            self.assertTrue(all(inside(v[:2],ring) and .0999<=v[2]<=.2501 for v in mesh['vertices']))
        self.assertEqual(meshes[2],dynamic_emitter(field,ring,1,.1,.15,.25))
        def area(mesh):
            total=0
            for face in mesh['faces']:
                points=[mesh['vertices'][i] for i in face]
                if not all(abs(v[2]-.25)<1e-8 for v in points):continue
                total+=abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(points,points[1:]+points[:1])))/2
            return total
        areas=[area(m) for m in meshes]
        self.assertEqual(areas,sorted(areas));self.assertGreater(areas[-1],areas[1])
        # Parent activation ordering comes from the unchanged field implementation.
        self.assertTrue(all(field.arrival_s[p]<field.arrival_s[c] for c,p in field.parent.items()))

    def test_dynamic_unreachable_region_not_emitted(self):
        ring=[[-1,-1],[1,-1],[1,1],[-1,1]]
        f=build_field(ring,[-.4,0],.2,.5,blocked=[(2,j) for j in range(-5,6)])
        m=dynamic_emitter(f,ring,20,.1,.15)
        self.assertTrue(all(v[0]<.0001 for v in m['vertices']))

    def test_api_assign_fails_closed(self):
        class Fake:
            value=0
        f=Fake();assign(f,{'value':2});self.assertEqual(f.value,2)
        with self.assertRaises(RuntimeError):assign(f,{'missing':1})
        class Clamp:
            @property
            def value(self):return 1
            @value.setter
            def value(self,v):pass
        with self.assertRaises(RuntimeError):assign(Clamp(),{'value':3})

    def test_blender_relative_cache_path_matches_absolute_binding(self):
        from types import SimpleNamespace
        # Emulates documented Blender path resolution, not actual Blender API IO.
        def abspath(value):return str(self.root/value[2:]) if value.startswith('//') else value
        bpy=SimpleNamespace(path=SimpleNamespace(abspath=abspath))
        self.assertEqual(checked_cache_path(bpy,'//cache',self.root),(self.root/'cache').resolve())
        self.assertEqual(checked_cache_path(bpy,str(self.root/'cache'),self.root),(self.root/'cache').resolve())

    def test_wrong_cache_directory_remains_rejected(self):
        from types import SimpleNamespace
        def abspath(value):return str(self.root/value[2:]) if value.startswith('//') else value
        bpy=SimpleNamespace(path=SimpleNamespace(abspath=abspath))
        for value in ('//other-cache','//../cache',str(self.root/'other-run/cache')):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError,'Cache path mismatch'):checked_cache_path(bpy,value,self.root)

    def test_fluid_rna_is_dormant_before_type_assignment(self):
        from types import SimpleNamespace
        for kind in ('DOMAIN','FLOW','EFFECTOR'):
            class Modifier:
                type='FLUID'
                show_viewport=True;show_render=True
                domain_settings=object();flow_settings=object();effector_settings=object()
                @property
                def fluid_type(self):return self.kind
                @fluid_type.setter
                def fluid_type(self,value):
                    if self.show_viewport or self.show_render:raise AssertionError('Premature fluid evaluation')
                    self.kind=value
            modifier=Modifier()
            obj=SimpleNamespace(modifiers=SimpleNamespace(new=lambda name,type_:modifier))
            actual,settings=dormant_fluid(obj,'test',kind)
            self.assertIs(actual,modifier);self.assertIsNotNone(settings)
            self.assertFalse(modifier.show_viewport);self.assertFalse(modifier.show_render)

    def test_missing_rna_stops_without_forced_dependency_update(self):
        from types import SimpleNamespace
        modifier=SimpleNamespace(flow_settings=None)
        obj=SimpleNamespace(modifiers=SimpleNamespace(new=lambda name,type_:modifier))
        with self.assertRaisesRegex(RuntimeError,'RNA initialization'):
            dormant_fluid(obj,'test','FLOW')

    def test_bake_activation_requires_complete_prototype(self):
        from types import SimpleNamespace
        def obj(kind):return SimpleNamespace(modifiers=[SimpleNamespace(type='FLUID',fluid_type=kind,show_viewport=False,show_render=False)])
        objects=[obj(k) for k in ('DOMAIN','EFFECTOR','FLOW')]
        with self.assertRaises(RuntimeError):activate_fluid_for_bake(objects[:1])
        self.assertFalse(objects[0].modifiers[0].show_viewport)
        activate_fluid_for_bake(objects)
        self.assertTrue(all(o.modifiers[0].show_viewport and o.modifiers[0].show_render for o in objects))

    def test_logging_tracks_success_and_failure(self):
        plan(self.c);bad=deepcopy(self.c);bad['stage']='Room8'
        with self.assertRaises(ValueError):plan(bad)
        events=[json.loads(line) for p in (self.root/'operations').glob('*.jsonl') for line in p.read_text().splitlines()]
        matched=[e for e in events if e['operation']=='room.mantaflow.prototype']
        self.assertTrue(any(e['event']=='success' for e in matched));self.assertTrue(any(e['event']=='failure' for e in matched))
        self.assertTrue(all(e['trace_id']=='mf-offline-test' for e in matched))


if __name__=='__main__':unittest.main()
