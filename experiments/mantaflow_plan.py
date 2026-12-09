"""Pure CPU prototype contracts. No Blender import, simulation or Room8 asset IO."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from experiments.continuous_field import finite, inside
from render_engine.jobs.operation_logging import traced


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def file_sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def frame_at(seconds, fps):
    value = finite(seconds) * fps
    if seconds < 0 or abs(value - round(value)) > 1e-7:
        raise ValueError('Time must be nonnegative and on a frame boundary')
    return round(value) + 1


def validate(config):
    if config['schema_version'] != 1 or config['stage'] != 'simple_room':
        raise ValueError('Only stage-one simple room is executable; Room8/dynamic bake gated')
    for key in ('simulation_authorized', 'render_authorized'):
        if type(config[key]) is not bool:
            raise ValueError('Explicit boolean authorization flags required')
    # Bound every numeric JSON value; reject NaN, infinity and bool-as-number.
    def walk(value):
        if isinstance(value, dict):
            for item in value.values(): walk(item)
        elif isinstance(value, list):
            for item in value: walk(item)
        elif type(value) in (int, float): finite(value)
    walk(config)
    d, s, sim, r, b = (config[k] for k in ('domain', 'source', 'simulation', 'render', 'budget'))
    if len(d['size_m']) != 3 or any(not .5 <= v <= 4 for v in d['size_m']):
        raise ValueError('Prototype domain exceeds 4m budget')
    if type(d['resolution']) is not int or not 32 <= d['resolution'] <= 64:
        raise ValueError('Stage-one resolution budget is 32..64')
    voxel = max(d['size_m']) / d['resolution']
    if not 2 * voxel <= d['roof_thickness_m'] <= .3 or not .8 <= d['roof_z_m'] < d['size_m'][2] - d['roof_thickness_m']:
        raise ValueError('Roof must be resolved and inside domain')
    sides = d['open_sides']
    if not isinstance(sides, list) or len(set(sides)) != len(sides) or set(sides) - {'front', 'back', 'left', 'right'}:
        raise ValueError('Explicit side vents required; top and bottom remain closed')
    if len(s['center_xy_m']) != 2 or len(s['size_xy_m']) != 2:
        raise ValueError('Invalid source dimensions')
    if any(not 2 * voxel <= size <= 1 for size in s['size_xy_m']) or s['thickness_m'] < 2 * voxel:
        raise ValueError('Emitter must span at least two voxels')
    if any(abs(center) + size / 2 + 2 * voxel >= extent / 2 for center, size, extent in zip(s['center_xy_m'], s['size_xy_m'], d['size_m'])):
        raise ValueError('Emitter exceeds domain interior')
    if not 0 < s['bottom_z_m'] < s['bottom_z_m'] + s['thickness_m'] < d['roof_z_m']:
        raise ValueError('Invalid source height')
    if type(sim['fps']) is not int or sim['fps'] != 12 or not 1 <= sim['duration_s'] <= 6:
        raise ValueError('Stage-one time budget is <=6 seconds at 12fps')
    if not 0 <= s['smoke_start_s'] < s['fire_start_s'] < sim['duration_s']:
        raise ValueError('Smoke must precede fire')
    if sim['cache_type'] != 'MODULAR' or sim['cache_format'] != 'OPENVDB' or sim['noise_enabled'] is not False:
        raise ValueError('Prototype requires modular OpenVDB without upres')
    if type(sim['threads']) is not int or not 1 <= sim['threads'] <= 4:
        raise ValueError('CPU thread budget exceeded')
    if not 1 <= d['timesteps_min'] <= d['timesteps_max'] <= 4:
        raise ValueError('Substep budget exceeded')
    ranges = [(d['vorticity'], 0, 2), (d['burning_rate'], .01, 4), (d['flame_smoke'], 0, 2),
              (d['buoyancy_density'], -5, 5), (d['buoyancy_heat'], -5, 5),
              (s['smoke_density'], .01, 1), (s['fuel_amount'], .01, 3),
              (s['temperature_difference'], .01, 3), (s['upward_velocity_m_s'], 0, 2),
              (s['surface_distance_voxels'], .5, 2)]
    if any(type(v) not in (int, float) or not lo <= v <= hi for v, lo, hi in ranges):
        raise ValueError('Fluid control outside prototype bounds')
    if r['engine'] != 'BLENDER_EEVEE_NEXT' or r['resolution'] != [640, 360] or r['samples'] != 64:
        raise ValueError('Render budget is 640x360/64 samples/EEVEE')
    if not r['key_times_s'] or len(r['key_times_s']) > 3 or r['key_times_s'] != sorted(set(r['key_times_s'])):
        raise ValueError('At most three ordered unique stills')
    for t in [sim['duration_s'], s['smoke_start_s'], s['fire_start_s'], *r['key_times_s']]:
        frame_at(t, sim['fps'])
    if any(t > sim['duration_s'] for t in r['key_times_s']):
        raise ValueError('Still outside baked interval')
    caps = {'build_timeout_s': 90, 'bake_timeout_s': 900, 'render_timeout_s': 300,
            'process_rss_limit_mb': 8192, 'cache_limit_mb': 4096, 'minimum_free_disk_mb': 6144}
    if set(b) != set(caps) or any(type(b[k]) is not int or not 1 <= b[k] <= cap for k, cap in caps.items()):
        raise ValueError('Resource budget exceeds prototype ceiling')
    m = config['material']
    if len(m['smoke_color']) != 4 or any(not 0 <= v <= 1 for v in m['smoke_color']):
        raise ValueError('Invalid smoke color')
    if not 0 < m['density_multiplier'] <= 5 or not 0 < m['fire_emission'] <= 20 or not 500 <= m['temperature_min_k'] < m['temperature_max_k'] <= 3500:
        raise ValueError('Invalid field shader controls')
    return config


@traced('room.mantaflow.prototype', 'offline_plan')
def plan(config):
    validate(config)
    d, sim = config['domain'], config['simulation']
    voxel = max(d['size_m']) / d['resolution']
    dims = [math.ceil(v / voxel) for v in d['size_m']]
    frames = frame_at(sim['duration_s'], sim['fps'])
    return {'stage': 'simple_room', 'voxel_size_m': voxel, 'nominal_voxels_xyz': dims,
            'nominal_cell_count': math.prod(dims), 'cache_frames': [1, frames],
            'frame_intervals': frames - 1, 'solver_substeps_actual': None,
            'solver_substeps_per_interval_bounds': [d['timesteps_min'], d['timesteps_max']],
            'render_frames': [frame_at(t, sim['fps']) for t in config['render']['key_times_s']],
            'budget': config['budget'], 'build_completed': False, 'simulation_completed': False,
            'cache_reload_verified': False, 'render_completed': False, 'visual_approved': False,
            'estimated_wall_time_measured': False}


def source_state(config, seconds):
    s = config['source']
    return {'use_inflow': seconds >= s['smoke_start_s'],
            'density': s['smoke_density'] if seconds >= s['smoke_start_s'] else 0.,
            'fuel_amount': s['fuel_amount'] if seconds >= s['fire_start_s'] else 0.}


@traced('room.mantaflow.prototype', 'dynamic_emission_plan')
def dynamic_emitter(field, ring, seconds, bottom_z, thickness, delay=0.):
    """Stage-two candidate ONLY: one welded thin source, never a visible fire shell.

    Caller supplies the existing verified arrival field (including seed 22 for
    Room8). No Room8 asset read, simulation or fallback to V07 is performed.
    """
    from experiments.visual_state import envelope,mesh_components
    if not all(math.isfinite(v) for v in (seconds, bottom_z, thickness, delay)) or thickness <= 0 or delay < 0:
        raise ValueError('Invalid emission slab')
    mesh = envelope(field, ring, seconds - delay, lambda p: bottom_z, lambda p: bottom_z + thickness)
    if any(not inside(v[:2], ring) for v in mesh['vertices']):
        raise ValueError('Source outside room boundary')
    if mesh_components(mesh)>1:
        raise ValueError('Emission support disconnected; do not create remote fire sources')
    return mesh


def cache_inventory(directory):
    """Nonempty frame files and exact SHA; inventory alone is NOT simulation proof."""
    directory = Path(directory).resolve(strict=True)
    result = {}
    for path in sorted(directory.rglob('*')):
        if path.is_symlink(): raise ValueError('Cache symlinks forbidden')
        if path.is_file():
            if not path.stat().st_size: raise ValueError('Empty cache file')
            result[path.relative_to(directory).as_posix()] = {'bytes': path.stat().st_size, 'sha256': file_sha(path)}
    return result


def check_cache(run, binding):
    run = Path(run)
    manifest = json.loads((run / 'cache-receipt.json').read_text(encoding='utf-8'))
    if manifest['binding'] != binding or not manifest['simulation_completed']:
        raise ValueError('Cache belongs to another configuration/source or incomplete bake')
    if manifest['files'] != cache_inventory(run / 'cache'):
        raise ValueError('Cache changed since bake')
    return manifest
