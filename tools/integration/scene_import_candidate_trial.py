"""Closed-gate no-listener candidate check. No container/build/SSH entry point."""
import hashlib
import os
from pathlib import Path
from render_engine.jobs.operation_logging import traced

GATES = ('DK_CLOUD_V2_ENABLED', 'DK_CLOUD_IMPORT_ENABLED', 'SCENE_PROCESSING_REGISTER_ENABLED',
         'MODEL_ASSET_UPLOAD_ENABLED', 'MODEL_ASSET_DELETE_ENABLED', 'MODEL_SPATIAL_PROCESS_ENABLED',
         'MODEL_SCENE_BUILD_ENABLED', 'ROOM_JOB_RENDER_ENABLED', 'ROOM_JOB_V15_ENABLED', 'ROOM_JOB_V15_CONTROLLED_ENABLED')


def verify_installation(root, manifest):
    root = Path(root).resolve()
    if any(os.getenv(name) == '1' for name in GATES):
        raise ValueError('Candidate gates must remain closed')
    required = 'backend/services/scene_processing_registration.py'
    if required not in manifest: raise ValueError('Registration module missing from manifest')
    for name, digest in manifest.items():
        path = root / name
        if Path(name).is_absolute() or '..' in Path(name).parts or not path.resolve().is_relative_to(root) or path.is_symlink():
            raise ValueError('Unsafe installation path')
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('Installed source fingerprint differs')


@traced('scene.import.release', 'closed_candidate_api_trial')
def run(root, manifest):
    verify_installation(root, manifest)
    from fastapi.testclient import TestClient
    from backend.api.main import app
    from backend.services import scene_processing_registration  # noqa: F401
    checks = [('/api/vendor-cloud/v2/options', 200),
              ('/api/room-jobs/options', 200),
              ('/api/vendor-cloud/v2/imports', 403),
              ('/api/vendor-cloud/v2/scenes/fixture', 403),
              ('/api/vendor-cloud/v2/imports/import-' + 'a'*32 + '/processing-target', 403)]
    observations = []
    client = TestClient(app)
    for path, expected in checks:
        response = client.get(path, headers={'X-Trace-ID': 'scene-closed-candidate-trial'})
        if response.status_code != expected: raise ValueError('Closed HTTP contract differs')
        if not response.headers.get('x-request-id') or not response.headers.get('x-trace-id'):
            raise ValueError('Request context missing')
        if path == '/api/vendor-cloud/v2/options' and any(response.json().get(k) is not False for k in
                ('read_enabled', 'import_enabled', 'render_enabled', 'processing_registration_enabled')):
            raise ValueError('API gates differ')
        if path == '/api/room-jobs/options':
            profile=response.json()['profiles']['v15_controlled']
            if response.json()['render_enabled'] is not False or profile['enabled'] is not False or profile['profile_id']!='room8-v15-controls-v2':
                raise ValueError('Room options profile differs')
        observations.append({'status': expected, 'request_id': response.headers['x-request-id']})
    return {'checks': observations, 'closed_api_verified': True, 'database_accessed': False,
            'vendor_contacted': False, 'render_started': False}
