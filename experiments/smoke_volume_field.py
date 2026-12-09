"""V10: merge transported smoke into one bounded, saturating density grid.

Art-directed absolute-time field, not Mantaflow or a physical prediction.
No bpy, numpy, VDB dependency, simulation bake or rendering entry point.
"""
from array import array
import hashlib
import math
from experiments.continuous_field import finite, inside, segment_inside
from experiments.smoke_billows import controls as packet_controls, packets, smooth
from render_engine.jobs.operation_logging import traced


def controls(config):
    packet_controls(config)
    p=config['merged_smoke']
    for key,lo,hi in [('voxel_m',.10,.25),('kernel_width',1.,2.),
                     ('saturation_gain',.1,2.),('noise_strength',0.,.8)]:
        if not lo<=finite(p[key])<=hi:raise ValueError('Invalid merged smoke control: '+key)
    if type(p['smoothing_passes']) is not int or not 0<=p['smoothing_passes']<=3:
        raise ValueError('Invalid smoke smoothing budget')
    if type(p['max_voxels']) is not int or not 1<=p['max_voxels']<=300000:
        raise ValueError('Smoke voxel budget exceeded')
    return p


@traced('room.continuous.smoke','merge_density_grid')
def density_grid(field,ring,config,seconds):
    p=controls(config);smoke=config['billowing_smoke']
    low=[min(v[k] for v in ring) for k in (0,1)]+[config['seed']['proposed_base_z_m']]
    high=[max(v[k] for v in ring) for k in (0,1)]+[config['visual']['roof_z_m']]
    dimensions=[max(2,math.ceil((b-a)/p['voxel_m'])) for a,b in zip(low,high)]
    nx,ny,nz=dimensions
    if nx*ny*nz>p['max_voxels']:raise ValueError('Smoke voxel budget exceeded')
    if nx>4096 or ny*nz>8192:raise ValueError('Smoke atlas dimension budget exceeded')
    step=[(b-a)/n for a,b,n in zip(low,high,dimensions)]
    xy_mask=[inside((low[0]+(i+.5)*step[0],low[1]+(j+.5)*step[1]),ring)
             for j in range(ny) for i in range(nx)]
    values=array('f',[0.])*(nx*ny*nz)
    state=packets(field,ring,config,seconds)
    for packet in state:
        center=packet['position'];scale=[v*p['kernel_width'] for v in packet['scale']]
        bounds=[(max(0,math.floor((c-2*r-a)/s)),min(n-1,math.ceil((c+2*r-a)/s)))
                for c,r,a,s,n in zip(center,scale,low,step,dimensions)]
        reachable_xy={j*nx+i for j in range(bounds[1][0],bounds[1][1]+1)
                      for i in range(bounds[0][0],bounds[0][1]+1)
                      if xy_mask[j*nx+i] and segment_inside(center[:2],
                         (low[0]+(i+.5)*step[0],low[1]+(j+.5)*step[1]),ring)}
        for k in range(bounds[2][0],bounds[2][1]+1):
            qz=((low[2]+(k+.5)*step[2]-center[2])/scale[2])**2
            if qz>=4:continue
            for j in range(bounds[1][0],bounds[1][1]+1):
                qyz=qz+((low[1]+(j+.5)*step[1]-center[1])/scale[1])**2
                if qyz>=4:continue
                for i in range(bounds[0][0],bounds[0][1]+1):
                    if j*nx+i not in reachable_xy:continue
                    q=qyz+((low[0]+(i+.5)*step[0]-center[0])/scale[0])**2
                    if q>=4:continue
                    # Overlapping kernels are merged BEFORE extinction. Broad
                    # low-density shoulders bridge the V09 hard packet edges.
                    values[(k*ny+j)*nx+i]+=packet['alpha']*math.exp(-1.6*q)*smooth(4-q)
    for index,value in enumerate(values):
        values[index]=-math.expm1(-p['saturation_gain']*value)
    # Limited separable smoothing; mask every pass to keep concave rooms empty.
    for _ in range(p['smoothing_passes']):
        for axis,stride in enumerate((1,nx,nx*ny)):
            result=array('f',[0.])*len(values)
            for k in range(nz):
                for j in range(ny):
                    for i in range(nx):
                        if not xy_mask[j*nx+i]:continue
                        at=(k*ny+j)*nx+i;coordinate=(i,j,k)[axis]
                        result[at]=.5*values[at]+(.25*values[at-stride] if coordinate else 0)+(.25*values[at+stride] if coordinate+1<dimensions[axis] else 0)
            values=result
    # Zero at domain top/bottom: a ceiling layer with volume, not a hard lid.
    for k in range(nz):
        z=low[2]+(k+.5)*step[2]
        taper=smooth((high[2]-z)/.12)*smooth((z-low[2])/.12)
        for at in range(k*nx*ny,(k+1)*nx*ny):values[at]*=taper
    return {'values':values,'dimensions':dimensions,'bounds':[low,high],
            'voxel_step_m':step,'packet_count':len(state),'ceiling_packets':sum(v['ceiling'] for v in state),
            'seconds':seconds,'xy_mask':xy_mask}


def components(grid,threshold=.08):
    """Six-neighbour density support; does not claim visible smoke coverage."""
    nx,ny,nz=grid['dimensions'];values=grid['values']
    remaining={i for i,v in enumerate(values) if v>threshold};sizes=[]
    while remaining:
        stack=[remaining.pop()];size=0
        while stack:
            at=stack.pop();size+=1;i=at%nx;j=(at//nx)%ny;k=at//(nx*ny)
            for allowed,other in ((i>0,at-1),(i+1<nx,at+1),(j>0,at-nx),(j+1<ny,at+nx),(k>0,at-nx*ny),(k+1<nz,at+nx*ny)):
                if allowed and other in remaining:remaining.remove(other);stack.append(other)
        sizes.append(size)
    return sorted(sizes,reverse=True)


def summary(grid):
    values=grid['values'];sizes=components(grid)
    return {key:grid[key] for key in ('seconds','dimensions','bounds','voxel_step_m','packet_count','ceiling_packets')} | {
        'density_min':min(values),'density_max':max(values),'nonzero_voxels':sum(v>0 for v in values),
        'support_threshold':.08,'support_components':len(sizes),
        'largest_component_fraction':sizes[0]/sum(sizes) if sizes else 0.,
        'density_sha256':hashlib.sha256(values.tobytes()).hexdigest(),
        'representation':'single_merged_density_field','physical_simulation':False}


def atlas_pixels(grid):
    """z-major slices stacked vertically, linear float image in Blender."""
    result=array('f',[0.])*(len(grid['values'])*4)
    for i,value in enumerate(grid['values']):
        result[i*4]=result[i*4+1]=result[i*4+2]=value;result[i*4+3]=1.
    return result


def carrier_mesh(ring,bounds):
    """Closed room prism; only sampled density is rendered, no surface shader."""
    from render_engine.geometry.room_clip_geometry import triangulate
    count=len(ring);vertices=[(x,y,z) for z in (bounds[0][2],bounds[1][2]) for x,y in ring]
    index={tuple(v):i for i,v in enumerate(ring)};faces=[]
    for triangle in triangulate(ring):
        ids=tuple(index[tuple(v)] for v in triangle)
        # triangulate returns CCW triangles; bottom points outward/down.
        faces.extend((tuple(reversed(ids)),tuple(i+count for i in ids)))
    area=sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(ring,ring[1:]+ring[:1]))
    for i in range(count):
        j=(i+1)%count;face=(i,j,j+count,i+count)
        faces.append(face if area>0 else tuple(reversed(face)))
    return {'vertices':vertices,'faces':faces}
