"""Independent candidate: R3 lobes above a shallow connected fuel front.

No scan-point ignition, no new GPU entry, no change to selected V09 sources.
"""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path

from experiments.conflagration import smooth
from experiments.visual_composition import patch_layout,local_arrival
from experiments.visual_state import adaptation_style,envelope
from experiments.continuous_field import inside,segment_inside,finite
from render_engine.effects.room_fire_config import tongue_specs,flame_mesh
from render_engine.jobs.operation_logging import traced

ROOT=Path(__file__).resolve().parents[1]


def load_recipe(path):
    recipe=json.loads(Path(path).read_text(encoding='utf-8'))
    base=(ROOT/recipe['base_config']).resolve()
    if not base.is_relative_to(ROOT) or hashlib.sha256(base.read_bytes()).hexdigest()!=recipe['base_sha256']:
        raise ValueError('Frozen V09 preset changed')
    config=json.loads(base.read_text(encoding='utf-8'));controls(recipe)
    return recipe,config


def controls(recipe):
    p=recipe['fire']
    expected={'early_height_m','late_height_m','height_growth_s','growth_start_s','local_rise_s',
              'minimum_xy_scale','connector_height_m','connector_density','connector_emission'}
    if set(p)!=expected or recipe['render_authorized'] is not False:
        raise ValueError('Offline candidate only; unexpected controls')
    if any(not 0<finite(v)<20 for v in p.values()):raise ValueError('Invalid fire parameter')
    if not .25<=p['minimum_xy_scale']<=1 or not p['early_height_m']<p['late_height_m']:
        raise ValueError('Invalid lobe scale')
    if p['connector_height_m']>.12:raise ValueError('Connector must stay below visible flames')
    return p


@traced('room.fire_revision','connected_front_layout')
def layout(field,config,ring=None):
    # Existing irregular coarse patches, not a new emitter at every 0.2m cell.
    c=deepcopy(config);c['conflagration']['detail_count']=16
    result=patch_layout(field,c)
    seed=config['seed']['raw_camera_xyz_m'][:2]
    arrival=local_arrival(field,seed)
    if arrival is None:raise ValueError('Historical seed lacks supported low surface')
    candidates=[]
    for i,j in field.arrival_s:
        cells=((i,j),(i+1,j),(i+1,j+1),(i,j+1))
        if not all(cell in field.arrival_s for cell in cells):continue
        xy=[field.origin[0]+(i+.5)*field.spacing_m,field.origin[1]+(j+.5)*field.spacing_m]
        if math.dist(xy,seed)<=.4:candidates.append(xy)
    style=adaptation_style(config)
    vertices,faces=flame_mesh(tongue_specs(style,22,True),style['quality']['tongue_rings'],style['quality']['tongue_sides'])
    anchor=None
    for xy in sorted(candidates,key=lambda q:math.dist(q,seed)):
        if ring is not None and fit_lobes(vertices,faces,xy,config['seed']['proposed_base_z_m']+.015,
                     .95/max(v[2] for v in vertices),field,ring,3,
                     config['visual']['smoke_lead_s'],.35):
            anchor=xy;break
    if anchor is None:anchor=min(candidates,key=lambda q:math.dist(q,seed)) if candidates else seed
    arrival=local_arrival(field,anchor)
    first={'id':10000,'xy':anchor,'historical_seed_xy':seed,'offset_m':math.dist(anchor,seed),'smoke_after_s':arrival,
           'fire_after_s':arrival+config['visual']['smoke_lead_s']}
    return [first]+[p for p in result if math.dist(p['xy'],seed)>.45]


def fit_lobes(vertices,faces,xy,base,scale_z,field,ring,seconds,delay,minimum,maximum=1):
    # Fuel roots must be on active connected support. Upper tongues may lean over
    # adjacent unburnt ground, but every vertex/edge stays inside Room8 boundary.
    roots=[i for i,v in enumerate(vertices) if abs(v[2])<1e-9]
    for scale in (1,.8,.6,.45,minimum):
        if scale<minimum or scale>maximum:continue
        world=[(xy[0]+v[0]*scale,xy[1]+v[1]*scale,base+v[2]*scale_z) for v in vertices]
        if not all(inside(v[:2],ring) for v in world):continue
        if not all(segment_inside(world[f[i]][:2],world[f[(i+1)%len(f)]][:2],ring) for f in faces for i in range(len(f))):continue
        probes=[world[i][:2] for i in roots]
        # Check root face interiors too, not only a few corner vertices.
        for f in faces:
            if all(i in roots for i in f):
                center=[sum(world[i][k] for i in f)/len(f) for k in (0,1)]
                probes.append(center)
                probes.extend(((world[a][0]+world[b][0])/2,(world[a][1]+world[b][1])/2) for a,b in zip(f,f[1:]+f[:1]))
        if all((a:=local_arrival(field,q)) is not None and a+delay<seconds for q in probes):
            return {'vertices':world,'faces':faces,'xy_fit_scale':scale,'root_points':probes}
    return None


@traced('room.fire_revision','r3_lobes_and_low_connector')
def evaluate(field,ring,config,recipe,seconds,patches=None):
    p=controls(recipe);t=finite(seconds)
    if t<0:raise ValueError('Negative time')
    base=config['seed']['proposed_base_z_m'];roof=config['visual']['roof_z_m']
    style=adaptation_style(config);lead=config['visual']['smoke_lead_s']
    patches=layout(field,config,ring) if patches is None else patches
    connector=envelope(field,ring,t-lead,lambda q:base+.002,
        lambda q:base+.003+p['connector_height_m']*smooth((t-lead-q[2])/.4))
    groups=[]
    for patch in patches:
        age=t-patch['fire_after_s']
        if age<=0:continue
        seed=patch['id'];specs=tongue_specs(style,22 if seed==10000 else 22000+seed,True)
        if 'active_lobe_indices' in patch:
            specs=[specs[i] for i in patch['active_lobe_indices']]
            if not specs:raise ValueError('Placement contains no supported R3 lobes')
        for spec in specs:
            spec['lean']=[v+.055*math.sin(t*2.7+spec['phase']+k) for k,v in enumerate(spec['lean'])]
        vertices,faces=flame_mesh(specs,style['quality']['tongue_rings'],style['quality']['tongue_sides'])
        # Keep R3's relative lobe heights/radii and original Generated material
        # coordinates. A bounded rise establishes a visible small fire, then tall
        # sustained lobes; no eight-second extinction curve or raised fire base.
        growth=smooth((t-p['growth_start_s'])/p['height_growth_s'])
        variation=.88+.12*math.sin(seed*.71+t*1.9)
        height=(p['early_height_m']+(p['late_height_m']-p['early_height_m'])*growth)*smooth(age/p['local_rise_s'])*variation
        height=min(height,roof-base-.15)
        mesh=fit_lobes(vertices,faces,patch['xy'],base+.015,height/max(v[2] for v in vertices),
                       field,ring,t,lead,p['minimum_xy_scale'],patch.get('max_xy_scale',1))
        if mesh:groups.append({'id':seed,'mesh':mesh,'age_s':age,'intensity':smooth(age/p['local_rise_s'])})
    return {'seconds':t,'connector':connector,'tongues':groups,
            'visual_approved':False,'smoke_modified':False}
