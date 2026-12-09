"""Single connected front guided by later tongue locations, CPU only.

Original guide order is a preference. Already-reached anchors are reported,
not forcibly reignited. Ground and tongue scheduling share one arrival field;
the selected smoke continues to use the original field.
"""
from collections import deque
from copy import deepcopy
import heapq
import math

from experiments.continuous_field import ArrivalField,finite,segment_inside
from experiments.visual_composition import local_arrival,composition
from experiments.visual_state import geometry
from experiments.r3_front_fire import evaluate as early_geometry
from experiments.smoke_billows import packets
from render_engine.jobs.operation_logging import traced


def neighbours(field,ring,cell):
    for dx,dy in ((-1,0),(0,-1),(0,1),(1,0)):
        other=(cell[0]+dx,cell[1]+dy)
        if other in field.arrival_s and segment_inside(field.xy(cell),field.xy(other),ring):yield other


def path_between(field,ring,start,end):
    queue=deque([start]);parents={start:None}
    while queue:
        cell=queue.popleft()
        if cell==end:
            result=[]
            while cell is not None:result.append(cell);cell=parents[cell]
            return result[::-1]
        for other in neighbours(field,ring,cell):
            if other not in parents:parents[other]=cell;queue.append(other)
    raise ValueError('Guide cannot be reached without crossing boundary')


@traced('room.guided_fire','build_shared_arrival_timeline')
def build(original,ring,config,controls,guides):
    if controls['render_authorized'] is not False:raise ValueError('Offline timeline candidate only')
    start=finite(controls['seed_fire_s']);end=finite(controls['complete_fire_s']);gain=finite(controls['branch_delay_gain'])
    if not 0<start<end<=8 or not .1<=gain<=10:raise ValueError('Invalid guided timeline budget')
    if controls['smoke_policy']!='preserve_original_field' or controls['guide_policy']!='existing_early_and_reference_tongue_order':raise ValueError('Unknown guide/smoke policy')
    lead=config['visual']['smoke_lead_s'];seed=min(original.arrival_s,key=lambda c:(original.arrival_s[c],c))
    progress={seed:0.};route_parents={};cursor=seed;walked=0.;rows=[]
    ordered=sorted(guides,key=lambda g:(g['fire_after_s'],g['family'],g['id']))
    for guide in ordered:
        anchor=min(original.arrival_s,key=lambda q:(math.dist(original.xy(q),guide['xy']),q))
        if math.dist(original.xy(anchor),guide['xy'])>original.spacing_m*1.5:raise ValueError('Guide outside supported domain')
        reused=anchor in progress
        route=path_between(original,ring,cursor,anchor)
        for a,b in zip(route,route[1:]):
            walked+=original.spacing_m
            if b not in progress:progress[b]=walked;route_parents[b]=a
        cursor=anchor
        rows.append({'family':guide['family'],'id':guide['id'],'xy':guide['xy'],
            'original_fire_s':guide['fire_after_s'],'anchor_cell':list(anchor),'already_on_reached_route':reused})
    # Voronoi branches attached to the guide spine. Each branch has a strictly
    # earlier parent; future route roots never become independent igniters.
    distances={c:0. for c in progress};owner={c:c for c in progress};parents=dict(route_parents)
    queue=[(0.,c,c) for c in progress];heapq.heapify(queue)
    while queue:
        distance,root,cell=heapq.heappop(queue)
        if distance!=distances[cell] or root!=owner[cell]:continue
        for other in neighbours(original,ring,cell):
            if other in progress:continue
            candidate=distance+original.spacing_m
            if (candidate,root)<(distances.get(other,math.inf),owner.get(other,(math.inf,math.inf))):
                distances[other]=candidate;owner[other]=root;parents[other]=cell
                heapq.heappush(queue,(candidate,root,other))
    if set(distances)!=set(original.arrival_s):raise ValueError('Unreachable branch in original domain')
    raw={c:progress[owner[c]]+distances[c]*gain for c in distances};maximum=max(raw.values())
    if maximum<=0:raise ValueError('Empty spread route')
    arrivals={c:start-lead+(end-start)*v/maximum for c,v in raw.items()}
    field=ArrivalField(original.origin,original.spacing_m,original.allowed,arrivals,parents)
    if any(arrivals[p]>=arrivals[c] for c,p in parents.items()):raise ValueError('Front disconnected in time')
    synchronized=[]
    for guide,row in zip(ordered,rows):
        patch=deepcopy(guide)
        x=(patch['xy'][0]-field.origin[0])/field.spacing_m;y=(patch['xy'][1]-field.origin[1])/field.spacing_m
        i,j=math.floor(x),math.floor(y);cells=((i,j),(i+1,j),(i+1,j+1),(i,j+1))
        if not all(c in field.arrival_s for c in cells):raise ValueError('Guide lacks an interpolated root quad')
        ready=max(field.arrival_s[c] for c in cells)
        patch.update(smoke_after_s=ready,fire_after_s=ready+lead)
        row.update(front_center_fire_s=local_arrival(field,patch['xy'])+lead,
                   root_quad_ready_s=ready+lead,delay_after_front_s=ready-local_arrival(field,patch['xy']))
        synchronized.append(patch)
    return {'fire_field':field,'original_smoke_field':original,'guides':synchronized,'report':rows,
            'rendered':False,'visual_approved':False,'route_length_m':walked,
            'completion_fire_s':max(arrivals.values())+lead}


@traced('room.guided_fire','sample_shared_front_and_tongues')
def sample(plan,ring,config,early_recipe,seconds):
    fire=plan['fire_field'];t=finite(seconds)
    if not 0<=t<=12:raise ValueError('Outside 12-second experiment')
    early=[g for g in plan['guides'] if g['family']=='early']
    late=[g for g in plan['guides'] if g['family']=='reference']
    return {'seconds':t,'ground_and_body':geometry(fire,ring,config,t),
            'early':early_geometry(fire,ring,config,early_recipe,t,early),
            'reference_tongues':composition(fire,ring,config,t,late),
            'base_smoke':packets(plan['original_smoke_field'],ring,config,t),
            'rendered':False,'visual_approved':False}
