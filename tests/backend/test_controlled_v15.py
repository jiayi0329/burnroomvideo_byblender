"""Offline contract and material socket tests, not Blender visual acceptance."""
import json
import unittest
from copy import deepcopy
from types import SimpleNamespace as NS
from render_engine.controlled_v15.contract import parameters, snapshot, validate_snapshot
from render_engine.controlled_v15.materials import MaterialControls, TARGETS
from unittest.mock import patch
from tests.backend.test_room_jobs import JobsFixture
from backend.services import room_job_service, room_v15_service


class ControlledParameters(unittest.TestCase):
    def test_progression_identity_inverse_and_shared_schedule(self):
        from render_engine.controlled_v15.effects import progression
        from experiments.story18_clock import interpolate
        for frame in range(433):
            t=frame/24
            self.assertAlmostEqual(progression(t), interpolate(t))
        for duration in (5,7,9):
            values=[progression(i/24,duration) for i in range(433)]
            self.assertEqual(values,sorted(values))
            self.assertEqual(progression(5+duration,duration),8)
            self.assertEqual(progression(18,duration),12)
            for t in (0,1,3,5,8,12,18):
                self.assertAlmostEqual(progression(progression(t,duration),duration,True),t)
        with self.assertRaises(ValueError):progression(-1)

    def test_rooted_height_preserves_each_component_and_xy(self):
        from render_engine.controlled_v15.effects import rooted_vertices
        vertices=[(0,0,-1),(0,0,1),(1,0,0),(2,0,-.5),(2,0,1.8),(3,0,0)]
        faces=[[0,1,2],[3,4,5]]
        self.assertEqual(rooted_vertices(vertices,faces,1,1.85),vertices)
        result=rooted_vertices(vertices,faces,1.25,1.85)
        self.assertEqual(result[0],vertices[0]);self.assertEqual(result[3],vertices[3])
        self.assertEqual([p[:2] for p in result],[p[:2] for p in vertices])
        self.assertLessEqual(result[1][2],1.7)
        # Existing baseline vertices above the roof safety band are not moved
        # higher; identity remains identity rather than rewriting old geometry.
        self.assertEqual(result[4][2],vertices[4][2])

    def test_worker_clock_restores_frozen_functions(self):
        from render_engine.controlled_v15.effects import worker_clock
        from experiments import story18_clock,blender_story18
        original=story18_clock.interpolate;original2=blender_story18.interpolate
        with worker_clock(snapshot({'smoke_density_scale':1,'exposure_ev':0,'spread_duration_s':5})):
            self.assertEqual(story18_clock.interpolate(10),8)
            self.assertEqual(blender_story18.interpolate(10),8)
        self.assertIs(story18_clock.interpolate,original)
        self.assertIs(blender_story18.interpolate,original2)

    def test_controlled_verifier_keeps_records_and_rejects_wrong_clock(self):
        from render_engine.controlled_v15.effects import verify_frames
        settings=snapshot({'smoke_density_scale':1,'exposure_ev':0,'spread_duration_s':5})
        record={'request':{'seconds':10},'story18_clock':{'progress_seconds':8,'controlled_parameters':settings}}
        before=deepcopy(record)
        with patch('experiments.story18_contract.verify_frames') as original:
            verify_frames(settings,None,[record],[],{})
            self.assertEqual(record,before)
            self.assertNotEqual(original.call_args.args[1][0]['story18_clock']['progress_seconds'],8)
            record['story18_clock']['progress_seconds']=7
            with self.assertRaises(ValueError):verify_frames(settings,None,[record],[],{})
            self.assertEqual(original.call_count,1)

    def test_emission_multiplier_is_applied_and_does_not_accumulate(self):
        from render_engine.controlled_v15.effects import FireControls
        class Collection(dict):
            def __iter__(self):return iter(self.values())
        class Scene(dict): pass
        scene=Scene();scene.objects=Collection({'A2_HypotheticalRoof':NS(type='MESH',hide_render=True,data=NS(vertices=[NS(co=NS(z=1.85))]))})
        materials=Collection()
        for name in ('A2_CF_body','A2_CF_body.001','A2_CF_flame','A2_R3_tongue'):
            materials[name]=NS(name=name,node_tree=NS(nodes={'EmissionEnvelope':NS(outputs=[NS(default_value=2.)])}))
        settings=snapshot({'smoke_density_scale':1,'exposure_ev':0,'fire_emission_scale':1.5})
        controls=FireControls(scene,materials,settings)
        controls.apply();controls.apply()
        self.assertEqual([m.node_tree.nodes['EmissionEnvelope'].outputs[0].default_value for m in materials],[3.]*4)
        self.assertEqual(json.loads(scene['controlled_fire_json'])['emission_materials'],4)

    def test_strict_bounds_steps_and_types(self):
        for patch in ({'smoke_density_scale': .74}, {'smoke_density_scale': 1.01},
                      {'exposure_ev': .6}, {'exposure_ev': True},
                      {'exposure_ev': float('nan')}, {'extra': 1}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                parameters({'smoke_density_scale': 1, 'exposure_ev': 0, **patch})

    def test_snapshot_deterministic_and_tampering_rejected(self):
        p = {'smoke_density_scale': 1, 'exposure_ev': 0}
        a = snapshot(p)
        self.assertEqual(a, snapshot(dict(reversed(list(p.items())))))
        changed = deepcopy(a)
        changed['parameters']['exposure_ev'] = .1
        with self.assertRaises(ValueError): validate_snapshot(changed)

    def test_material_values_apply_without_accumulation(self):
        class Scene(dict): pass
        scene = Scene(a2_v15_clock_json='{}')
        scene.view_settings = NS(exposure=.2)
        sockets = []
        materials = {}
        for name, names in TARGETS.items():
            nodes = {}
            for node in names:
                socket = NS(default_value=2.0, is_linked=False)
                sockets.append(socket)
                nodes[node] = NS(operation='MULTIPLY', inputs=[None, socket])
            materials[name] = NS(use_nodes=True, node_tree=NS(nodes=nodes))
        controls = MaterialControls(scene, materials, snapshot({'smoke_density_scale': 1.25, 'exposure_ev': -.3}))
        for _ in range(3): controls.apply()
        self.assertEqual([s.default_value for s in sockets], [2.5] * 6)
        self.assertAlmostEqual(scene.view_settings.exposure, -.1)
        self.assertEqual(json.loads(scene['a2_v15_clock_json'])['controlled_parameters'], controls.settings)
        sockets[0].is_linked = True
        with self.assertRaises(ValueError): MaterialControls(scene, materials, controls.settings)

    def test_missing_material_fails_closed(self):
        scene = NS(view_settings=NS(exposure=0))
        with self.assertRaises(ValueError): MaterialControls(scene, {}, snapshot({'smoke_density_scale': 1, 'exposure_ev': 0}))

    def test_preflight_operation_logs_success_and_failure_without_payload(self):
        from render_engine.jobs import operation_logging as log
        body = {'room_id': 'Room8', 'style_preset': 'v15_controlled', 'preset': 'story18',
                'camera_mode': 'storyboard', 'baseline_id': room_v15_service.BASELINE,
                'parameters': {'smoke_density_scale': 1, 'exposure_ev': 0}}
        captured = []
        def emit(event, **fields):
            captured.append({**log.current_context(), **fields, 'event': event})
        with patch.object(log, 'emit', side_effect=emit), log.bind_context(trace_id='controls-test'):
            room_v15_service.controlled_preflight(body)
            with self.assertRaises(ValueError): room_v15_service.controlled_preflight({**body, 'parameters': {}})
        terminal = [e for e in captured if e['event'] in ('success', 'failure')]
        self.assertEqual([e['event'] for e in terminal], ['success', 'failure'])
        for event in terminal:
            self.assertEqual(event['operation'], 'room.api.v15_controlled')
            self.assertEqual(event['trace_id'], 'controls-test')
            self.assertGreaterEqual(event['duration_ms'], 0)
            self.assertNotIn('parameters', event)

    def test_runner_changes_worker_only_and_preserves_guarded_function(self):
        from experiments import story18_runner
        from render_engine.controlled_v15.runner import derived_execute
        derived = derived_execute(story18_runner)
        self.assertIn('controlled_v15/worker.py', derived.__code__.co_consts)
        self.assertIs(derived.__globals__['supervise'], story18_runner.supervise)
        self.assertIs(derived.__globals__['gpu_lock'], story18_runner.gpu_lock)
        self.assertIs(derived.__globals__['verify_frames'], story18_runner.verify_frames)


class ControlledAPI(JobsFixture):
    def test_preflight_never_submits_or_resolves_assets(self):
        body = {**self.payload, 'style_preset': 'v15_controlled', 'preset': 'story18',
                'camera_mode': 'storyboard', 'baseline_id': room_v15_service.BASELINE,
                'confirm_render': False, 'parameters': {'smoke_density_scale': 1.2, 'exposure_ev': .1}}
        with patch.object(room_job_service, 'submit') as submit, patch.object(room_job_service.repository, 'resolve') as resolve:
            response = self.client.post('/api/room-jobs/controlled-preflight', json=body)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()['creates_task'])
        self.assertEqual(response.json()['parameter_snapshot'], snapshot(body['parameters']))
        self.assertTrue(response.headers.get('x-request-id'))
        submit.assert_not_called(); resolve.assert_not_called()

    def test_fixed_profile_rejects_parameters(self):
        self.assertEqual(self.post({**self.payload, 'parameters': {'smoke_density_scale': 1, 'exposure_ev': 0}}).status_code, 422)
