"""V10 CPU density and mocked Blender adapter; not visual acceptance."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock
from experiments.continuous_field import field_from_config
from experiments.smoke_volume_field import controls,density_grid,summary,atlas_pixels,carrier_mesh
from experiments.blender_smoke_field import material,attach
from render_engine.jobs.operation_logging import bind_context,JsonlSink

ROOT=Path(__file__).resolve().parents[2]


class SmokeFieldTests(unittest.TestCase):
    def setUp(self):
        self.config=json.loads((ROOT/'configs/experiments/room8_continuous_a_v10_merged_smoke.json').read_text(encoding='utf-8'))
        self.ring=[[-2,-2],[2,-2],[2,0],[.6,0],[.6,2],[-2,2]]
        self.field=field_from_config(self.config,self.ring,[-1,0])
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        context=bind_context(trace_id='merged-smoke-offline',sink=JsonlSink(Path(self.temp.name)))
        context.__enter__();self.addCleanup(context.__exit__,None,None,None)

    def grid(self,t=9,c=None):return density_grid(self.field,self.ring,c or self.config,t)

    def test_fire_camera_light_assets_and_v09_controls_unchanged(self):
        old=json.loads((ROOT/'configs/experiments/room8_continuous_a_v09_billow_smoke.json').read_text(encoding='utf-8'))
        new=deepcopy(self.config);new.pop('merged_smoke')
        for c in (old,new):c.pop('experiment_id');c.pop('implementation_status')
        self.assertEqual(old,new);self.assertFalse(new['render_authorized'])

    def test_density_saturates_and_boundary_is_empty(self):
        g=self.grid();nx,ny,nz=g['dimensions']
        self.assertGreater(max(g['values']),.1)
        self.assertTrue(all(0<=v<=1 for v in g['values']))
        for k in range(nz):
            for xy,allowed in enumerate(g['xy_mask']):
                if not allowed:self.assertEqual(g['values'][k*nx*ny+xy],0)

    def test_absolute_time_and_no_smoke_modes(self):
        a=summary(self.grid());self.grid(3)
        self.assertEqual(a,summary(self.grid()))
        self.assertEqual(max(self.grid(0)['values']),0)
        for mode in ('none','flame'):
            c=deepcopy(self.config);c['visual']['mode']=mode
            self.assertEqual(max(self.grid(c=c)['values']),0)

    def test_continuous_time_has_no_object_birth_jump(self):
        a=self.grid(6);b=self.grid(6.001)
        mean=sum(abs(x-y) for x,y in zip(a['values'],b['values']))/len(a['values'])
        self.assertLess(mean,.002)

    def test_atlas_data_layout_and_slice_boundary(self):
        g=self.grid();rgba=atlas_pixels(g);nx,ny,nz=g['dimensions']
        self.assertEqual(len(rgba),nx*ny*nz*4)
        for i in (0,nx*ny-1,nx*ny,len(g['values'])-1):
            self.assertEqual(list(rgba[4*i:4*i+4]),[g['values'][i]]*3+[1.])

    def test_roi_connected_in_late_density_support(self):
        report=summary(self.grid())
        self.assertGreater(report['largest_component_fraction'],.95)
        self.assertEqual(report['representation'],'single_merged_density_field')

    def test_roof_display_independent_of_smoke(self):
        ref=self.grid()['values']
        for mode in ('full','cutaway','outline'):
            c=deepcopy(self.config);c['visual']['roof_mode']=mode
            self.assertEqual(ref,self.grid(c=c)['values'])

    def test_closed_carrier_for_both_polygon_windings(self):
        for ring in (self.ring,list(reversed(self.ring))):
            mesh=carrier_mesh(ring,[[-2,-2,-1],[2,2,2]])
            edges={};directed={}
            for f in mesh['faces']:
                for a,b in zip(f,f[1:]+f[:1]):
                    key=tuple(sorted((a,b)));edges[key]=edges.get(key,0)+1
                    directed[(a,b)]=directed.get((a,b),0)+1
            self.assertTrue(all(v==2 for v in edges.values()))
            self.assertTrue(all(directed.get((b,a),0)==v for (a,b),v in directed.items()))

    def test_bad_parameters_and_resource_budget_rejected(self):
        for key,value in [('voxel_m',float('nan')),('kernel_width',5),('max_voxels',1),('smoothing_passes',8)]:
            c=deepcopy(self.config);c['merged_smoke'][key]=value
            with self.assertRaises(ValueError):self.grid(c=c)

    def mock_bpy(self):
        bpy=MagicMock();mat=MagicMock();bpy.data.materials.new.return_value=mat;nodes=[]
        def make(code):
            n=MagicMock();n.bl_idname=code;inputs={};outputs={}
            n.inputs.__getitem__.side_effect=lambda k:inputs.setdefault(k,MagicMock())
            n.outputs.__getitem__.side_effect=lambda k:outputs.setdefault(k,MagicMock())
            nodes.append(n);return n
        mat.node_tree.nodes.new.side_effect=make
        mat.node_tree.nodes.__getitem__.side_effect=lambda k:next(n for n in nodes if n.name==k)
        return bpy,mat,nodes

    def test_shader_samples_same_float_atlas_with_z_interpolation(self):
        bpy,mat,nodes=self.mock_bpy();image=MagicMock()
        material(bpy,self.config,self.grid(),image)
        samples=[n for n in nodes if n.bl_idname=='ShaderNodeTexImage']
        self.assertEqual(len(samples),2)
        self.assertTrue(all(n.image is image and n.interpolation=='Linear' for n in samples))
        self.assertIn('InterpolatedDensity',[n.name for n in nodes])
        self.assertNotIn('ShaderNodeObjectInfo',[n.bl_idname for n in nodes])
        self.assertNotIn('RadialDistance',[n.name for n in nodes])

    def test_one_volume_object_updated_at_jump_time_and_logged(self):
        bpy,mat,nodes=self.mock_bpy();scene={};image=bpy.data.images.new.return_value
        image.name='test-density';image.size=[25,400];mat.name='test-material'
        update=attach(bpy,MagicMock(),scene,self.field,self.ring,self.config)
        bpy.data.objects.new.assert_called_once()
        output=next(n for n in nodes if n.name=='MergedOutput');output.inputs['Volume'].is_linked=True
        update(9);report=json.loads(scene['a2_billow_smoke_json'])
        self.assertEqual(report['smoke_objects'],1)
        self.assertTrue(report['volume_output_connected']);self.assertTrue(report['old_bulk_smoke_hidden'])
        self.assertEqual(image.colorspace_settings.name,'Non-Color')
        self.assertEqual(image.pixels.foreach_set.call_count,2)
        lines=[json.loads(line) for p in Path(self.temp.name).glob('*.jsonl') for line in p.read_text(encoding='utf-8').splitlines()]
        self.assertTrue(any(v.get('trace_id')=='merged-smoke-offline' and v.get('stage')=='merge_density_grid' for v in lines))


if __name__=='__main__':unittest.main()
