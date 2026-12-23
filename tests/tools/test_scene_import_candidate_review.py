import unittest
from tools.integration.scene_import_candidate_review import require_trial


class CandidateReviewTests(unittest.TestCase):
    def receipt(self):
        result={name:True for name in ('trial_complete','migrations_verified','object_readback_verified',
            'rollback_verified','idempotency_and_alias_verified','recent_five_verified',
            'application_role_verified','production_runtime_unchanged','cleanup_complete')}
        result.update({name:False for name in ('vendor_contacted','worker_executed','gpu_used','production_modified')})
        result['cleanup_errors']=[]
        return result

    def test_success_only(self):require_trial(self.receipt())

    def test_failed_cleanup_or_partial_trial_not_accepted(self):
        for key in ('cleanup_complete','migrations_verified','rollback_verified'):
            with self.assertRaises(ValueError):require_trial({**self.receipt(),key:False})
        with self.assertRaises(ValueError):require_trial({**self.receipt(),'cleanup_errors':['error']})

    def test_scope_expansion_not_accepted(self):
        for key in ('worker_executed','vendor_contacted','production_modified'):
            with self.assertRaises(ValueError):require_trial({**self.receipt(),key:True})
