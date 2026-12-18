"""Opt-in cloud reads and explicit one-shot imports; no credentials accepted by the browser."""
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from backend.services import vendor_cloud as cloud, model_assets

router = APIRouter(prefix='/api/vendor-cloud', tags=['vendor cloud import'])


def call(function, *args):
    try:
        return function(*args)
    except model_assets.AssetError as error:
        raise HTTPException(error.status, detail={'code': error.code}) from None
    except Exception:
        raise HTTPException(502, detail={'code': 'vendor_request_failed'}) from None


class ImportRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    scene_code: str = Field(pattern=r'^[A-Za-z0-9_-]{1,96}$')
    confirmed: bool = Field(strict=True)


@router.get('/options')
def options():
    return cloud.options()


@router.get('/scenes/page/{page}')
def scenes(page: int):
    return call(cloud.scenes, page)


@router.get('/scenes/{scene_code}')
def inspect(scene_code: str):
    return call(cloud.inspect_scene, scene_code)


@router.post('/imports')
def import_scene(body: ImportRequest, idempotency_key: str = Header(alias='Idempotency-Key')):
    return call(cloud.import_scene, body.scene_code, idempotency_key, body.confirmed)


@router.get('/imports/{import_id}')
def read_import(import_id: str):
    return call(cloud.read_import, import_id)
