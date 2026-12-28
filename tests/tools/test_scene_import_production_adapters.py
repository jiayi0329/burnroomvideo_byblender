import unittest
from unittest.mock import MagicMock,patch
from tools.integration.scene_import_storage_adapter import configure_storage
from tools.integration.scene_import_app_adapter import switch_app


class AdapterTests(unittest.TestCase):
    def args(self):
        return dict(raw_sql=b'fixture',sql_sha='fixture',role='app',backup={},runtime={},compose_sha256={})

    def test_unapproved_storage_has_no_connections(self):
        connect=MagicMock();client=MagicMock()
        with self.assertRaises(ValueError):configure_storage(connect,client,lambda r:None,**self.args())
        connect.assert_not_called();self.assertEqual(client.mock_calls,[])

    @patch('tools.integration.scene_import_storage_adapter.validate_backup')
    @patch('tools.integration.scene_import_storage_adapter.apply_002',return_value={'sha256':'fixture'})
    @patch('tools.integration.scene_import_storage_adapter.provision_private_bucket',side_effect=RuntimeError('secret'))
    def test_bucket_failure_preserves_migration(self,*mocks):
        saved=[]
        client=MagicMock();client.bucket_exists.return_value=False
        result=configure_storage(MagicMock(),client,saved.append,authorized=True,**self.args())
        self.assertTrue(result['migration_committed'])
        self.assertFalse(result['success']);self.assertTrue(result['reconciliation_required'])
        self.assertNotIn('secret',str(result))

    @patch('tools.integration.scene_import_app_adapter.subprocess.check_output')
    def test_switch_refuses_before_commands(self,command):
        with self.assertRaises(ValueError):
            switch_app({},'/tmp/no.yml',expected_image_id='bad',candidate_tag='bad',verify_current=lambda:True,
                       verify_idle_and_closed=lambda:True,save=lambda r:None)
        command.assert_not_called()

    @patch('tools.integration.scene_import_storage_adapter.validate_backup')
    @patch('tools.integration.scene_import_storage_adapter.apply_002',side_effect=RuntimeError())
    def test_migration_failure_never_calls_bucket(self,*mocks):
        client=MagicMock()
        client.bucket_exists.return_value=False
        result=configure_storage(MagicMock(),client,lambda r:None,authorized=True,**self.args())
        self.assertFalse(result['migration_committed']);client.make_bucket.assert_not_called()
