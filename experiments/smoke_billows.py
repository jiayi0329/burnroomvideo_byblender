"""V09 smoke packets: absolute-time advection, not a fluid/CFD simulation.

Sparse emitters follow the existing arrival field. Packets rise, widen, then
flatten/spread under the engineering roof. No filled room-height smoke shell.
"""
import math
import random
from experiments.continuous_field import finite, inside, segment_inside
from render_engine.jobs.operation_logging import traced


def controls(config):
    p = config['billowing_smoke']
    limits = {'source_spacing_m': (.6, 2), 'emission_interval_s': (.3, 1),
              'lifetime_s': (3, 8), 'rise_m_s': (.5, 2),
              'radius_m': (.1, .5), 'radius_growth_m_s': (.05, .3),
              'max_radius_m': (.4, 1.2), 'ceiling_spread_m_s': (.1, .8),
              'layer_half_depth_m': (.12, .5), 'fade_s': (.2, 1),
              'scatter_density': (.1, 1.5), 'absorption_density': (.1, 3),
              'edge_softness': (.1, .6), 'noise_scale': (1, 8),
              'noise_contrast': (1, 6), 'noise_speed': (.1, 2)}
    for key, (lo, hi) in limits.items():
        if not lo <= finite(p[key]) <= hi:
            raise ValueError('Invalid billowing smoke control: ' + key)
    if type(p['max_sources']) is not int or not 1 <= p['max_sources'] <= 16:
        raise ValueError('Smoke source budget exceeded')
    if type(p['max_packets']) is not int or not 1 <= p['max_packets'] <= 256:
        raise ValueError('Smoke packet budget exceeded')
    if math.ceil(p['lifetime_s']/p['emission_interval_s'])*p['max_sources'] > p['max_packets']:
        raise ValueError('Configured smoke packet budget too small')
    if len(p['color']) != 4 or any(not 0 <= finite(v) <= 1 for v in p['color']):
        raise ValueError('Invalid smoke color')
    return p


def clearance(xy, ring):
    """Inscribed circle distance: conservatively keeps complete packets inside."""
    if not inside(xy, ring):
        return 0.
    distances = []
    for a, b in zip(ring, ring[1:]+ring[:1]):
        dx, dy = b[0]-a[0], b[1]-a[1]
        u = max(0., min(1., ((xy[0]-a[0])*dx+(xy[1]-a[1])*dy)/(dx*dx+dy*dy)))
        distances.append(math.hypot(xy[0]-a[0]-u*dx, xy[1]-a[1]-u*dy))
    return min(distances)


def smooth(value):
    x = max(0., min(1., value))
    return x*x*(3-2*x)


@traced('room.continuous.smoke', 'billow_sources')
def sources(field, ring, config):
    p = controls(config)
    rng = random.Random(config['visual']['seed'])
    candidates = [(t, rng.random(), c) for c, t in sorted(field.arrival_s.items())]
    selected = []
    for arrival, _, cell in sorted(candidates):
        xy = field.xy(cell)
        if selected and any(math.dist(xy, s['xy']) < p['source_spacing_m'] for s in selected):
            continue
        # Gradual inward entrainment prevents a wall-adjacent seed from forcing
        # every rising packet to remain a thin pencil. It never crosses a wall.
        nearby = [field.xy(c) for c in field.arrival_s
                  if math.dist(xy, field.xy(c)) <= .6 and segment_inside(xy, field.xy(c), ring)]
        anchor = max(nearby, key=lambda v: clearance(v, ring))
        selected.append({'id': len(selected), 'xy': xy, 'anchor': anchor,
                         'arrival_s': arrival, 'phase': rng.random()*2*math.pi})
        if len(selected) == p['max_sources']:
            break
    return selected


@traced('room.continuous.smoke', 'advected_billows')
def packets(field, ring, config, seconds, emitters=None):
    p = controls(config)
    t = finite(seconds)
    if not 0 <= t <= 12:
        raise ValueError('Smoke evaluation outside experiment timeline')
    if config['visual']['mode'] not in ('smoke', 'combined'):
        return []
    base = config['seed']['proposed_base_z_m']
    roof = config['visual']['roof_z_m']
    result = []
    for source in emitters if emitters is not None else sources(field, ring, config):
        interval = p['emission_interval_s']
        last = math.floor((t-source['arrival_s'])/interval)
        first = max(0, math.floor((t-source['arrival_s']-p['lifetime_s'])/interval))
        for index in range(first, last+1):
            age = t-source['arrival_s']-index*interval
            if not 0 < age < p['lifetime_s']:
                continue
            phase = source['phase'] + index*2.399963229728653
            alpha = smooth(age/p['fade_s'])*smooth((p['lifetime_s']-age)/p['fade_s'])
            ceiling_age = max(0., age-(roof-base-.4)/p['rise_m_s'])
            inward = smooth(age/.8)
            xy = [source['xy'][k]+(source['anchor'][k]-source['xy'][k])*inward for k in (0, 1)]
            travel = .1*math.sin(age*1.3)+ceiling_age*p['ceiling_spread_m_s']
            trial = [xy[0]+math.cos(phase)*travel, xy[1]+math.sin(phase)*travel]
            # Continuous motion saturates at the first boundary; never teleport
            # into another polygon arm across a concave indentation.
            if not segment_inside(xy, trial, ring):
                lo, hi = 0., 1.
                for _ in range(24):
                    mid = (lo+hi)/2
                    q = [xy[k]+(trial[k]-xy[k])*mid for k in (0, 1)]
                    if segment_inside(xy, q, ring): lo = mid
                    else: hi = mid
                trial = [xy[k]+(trial[k]-xy[k])*lo*.95 for k in (0, 1)]
            # Reserve space around the source: do not drive packets all the way
            # to a wall where their inscribed radius would collapse abruptly.
            if clearance(trial, ring) < min(.3, clearance(xy, ring)):
                lo, hi = 0., 1.
                for _ in range(24):
                    mid = (lo+hi)/2
                    q = [xy[k]+(trial[k]-xy[k])*mid for k in (0, 1)]
                    if clearance(q, ring) >= min(.3, clearance(xy, ring)): lo = mid
                    else: hi = mid
                trial = [xy[k]+(trial[k]-xy[k])*lo for k in (0, 1)]
            xy = trial
            radius = min(p['max_radius_m'], (p['radius_m']+p['radius_growth_m_s']*age)*(1+.12*math.sin(phase+age*1.7)))
            radius = min(radius, clearance(xy, ring)*.98)
            flatten = smooth(ceiling_age/.5)
            rz = (1-flatten)*min(.65, radius*1.25)+flatten*p['layer_half_depth_m']
            z = min(roof-rz-.02, base+.12+age*p['rise_m_s'])
            rz = min(rz, z-base-.01, roof-z-.01)
            if radius <= .005 or rz <= .005:
                continue
            result.append({'id': f"{source['id']}-{index}", 'source_id': source['id'],
                           'emitted_at_s': source['arrival_s']+index*interval,
                           'age_s': age, 'position': [*xy, z],
                           'scale': [radius, radius*(.85+.1*math.sin(phase)), rz],
                           'alpha': alpha, 'phase': phase, 'ceiling': ceiling_age > 0})
    if len(result) > p['max_packets']:
        raise ValueError('Active smoke packet budget exceeded')
    return result
