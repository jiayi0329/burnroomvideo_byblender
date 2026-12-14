"""Immutable spatial checks for uploaded scans, never renderer approval."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import time
import uuid
from datetime import datetime, timezone

from backend.services import model_assets as assets, model_spatial as spatial
from render_engine.geometry.floorplan_alignment import contains, edges, segment_distance
from render_engine.geometry.room_source_io import read_obj
from render_engine.jobs.operation_logging import current_context, traced


def finite(value):
    return type(value) in (int, float) and math.isfinite(value) and abs(value) <= 1e6


@traced('model.spatial', 'read_uploaded_points')
def points(asset_id):
    record = assets.read(asset_id)
    if record['kind'] != 'scan_zip' or record['status'] != 'awaiting_spatial_configuration':
        raise assets.AssetError(409, 'scan_asset_required')
    assets.file_for(asset_id)
    names = [entry['path'] for entry in record['files'] if entry['path'].split('/')[-1] == 'points.json']
    if len(names) != 1:
        raise assets.AssetError(422, 'spatial_point_schema_unsupported')
    path, _ = assets.file_for(asset_id, names[0])
    data = json.loads(path.read_text(encoding='utf-8-sig'))
    rows = data.get('points') if isinstance(data, dict) else data
    if not isinstance(rows, list) or not 1 <= len(rows) <= 10000:
        raise assets.AssetError(422, 'spatial_point_schema_unsupported')
    result = []
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or type(row.get('id')) not in (str, int):
            raise assets.AssetError(422, 'spatial_point_schema_unsupported')
        ident = str(row['id'])
        position = row.get('position')
        if not ident or len(ident) > 128 or not ident.isprintable() or ident in ids:
            raise assets.AssetError(422, 'spatial_point_id_invalid_or_duplicate')
        if not isinstance(position, list) or len(position) != 3 or not all(finite(v) for v in position):
            raise assets.AssetError(422, 'spatial_point_position_invalid')
        ids.add(ident)
        result.append({'id': ident, 'position': position})
    return {'points': result, 'points_sha256': assets.sha256(path), 'coordinate_basis': 'raw_obj_xyz'}


def membership(xy, polygon, tolerance):
    if min(segment_distance(xy, a, b) for a, b in edges(polygon)) <= tolerance:
        return 'boundary'
    return 'interior' if contains(xy, polygon) else 'outside'


def surface_projection(mesh, xy, floor_z):
    """Up/down facing near-horizontal triangles at XY near explicit floor reference."""
    found = []
    x, y = xy
    for face in mesh['faces']:
        a, b, c = [mesh['vertices'][corner[0]] for corner in face['corners']]
        ux, uy, uz = [b[k] - a[k] for k in range(3)]
        vx, vy, vz = [c[k] - a[k] for k in range(3)]
        normal = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
        length = math.sqrt(sum(v * v for v in normal))
        if length < 1e-12 or abs(normal[2]) / length < .5:
            continue
        denominator = (b[1]-c[1])*(a[0]-c[0]) + (c[0]-b[0])*(a[1]-c[1])
        if abs(denominator) < 1e-12:
            continue
        u = ((b[1]-c[1])*(x-c[0])+(c[0]-b[0])*(y-c[1])) / denominator
        v = ((c[1]-a[1])*(x-c[0])+(a[0]-c[0])*(y-c[1])) / denominator
        if min(u, v, 1-u-v) < -1e-9:
            continue
        z = u*a[2]+v*b[2]+(1-u-v)*c[2]
        if abs(z-floor_z) <= .15:
            found.append(z)
    if not found:
        raise assets.AssetError(422, 'ignition_low_surface_not_found')
    if max(found)-min(found) > .05:
        raise assets.AssetError(422, 'ignition_low_surface_ambiguous')
    return min(found, key=lambda z: abs(z-floor_z))


@traced('model.spatial', 'check_height_points_and_ignition')
def evaluate(asset_id, version, payload):
    parent = spatial.report(asset_id, version)
    if payload.get('confirmed') is not True or payload.get('height_basis') != 'engineering_assumption':
        raise assets.AssetError(422, 'spatial_context_confirmation_required')
    floor_z, roof_z = payload.get('floor_z_m'), payload.get('roof_z_m')
    tolerance = payload.get('boundary_tolerance_m')
    if not finite(floor_z) or not finite(roof_z) or not .2 <= roof_z-floor_z <= 20:
        raise assets.AssetError(422, 'spatial_height_invalid')
    if not finite(tolerance) or not .001 <= tolerance <= .1:
        raise assets.AssetError(422, 'spatial_boundary_tolerance_invalid')
    uploaded = points(asset_id)
    polygon = parent['polygon']
    rows = [{**p, 'xy_membership': membership(p['position'][:2], polygon, tolerance),
             'within_configured_height': floor_z <= p['position'][2] <= roof_z} for p in uploaded['points']]
    selected = next((p for p in rows if p['id'] == payload.get('ignition_point_id')), None)
    if selected is None:
        raise assets.AssetError(422, 'ignition_point_not_registered')
    if selected['xy_membership'] != 'interior':
        raise assets.AssetError(422, 'ignition_point_must_be_interior')
    model = spatial.version_path(asset_id, version) / parent['obj_path']
    z = surface_projection(read_obj(model), selected['position'][:2], floor_z)
    if z + .03 >= roof_z:
        raise assets.AssetError(422, 'ignition_above_configured_roof')
    return {'points': rows, 'points_sha256': uploaded['points_sha256'],
            'source_sha256': parent['source_sha256'], 'coordinate_basis': 'raw_obj_xyz', 'units': 'metres',
            'counts': {name: sum(p['xy_membership'] == name for p in rows) for name in ('interior', 'boundary', 'outside')},
            'height_m': roof_z-floor_z, 'height_is_measured': False,
            'ignition': {'point_id': selected['id'], 'source_position': selected['position'],
                         'surface_position': [*selected['position'][:2], z],
                         'root_position': [*selected['position'][:2], z+.03], 'clearance_m': .03,
                         'projection_tolerance_m': .15, 'full_mesh_collision_proven': False},
            'spatial_approved': False, 'render_enabled': False,
            'warnings': ['engineering_height_not_measurement', 'xy_membership_not_room_volume_proof',
                         'single_surface_sample_not_fire_footprint_collision_proof']}


def review_root(asset_id, version):
    root = spatial.version_path(asset_id, version) / 'reviews'
    if root.resolve() != root:
        raise assets.AssetError(409, 'spatial_path_redirected')
    return root


@traced('model.spatial', 'read_context_review')
def read_review(asset_id, version, review_id):
    spatial.report(asset_id, version)
    if not re.fullmatch(r'review-[a-f0-9]{32}', review_id):
        raise assets.AssetError(404, 'spatial_review_not_found')
    folder = review_root(asset_id, version) / review_id
    if folder.resolve() != folder:
        raise assets.AssetError(409, 'spatial_path_redirected')
    path = folder / 'report.json'
    if not path.is_file():
        raise assets.AssetError(404, 'spatial_review_not_found')
    if path.resolve() != path or (folder/'sha256.txt').resolve() != folder/'sha256.txt':
        raise assets.AssetError(409, 'spatial_path_redirected')
    if assets.sha256(path) != (folder/'sha256.txt').read_text(encoding='ascii'):
        raise assets.AssetError(409, 'spatial_review_changed')
    result = json.loads(path.read_text(encoding='utf-8'))
    if assets.sha256(spatial.version_path(asset_id, version)/'report.json') != result['parent_report_sha256']:
        raise assets.AssetError(409, 'spatial_parent_changed')
    if points(asset_id)['points_sha256'] != result['points_sha256']:
        raise assets.AssetError(409, 'spatial_points_changed')
    return result


@traced('model.spatial', 'list_context_reviews')
def list_reviews(asset_id, version):
    spatial.report(asset_id, version)
    root = review_root(asset_id, version)
    return {'reviews': [read_review(asset_id, version, p.name) for p in sorted(root.iterdir())
                        if re.fullmatch(r'review-[a-f0-9]{32}', p.name)] if root.exists() else []}


@traced('model.spatial', 'save_context_review')
def save_review(asset_id, version, payload, key):
    started = time.monotonic()
    if os.getenv('MODEL_SPATIAL_PROCESS_ENABLED') != '1':
        raise assets.AssetError(403, 'spatial_processing_disabled')
    if not re.fullmatch(r'[A-Za-z0-9_-]{16,96}', key or ''):
        raise assets.AssetError(422, 'spatial_key_required')
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()
    ident = 'review-' + hashlib.sha256(key.encode()).hexdigest()[:32]
    with assets.metadata_lock(assets.directory(asset_id)):
        root = review_root(asset_id, version)
        target = root / ident
        if target.exists():
            existing = read_review(asset_id, version, ident)
            if existing['configuration_sha256'] != digest:
                raise assets.AssetError(409, 'spatial_key_conflict')
            return existing
        result = evaluate(asset_id, version, payload)
        result.update(schema_version=1, asset_id=asset_id, version=version, review_id=ident,
                      configuration=payload, configuration_sha256=digest,
                      parent_report_sha256=assets.sha256(spatial.version_path(asset_id, version)/'report.json'),
                      created_at=datetime.now(timezone.utc).isoformat(), elapsed_seconds=time.monotonic()-started,
                      trace_id=current_context().get('trace_id'), request_id=current_context().get('request_id'))
        root.mkdir(exist_ok=True)
        staging = root / ('pending-'+uuid.uuid4().hex)
        staging.mkdir()
        path = staging / 'report.json'
        path.write_text(json.dumps(result, ensure_ascii=False, allow_nan=False), encoding='utf-8')
        (staging/'sha256.txt').write_text(assets.sha256(path), encoding='ascii')
        staging.rename(target)
        return result
