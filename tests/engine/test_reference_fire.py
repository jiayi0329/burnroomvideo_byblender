"""Reference identity and early/late restoration, without Blender or GPU."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as N
import unittest
from unittest.mock import MagicMock,patch
from experiments.blender_reference_fire import validate,weights,weight_material,attach,mesh_digest
from render_engine.jobs.operation_logging import bind_context,JsonlSink

ROOT=Path(__file__).resolve().parents[2]

class ReferenceFireTests(unittest.TestCase):
    def setUp(self):
        self.p=json.loads((ROOT/'configs/experiments/room8_reference_fire_v13.json').read_text(encoding='utf-8'))
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        ctx=bind_context(trace_id='reference-fire-offline',sink=JsonlSink(Path(self.tmp.name)));ctx.__enter__();self.addCleanup(ctx.__exit__,None,None,None)
        # Validate the package's pinned byte stream, not checkout-dependent
        # CRLFs. Production validation still hashes EXACT staged bytes.
        from experiments.story18_package import source_bytes
        m=json.loads((ROOT/'configs/experiments/room8_v15_baseline.json').read_text(encoding='utf-8'))
        self.staged=Path(self.tmp.name)/'code'
        for name in (self.p['reference_fire_config'],self.p['current_smoke_config'],*self.p['fire_source_sha256']):
            p=self.staged/name;p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(source_bytes(ROOT/name,m['source_files'][name]))
        root_patch=patch('experiments.blender_reference_fire.ROOT',self.staged);root_patch.start();self.addCleanup(root_patch.stop)

    def test_verified_reference_and_current_smoke_share_fire_controls(self):
        validate(self.p)
        self.assertEqual(self.p['reference_image_sha256'],'0654d5a483626fb4aaf1572d5fa068d27a08165c733c44cd7d9594f9510a7691')

    def test_fixed_time_transition_no_late_attenuation(self):
        self.assertEqual(weights(self.p,3),(1,0));self.assertEqual(weights(self.p,4),(1,0))
        for t in (7,9,12):self.assertEqual(weights(self.p,t),(0,1))
        self.assertEqual(weights(self.p,5.5),(.5,.5))
        for t in (-1,13):
            with self.assertRaises(ValueError):weights(self.p,t)

    def test_changed_fire_source_and_gpu_or_v12_flag_rejected(self):
        for key in ('render_authorized','v12_bands_enabled'):
            p=deepcopy(self.p);p[key]=True
            with self.assertRaises(ValueError):validate(p)
        p=deepcopy(self.p);p['reference_fire_sha256']='0'*64
        with self.assertRaises(ValueError):validate(p)

    def test_modified_staged_reference_bytes_are_still_rejected(self):
        file=self.staged/self.p['reference_fire_config']
        file.write_bytes(file.read_bytes()+b'\n')
        with self.assertRaises(ValueError):validate(self.p)

    def test_original_values_not_multiplied_at_full_reference_weight(self):
        mat=N(node_tree=N(nodes={name:N(outputs=[N(default_value=value)]) for name,value in [('DensityEnvelope',1.1),('EmissionEnvelope',8)]}))
        weight_material(mat,1)
        self.assertEqual(mat.node_tree.nodes['EmissionEnvelope'].outputs[0].default_value,8)

    def test_mesh_digest_checks_shape_and_polygon_order(self):
        vertices=[(0,0,0),(1,0,0),(0,1,0)]
        a=mesh_digest(vertices,[(0,1,2)])
        self.assertNotEqual(a,mesh_digest(vertices,[(2,1,0)]))
        self.assertNotEqual(a,mesh_digest([(0,0,.1),*vertices[1:]],[(0,1,2)]))

    def test_mock_frame_jumps_restore_original_body_and_keep_same_smoke_time(self):
        def material():return N(node_tree=N(nodes={name:N(outputs=[N(default_value=value)]) for name,value in [('DensityEnvelope',1.1),('EmissionEnvelope',8)]}))
        earlymat=material();reference=material();detail=material()
        def mesh():return N(name='test_mesh',materials=[],vertices=[],polygons=[],clear_geometry=MagicMock(),from_pydata=MagicMock(),update=MagicMock())
        body=N(name='A2_body',data=mesh());body.data.materials=[earlymat]
        earlyobj=N(name='A2_V11_Tongues_10000',data=N(materials=[detail]),hide_render=False)
        class Scene(dict):pass
        scene=Scene();scene.objects=[body,earlyobj]
        scene.collection=N(objects=N(link=scene.objects.append))
        calls=[]
        def early(t):
            calls.append(('early',t));scene['a2_billow_smoke_json']=json.dumps({'seconds':t})
            earlyobj.hide_render=False
            for mat in (earlymat,detail):
                mat.node_tree.nodes['DensityEnvelope'].outputs[0].default_value=1.1
                mat.node_tree.nodes['EmissionEnvelope'].outputs[0].default_value=8
        def original(t):
            calls.append(('original',t));scene['a2_billow_smoke_json']=json.dumps({'seconds':t})
            reference.node_tree.nodes['DensityEnvelope'].outputs[0].default_value=1.1
            reference.node_tree.nodes['EmissionEnvelope'].outputs[0].default_value=8
        def handler(current,*args):early(0)
        handler.__module__='experiments.blender_visual';handler.__name__='frame_change'
        handlers=[handler]
        class Objects(dict):
            def new(self,name,data):return N(name=name,data=data,hide_render=False)
        bpy=N(data=N(objects=Objects({'A2_body':body}),materials={'A2_CF_body':reference,'A2_CF_flame':material(),'A2_R3_tongue':material()},
                     meshes=N(new=lambda name:mesh())),app=N(handlers=N(frame_change_pre=handlers)))
        with patch.dict(sys.modules,{'bpy':bpy}):apply=attach(scene,early,original,self.p)
        apply(9);self.assertIs(body.data.materials[0],reference);self.assertTrue(earlyobj.hide_render)
        self.assertEqual(reference.node_tree.nodes['EmissionEnvelope'].outputs[0].default_value,8)
        apply(3);self.assertIs(body.data.materials[0],earlymat);self.assertFalse(earlyobj.hide_render)
        apply(9);self.assertEqual(calls[-2:],[('early',9),('original',9)])
        self.assertEqual(json.loads(scene['a2_v13_reference_fire_json'])['reference_weight'],1)
        # Repeated middle-frame evaluation must reset first, never compound
        # weights; both evaluators receive the same global time.
        for _ in range(2):
            apply(5.5)
            self.assertEqual(calls[-2:],[('early',5.5),('original',5.5)])
            self.assertEqual(reference.node_tree.nodes['EmissionEnvelope'].outputs[0].default_value,4)
            self.assertEqual(detail.node_tree.nodes['EmissionEnvelope'].outputs[0].default_value,4)
            self.assertFalse(earlyobj.hide_render)
        apply(7);self.assertTrue(earlyobj.hide_render)
        self.assertEqual(reference.node_tree.nodes['EmissionEnvelope'].outputs[0].default_value,8)
        apply(4);self.assertIs(body.data.materials[0],earlymat)
        self.assertEqual(json.loads(scene['a2_v13_reference_fire_json'])['reference_weight'],0)
        self.assertEqual(len(handlers),1)

    def test_transition_weights_are_continuous_and_do_not_reset_at_cut(self):
        samples=[weights(self.p,frame/24) for frame in range(72,193)]
        self.assertEqual([b for a,b in samples],sorted(b for a,b in samples))
        self.assertTrue(all(abs(a+b-1)<1e-12 for a,b in samples))
        for t in (4,7):
            self.assertLess(abs(weights(self.p,t+1e-5)[1]-weights(self.p,t-1e-5)[1]),1e-8)
        self.assertEqual(weights(self.p,95/24),(1,0))

    def test_reference_verification_logs_context(self):
        validate(self.p)
        events=[json.loads(l) for p in Path(self.tmp.name).glob('*.jsonl') for l in p.read_text(encoding='utf-8').splitlines()]
        self.assertTrue(any(e.get('trace_id')=='reference-fire-offline' and e.get('event')=='success' for e in events))

if __name__=='__main__':unittest.main()
