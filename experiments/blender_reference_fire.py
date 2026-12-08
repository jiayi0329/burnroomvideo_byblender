"""V13 restoration, not another fire generator. No render or launch CLI."""
import hashlib
import inspect
import json
import struct
from pathlib import Path
from experiments.conflagration import smooth
from render_engine.jobs.operation_logging import traced

ROOT=Path(__file__).resolve().parents[1]


def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def mesh_digest(vertices,faces):
    """Hash Blender float32 coordinates and polygon order, not double JSON."""
    result=hashlib.sha256()
    for vertex in vertices:result.update(struct.pack('<3f',*vertex))
    for face in faces:
        result.update(struct.pack('<I',len(face)))
        result.update(struct.pack('<'+'I'*len(face),*face))
    return result.hexdigest()


@traced('room.reference_fire','verify_selected_reference')
def validate(p):
    if p['render_authorized'] is not False or p['v12_bands_enabled'] is not False:
        raise ValueError('Restoration config must remain closed and without V12')
    if p['transition_start_s']!=4 or p['transition_end_s']!=7:
        raise ValueError('Only the proposed 4..7s transition is configured')
    reference=ROOT/p['reference_fire_config'];current=ROOT/p['current_smoke_config']
    if sha(reference)!=p['reference_fire_sha256'] or sha(current)!=p['current_smoke_sha256']:
        raise ValueError('Reference/current preset changed')
    a,b=read(reference),read(current)
    smoke_only={'upper_smoke','ceiling_coverage','experiment_id','implementation_status','edge_smoke','billowing_smoke'}
    if any(a.get(k)!=b.get(k) for k in set(a)|set(b) if k not in smoke_only):
        raise ValueError('Reference fire/scene controls differ from smoke preset')
    for name,expected in p['fire_source_sha256'].items():
        if sha(ROOT/name)!=expected:raise ValueError('Selected fire source changed')


def weights(p,seconds):
    if not 0<=seconds<=12:raise ValueError('Outside proposed 12s timeline')
    late=smooth((seconds-p['transition_start_s'])/(p['transition_end_s']-p['transition_start_s']))
    return 1-late,late


@traced('room.reference_fire','construct_restoration')
def construct(snapshot,recipe_path,placement_path,restoration_path):
    path=Path(restoration_path).resolve()
    if snapshot['guards'].get(str(path))!=sha(path):raise ValueError('Restoration profile must be guarded')
    p=read(path);validate(p)
    from experiments.blender_r3_front_fire import construct as construct_early
    scene,early=construct_early(snapshot,recipe_path,placement_path)
    # The accepted adapter wraps the ORIGINAL absolute-time V09 evaluator. Do
    # not regenerate reference fire with a replacement algorithm or V12 bands.
    original=inspect.getclosurevars(early).nonlocals.get('apply_effect')
    if not callable(original):raise ValueError('Accepted adapter no longer exposes frozen evaluator')
    return scene,attach(scene,early,original,p)


def weight_material(mat,weight):
    for name in ('DensityEnvelope','EmissionEnvelope'):
        n=mat.node_tree.nodes.get(name)
        if n:n.outputs[0].default_value*=weight


@traced('room.reference_fire','attach_early_late_transition')
def attach(scene,early,original,p):
    import bpy
    body=bpy.data.objects['A2_body'];early_material=body.data.materials[0]
    reference_material=bpy.data.materials['A2_CF_body']
    mesh=bpy.data.meshes.new('A2_V13_EarlyConnector');mesh.materials.append(early_material)
    connector=bpy.data.objects.new(mesh.name,mesh);scene.collection.objects.link(connector);connector.hide_render=True
    legacy_fire=[bpy.data.materials[n] for n in ('A2_CF_body','A2_CF_flame','A2_R3_tongue')]
    def apply(seconds):
        early_weight,late_weight=weights(p,seconds)
        # Restore bindings first so jumping backwards after a late frame cannot
        # accidentally apply early controls to the reference material.
        body.data.materials[0]=early_material;early(seconds)
        smoke=scene['a2_billow_smoke_json'];connector.hide_render=True
        if late_weight>0:
            if early_weight>0:
                mesh.clear_geometry();mesh.from_pydata([tuple(v.co) for v in body.data.vertices],[],
                    [tuple(f.vertices) for f in body.data.polygons]);mesh.update();connector.hide_render=not bool(mesh.polygons)
                weight_material(early_material,early_weight)
            original(seconds) # SAME global time, never restart on camera change.
            body.data.materials[0]=reference_material
            for mat in legacy_fire:weight_material(mat,late_weight)
            for obj in scene.objects:
                if obj.name.startswith('A2_V11_Tongues_'):
                    if early_weight==0:obj.hide_render=True
                    else:weight_material(obj.data.materials[0],early_weight)
            if scene['a2_billow_smoke_json']!=smoke:raise ValueError('Reference restoration changed smoke state')
        scene['a2_v13_reference_fire_json']=json.dumps({'seconds':seconds,'early_weight':early_weight,'reference_weight':late_weight,
            'reference_image_sha256':p['reference_image_sha256'],'current_smoke_retained':True,
            'v12_bands_enabled':False,'visual_approved':False})
    def frame_change(current,*args):apply((current.frame_current-1+current.frame_subframe)/current.render.fps)
    handlers=bpy.app.handlers.frame_change_pre;matches=[]
    for i,h in enumerate(handlers):
        if h.__module__!='experiments.blender_visual' or h.__name__!='frame_change':continue
        if any(c.cell_contents is early for c in h.__closure__ or ()):matches.append(i)
    if len(matches)!=1:raise ValueError('Exactly one accepted frame callback required')
    frame_change.__module__='experiments.blender_visual';handlers[matches[0]]=frame_change
    apply(0)
    return apply
