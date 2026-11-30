"""CPU synthetic grids and mock nodes; no real VDB or renderer invoked."""
import ast
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import MagicMock

from experiments.mantaflow_diagnostics import (analyze_fields,components,diagnostic_recipes,field_overlap,scalar_stats,temperature_relationship,validate_abc_request,verify_abc_controls)
from experiments.blender_mantaflow_diagnostics import diagnostic_material
from render_engine.jobs.operation_logging import bind_context,JsonlSink

ROOT=Path(__file__).resolve().parents[2]


class DiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.ctx=bind_context(trace_id='mf-field-offline',sink=JsonlSink(Path(self.temp.name)))
        self.ctx.__enter__();self.addCleanup(self.ctx.__exit__,None,None,None)
        self.dims=(2,2,6);self.bounds=[[0,0,0],[2,2,3]]

    def test_scalar_missing_zero_and_nonfinite(self):
        self.assertFalse(scalar_stats(None)['available']);self.assertFalse(scalar_stats([])['available'])
        self.assertEqual(scalar_stats([0,0])['positive_count'],0)
        self.assertEqual(scalar_stats([0,.1,.2,.3])['active_p50'],.2)
        with self.assertRaises(ValueError):scalar_stats([float('nan')])

    def test_temperature_derived_relation_and_old_clamp(self):
        f=[0,.2,.5,1];t=[0,1,1.75,3]
        r=temperature_relationship(f,t,.5,3)
        self.assertAlmostEqual(r['formula_max_abs_error'],0)
        self.assertEqual(r['old_maprange_from_0_to_1_clamped_high_fraction'],1)
        self.assertFalse(temperature_relationship(f,None,.5,3)['available'])

    def test_overlap_denominators(self):
        r=field_overlap([1,1,0],[0,1,1]);self.assertEqual(r['fraction_of_flame_inside_smoke'],.5)
        self.assertAlmostEqual(r['positive_jaccard'],1/3)

    def test_component_indexing_does_not_wrap_rows(self):
        self.assertEqual(components([0,1,1,0],(2,2,1),.1)['connected_components'],2)
        self.assertEqual(components([1,1,1,0],(2,2,1),.1)['connected_components'],1)

    def test_height_and_roof_footprint(self):
        d=[0.]*24;f=[0.]*24;d[0]=.1;d[16]=.2;d[17]=.3;f[0]=.4
        r=analyze_fields(self.dims,self.bounds,2.5,.2,f,d)
        self.assertEqual(r['near_roof']['occupied_xy_area_m2'],2)
        self.assertEqual(r['density_by_height'][4]['positive_voxels'],2)
        self.assertAlmostEqual(r['density_by_height'][4]['z_center_m'],2.25)
        self.assertFalse(r['near_roof']['velocity_available'])
        self.assertFalse(r['temperature']['available'])

    def test_velocity_and_above_roof_are_reported_not_assumed(self):
        d=[0.]*24;d[16]=.5;d[20]=.25;f=[0.]*24;velocity=[0.]*72;velocity[48:51]=[3,4,2]
        r=analyze_fields(self.dims,self.bounds,2.4,.2,f,d,velocity=velocity)
        self.assertEqual(r['near_roof']['density_weighted_horizontal_speed'],5)
        self.assertAlmostEqual(r['density_sum_fraction_above_roof'],1/3)

    def test_grid_shape_mismatch_stops(self):
        with self.assertRaises(ValueError):analyze_fields(self.dims,self.bounds,2.4,.2,[0],[0])

    def test_proposals_keep_controls_and_combined_closed(self):
        p=diagnostic_recipes();self.assertEqual(p['common']['times_s'],[6]);self.assertFalse(p['common']['gpu_authorized'])
        self.assertFalse(p['D']['prepared']);self.assertFalse(p['cycles']['default_included'])
        self.assertEqual(p['A']['emission'],p['C']['emission']);self.assertEqual(p['B']['emission'],0)

    def test_abc_request_refuses_scope_or_quality_expansion(self):
        from copy import deepcopy
        request={'modes':['A','B','C'],'seconds':6,'frame':73,'resolution':[640,360],'samples':64,'tile_size':'8','volume_steps':64,
                 'rebake':False,'combined':False,'cycles':False,'gpu_authorized':False,'timeout_s':120,'rss_limit_mib':1536,'threads':4}
        self.assertIs(validate_abc_request(request),request)
        for key,value in [('modes',['A','B','C','D']),('seconds',3),('tile_size','2'),('rebake',True),('timeout_s',600),('gpu_authorized',1)]:
            candidate=deepcopy(request);candidate[key]=value
            with self.subTest(key=key):
                with self.assertRaises(ValueError):validate_abc_request(candidate)

    def test_scene_control_comparison_allows_only_material_changes(self):
        from copy import deepcopy
        a={k:{} for k in ('engine','resolution','eevee','view','camera','lights','world_nodes','roof')};a['materials']=['old']
        b=deepcopy(a);b['materials']=['new'];verify_abc_controls(a,b)
        for key in ('camera','view','lights','eevee','world_nodes','roof'):
            b=deepcopy(a);b[key]={'changed':True}
            with self.subTest(key=key):
                with self.assertRaises(ValueError):verify_abc_controls(a,b)

    def test_abc_worker_has_render_but_no_bake_or_save(self):
        tree=ast.parse((ROOT/'experiments/mantaflow_abc_worker.py').read_text())
        calls=[ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n,ast.Call)]
        self.assertIn('bpy.ops.render.render',calls)
        self.assertFalse(any('ops.fluid' in v or 'save_as' in v for v in calls))
        self.assertIn('validate_abc_request',calls);self.assertIn('verify_abc_controls',calls)

    def material(self,mode):
        created=[];links=[]
        def socket(name=''):return SimpleNamespace(name=name,default_value=None)
        def new(code):
            if code=='ShaderNodeVolumeInfo':inputs={};outputs={k:socket(k) for k in ('Flame','Density','Temperature')}
            elif code=='ShaderNodeVolumePrincipled':
                inputs={k:socket(k) for k in ('Density Attribute','Color Attribute','Temperature Attribute','Blackbody Intensity','Density','Emission Strength','Color','Emission Color')};outputs={'Volume':socket('Volume')}
            elif code=='ShaderNodeOutputMaterial':inputs={'Volume':socket('out Volume')};outputs={}
            elif code=='ShaderNodeMath':inputs={0:socket(),1:socket()};outputs={0:socket()}
            elif code=='ShaderNodeMapRange':inputs={k:socket(k) for k in ('From Min','From Max','To Min','To Max','Value')};outputs={'Result':socket('Result')}
            else:inputs={'Temperature':socket('Blackbody Temperature')};outputs={0:socket()}
            n=SimpleNamespace(bl_idname=code,inputs=inputs,outputs=outputs);created.append(n);return n
        m=SimpleNamespace(node_tree=SimpleNamespace(nodes=SimpleNamespace(clear=lambda:None,new=new),links=SimpleNamespace(new=lambda a,b:links.append((a,b)))))
        bpy=SimpleNamespace(data=SimpleNamespace(materials=SimpleNamespace(new=lambda name:m)))
        diagnostic_material(bpy,mode);return created,links

    def test_A_has_no_density_or_temperature_input(self):
        nodes,links=self.material('A');v=next(n for n in nodes if n.bl_idname=='ShaderNodeVolumePrincipled')
        self.assertEqual(v.inputs['Density'].default_value,0)
        self.assertFalse(any(a.name=='Temperature' for a,b in links))
        self.assertTrue(any(a.name=='Flame' for a,b in links))

    def test_B_has_density_without_emission_link(self):
        nodes,links=self.material('B');v=next(n for n in nodes if n.bl_idname=='ShaderNodeVolumePrincipled')
        self.assertEqual(v.inputs['Emission Strength'].default_value,0)
        self.assertFalse(any(b is v.inputs['Emission Strength'] for a,b in links))
        self.assertTrue(any(a.name=='Density' for a,b in links))

    def test_C_uses_flame_artistic_temperature_not_unverified_units(self):
        nodes,links=self.material('C');mapping=next(n for n in nodes if n.bl_idname=='ShaderNodeMapRange')
        self.assertEqual(mapping.inputs['To Min'].default_value,1000)
        self.assertTrue(any(a.name=='Flame' and b is mapping.inputs['Value'] for a,b in links))

    def test_combined_material_rejected(self):
        with self.assertRaises(ValueError):diagnostic_material(None,'D')

    def test_inspector_has_no_bake_render_or_save_operator(self):
        source=(ROOT/'experiments/mantaflow_inspect_worker.py').read_text();tree=ast.parse(source)
        calls=[ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n,ast.Call)]
        self.assertFalse(any('bake' in v or 'ops.render' in v or 'save_' in v for v in calls))
        self.assertIn('bpy.ops.wm.open_mainfile',calls)

    def test_statistics_have_correlated_operation_events(self):
        analyze_fields(self.dims,self.bounds,2.4,.2,[0.]*24,[0.]*24)
        events=[json.loads(line) for p in Path(self.temp.name).glob('*.jsonl') for line in p.read_text().splitlines()]
        self.assertTrue(any(e['event']=='success' and e['trace_id']=='mf-field-offline' for e in events))


if __name__=='__main__':unittest.main()
