"""Additive migration primitive for a future explicitly approved release executor.

No CLI, connection, commit, role creation or password change. Caller owns the
transaction and must verify runtime, backup and maintenance lock first.
"""
import hashlib
from render_engine.jobs.operation_logging import traced
from backend.paths import BASELINE_MIGRATION_SHA256

TABLES = ('scene_import_jobs', 'scene_import_submissions', 'scan_model_versions', 'scene_import_files')


@traced('scene.import.release', 'additive_002_transaction')
def apply_002(conn, raw: bytes, expected_sha: str, role: str):
    from psycopg import sql
    digest = hashlib.sha256(raw).hexdigest()
    if digest != expected_sha or role in ('', 'postgres'):
        raise ValueError('Migration fingerprint or application role invalid')
    conn.execute('SELECT pg_advisory_xact_lock(623017)')
    rows = conn.execute('SELECT version,sha256 FROM schema_migrations ORDER BY version').fetchall()
    if rows != [{'version': '001_rooms.sql', 'sha256': BASELINE_MIGRATION_SHA256}]:
        raise ValueError('Expected exact pre-migration inventory; stop without retry')
    if not conn.execute('SELECT 1 FROM pg_roles WHERE rolname=%s', (role,)).fetchone():
        raise ValueError('Existing application role required')
    conn.execute(raw.decode('utf-8-sig'))
    conn.execute('INSERT INTO schema_migrations VALUES (%s,%s)', ('002_scene_imports.sql', digest))
    for table in TABLES:
        conn.execute(sql.SQL('GRANT SELECT, INSERT, UPDATE ON TABLE {} TO {}').format(sql.Identifier(table), sql.Identifier(role)))
    return {'migration': '002_scene_imports.sql', 'sha256': digest, 'transaction_committed': False,
            'password_changed': False, 'historical_tables_changed': False}
