"""Local-only verification of existing downloaded assets; never builds or writes assets."""
from pathlib import Path
import argparse
import os

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from backend.api.model_assets import router
from backend.services.request_logging import OperationLoggingMiddleware


class ReadonlyGuard:
    """Pure ASGI guard preserves streaming and HEAD completion semantics."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] == 'http' and scope['method'] not in ('GET', 'HEAD'):
            await JSONResponse({'detail': {'code': 'local_evidence_readonly'}}, status_code=403)(scope, receive, send)
            return
        await self.app(scope, receive, send)


def create_app(data_root: Path):
    from backend.paths import project_root
    from backend.services import room_job_service
    base = (project_root() / 'data/cpu').resolve()
    data_root = data_root.resolve()
    if not data_root.is_relative_to(base) or not (data_root / 'uploaded_assets').is_dir():
        raise ValueError('Existing downloaded CPU evidence directory required')
    for name in ('MODEL_ASSET_UPLOAD_ENABLED', 'MODEL_ASSET_DELETE_ENABLED',
                 'MODEL_SCENE_BUILD_ENABLED', 'MODEL_SPATIAL_PROCESS_ENABLED'):
        os.environ[name] = '0'
    room_job_service.DATA_ROOT = data_root
    app = FastAPI(title='本地既有资产只读验收', docs_url=None, redoc_url=None)

    app.add_middleware(ReadonlyGuard)
    app.add_middleware(OperationLoggingMiddleware)
    app.include_router(router)
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', type=Path, required=True)
    parser.add_argument('--port', type=int, default=4176)
    args = parser.parse_args()
    import uvicorn
    uvicorn.run(create_app(args.data_root), host='127.0.0.1', port=args.port, access_log=False)


if __name__ == '__main__':
    main()
