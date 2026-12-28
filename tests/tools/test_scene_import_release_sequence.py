import copy
import unittest
from tools.integration.scene_import_release_sequence import run_sequence, STEPS


class SequenceTests(unittest.TestCase):
    def setup_adapters(self, failure=None, safe=False):
        calls=[]
        def operation(name):
            def invoke(receipt):
                calls.append(name)
                if name == failure: raise RuntimeError('sensitive detail')
                return {'verified':True}
            return invoke
        adapters={name:operation(name) for name in (*STEPS,'rollback_app')}
        adapters['safe_to_rollback']=lambda receipt:safe
        return adapters,calls

    def test_no_authorization_no_side_effect(self):
        adapters,calls=self.setup_adapters()
        with self.assertRaises(ValueError):run_sequence(adapters,lambda r:None)
        self.assertEqual(calls,[])

    def test_success_order_and_intent(self):
        adapters,calls=self.setup_adapters(); saved=[]
        result=run_sequence(adapters,lambda r:saved.append(copy.deepcopy(r)),authorized=True)
        self.assertTrue(result['success']); self.assertEqual(calls,list(STEPS))
        self.assertEqual(saved[0]['pending_stage'],'fresh_preflight')

    def test_each_failure_stops_without_retry(self):
        for failed in STEPS:
            adapters,calls=self.setup_adapters(failed)
            result=run_sequence(adapters,lambda r:None,authorized=True)
            self.assertEqual(calls,list(STEPS[:STEPS.index(failed)+1]))
            self.assertEqual(result['failed_stage'],failed)
            self.assertNotIn('sensitive detail',str(result))
            self.assertFalse(result['success'])

    def test_app_failure_safe_rollback_only(self):
        adapters,calls=self.setup_adapters('readonly_acceptance',safe=True)
        result=run_sequence(adapters,lambda r:None,authorized=True)
        self.assertEqual(result['rollback'],'verified'); self.assertEqual(calls[-1],'rollback_app')

    def test_receipt_write_failure_stops_before_operation(self):
        adapters,calls=self.setup_adapters()
        def fail(r): raise OSError()
        with self.assertRaises(OSError):run_sequence(adapters,fail,authorized=True)
        self.assertEqual(calls,[])
