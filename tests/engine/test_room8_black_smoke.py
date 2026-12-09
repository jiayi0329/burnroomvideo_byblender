"""Smoke-only preset regression, CPU/mock nodes; not visual acceptance."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock

from experiments.continuous_field import field_from_config
from experiments.visual_state import geometry,validate
from experiments.conflagration_material import build_material,update_material
from render_engine.jobs.operation_logging import bind_context,JsonlSink

ROOT=Path(__file__).resolve().parents[2]


class BlackSmokeTests(unittest.TestCase):
    def setUp(self):
        self.old=json.loads((ROOT/'configs/experiments/room8_continuous_a_v07.json').read_text())
        self.new=json.loads((ROOT/'configs/experiments/room8_continuous_a_v08_black_smoke.json').read_text())
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.context=bind_context(trace_id='v08-smoke-offline',sink=JsonlSink(Path(self.temp.name)))
        self.context.__enter__();self.addCleanup(self.context.__exit__,None,None,None)

    def test_only_four_effective_smoke_controls_change(self):
        old=deepcopy(self.old);new=deepcopy(self.new)
        for c in (old,new):
            c.pop('experiment_id');c.pop('implementation_status')
        changed={k for k in old['conflagration'] if old['conflagration'][k]!=new['conflagration'][k]}
        self.assertEqual(changed,{'smoke_color','smoke_scatter_density','smoke_absorption_density','layer_absorption_density'})
        for key in changed:new['conflagration'][key]=old['conflagration'][key]
        self.assertEqual(old,new)

    def test_geometry_propagation_and_roof_remain_identical(self):
        ring=[[-1.5,-1.5],[1.5,-1.5],[1.5,1.5],[-1.5,1.5]]
        old=field_from_config(self.old,ring,[0,0]);new=field_from_config(self.new,ring,[0,0])
        self.assertEqual(old,new)
        for t in (0,1,3,6,9,12):
            with self.subTest(seconds=t):self.assertEqual(geometry(old,ring,self.old,t),geometry(new,ring,self.new,t))

    def shader(self,config,kind):
        bpy=MagicMock();material=MagicMock();bpy.data.materials.new.return_value=material;nodes=[]
        def make(code):
            n=MagicMock();n.bl_idname=code;sockets={};outputs={}
            n.inputs.__getitem__.side_effect=lambda key:sockets.setdefault(key,MagicMock())
            n.outputs.__getitem__.side_effect=lambda key:outputs.setdefault(key,MagicMock())
            nodes.append(n);return n
        material.node_tree.nodes.new.side_effect=make
        material.node_tree.nodes.__getitem__.side_effect=lambda key:next(n for n in nodes if n.name==key)
        result,controls=build_material(bpy,'offline',config,kind)
        return result,controls,nodes

    def test_absorption_and_color_reach_real_shader_inputs(self):
        for kind,absorption in [('smoke',1.8),('layer',1.5)]:
            material,controls,nodes=self.shader(self.new,kind);update_material(material,controls,self.new,kind,9)
            self.assertEqual(controls['density'].default_value,.10)
            self.assertEqual(controls['absorption'].default_value,absorption)
            scatter=next(n for n in nodes if n.bl_idname=='ShaderNodeVolumeScatter')
            self.assertEqual(scatter.inputs['Color'].default_value,[.006,.007,.009,1])
            self.assertNotIn('emission',controls)
            self.assertNotIn('ShaderNodeVolumePrincipled',[n.bl_idname for n in nodes])

    def test_fire_controls_identical_at_all_stages(self):
        for kind in ('flame','body'):
            m1,c1,n1=self.shader(self.old,kind);m2,c2,n2=self.shader(self.new,kind)
            self.assertEqual([n.bl_idname for n in n1],[n.bl_idname for n in n2])
            self.assertEqual(m1.__setitem__.call_args_list,m2.__setitem__.call_args_list)
            for t in (0,1,3,6,9,12):
                update_material(m1,c1,self.old,kind,t);update_material(m2,c2,self.new,kind,t)
                self.assertEqual(c1['density'].default_value,c2['density'].default_value)
                self.assertEqual(c1['emission'].default_value,c2['emission'].default_value)

    def test_opacity_increase_keeps_noise_floor_and_distinct_layer(self):
        old=self.old['conflagration'];new=self.new['conflagration']
        self.assertEqual(new['smoke_density_floor'],old['smoke_density_floor'])
        self.assertEqual(new['noise_scale'],old['noise_scale'])
        self.assertLess(new['smoke_scatter_density'],old['smoke_scatter_density'])
        self.assertGreater(new['smoke_absorption_density'],old['smoke_absorption_density'])
        self.assertLess(new['layer_absorption_density'],new['smoke_absorption_density'])

    def test_render_and_production_flags_remain_closed(self):
        validate(self.new)
        self.assertFalse(self.new['render_authorized']);self.assertFalse(self.new['integration']['production_api_enabled'])
        self.assertEqual(self.old['asset_binding'],self.new['asset_binding'])
        self.assertEqual(self.old['experimental_quality'],self.new['experimental_quality'])


if __name__=='__main__':unittest.main()
