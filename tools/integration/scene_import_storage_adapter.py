"""Concrete production storage step, callable only by reviewed locked executor.

No CLI or automatic connection. Caller supplies existing authenticated clients,
verified backup and durable receipt writer; never delete a bucket or roll back a
committed migration automatically.
"""
from render_engine.jobs.operation_logging import stage, traced
from tools.integration.scene_import_migration_step import apply_002
from tools.integration.scene_import_release_guards import validate_backup, provision_private_bucket


@traced('scene.import.release','storage_configuration')
def configure_storage(connect_admin, client, save, *, raw_sql, sql_sha, role,
                      backup, runtime, compose_sha256, authorized=False):
    if authorized is not True: raise ValueError('Storage mutation not approved')
    validate_backup(backup,runtime,compose_sha256)
    result={'migration_committed':False,'bucket_created':False,'success':False,
            'automatic_database_restore':False,'automatic_object_cleanup':False}
    # This release was reviewed with an absent bucket. Do not adopt a raced or
    # pre-existing bucket with unknown ownership/access merely because it has no policy.
    if client.bucket_exists('burnscape-scan-imports'):
        raise ValueError('Reviewed absent bucket now exists; reconcile before migration')
    result['pending_stage']='migration';save(dict(result))
    try:
        with stage('scene.import.release','production_002_transaction'):
            with connect_admin() as conn:
                migrated=apply_002(conn,raw_sql,sql_sha,role)
            # psycopg context commits only on successful exit.
            result['migration_committed']=True
            result['migration_sha256']=migrated['sha256']
        result['pending_stage']='bucket';save(dict(result))
        with stage('scene.import.release','production_bucket_configuration'):
            bucket=provision_private_bucket(client,authorized=True)
            result.update(bucket=bucket['bucket'],bucket_created=bucket['created'],
                          anonymous_policy_absent=bucket['anonymous_policy_absent'])
        result['pending_stage']=None
        result['success']=True
    except Exception as exc:
        result['error_type']=type(exc).__name__
        # A connection loss during commit, or make_bucket error, may be ambiguous.
        result['reconciliation_required']=True
    save(dict(result))
    return result
