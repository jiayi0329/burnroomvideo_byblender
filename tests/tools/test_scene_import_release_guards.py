import unittest
from unittest.mock import MagicMock
from tools.integration.scene_import_release_guards import validate_backup, rollback_arguments, provision_private_bucket


class ReleaseGuards(unittest.TestCase):
    def test_unapproved_bucket_never_contacts_storage(self):
        client = MagicMock()
        with self.assertRaises(ValueError): provision_private_bucket(client)
        self.assertEqual(client.mock_calls, [])

    def test_existing_policy_is_not_removed(self):
        client = MagicMock(); client.bucket_exists.return_value = True
        client.get_bucket_policy.return_value = '{}'
        with self.assertRaises(ValueError): provision_private_bucket(client, authorized=True)
        client.make_bucket.assert_not_called(); client.delete_bucket_policy.assert_not_called()

    def test_backup_binds_every_compose_and_runtime(self):
        runtime = {'image_id':'fixture'}; chain = {'/fixture/a.yml':'a'*64}
        receipt = {k:True for k in ('backup_complete','database_dump_format_checked','running_image_unchanged','compose_unchanged','original_inputs_unchanged')}
        receipt.update(expected_runtime=runtime, compose_sha256=chain, backup_directory='/data/zhaojy/burnroom-data/deploy-backups/test', rollback_image='burnroom-app:rollback-test', sha256={k:'a'*64 for k in ('database.dump','image-tag.txt','rollback-image.override.yml','compose-1.yml')})
        self.assertTrue(validate_backup(receipt,runtime,chain))
        receipt['sha256']['compose-1.yml']='b'*64
        with self.assertRaises(ValueError): validate_backup(receipt,runtime,chain)

    def test_rollback_only_app_preserves_chain(self):
        runtime={'project':'fixture','working_dir':'/home/zhaojy/burnroom-prod','compose_files':['/home/zhaojy/burnroom-prod/base.yml']}
        args=rollback_arguments(runtime,'/home/zhaojy/burnroom-prod/new/rollback.yml')
        self.assertEqual(args[-1], 'app-server'); self.assertIn('--no-deps',args)
        with self.assertRaises(ValueError): rollback_arguments(runtime,'/tmp/rollback.yml')
