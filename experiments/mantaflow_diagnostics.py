"""Pure CPU field statistics and explicit same-cache diagnostic recipes."""
from __future__ import annotations
import math
from render_engine.jobs.operation_logging import traced


def scalar_stats(values,threshold=1e-5):
    if values is None:return {'available':False,'reason':'not_exposed_or_unreadable'}
    if not values:return {'available':False,'reason':'empty_array'}
    if not all(math.isfinite(v) for v in values):raise ValueError('Nonfinite cached field')
    active=sorted(v for v in values if v>threshold)
    def quantile(q):return active[round((len(active)-1)*q)] if active else None
    return {'available':True,'count':len(values),'min':min(values),'max':max(values),'positive_count':len(active),
            'sum':math.fsum(values),'active_p10':quantile(.1),'active_p50':quantile(.5),'active_p90':quantile(.9),
            'threshold':threshold}


def field_overlap(flame,density,threshold=1e-5):
    both=sum(f>threshold and d>threshold for f,d in zip(flame,density))
    nf=sum(v>threshold for v in flame);nd=sum(v>threshold for v in density)
    return {'both_positive_voxels':both,'fraction_of_flame_inside_smoke':both/nf if nf else None,
            'fraction_of_smoke_inside_flame':both/nd if nd else None,
            'positive_jaccard':both/(nf+nd-both) if nf+nd-both else None}


def temperature_relationship(flame,temperature,ignition,max_temperature):
    if temperature is None:return {'available':False,'reason':'temperature_grid_not_exposed'}
    if len(flame)!=len(temperature):raise ValueError('Temperature grid shape mismatch')
    active=[(f,t) for f,t in zip(flame,temperature) if f>.01]
    errors=[abs(t-(ignition+f*(max_temperature-ignition))) for f,t in zip(flame,temperature) if f>.01]
    return {'available':True,'interpretation':'RNA temperature_grid derived from flame; values in thousands of kelvin, not independent heat',
            'formula_max_abs_error':max(errors,default=None),'active_temperature':scalar_stats([t for _,t in active]),
            'old_maprange_from_0_to_1_clamped_high_fraction':sum(t>=1 for _,t in active)/len(active) if active else None,
            'not_a_measurement_or_fire_prediction':True}


def components(values,dims,threshold):
    nx,ny,nz=dims;active={i for i,v in enumerate(values) if v>threshold};count=0;sizes=[]
    while active:
        pending=[active.pop()];count+=1;size=0
        while pending:
            i=pending.pop();size+=1;x=i%nx;y=(i//nx)%ny;z=i//(nx*ny)
            neighbours=[]
            if x:neighbours.append(i-1)
            if x+1<nx:neighbours.append(i+1)
            if y:neighbours.append(i-nx)
            if y+1<ny:neighbours.append(i+nx)
            if z:neighbours.append(i-nx*ny)
            if z+1<nz:neighbours.append(i+nx*ny)
            for j in neighbours:
                if j in active:active.remove(j);pending.append(j)
        sizes.append(size)
    return {'threshold':threshold,'connected_components':count,'largest_component_voxels':max(sizes,default=0)}


def support_bounds(values,dims,bounds,threshold=1e-5):
    step=[(bounds[1][k]-bounds[0][k])/dims[k] for k in range(3)];lo=[math.inf]*3;hi=[-math.inf]*3
    weighted=[0.]*3;mass=0
    for i,v in enumerate(values):
        if v<=threshold:continue
        coords=(i%dims[0],i//dims[0]%dims[1],i//(dims[0]*dims[1]));mass+=v
        for k in range(3):
            point=bounds[0][k]+(coords[k]+.5)*step[k]
            lo[k]=min(lo[k],point);hi[k]=max(hi[k],point);weighted[k]+=v*point
    return {'threshold':threshold,'positive_center_bounds_m':[lo,hi] if mass else None,
            'value_weighted_centroid_m':[v/mass for v in weighted] if mass else None}


@traced('room.mantaflow.diagnostics','field_statistics')
def analyze_fields(dims,bounds,roof_z,roof_thickness,flame,density,temperature=None,heat=None,velocity=None,ignition=.5,max_temperature=3.):
    if len(dims)!=3 or any(type(n) is not int or n<=0 for n in dims):raise ValueError('Invalid actual grid dimensions')
    n=math.prod(dims)
    if len(flame)!=n or len(density)!=n:raise ValueError('Actual grid resolution and array sizes differ')
    if len(bounds)!=2 or any(bounds[1][k]<=bounds[0][k] for k in range(3)):raise ValueError('Invalid world bounds')
    if heat is not None and len(heat)!=n:heat=None
    for values in (flame,density,temperature,heat):
        if values is not None and not all(math.isfinite(v) for v in values):raise ValueError('Nonfinite cache field')
    nx,ny,nz=dims;step=[(bounds[1][k]-bounds[0][k])/dims[k] for k in range(3)];voxel_volume=math.prod(step)
    layers=[];footprint=set();roof_mass=0.;roof_count=0;roof_peak=0.;above_mass=0.;weighted_horizontal=0.;weighted_vertical=0.
    roof_footprints={t:set() for t in (.001,.01,.05)}
    velocity_available=velocity is not None and len(velocity)==n*3 and all(math.isfinite(v) for v in velocity)
    for z in range(nz):
        height=bounds[0][2]+(z+.5)*step[2];start=z*nx*ny;row=density[start:start+nx*ny]
        flame_row=flame[start:start+nx*ny]
        layers.append({'z_center_m':height,'density_sum':math.fsum(row),'density_max':max(row),'positive_voxels':sum(v>1e-5 for v in row),
                       'flame_sum':math.fsum(flame_row),'flame_max':max(flame_row),'flame_positive_voxels':sum(v>1e-5 for v in flame_row)})
        if height>=roof_z+roof_thickness:above_mass+=math.fsum(row)
        if not roof_z-3*step[2]<=height<roof_z:continue
        for j,d in enumerate(row):
            if d<=1e-5:continue
            footprint.add(j);roof_mass+=d;roof_count+=1;roof_peak=max(roof_peak,d)
            for threshold in roof_footprints:
                if d>threshold:roof_footprints[threshold].add(j)
            if velocity_available:
                i=start+j;vx,vy,vz=velocity[3*i:3*i+3]
                weighted_horizontal+=d*math.hypot(vx,vy);weighted_vertical+=d*vz
    xy=([(bounds[0][0]+(j%nx+.5)*step[0],bounds[0][1]+(j//nx+.5)*step[1]) for j in footprint])
    total=math.fsum(density)
    return {'actual_resolution':list(dims),'coordinate_assumption':'nonadaptive, no upres, axis-aligned applied domain; x fastest, then y, then z',
            'voxel_size_m':step,'flame':scalar_stats(flame),'density':scalar_stats(density),'temperature':scalar_stats(temperature),
            'flame_spatial':support_bounds(flame,dims,bounds),'density_spatial':support_bounds(density,dims,bounds),
            'heat':dict(scalar_stats(heat),meaning='RNA heat_grid = solver heat * 0.5; not independent measured kelvin'),
            'temperature_relationship':temperature_relationship(flame,temperature,ignition,max_temperature),
            'overlap':field_overlap(flame,density),'flame_components':[components(flame,dims,t) for t in (.05,.2,.5)],
            'density_by_height':layers,'density_integral_arbitrary_units':total*voxel_volume,
            'near_roof':{'z_band_m':[roof_z-3*step[2],roof_z],'positive_voxels':roof_count,'density_max':roof_peak,
                'density_sum_fraction':roof_mass/total if total else None,'occupied_xy_area_m2':len(footprint)*step[0]*step[1],
                'xy_area_m2_at_density_thresholds':{str(t):len(v)*step[0]*step[1] for t,v in roof_footprints.items()},
                'occupied_xy_bounds_m':[[min(p[k] for p in xy) for k in range(2)],[max(p[k] for p in xy) for k in range(2)]] if xy else None,
                'density_weighted_horizontal_speed':weighted_horizontal/roof_mass if velocity_available and roof_mass else None,
                'density_weighted_vertical_velocity':weighted_vertical/roof_mass if velocity_available and roof_mass else None,
                'velocity_available':velocity_available,'interpretation':'support near ceiling and snapshot velocity, not proof of complete time evolution'},
            'density_sum_fraction_above_roof':above_mass/total if total else None}


def diagnostic_recipes():
    """Plans only. All variants keep camera/exposure/lights/resolution/cache fixed."""
    return {'common':{'times_s':[6],'resolution':[640,360],'engine':'BLENDER_EEVEE_NEXT','samples':64,
                      'camera_exposure_lights':'identical_to_cached_original','rebake':False,'gpu_authorized':False},
            'A':{'purpose':'shape of flame independent of smoke extinction','emission':'Flame * original 8',
                 'color':'fixed orange','density':0,'temperature':'not used','other_changes':[]},
            'B':{'purpose':'density shape and ceiling layer without emission','density':'Density * original 1.5',
                 'color':'original smoke color','emission':0,'other_changes':[]},
            'C':{'purpose':'color and core separation versus A','emission':'Flame * original 8','density':0,
                 'color':'Blackbody(1000 + Flame * 1400); artistic mapping, not physical temperature',
                 'temperature_variant':'deferred until RNA versus shader attribute units are independently confirmed',
                 'other_changes':[]},
            'D':{'prepared':False,'reason':'only after A/B/C establish separately visible components'},
            'quality_control':{'default_included':False,'purpose':'optional same A6 material with only tile/steps changed after actual settings audit'},
            'cycles':{'default_included':False,'purpose':'only if EEVEE sampling control cannot distinguish field/material effects'}}


def validate_abc_request(request):
    """No command-line expansion of modes/time/quality; caller freezes this JSON."""
    if request['modes']!=['A','B','C'] or request['seconds']!=6 or request['frame']!=73:
        raise ValueError('Only A6/B6/C6 are proposed')
    if request['resolution']!=[640,360] or request['samples']!=64 or request['tile_size']!='8' or request['volume_steps']!=64:
        raise ValueError('Original renderer quality must remain fixed for ABC comparison')
    if request['rebake'] is not False or request['combined'] is not False or request['cycles'] is not False:
        raise ValueError('No simulation, Combined or Cycles in this request')
    if type(request['gpu_authorized']) is not bool:raise ValueError('Explicit GPU flag required')
    if request['timeout_s']!=120 or request['rss_limit_mib']!=1536 or request['threads']!=4:
        raise ValueError('ABC resource ceiling differs')
    return request


def fixed_scene_controls(audit):
    """Material slot changes alone are allowed; preserve scene and render controls."""
    return {k:audit[k] for k in ('engine','resolution','eevee','view','camera','lights','world_nodes','roof')}


def verify_abc_controls(expected,actual):
    if fixed_scene_controls(expected)!=fixed_scene_controls(actual):
        raise ValueError('ABC camera, exposure, lights, roof or render settings changed')
