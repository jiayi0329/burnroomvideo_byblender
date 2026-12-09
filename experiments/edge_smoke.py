"""Boundary-connected smoke downwash: art-directed, not a fluid simulation."""
from array import array
import math
from experiments.continuous_field import finite,segment_inside
from experiments.ceiling_coverage import controls as ceiling_controls,arrival_map,activation
from experiments.smoke_billows import smooth
from render_engine.jobs.operation_logging import traced


def controls(config):
    ceiling_controls(config);p=config['edge_smoke']
    for key,lo,hi in [('width_m',.4,1.2),('front_drop_m',.5,1.3),('end_drop_m',.5,1.3),
                      ('start_s',3.,5.),('full_s',7.,9.),('feather_m',.1,.3),('join_overlap_m',.1,.3)]:
        if not lo<=finite(p[key])<=hi:raise ValueError('Invalid edge smoke control: '+key)
    if p['full_s']<=p['start_s']:raise ValueError('Invalid edge smoke timeline')
    if len(p['reference_view_xy'])!=2:raise ValueError('Invalid edge smoke view reference')
    for v in p['reference_view_xy']:finite(v)
    low=config['visual']['roof_z_m']-.02-config['ceiling_coverage']['depth_m']
    if low-max(p['front_drop_m'],p['end_drop_m'])<=config['seed']['proposed_base_z_m']+.3:
        raise ValueError('Edge smoke too close to the floor')
    return p


def roles(ring,config):
    p=controls(config);axis=0 if max(v[0] for v in ring)-min(v[0] for v in ring)>=max(v[1] for v in ring)-min(v[1] for v in ring) else 1
    axis_min=min(v[axis] for v in ring);axis_max=max(v[axis] for v in ring)
    area=sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(ring,ring[1:]+ring[:1]));sign=1 if area>0 else -1
    result=[]
    for index,(a,b) in enumerate(zip(ring,ring[1:]+ring[:1])):
        dx,dy=b[0]-a[0],b[1]-a[1];length=math.hypot(dx,dy)
        if length<.025:continue # Tiny survey outline edges do not define new downwash sources.
        normal=(sign*dy/length,-sign*dx/length)
        view=[p['reference_view_xy'][k]-(a[k]+b[k])/2 for k in (0,1)];norm=math.hypot(*view)
        front=sum(normal[k]*view[k] for k in (0,1))/max(norm,1e-9)>.1
        midpoint=(a[axis]+b[axis])/2
        near_end=min(midpoint-axis_min,axis_max-midpoint)<=p['width_m']*1.25
        end=abs(normal[axis])>.6 and near_end
        if front or end:result.append({'index':index,'a':a,'b':b,'front':front,'end':end,
                                     'drop_m':max(p['front_drop_m'] if front else 0,p['end_drop_m'] if end else 0)})
    return result


@traced('room.continuous.smoke','edge_downwash_map')
def build_map(field,ring,config):
    p=controls(config);data=arrival_map(field,ring,config);selected=roles(ring,config)
    nx,ny=data['dimensions'];low,high=data['bounds'];maximum=max(p['front_drop_m'],p['end_drop_m'])
    drop=[];weights=[];pixels=array('f')
    for j in range(ny):
        for i in range(nx):
            xy=[low[0]+(i+.5)*(high[0]-low[0])/nx,low[1]+(j+.5)*(high[1]-low[1])/ny]
            index=j*nx+i;weight=0.;depth=0.
            if data['mask'][index]:
                for edge in selected:
                    a,b=edge['a'],edge['b'];dx,dy=b[0]-a[0],b[1]-a[1]
                    u=max(0.,min(1.,((xy[0]-a[0])*dx+(xy[1]-a[1])*dy)/(dx*dx+dy*dy)))
                    point=[a[0]+u*dx,a[1]+u*dy];distance=math.dist(xy,point)
                    if distance>=p['width_m'] or not segment_inside(point,xy,ring):continue
                    w=smooth(1-distance/p['width_m'])
                    # Shared spatial contour, not a flat vertical curtain.
                    contour=.85+.15*math.sin(xy[0]*.83+xy[1]*1.17+config['visual']['seed'])
                    weight=max(weight,w);depth=max(depth,edge['drop_m']*w*contour)
            drop.append(depth);weights.append(weight)
            pixels.extend((data['values'][index],depth/maximum,weight,1.))
    return {**data,'drop_m':drop,'edge_weight':weights,'rgba':pixels,'selected_edges':selected}


def growth(config,seconds):
    p=controls(config);t=finite(seconds)
    if not 0<=t<=12:raise ValueError('Edge evaluation outside experiment timeline')
    return smooth((t-p['start_s'])/(p['full_s']-p['start_s']))


def bounds(config):
    p=controls(config);low=config['visual']['roof_z_m']-.02-config['ceiling_coverage']['depth_m']
    return low-max(p['front_drop_m'],p['end_drop_m']),low+p['join_overlap_m']


def local_floor(data,config,index,seconds):
    low=config['visual']['roof_z_m']-.02-config['ceiling_coverage']['depth_m']
    return low-data['drop_m'][index]*growth(config,seconds)*activation(data['values'][index],config,seconds)


def sample_map(data,xy):
    """CPU equivalent of the linear, clamped floating data-image lookup."""
    nx,ny=data['dimensions'];low,high=data['bounds']
    uv=[max(0.,min(n-1.,(xy[k]-low[k])/(high[k]-low[k])*n-.5)) for k,n in enumerate((nx,ny))]
    i,j=map(math.floor,uv);u,v=uv[0]-i,uv[1]-j
    result=[0.,0.,0.]
    for x,y,w in ((i,j,(1-u)*(1-v)),(min(i+1,nx-1),j,u*(1-v)),(i,min(j+1,ny-1),(1-u)*v),(min(i+1,nx-1),min(j+1,ny-1),u*v)):
        at=(y*nx+x)*4
        for channel in range(3):result[channel]+=data['rgba'][at+channel]*w
    return result


def summary(data,config,seconds):
    active=[i for i,v in enumerate(data['edge_weight']) if v>0 and activation(data['values'][i],config,seconds)>0 and growth(config,seconds)>0]
    return {'seconds':seconds,'dimensions':data['dimensions'],'active_edge_samples':len(active),
            'raw_z_bounds_m':list(bounds(config)),
            'lowest_active_floor_z_m':min((local_floor(data,config,i,seconds) for i in active),default=None),
            'selected_edges':[{'index':e['index'],'front':e['front'],'end':e['end']} for e in data['selected_edges']],
            'density_gain':config['ceiling_coverage']['density_gain'],
            'original_fire_camera_exposure_unchanged':True,'not_physical_prediction':True}
