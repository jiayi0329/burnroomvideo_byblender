"""Strict point import views. Original JSON bytes, IDs and poses are never edited."""
from __future__ import annotations
from copy import deepcopy
import math

from backend.services.model_assets import AssetError


def number(value):
    return type(value) in (int,float) and math.isfinite(value) and abs(value)<=1e6


def identifier(value):
    if type(value) not in (str,int) or not str(value) or len(str(value))>128 or not str(value).isprintable():
        raise AssetError(422,'spatial_point_id_invalid_or_duplicate')
    return str(value)


def adapt(value):
    rows=value.get('points') if isinstance(value,dict) else value
    if not isinstance(rows,list) or not 1<=len(rows)<=10000:raise AssetError(422,'spatial_point_schema_unsupported')
    result=[];ids=set();schemas=set()
    for row in rows:
        if not isinstance(row,dict):raise AssetError(422,'spatial_point_schema_unsupported')
        canonical='position' in row
        legacy=isinstance(row.get('pose'),dict) and 'translation' in row['pose']
        if canonical and legacy:raise AssetError(422,'spatial_point_schema_ambiguous')
        if canonical:
            schema='canonical_id_position_v1';ident=identifier(row.get('id'));position=row['position']
            point={'id':ident,'position':deepcopy(position),'source_id':deepcopy(row.get('id'))}
        elif legacy:
            schema='scanner_pose_device_v1';device=row.get('device');ident=identifier(device)
            if not ident.isascii() or not ident.isdigit() or int(ident)>999999999:raise AssetError(422,'spatial_point_id_invalid_or_duplicate')
            pose=row['pose'];translation=pose['translation']
            if not isinstance(translation,dict) or not all(number(translation.get(axis)) for axis in ('x','y','z')):
                raise AssetError(422,'spatial_point_position_invalid')
            position=[translation[axis] for axis in ('x','y','z')]
            if any(axis in row for axis in ('x','y','z')) and (not all(number(row.get(axis)) for axis in ('x','y','z')) or [row.get(axis) for axis in ('x','y','z')]!=position):
                raise AssetError(422,'spatial_point_schema_ambiguous')
            retained_pose={'translation':deepcopy(translation)}
            if 'rotation' in pose:
                rotation=pose['rotation']
                if not isinstance(rotation,dict) or not all(number(rotation.get(axis)) for axis in ('w','x','y','z')) or sum(rotation[axis]**2 for axis in ('w','x','y','z'))<1e-12:
                    raise AssetError(422,'spatial_point_pose_invalid')
                retained_pose['rotation']=deepcopy(rotation)
            source_id=row.get('id')
            if source_id is not None:identifier(source_id)
            point={'id':ident,'position':position,'source_device':deepcopy(device),'source_id':deepcopy(source_id),
                   'source_pose':retained_pose,'unmapped_pose_fields':sorted(set(pose)-{'translation','rotation'})}
        else:raise AssetError(422,'spatial_point_schema_unsupported')
        if not isinstance(position,list) or len(position)!=3 or not all(number(v) for v in position):raise AssetError(422,'spatial_point_position_invalid')
        if ident in ids:raise AssetError(422,'spatial_point_id_invalid_or_duplicate')
        ids.add(ident);schemas.add(schema);result.append(point)
    if len(schemas)!=1:raise AssetError(422,'spatial_point_schema_ambiguous')
    schema=schemas.pop()
    return {'points':result,'source_schema':schema,'adapter_version':1,
            'mapping':{'id':'device' if schema=='scanner_pose_device_v1' else 'id',
                       'position':'pose.translation[x,y,z]' if schema=='scanner_pose_device_v1' else 'position[x,y,z]'},
            'coordinates_transformed':False,'rotation_normalized':False,'source_file_modified':False}
