"""V12: scan-supported low carpet and thick irregular arrival-contour ribbons.

No scan points as emitters, no GPU or asset edits. Retains the original arrival
times. Surface height bands are explicit artistic hypotheses, not fuel labels.
"""
from copy import deepcopy
import math
from experiments.continuous_field import ArrivalField,inside,segment_inside,finite
from experiments.front_fire_placement import SurfaceIndex
from experiments.visual_state import envelope
from experiments.conflagration import smooth
from render_engine.jobs.operation_logging import traced


def local_arrival(field,point):
    """Include the closed boundary of an existing quad; no extrapolation."""
    x=(point[0]-field.origin[0])/field.spacing_m;y=(point[1]-field.origin[1])/field.spacing_m
    for i in (math.floor(x),math.floor(x)-1,math.floor(x)+1):
        for j in (math.floor(y),math.floor(y)-1,math.floor(y)+1):
            u,v=x-i,y-j
            if not -1e-8<=u<=1+1e-8 or not -1e-8<=v<=1+1e-8:continue
            cells=((i,j),(i+1,j),(i+1,j+1),(i,j+1))
            if not all(q in field.arrival_s for q in cells):continue
            u=min(1,max(0,u));v=min(1,max(0,v));a,b,c,d=[field.arrival_s[q] for q in cells]
            return a*(1-u)+b*(u-v)+c*v if u>=v else a*(1-v)+c*u+d*(v-u)
    return None


def controls(p):
    required={'schema_version','render_authorized','scope','support_z_range_m','horizontal_normal_min','scan_display_cut_z_m','occlusion_margin_m',
        'max_neighbour_step_m','render_step_tolerance_m','surface_offset_m','ground_height_m','band_interval_s',
        'band_half_width_m','early_band_height_m','late_band_height_m','large_start_s','large_transition_s',
        'density','emission','noise_scale','noise_threshold','noise_speed'}
    if set(p)!=required:raise ValueError('Unknown or missing V12 controls')
    if p['render_authorized'] is not False:raise ValueError('V12 offline candidate required')
    lo,hi=p['support_z_range_m']
    if not -2<=finite(lo)<finite(hi)<=0:raise ValueError('Invalid support height hypothesis')
    if not -1<=finite(p['scan_display_cut_z_m'])<=0:raise ValueError('Invalid display geometry cut')
    for k in ('occlusion_margin_m','max_neighbour_step_m','render_step_tolerance_m','surface_offset_m','ground_height_m','band_interval_s','band_half_width_m',
              'early_band_height_m','late_band_height_m','large_start_s','large_transition_s','density','emission','noise_scale','noise_speed'):
        if not 0<finite(p[k])<=20:raise ValueError('Invalid V12 parameter: '+k)
    if not .9<=p['horizontal_normal_min']<=1 or not 0<p['noise_threshold']<1:raise ValueError('Invalid surface/noise constraint')
    if p['ground_height_m']>.15 or p['late_band_height_m']>2:raise ValueError('Not a low carpet/ribbon candidate')
    return p


@traced('room.ground_fire','scan_supported_domain')
def domain(candidate,field,p):
    controls(p);faces=[]
    for face in candidate['geometry']['faces']:
        a,b,c=[v[:3] for v in face['corners']]
        u=[b[i]-a[i] for i in range(3)];v=[c[i]-a[i] for i in range(3)]
        normal=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
        length=math.sqrt(sum(x*x for x in normal))
        if length and abs(normal[2])/length>=p['horizontal_normal_min']:faces.append(face)
    index=SurfaceIndex({'geometry':{'faces':faces}},p['support_z_range_m'][1]);heights={}
    obstacles=SurfaceIndex(candidate,p['scan_display_cut_z_m'])
    for cell in field.arrival_s:
        hits=[z for z in index.hits(field.xy(cell)) if p['support_z_range_m'][0]<=z<=p['support_z_range_m'][1]]
        if hits:
            z=min(hits);all_hits=obstacles.hits(field.xy(cell))
            if all_hits and max(all_hits)-z>p['occlusion_margin_m']:continue
            heights[cell]=z
    seed=min(field.arrival_s,key=field.arrival_s.get)
    if seed not in heights:raise ValueError('22 seed has no eligible scan-supported surface')
    accepted={};parents={}
    for cell,arrival in sorted(field.arrival_s.items(),key=lambda item:(item[1],item[0])):
        if cell not in heights:continue
        if cell==seed:accepted[cell]=arrival;continue
        neighbours=[q for q in ((cell[0]-1,cell[1]),(cell[0]+1,cell[1]),(cell[0],cell[1]-1),(cell[0],cell[1]+1))
                    if q in accepted and accepted[q]<arrival and abs(heights[q]-heights[cell])<=p['max_neighbour_step_m']]
        if neighbours:accepted[cell]=arrival;parents[cell]=min(neighbours,key=lambda q:(accepted[q],q))
    # Do not invent sloping fire-support ramps through abrupt scan steps.
    display={q:a for q,a in accepted.items() if all(abs(heights[q]-heights[n])<=p['render_step_tolerance_m']
        for n in ((q[0]-1,q[1]),(q[0]+1,q[1]),(q[0],q[1]-1),(q[0],q[1]+1)) if n in accepted)}
    supported=ArrivalField(field.origin,field.spacing_m,field.allowed,display,parents)
    height_field=ArrivalField(field.origin,field.spacing_m,field.allowed,{q:heights[q] for q in accepted},{})
    return {'field':supported,'height_field':height_field,'excluded_nodes':len(field.arrival_s)-len(display),
            'reachable_support_nodes':len(accepted),'step_edge_nodes_omitted':len(accepted)-len(display),
            'height_range_m':[min(heights[q] for q in accepted),max(heights[q] for q in accepted)],
            'semantics':'near-horizontal scanned surface in configured Z interval; not confirmed floor/fuel'}


def triangles(field):
    for i,j in sorted(field.arrival_s):
        cells=((i,j),(i+1,j),(i+1,j+1),(i,j+1))
        if all(q in field.arrival_s for q in cells):
            yield tuple(cells[k] for k in (0,1,2))
            yield tuple(cells[k] for k in (0,2,3))


def area(mesh):
    total=0
    for face in mesh['faces']:
        a=mesh['vertices'][face[0]]
        for i in range(1,len(face)-1):
            b,c=[mesh['vertices'][face[k]] for k in (i,i+1)]
            total+=max(0,(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/2
    return total


def contours(field,level):
    for triangle in triangles(field):
        points=[]
        for a,b in zip(triangle,triangle[1:]+triangle[:1]):
            va,vb=field.arrival_s[a],field.arrival_s[b]
            if (va<=level<vb) or (vb<=level<va):
                t=(level-va)/(vb-va);x,y=field.xy(a),field.xy(b)
                points.append([x[k]+t*(y[k]-x[k]) for k in (0,1)])
        if len(points)==2 and math.dist(*points)>1e-6:yield points


@traced('room.ground_fire','absolute_carpet_and_fire_bands')
def evaluate(support,ring,config,p,seconds):
    controls(p);t=finite(seconds)
    if not 0<=t<=12:raise ValueError('Outside 0..12 second experiment')
    field=support['field'];heights=support['height_field'];lead=config['visual']['smoke_lead_s']
    def height(q):
        z=local_arrival(heights,q)
        if z is None:raise ValueError('Unsupported interpolated ribbon')
        return z+p['surface_offset_m']
    carpet=envelope(field,ring,t-lead,lambda q:height(q),
        lambda q:height(q)+.002+p['ground_height_m']*smooth((t-lead-q[2])/.5))
    ribbons=[];large=smooth((t-p['large_start_s'])/p['large_transition_s'])
    low=min(field.arrival_s.values());high=max(field.arrival_s.values());level=low+p['band_interval_s']*.35;index=0
    while level<min(high,t-lead):
        mesh={'vertices':[],'faces':[]};age=smooth((t-lead-level)/.5)
        for a,b in contours(field,level):
            dx,dy=b[0]-a[0],b[1]-a[1];length=math.hypot(dx,dy)
            width=p['band_half_width_m']*(.45+.55*large)*age
            normal=[-dy/length*width,dx/length*width]
            # Clip finite width against the same active field and Room8. A
            # failed segment is omitted, never stretched through a wall.
            points=None
            for shrink in (1,.7,.4):
                q=[[a[k]+normal[k]*shrink for k in (0,1)],[b[k]+normal[k]*shrink for k in (0,1)],
                   [b[k]-normal[k]*shrink for k in (0,1)],[a[k]-normal[k]*shrink for k in (0,1)]]
                if all(inside(v,ring) and (vtime:=local_arrival(field,v)) is not None and vtime+lead<t for v in q) and all(segment_inside(x,y,ring) for x,y in zip(q,q[1:]+q[:1])):
                    points=q;break
            if points is None:continue
            bottom=[height(q) for q in points];top=[]
            for q,z in zip(points,bottom):
                wave=(.5+.5*math.sin(q[0]*4.1+q[1]*2.7-t*3.3+index))**2
                h=(p['early_band_height_m']*(1-large)+p['late_band_height_m']*large)*age*(.25+.75*wave)
                top.append(min(config['visual']['roof_z_m']-.15,z+max(.01,h)))
            start=len(mesh['vertices']);mesh['vertices'] += [(*q,z) for q,z in zip(points,bottom)]+[(*q,z) for q,z in zip(points,top)]
            mesh['faces'] += [tuple(start+i for i in f) for f in ((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7))]
        ribbons.append({'id':index,'arrival_s':level,'mesh':mesh});level+=p['band_interval_s'];index+=1
    return {'seconds':t,'carpet':carpet,'ribbons':ribbons,'active_support_area_m2':area(carpet),
            'visual_approved':False,'source_type':'arrival_contour_bands_not_grid_emitters'}
