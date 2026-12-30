import json
import unittest
from unittest.mock import patch
import requests
from backend.services import vendor_cloud as cloud


class RequestDiagnosticTests(unittest.TestCase):
    def test_timeout_type_preserved_without_secret(self):
        with patch.object(cloud,'options',return_value={'read_enabled':True}),patch.object(cloud,'new_session',side_effect=requests.exceptions.ConnectTimeout('Authorization=secret')):
            with self.assertRaises(cloud.VendorRequestError) as caught:cloud.vendor_json('/scene/getSceneList',{})
        error=caught.exception
        self.assertEqual(error.code,'vendor_request_failed')
        self.assertEqual(error.diagnostic['exception_type'],'ConnectTimeout')
        self.assertNotIn('secret',str(error)+json.dumps(error.diagnostic))
