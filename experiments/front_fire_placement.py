"""Deterministic scan-supported XY placement. Never raises fire onto furniture."""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path

from experiments.r3_front_fire import layout,local_arrival,adaptation_style,tongue_specs,flame_mesh
from experiments.continuous_field import field_from_config,inside,segment_inside
from experiments.run_visual import projection_hits
from render_engine.jobs.operation_logging import traced


class SurfaceIndex:
    """Broad-phase XY index, then the existing exact triangle projection."""
    def __init__(self,candidate,ceiling):
        self.bins={};self.ceiling=ceiling;self.cache={}
        for face in candidate['geometry']['faces']:
            points=[v[:3] for v in face['corners']]
            lo=[math.floor(min(p[k] for p in points)/.25) for k in (0,1)]
            hi=[math.floor(max(p[k] for p in points)/.25) for k in (0,1)]
            for i in range(lo[0],hi[0]+1):
                for j in range(lo[1],hi[1]+1):self.bins.setdefault((i,j),[]).append(face)
    def hits(self,xy):
        key=tuple(round(x,8) for x in xy)
        if key not in self.cache:
            faces=self.bins.get(tuple(math.floor(x/.25) for x in xy),[])
            self.cache[key]=projection_hits({'geometry':{'faces':faces}},*xy,self.ceiling)
        return self.cache[key]


def footprint(specs,quality,xy,scale):
    vertices,faces=flame_mesh(specs,quality['tongue_rings'],quality['tongue_sides'])
    probes=[]
    for f in faces:
        if all(abs(vertices[i][2])<1e-9 for i in f):
            points=[[xy[k]+vertices[i][k]*scale for k in (0,1)] for i in f]
            probes.extend(points)
            # Dense radial samples, including interiors, not just ring vertices.
            center=[sum(p[k] for p in points)/len(points) for k in (0,1)]
            probes.append(center)
            for a,b in zip(points,points[1:]+points[:1]):
                for fraction in (.25,.5,.75):
                    edge=[a[k]+fraction*(b[k]-a[k]) for k in (0,1)]
                    for radius in (.25,.5,.75,1):probes.append([center[k]+radius*(edge[k]-center[k]) for k in (0,1)])
    return probes


@traced('room.fire_revision','plan_supported_root_positions')
def plan(candidate,config,recipe,max_shift=.8):
    if max_shift!=.8:raise ValueError('Placement search limited to 0.8m')
    ring=candidate['polygon_raw_xy'];seed=config['seed']['raw_camera_xyz_m'][:2]
    field=field_from_config(config,ring,seed);patches=layout(field,config,ring)
    index=SurfaceIndex(candidate,config['display_cut_z_m']);root_z=config['seed']['proposed_base_z_m']+.015
    style=adaptation_style(config);minimum=recipe['fire']['minimum_xy_scale'];moves=[];accepted=[];blocked=[]
    def safe(specs,xy,maximum):
        for scale in (1,.8,.6,.45,minimum):
            if scale>maximum:continue
            for q in footprint(specs,style['quality'],xy,scale):
                if not inside(q,ring) or local_arrival(field,q) is None:return False
                hits=index.hits(q)
                if not hits or not -.001<=root_z-hits[-1]<=.05:return False
        return True
    for original in patches:
        patch=deepcopy(original);xy=patch['xy'];device=22 if patch['id']==10000 else 22000+patch['id']
        specs=tongue_specs(style,device,True)
        if safe(specs,xy,1):
            patch['max_xy_scale']=1;accepted.append(patch);continue
        offsets=sorted(((i*.1,j*.1) for i in range(-8,9) for j in range(-8,9) if math.hypot(i*.1,j*.1)<=max_shift+1e-9),key=lambda d:(math.hypot(*d),d))
        choice=None
        for dx,dy in offsets:
            target=[xy[0]+dx,xy[1]+dy]
            if not segment_inside(xy,target,ring) or local_arrival(field,target) is None:continue
            # Overlapping fire footprints are allowed; identical emitter centres
            # are not. A 35cm exclusion would forbid useful adjacent safe roots.
            if any(math.dist(target,p['xy'])<.15 for p in accepted):continue
            for maximum in (1,.8,.6,.45,minimum):
                if safe(specs,target,maximum):choice=(target,maximum,list(range(len(specs))));break
                # Retain original R3 lobes individually when an entire four-lobe
                # cluster cannot stand on the narrow supported floor. Never
                # squeeze the whole group below the minimum width or lift it.
                valid=[i for i,spec in enumerate(specs) if safe([spec],target,maximum)]
                if valid:choice=(target,maximum,valid);break
            if choice:break
        if not choice:
            blocked.append(patch['id']);continue
        target,maximum,lobes=choice
        # Fixed position before emission, not a per-frame relocation. Keep the
        # old activation threshold or delay it; never ignite this source earlier.
        arrival=max(original['smoke_after_s'],local_arrival(field,target))
        patch.update(xy=target,max_xy_scale=maximum,active_lobe_indices=lobes,smoke_after_s=arrival,
                     fire_after_s=arrival+config['visual']['smoke_lead_s'])
        accepted.append(patch);moves.append({'id':patch['id'],'from_xy':xy,'to_xy':target,
            'shift_m':math.dist(xy,target),'max_xy_scale':maximum,'active_lobe_indices':lobes,'root_z_m':root_z,
            'original_fire_after_s':original['fire_after_s'],'fire_after_s':patch['fire_after_s']})
    return {'schema_version':1,'scope':'fixed_scan_supported_fire_roots_not_real_fuel_classification',
            'patches':accepted,'moves':moves,'blocked_ids':blocked,'complete':not blocked,
            'root_z_m':root_z,'search_radius_m':max_shift,'rendered':False,'visual_approved':False}


def load(path,candidate_sha,recipe_path):
    result=json.loads(Path(path).read_text(encoding='utf-8'))
    if not result.get('complete') or result.get('blocked_ids'):raise ValueError('Unresolved fire placements')
    if result['candidate_sha256']!=candidate_sha or result['recipe_sha256']!=hashlib.sha256(Path(recipe_path).read_bytes()).hexdigest():
        raise ValueError('Placement input fingerprint differs')
    if len({p['id'] for p in result['patches']})!=len(result['patches']):raise ValueError('Duplicate placement identity')
    return result['patches']
