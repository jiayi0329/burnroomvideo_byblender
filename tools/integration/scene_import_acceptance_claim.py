"""Exact-task claim primitive for a separately approved single-scene window.

No CLI or connection. Never consumes a different queued job or expires leases.
"""
import re
import uuid
from render_engine.jobs.operation_logging import traced


@traced('scene.import.acceptance','claim_exact_task')
def claim_exact(conn,import_id,scene_code,*,authorized=False):
    if authorized is not True:raise ValueError('Single-task worker not approved')
    if not re.fullmatch(r'import-[a-f0-9]{32}',import_id) or not re.fullmatch(r'[A-Za-z0-9_-]{1,96}',scene_code):
        raise ValueError('Invalid task binding')
    with conn.transaction():
        row=conn.execute('''UPDATE scene_import_jobs SET state='running',phase='resolving',worker_token=%s,
            lease_until=now()+interval '60 seconds',started_at=now(),updated_at=now(),revision=revision+1
            WHERE import_id=%s AND scene_code=%s AND state='queued' RETURNING *''',
            (uuid.uuid4().hex,import_id,scene_code)).fetchone()
        if not row:raise ValueError('Exact approved task not queued; do not retry or claim another')
    return row
