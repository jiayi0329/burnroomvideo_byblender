"""Uploaded assets and isolated CPU processing; never starts fire rendering."""
from __future__ import annotations
import mimetypes
from typing import Literal,Annotated
from fastapi import APIRouter,Header,HTTPException,Request
from fastapi.responses import FileResponse
from pydantic import BaseModel,ConfigDict,Field
from starlette.concurrency import run_in_threadpool
from backend.services import model_assets as assets
from render_engine.jobs.operation_logging import traced,stage

router=APIRouter(prefix='/api/model-assets',tags=['uploaded model assets'])

class Reservation(BaseModel):
    model_config=ConfigDict(extra='forbid')
    filename:str=Field(min_length=1,max_length=160)
    kind:Literal['scan_zip','preview_glb']
    size_bytes:int=Field(gt=0,strict=True)
    sha256:str=Field(pattern=r'^[a-f0-9]{64}$')

class Deletion(BaseModel):
    model_config=ConfigDict(extra='forbid')
    confirm_delete:bool=Field(strict=True)

class SpatialPreview(BaseModel):
    model_config=ConfigDict(extra='forbid')
    coordinate_basis:Literal['raw_obj_xy']
    units:Literal['metres']
    confirmed:bool=Field(strict=True)
    polygon:list[list[Annotated[float,Field(strict=True,allow_inf_nan=False)]]]=Field(min_length=3,max_length=64)

class SpatialContext(BaseModel):
    model_config=ConfigDict(extra='forbid')
    confirmed:bool=Field(strict=True)
    height_basis:Literal['engineering_assumption']
    floor_z_m:float=Field(strict=True,allow_inf_nan=False,ge=-1e6,le=1e6)
    roof_z_m:float=Field(strict=True,allow_inf_nan=False,ge=-1e6,le=1e6)
    boundary_tolerance_m:float=Field(strict=True,allow_inf_nan=False,ge=.001,le=.1)
    ignition_point_id:str=Field(min_length=1,max_length=128)

class SceneBuild(BaseModel):
    model_config=ConfigDict(extra='forbid')
    version:str=Field(pattern=r'^spatial-[a-f0-9]{32}$')
    review_id:str=Field(pattern=r'^review-[a-f0-9]{32}$')
    confirmed:bool=Field(strict=True)

class StaticSceneBuild(BaseModel):
    model_config=ConfigDict(extra='forbid')
    mode:Literal['static_scan']
    confirmed:bool=Field(strict=True)
    units:Literal['metres']
    units_confirmed:bool=Field(strict=True)

@router.get('/{asset_id}/scene-builds')
def scene_builds(asset_id:str):
    from backend.services.model_build import listing
    return call(listing,asset_id)

@router.post('/{asset_id}/scene-builds',status_code=202)
def submit_scene_build(asset_id:str,body:SceneBuild|StaticSceneBuild,idempotency_key:str=Header(alias='Idempotency-Key')):
    from backend.services.model_build import submit
    return call(submit,asset_id,body.model_dump(),idempotency_key)

@router.get('/{asset_id}/scene-builds/{job_id}')
def scene_build_task(asset_id:str,job_id:str):
    from backend.services.model_build import get
    return call(get,asset_id,job_id)

@router.get('/{asset_id}/scene-builds/{job_id}/report')
def scene_build_report(asset_id:str,job_id:str):
    from backend.services.model_build import report
    return call(report,asset_id,job_id)

@router.get('/{asset_id}/scene-builds/{job_id}/files/{name}')
@router.head('/{asset_id}/scene-builds/{job_id}/files/{name}',include_in_schema=False)
def scene_build_file(asset_id:str,job_id:str,name:str):
    from backend.services.model_build import report,directory
    result=call(report,asset_id,job_id)
    if name not in [item['file'] for item in result['outputs']]:raise HTTPException(404,detail={'code':'scene_build_file_not_found'})
    return FileResponse(directory(asset_id,job_id)/'output'/name,media_type='model/gltf-binary' if name=='scene.glb' else 'application/octet-stream',filename=name,
                        headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})

@router.get('/{asset_id}/spatial-points')
def spatial_points(asset_id:str):
    from backend.services.model_spatial_review import points
    return call(points,asset_id)

@router.get('/{asset_id}/spatial-versions/{version}/reviews')
def spatial_reviews(asset_id:str,version:str):
    from backend.services.model_spatial_review import list_reviews
    return call(list_reviews,asset_id,version)

@router.post('/{asset_id}/spatial-versions/{version}/reviews',status_code=201)
def save_spatial_review(asset_id:str,version:str,body:SpatialContext,idempotency_key:str=Header(alias='Idempotency-Key')):
    from backend.services.model_spatial_review import save_review
    return call(save_review,asset_id,version,body.model_dump(),idempotency_key)

@router.get('/{asset_id}/spatial-versions/{version}/reviews/{review_id}')
def spatial_review_report(asset_id:str,version:str,review_id:str):
    from backend.services.model_spatial_review import read_review
    return call(read_review,asset_id,version,review_id)

@router.post('/{asset_id}/spatial-preview')
def spatial_preview(asset_id:str,body:SpatialPreview):
    from backend.services.model_spatial import preview
    return call(preview,asset_id,body.model_dump())

@router.get('/{asset_id}/spatial-versions')
def spatial_versions(asset_id:str):
    from backend.services.model_spatial import versions
    return call(versions,asset_id)

@router.post('/{asset_id}/spatial-versions',status_code=201)
def save_spatial(asset_id:str,body:SpatialPreview,idempotency_key:str=Header(alias='Idempotency-Key')):
    from backend.services.model_spatial import process
    return call(process,asset_id,body.model_dump(),idempotency_key)

@router.get('/{asset_id}/spatial-versions/{version}')
def spatial_report(asset_id:str,version:str):
    from backend.services.model_spatial import report
    return call(report,asset_id,version)

@router.get('/{asset_id}/spatial-versions/{version}/files/{name:path}')
def spatial_file(asset_id:str,version:str,name:str):
    from backend.services.model_spatial import report,version_path
    result=call(report,asset_id,version)
    if name not in [entry['path'] for entry in result['outputs']]:raise HTTPException(404,detail={'code':'spatial_file_not_found'})
    return FileResponse(version_path(asset_id,version)/name,media_type=mimetypes.guess_type(name)[0] or 'application/octet-stream',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})

def call(function,*args):
    try:return function(*args)
    except assets.AssetError as e:raise HTTPException(e.status,detail={'code':e.code}) from None
    except (OSError,ValueError,KeyError,TypeError):raise HTTPException(409,detail={'code':'asset_storage_or_record_invalid'}) from None

@router.get('/options')
def options():
    from backend.services.model_build import options as build_options
    return {**assets.options(),'scene_build':build_options()}

@router.get('')
def listing():return call(assets.listing)

@router.post('',status_code=201)
def reserve(body:Reservation,idempotency_key:str=Header(alias='Idempotency-Key')):
    return call(assets.reserve,body.model_dump(),idempotency_key)

@router.get('/{asset_id}')
def detail(asset_id:str):return assets.public(call(assets.read,asset_id))

@router.put('/{asset_id}/content')
@traced('model.asset','receive_and_validate')
async def upload(asset_id:str,request:Request):
    if not assets.enabled():raise HTTPException(403,detail={'code':'asset_upload_disabled'})
    record=call(assets.begin_upload,asset_id);folder=call(assets.directory,asset_id);count=0
    try:
        with stage('model.asset','stream_bytes'),(folder/'original.bin').open('xb') as stream:
            async for chunk in request.stream():
                count+=len(chunk)
                if count>record['size_bytes']:raise assets.AssetError(413,'asset_upload_too_large')
                stream.write(chunk)
        if count!=record['size_bytes']:raise assets.AssetError(422,'asset_upload_incomplete')
        record['status']='validating';assets.save(folder,record)
        return await run_in_threadpool(assets.validate_received,asset_id)
    except BaseException as e:
        record.update(status='validation_failed',validation='failed',error_code=e.code if isinstance(e,assets.AssetError) else 'asset_validation_failed')
        assets.save(folder,record)
        if isinstance(e,assets.AssetError):raise HTTPException(e.status,detail={'code':e.code,'asset_id':asset_id}) from None
        if isinstance(e,Exception):raise HTTPException(422,detail={'code':'asset_validation_failed','asset_id':asset_id}) from None
        raise

@router.get('/{asset_id}/content')
@router.head('/{asset_id}/content',include_in_schema=False)
def original(asset_id:str):
    path,record=call(assets.file_for,asset_id)
    media='model/gltf-binary' if record['kind']=='preview_glb' else 'application/zip'
    return FileResponse(path,media_type=media,filename=record['filename'],content_disposition_type='inline' if record['kind']=='preview_glb' else 'attachment',headers={'X-Content-Type-Options':'nosniff','X-Asset-SHA256':record['sha256'],'Cache-Control':'no-store'})

@router.get('/{asset_id}/files/{name:path}')
@router.head('/{asset_id}/files/{name:path}',include_in_schema=False)
def member(asset_id:str,name:str):
    path,_=call(assets.file_for,asset_id,name)
    return FileResponse(path,media_type=mimetypes.guess_type(name)[0] or 'application/octet-stream',headers={'X-Content-Type-Options':'nosniff','Cache-Control':'no-store'})

@router.delete('/{asset_id}')
def delete(asset_id:str,body:Deletion):
    if body.confirm_delete is not True:raise HTTPException(422,detail={'code':'asset_delete_confirmation_required'})
    return call(assets.delete,asset_id)
