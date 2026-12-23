"""Versioned asynchronous source import HTTP contract; no startup worker."""
from fastapi import APIRouter,Header,HTTPException,Query
from pydantic import BaseModel,ConfigDict,Field
from backend.services import scene_import_service as service,vendor_cloud as cloud

router=APIRouter(prefix='/api/vendor-cloud/v2',tags=['scene imports v2'])


def call(function,*args):
    try:return function(*args)
    except cloud.assets.AssetError as exc:raise HTTPException(exc.status,detail={'code':exc.code}) from None
    except LookupError:raise HTTPException(404,detail={'code':'scene_import_not_found'}) from None
    except ValueError:raise HTTPException(409,detail={'code':'scene_import_conflict'}) from None
    except Exception:raise HTTPException(503,detail={'code':'scene_import_storage_unavailable'}) from None


class Body(BaseModel):
    model_config=ConfigDict(extra='forbid')
    scene_code:str=Field(pattern=r'^[A-Za-z0-9_-]{1,96}$')
    confirmed:bool=Field(strict=True)


@router.get('/options')
def options():return service.options()


@router.get('/scenes/{scene_code}')
def inspect(scene_code:str):
    if not service.options()['read_enabled']:raise HTTPException(403,detail={'code':'vendor_v2_disabled'})
    return call(cloud.inspect_scene,scene_code)


@router.post('/imports',status_code=202)
def submit(body:Body,idempotency_key:str=Header(alias='Idempotency-Key')):
    return call(service.submit,body.scene_code,idempotency_key,body.confirmed)


@router.get('/imports')
def recent(limit:int=Query(default=5,ge=1,le=5)):return call(service.recent,limit)


@router.get('/imports/{import_id}')
def read(import_id:str):return call(service.read,import_id)


@router.get('/imports/{import_id}/processing-target')
def processing_target(import_id:str):return call(service.processing_target,import_id)


class ProcessingBody(BaseModel):
    model_config=ConfigDict(extra='forbid')
    version_id:str=Field(pattern=r'^scan-[a-f0-9]{32}$')
    manifest_sha256:str=Field(pattern=r'^[a-f0-9]{64}$')
    confirmed:bool=Field(strict=True)


@router.post('/imports/{import_id}/processing-target',status_code=201)
def register_processing_target(import_id:str,body:ProcessingBody,idempotency_key:str=Header(alias='Idempotency-Key')):
    return call(service.register_processing_target,import_id,body.version_id,body.manifest_sha256,idempotency_key,body.confirmed)


@router.get('/submissions/{key_hash}')
def recover(key_hash:str):return call(service.recover,key_hash)
