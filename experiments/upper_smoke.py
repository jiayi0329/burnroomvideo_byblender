"""V09-compatible extra smoke under the roof; base packets stay unchanged."""
import math
from experiments.continuous_field import finite,segment_inside
from experiments.smoke_billows import controls as base_controls,packets,clearance,smooth
from render_engine.jobs.operation_logging import traced


def controls(config):
    base=base_controls(config);p=config['upper_smoke']
    if type(p['copies_per_upper_packet']) is not int or not 1<=p['copies_per_upper_packet']<=5:
        raise ValueError('Upper smoke copy budget exceeded')
    if type(p['max_additional_packets']) is not int or not 1<=p['max_additional_packets']<=840:
        raise ValueError('Upper smoke object budget exceeded')
    if base['max_packets']*p['copies_per_upper_packet']>p['max_additional_packets']:
        raise ValueError('Upper smoke object pool too small')
    for key,lo,hi in [('upper_band_depth_m',.4,1.2),('spread_m',.05,.5),
                      ('fade_in_s',.2,1.),('opacity_gain',.2,1.)]:
        if not lo<=finite(p[key])<=hi:raise ValueError('Invalid upper smoke control: '+key)
    if config['visual']['roof_z_m']-p['upper_band_depth_m']<=config['seed']['proposed_base_z_m']:
        raise ValueError('Invalid upper smoke band')
    return p


@traced('room.continuous.smoke','extra_upper_packets')
def additional_packets(field,ring,config,seconds,base=None):
    p=controls(config);base=packets(field,ring,config,seconds) if base is None else base
    roof=config['visual']['roof_z_m'];floor=roof-p['upper_band_depth_m']
    delay=(roof-config['seed']['proposed_base_z_m']-.4)/config['billowing_smoke']['rise_m_s']
    result=[]
    for parent in base:
        if not parent['ceiling']:continue
        fade=smooth((parent['age_s']-delay)/p['fade_in_s'])
        if fade<=0:continue
        for index in range(p['copies_per_upper_packet']):
            phase=parent['phase']+(index+1)*2.399963229728653
            distance=p['spread_m']*fade*(.5+.5*math.sin(phase)**2)
            origin=parent['position'][:2]
            # Fan out rather than stacking exact coincident copies. Clamp the
            # entire footprint and the motion path to the same room polygon.
            xy=[origin[0]+math.cos(phase)*distance,origin[1]+math.sin(phase)*distance]
            if not segment_inside(origin,xy,ring):xy=list(origin)
            room=clearance(xy,ring)*.98
            rx=min(parent['scale'][0]*(.9+.15*math.sin(phase)),room)
            ry=min(parent['scale'][1]*(.9+.1*math.cos(phase)),rx)
            if min(rx,ry)<.01:
                xy=list(origin);rx=min(parent['scale'][0],clearance(xy,ring)*.98);ry=min(parent['scale'][1],rx)
            rz=min(parent['scale'][2]*(.8+.15*math.sin(phase)),p['upper_band_depth_m']*.4)
            # Keep the extra material in the upper band; retain the original
            # V09 source-to-roof plume beneath it, including its original fade.
            z=max(floor+rz+.01,min(roof-rz-.01,parent['position'][2]+.05*math.sin(phase)))
            if min(rx,ry,rz)<=.005:continue
            result.append({**parent,'id':parent['id']+'-upper-'+str(index),'parent_id':parent['id'],
                'position':[*xy,z],'scale':[rx,ry,rz],
                'alpha':parent['alpha']*p['opacity_gain']*fade,'phase':phase,'extra_upper':True})
    if len(result)>p['max_additional_packets']:raise ValueError('Upper smoke runtime budget exceeded')
    return result


def report(config,base,extra):
    return {'baseline_packets':len(base),'additional_upper_packets':len(extra),
            'total_packets':len(base)+len(extra),'count_ratio':(len(base)+len(extra))/len(base) if base else 0,
            'upper_band_raw_z_m':[config['visual']['roof_z_m']-config['upper_smoke']['upper_band_depth_m'],config['visual']['roof_z_m']],
            'quantity_is_packet_count_not_opacity_multiplier':True}
