import unittest
from unittest.mock import MagicMock
from tools.integration.scene_import_acceptance_claim import claim_exact


class ExactClaimTests(unittest.TestCase):
    def test_unapproved_never_queries(self):
        conn=MagicMock()
        with self.assertRaises(ValueError):claim_exact(conn,'import-'+'a'*32,'TEST')
        conn.execute.assert_not_called()

    def test_only_exact_scene_and_task(self):
        conn=MagicMock();conn.execute.return_value.fetchone.return_value={'import_id':'import-'+'a'*32}
        claim_exact(conn,'import-'+'a'*32,'TEST',authorized=True)
        sql,args=conn.execute.call_args.args
        self.assertIn('WHERE import_id=%s AND scene_code=%s',sql)
        self.assertEqual(args[1:],('import-'+'a'*32,'TEST'))
        self.assertNotIn('ORDER BY',sql)

    def test_missing_task_never_falls_back(self):
        conn=MagicMock();conn.execute.return_value.fetchone.return_value=None
        with self.assertRaises(ValueError):claim_exact(conn,'import-'+'a'*32,'TEST',authorized=True)
        self.assertEqual(conn.execute.call_count,1)
