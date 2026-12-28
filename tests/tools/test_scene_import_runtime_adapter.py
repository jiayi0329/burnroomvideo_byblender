import json
import unittest
from unittest.mock import patch
from tools.integration.scene_import_runtime_adapter import reconcile,rollback


class RuntimeTests(unittest.TestCase):
    def runtime(self):return {'image':'old','image_id':'sha256:old','project':'test','working_dir':'/fixture','compose_files':['/fixture/base.yml']}

    def detail(self,running=True):
        r=self.runtime()
        return {'Config':{'Image':r['image'],'Labels':{'com.docker.compose.project.config_files':','.join(r['compose_files']),
          'com.docker.compose.project.working_dir':r['working_dir'],'com.docker.compose.project':r['project']}},
          'Image':r['image_id'],'State':{'Running':running},'Mounts':[{'Destination':'/app/data','Source':'/data/zhaojy/burnroom-data/app-data','Type':'bind'}]}

    @patch('tools.integration.scene_import_runtime_adapter.query')
    def test_original_runtime(self,q):
        q.side_effect=['container',json.dumps(self.detail())]
        result=reconcile(self.runtime(),'new-id','new','/new.yml')
        self.assertEqual(result['state'],'original');self.assertTrue(result['verified'])

    @patch('tools.integration.scene_import_runtime_adapter.query')
    def test_ambiguous_stops(self,q):
        q.return_value='one two'
        self.assertEqual(reconcile(self.runtime(),'new','new','/new.yml')['state'],'ambiguous')
        self.assertEqual(q.call_count,1)

    @patch('tools.integration.scene_import_runtime_adapter.query')
    def test_stopped_app_not_verified(self,q):
        q.side_effect=['container',json.dumps(self.detail(False))]
        self.assertFalse(reconcile(self.runtime(),'new','new','/new.yml')['verified'])

    @patch('tools.integration.scene_import_runtime_adapter.query')
    def test_unapproved_rollback_has_no_queries(self,q):
        with self.assertRaises(ValueError):rollback({},'/tmp/no','bad','bad',lambda:True,lambda r:None)
        q.assert_not_called()
