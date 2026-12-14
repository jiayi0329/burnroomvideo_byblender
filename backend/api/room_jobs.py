"""Controlled Room8/R3 task API. Reads do not depend on PostgreSQL availability."""
from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Header, HTTPException, Path as PathParam, Query, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.adapters.postgres import room_job_repository
from backend.services import room_job_service as jobs
from backend.services import room_video
from backend.services import room_spatial_context
from render_engine.jobs.operation_logging import stage

router = APIRouter(prefix='/api/room-jobs', tags=['Room8 jobs'])
Identifier = Annotated[str, Field(pattern=r'^[A-Za-z0-9][A-Za-z0-9_-]{0,95}$', strict=True)]
JobIdentifier = Annotated[str, PathParam(pattern=r'^[A-Za-z0-9][A-Za-z0-9_-]{0,95}$')]


class CreateRoomJob(BaseModel):
    model_config = ConfigDict(extra='forbid')
    scene_code: Identifier
    room_id: Literal['Room8'] = 'Room8'
    asset_version: Identifier
    layout_version_id: Annotated[int, Field(gt=0, strict=True)]
    style_preset: Literal['r3', 'v15', 'v15_controlled'] = 'r3'
    preset: Literal['test', 'final', 'story18'] = 'test'
    camera_mode: Literal['overview', 'closeup', 'storyboard'] = 'overview'
    confirm_render: Annotated[bool, Field(strict=True)]
    approval_job_id: Identifier | None = None
    baseline_id: Literal['room8-v15-18s-movie03'] | None = None
    parameters: dict | None = None

    @model_validator(mode='after')
    def supported_profile(self):
        if self.style_preset in ('v15','v15_controlled'):
            if (self.preset != 'story18' or self.camera_mode != 'storyboard'
                    or self.baseline_id != 'room8-v15-18s-movie03' or self.approval_job_id is not None):
                raise ValueError('V15 requires its fixed baseline, story18 preset and storyboard camera')
        elif self.preset not in ('test', 'final') or self.camera_mode not in ('overview', 'closeup') or self.baseline_id is not None:
            raise ValueError('R3 profile does not accept V15 fields')
        if self.style_preset=='v15_controlled':
            from render_engine.controlled_v15.contract import parameters
            self.parameters=parameters(self.parameters)
        elif self.parameters is not None:raise ValueError('Fixed profiles reject controlled parameters')
        return self


def call(function, *args, _context=None, **kwargs):
    with stage('room.api', 'request_operation', **(_context or {})):
        return guarded_call(function, *args, **kwargs)


def guarded_call(function, *args, **kwargs):
    try:
        return function(*args, **kwargs)
    except jobs.JobError as exc:
        raise HTTPException(exc.status, detail={'code': exc.code}) from None
    except room_job_repository.CatalogUnavailable:
        raise HTTPException(503, detail={'code': 'catalog_unavailable'}) from None
    except (ValueError, KeyError, TypeError, OSError):
        raise HTTPException(409, detail={'code': 'job_inputs_or_evidence_invalid'}) from None
    except RuntimeError:
        raise HTTPException(409, detail={'code': 'render_conflict_or_launcher_error'}) from None
    except Exception:
        raise HTTPException(503, detail={'code': 'room_job_dependency_unavailable'}) from None


@router.get('/options')
def get_options():
    return jobs.options()


@router.get('/sources')
def get_sources():
    return call(room_job_repository.sources)


@router.post('', status_code=202)
def create_job(body: CreateRoomJob, idempotency_key: Annotated[str, Header(
        min_length=8, max_length=96, pattern=r'^[A-Za-z0-9][A-Za-z0-9_-]{7,95}$')]):
    if body.confirm_render is not True:
        raise HTTPException(422, detail={'code': 'explicit_confirmation_required'})
    if body.preset == 'final' and body.camera_mode != 'overview':
        raise HTTPException(422, detail={'code': 'final_requires_overview'})
    # Preserve the original R3 request fingerprint; adding an optional field
    # must not invalidate historical idempotency keys.
    excluded=({'baseline_id'} if body.style_preset=='r3' else set())|({'parameters'} if body.style_preset!='v15_controlled' else set())
    payload = body.model_dump(exclude=excluded)
    return call(jobs.submit, payload, idempotency_key,
                _context={'scene_code': body.scene_code, 'room_id': body.room_id, 'asset_version': body.asset_version})


@router.post('/controlled-preflight')
def controlled_preflight(body: CreateRoomJob):
    if body.style_preset!='v15_controlled':raise HTTPException(422,detail={'code':'controlled_profile_required'})
    from backend.services.room_v15_service import controlled_preflight as preflight
    return call(preflight,body.model_dump(),_context={'scene_code':body.scene_code,'room_id':body.room_id,'asset_version':body.asset_version})


@router.get('')
def list_jobs(scene_code: Annotated[str, Query(pattern=r'^[A-Za-z0-9][A-Za-z0-9_-]{0,95}$')],
              room_id: Literal['Room8'] = 'Room8', limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
    return call(jobs.history, scene_code, limit, offset, _context={'scene_code': scene_code, 'room_id': room_id})


@router.get('/{job_id}')
def get_job(job_id: JobIdentifier, scene_code: Annotated[str, Query(pattern=r'^[A-Za-z0-9][A-Za-z0-9_-]{0,95}$')],
            room_id: Literal['Room8'] = 'Room8'):
    return call(jobs.get_job, scene_code, job_id,
                _context={'scene_code': scene_code, 'room_id': room_id, 'job_id': job_id})


@router.get('/{job_id}/spatial-context')
def spatial_context(job_id: JobIdentifier, scene_code: Annotated[str, Query(pattern=r'^[A-Za-z0-9][A-Za-z0-9_-]{0,95}$')],
                    room_id: Literal['Room8'] = 'Room8'):
    return call(room_spatial_context.get_context, scene_code, job_id,
                _context={'scene_code': scene_code, 'room_id': room_id, 'job_id': job_id})


@router.get('/{job_id}/report')
def report(job_id: JobIdentifier, scene_code: Annotated[str, Query(pattern=r'^[A-Za-z0-9][A-Za-z0-9_-]{0,95}$')],
           room_id: Literal['Room8'] = 'Room8'):
    from backend.services.room_job_report import read_report
    return call(read_report,scene_code,job_id,
                _context={'scene_code':scene_code,'room_id':room_id,'job_id':job_id})


@router.get('/{job_id}/video')
@router.head('/{job_id}/video')
def video(job_id: JobIdentifier, request: Request,
          scene_code: Annotated[str, Query(pattern=r'^[A-Za-z0-9][A-Za-z0-9_-]{0,95}$')], room_id: Literal['Room8'] = 'Room8'):
    def open_video():
        job = jobs.job_directory(scene_code, job_id)
        spec = jobs.snapshot(job, scene_code)
        path = jobs.verified_video(job, spec)
        receipt = jobs.read_document(job, 'video_receipt.json')
        return room_video.response(path, receipt['sha256'], method=request.method,
            range_header=request.headers.get('range'), if_range=request.headers.get('if-range'))
    return call(open_video, _context={'scene_code': scene_code, 'room_id': room_id, 'job_id': job_id})
