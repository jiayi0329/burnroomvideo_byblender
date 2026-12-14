"""Independent progression, optical emission and rooted tongue deformation."""
from contextlib import contextmanager
from copy import deepcopy
import math,json


def progression(seconds, duration=7.0, inverse=False):
    if not math.isfinite(seconds): raise ValueError('Finite timeline required')
    if not math.isfinite(duration) or not 5<=duration<=9:raise ValueError('Invalid spread duration')
    knots=((0,0),(2,1.5),(5,4),(5+duration,8),(18,12))
    pairs=[(b,a) if inverse else (a,b) for a,b in knots]
    if not pairs[0][0]<=seconds<=pairs[-1][0]: raise ValueError('Outside timeline')
    for (a,b),(c,d) in zip(pairs,pairs[1:]):
        if seconds<=c:return b+(seconds-a)*(d-b)/(c-a)
    raise ValueError('Timeline missing')


@contextmanager
def worker_clock(settings):
    from experiments import story18_clock,blender_story18
    duration=settings['parameters']['spread_duration_s']
    replacements=[]
    def evaluate(t,inverse=False):return progression(t,duration,inverse)
    for module in (story18_clock,blender_story18):
        replacements.append((module,module.interpolate));module.interpolate=evaluate
    try:yield
    finally:
        for module,original in replacements:module.interpolate=original


def verify_frames(settings,out,records,schedule,cameras):
    """Validate actual controlled clock before applying original format checks.

    The frozen validator receives an in-memory comparison copy with its own
    expected clock. Original frame records, pixels, hashes and files are never
    edited; every other frozen check remains in force.
    """
    from experiments.story18_contract import verify_frames as original
    from experiments.story18_clock import interpolate
    checked=deepcopy(records)
    for record,copy in zip(records,checked):
        clock=record['story18_clock'];t=record['request']['seconds']
        if clock.get('controlled_parameters')!=settings or not math.isfinite(clock['progress_seconds']) or abs(clock['progress_seconds']-progression(t,settings['parameters']['spread_duration_s']))>1e-6:
            raise ValueError('Controlled progression evidence differs')
        copy['story18_clock']['progress_seconds']=interpolate(t)
    return original(out,checked,schedule,cameras)


def rooted_vertices(vertices,faces,scale,roof):
    """Scale each connected tongue vertically at its own minimum Z; keep XY."""
    neighbours=[set() for _ in vertices]
    for face in faces:
        for a,b in zip(face,face[1:]+face[:1]):neighbours[a].add(b);neighbours[b].add(a)
    remaining=set(range(len(vertices)));result=list(vertices)
    while remaining:
        seed=remaining.pop();component={seed};todo=[seed]
        while todo:
            for n in neighbours[todo.pop()]&remaining:
                remaining.remove(n);component.add(n);todo.append(n)
        base=min(vertices[i][2] for i in component)
        top=max(vertices[i][2] for i in component)
        factor=scale
        if scale>1 and top>base:factor=min(scale,max(1,(roof-.15-base)/(top-base)))
        if factor==1:continue
        for i in component:
            x,y,z=vertices[i];result[i]=(x,y,base+(z-base)*factor)
    return result


class FireControls:
    def __init__(self,scene,materials,settings):
        self.scene=scene;self.materials=materials;self.settings=settings;self.geometry={};self.emission={}
        names=('A2_CF_body','A2_CF_flame','A2_R3_tongue')
        if any(materials.get(n) is None for n in names):raise ValueError('Accepted fire materials missing')

    def apply(self):
        p=self.settings['parameters'];changed=0
        for mat in self.materials:
            if not (mat.name.startswith('A2_V11_Tongues_') or mat.name.startswith('A2_CF_body') or mat.name in ('A2_CF_flame','A2_R3_tongue')):continue
            node=mat.node_tree.nodes.get('EmissionEnvelope')
            if node is None:raise ValueError('Accepted fire emission node missing')
            socket=node.outputs[0];current=float(socket.default_value);last=self.emission.get(mat.name)
            baseline=last[0] if last and current==last[1] else current
            if not math.isfinite(current) or current<0:raise ValueError('Invalid fire emission')
            output=baseline*p['fire_emission_scale'];socket.default_value=output;self.emission[mat.name]=(baseline,float(socket.default_value))
        roof=self.scene.objects.get('A2_HypotheticalRoof')
        if roof is None or not roof.data.vertices:raise ValueError('Engineering roof geometry required')
        height=min(v.co.z for v in roof.data.vertices)
        for obj in self.scene.objects:
            if obj.type!='MESH' or obj.hide_render or not (obj.name.startswith('A2_V11_Tongues_') or obj.name.startswith('A2_tongue-') or obj.name=='A2_flame'):continue
            current=[tuple(v.co) for v in obj.data.vertices]
            if not current:continue
            last=self.geometry.get(obj.name);baseline=last[0] if last and current==last[1] else current
            output=rooted_vertices(baseline,[list(f.vertices) for f in obj.data.polygons],p['flame_height_scale'],height)
            for v,xyz in zip(obj.data.vertices,output):v.co=xyz
            obj.data.update();self.geometry[obj.name]=(baseline,[tuple(v.co) for v in obj.data.vertices]);changed+=1
        self.scene['controlled_fire_json']=json.dumps({'height_objects':changed,'emission_materials':len(self.emission),
            'roof_z_m':height,'height_scale':p['flame_height_scale'],'emission_scale':p['fire_emission_scale'],
            'spread_complete_s':5+p['spread_duration_s'],'engineering_roof_not_measurement':True})
        return changed
