import ast
import unittest
from unittest.mock import patch
from tools.integration.scene_import_storage_bridge import execute,program
from tools.integration.scene_import_http_acceptance import check


class BridgeTests(unittest.TestCase):
    def test_in_memory_program_python310(self):
        source=program();ast.parse(source,feature_version=(3,10))
        self.assertNotIn('print(os.environ',source)
        self.assertIn('connect(admin=True)',source)

    @patch('subprocess.run')
    def test_unapproved_no_command(self,command):
        with self.assertRaises(ValueError):execute('a'*64,{},'bad',lambda:True,lambda r:None)
        command.assert_not_called()

    @patch('urllib.request.build_opener')
    def test_http_refuses_write_or_external_path(self,opener):
        for item in ({'method':'POST','path':'/api/room-jobs','status':200},
                     {'method':'GET','path':'https://example.com','status':200}):
            with self.assertRaises(ValueError):check([item],'fixture')
        opener.return_value.open.assert_not_called()
