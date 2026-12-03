"""Room-wide upper smoke arrival map. Visual timing, not physical prediction."""
from array import array
import math
from experiments.continuous_field import finite,inside,segment_inside
from experiments.smoke_billows import smooth
from experiments.upper_smoke import controls as upper_controls
from render_engine.jobs.operation_logging import traced


def controls(config):
    upper_controls(config);p=config['ceiling_coverage']
    for key,lo,hi in [('spacing_m',.12,.25),('depth_m',.3,.8),('start_s',2.,4.),
                      ('complete_s',6.,9.),('fade_s',.2,1.),('density_gain',.1,.7),
                      ('edge_fade_fraction',.1,.4),('noise_floor',.1,.6)]:
        if not lo<=finite(p[key])<=hi:raise ValueError('Invalid ceiling coverage control: '+key)
    if p['complete_s']<=p['start_s']+p['fade_s']:raise ValueError('Invalid ceiling spread timeline')
    roof=config['visual']['roof_z_m'];base=config['seed']['proposed_base_z_m']
    earliest=config['accelerated_visual']['smoke_start_s']+(roof-base-.4)/config['billowing_smoke']['rise_m_s']
    if p['start_s']+1e-6<earliest:raise ValueError('Ceiling smoke precedes source-to-roof rise')
    if type(p['max_texels']) is not int or not 1<=p['max_texels']<=10000:raise ValueError('Invalid ceiling map budget')
    return p


def route_distance(field,ring,xy):
    candidates=sorted(field.arrival_s,key=lambda c:math.dist(xy,field.xy(c)))[:16]
    routes=[]
    for c in candidates:
        point=field.xy(c);gap=math.dist(xy,point)
        if gap<=field.spacing_m*3 and segment_inside(point,xy,ring):
            if field.distance_m is not None:distance=field.distance_m[c]
            else:
                distance=0.;cursor=c
                while cursor in field.parent:
                    parent=field.parent[cursor];distance+=math.dist(field.xy(cursor),field.xy(parent));cursor=parent
            routes.append(distance+gap)
    if not routes:raise ValueError('Ceiling location has no verified connection to the source field')
    return min(routes)


@traced('room.continuous.smoke','ceiling_coverage_map')
def arrival_map(field,ring,config):
    p=controls(config)
    if field.unreachable:raise ValueError('Unreachable area: do not force full ceiling smoke')
    low=[min(v[k] for v in ring) for k in (0,1)];high=[max(v[k] for v in ring) for k in (0,1)]
    nx,ny=[math.ceil((b-a)/p['spacing_m']) for a,b in zip(low,high)]
    if nx*ny>p['max_texels']:raise ValueError('Ceiling map budget exceeded')
    values=[];mask=[]
    for j in range(ny):
        for i in range(nx):
            xy=[low[0]+(i+.5)*(high[0]-low[0])/nx,low[1]+(j+.5)*(high[1]-low[1])/ny]
            allowed=inside(xy,ring);mask.append(allowed)
            values.append(route_distance(field,ring,xy) if allowed else None)
    corners=[route_distance(field,ring,v) for v in ring]
    maximum=max([v for v in values if v is not None]+corners)
    # Out-of-room texels use latest arrival, not zero; the exact polygon carrier
    # clips them away. No early activation leaks through a concave boundary.
    normalized=array('f',[(min(1.,v/maximum) if v is not None else 1.) for v in values])
    area=abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(ring,ring[1:]+ring[:1])))/2
    return {'dimensions':[nx,ny],'values':normalized,'mask':mask,'bounds':[low,high],
            'max_path_m':maximum,'polygon_area_m2':area,'boundary_vertices':len(ring)}


def activation(normalized,config,seconds):
    p=controls(config);t=finite(seconds)
    if not 0<=t<=12:raise ValueError('Ceiling evaluation outside experiment timeline')
    if config['visual']['mode'] not in ('smoke','combined'):return 0.
    arrival=p['start_s']+max(0.,min(1.,normalized))*(p['complete_s']-p['start_s']-p['fade_s'])
    return smooth((t-arrival)/p['fade_s'])


def report(data,config,seconds):
    active=[activation(v,config,seconds) for v,valid in zip(data['values'],data['mask']) if valid]
    count=sum(v>=.999 for v in active)
    return {'seconds':seconds,'dimensions':data['dimensions'],'polygon_area_m2':data['polygon_area_m2'],
            'boundary_vertices':data['boundary_vertices'],'valid_samples':len(active),
            'fully_active_samples':count,'fully_active_sample_fraction':count/len(active) if active else 0,
            'nonzero_activation_samples':sum(v>0 for v in active),
            'coverage_definition':'roof arrival samples, not rendered pixel or visibility coverage',
            'raw_z_band_m':[config['visual']['roof_z_m']-.02-config['ceiling_coverage']['depth_m'],config['visual']['roof_z_m']-.02],
            'start_s':config['ceiling_coverage']['start_s'],'complete_s':config['ceiling_coverage']['complete_s'],
            'not_physical_prediction':True}
