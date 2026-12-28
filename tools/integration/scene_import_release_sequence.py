"""Injected release sequence; no concrete production adapters or execution CLI.

Only a future reviewed adapter may perform operations. Never retry or roll back
database/object changes automatically. Failure receipt preserves completed stages.
"""
from render_engine.jobs.operation_logging import stage, traced

STEPS = ('fresh_preflight', 'backup', 'candidate_build', 'candidate_cpu_trial',
         'migration_002', 'private_bucket', 'switch_app', 'readonly_acceptance')


@traced('scene.import.release', 'protected_sequence')
def run_sequence(adapters, save_receipt, *, authorized=False):
    if authorized is not True: raise ValueError('Production execution not approved')
    if set(adapters) != {*STEPS, 'safe_to_rollback', 'rollback_app'}:
        raise ValueError('Incomplete release adapters')
    receipt = {'completed_stages': [], 'results': {}, 'success': False,
               'failed_stage': None, 'rollback': 'not_requested',
               'database_restore_executed': False, 'objects_deleted': False}
    # Save intent BEFORE each possible side effect; failures in saving stop execution.
    for name in STEPS:
        receipt['pending_stage'] = name
        save_receipt(receipt)
        try:
            with stage('scene.import.release', name):
                result = adapters[name](receipt)
                if not isinstance(result, dict) or result.get('verified') is not True:
                    raise ValueError('Stage verification incomplete')
            receipt['results'][name] = result
            receipt['completed_stages'].append(name)
            receipt['pending_stage'] = None
        except Exception as exc:
            receipt['failed_stage'] = name
            receipt['error_type'] = type(exc).__name__  # Never save raw exceptions/credentials.
            if name in ('switch_app', 'readonly_acceptance'):
                receipt['rollback'] = 'requires_runtime_reconciliation'
                save_receipt(receipt)
                try:
                    if adapters['safe_to_rollback'](receipt) is True:
                        receipt['rollback'] = 'requested'
                        save_receipt(receipt)
                        result = adapters['rollback_app'](receipt)
                        receipt['rollback'] = 'verified' if isinstance(result, dict) and result.get('verified') is True else 'unverified'
                    else:
                        receipt['rollback'] = 'blocked_unsafe_or_unknown'
                except Exception as rollback_error:
                    receipt['rollback'] = 'failed'
                    receipt['rollback_error_type'] = type(rollback_error).__name__
            save_receipt(receipt)
            return receipt
        save_receipt(receipt)
    receipt['success'] = True
    save_receipt(receipt)
    return receipt
