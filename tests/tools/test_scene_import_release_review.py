import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from backend.paths import BASELINE_MIGRATION_SHA256
from tools.integration.scene_import_release_review import prepare,inspect,inspection_source,storage_probe


class ReleaseReviewTests(unittest.TestCase):
    def test_preparation_pins_sources_without_remote_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            result=prepare(tmp)
            path=Path(result['review']);review=json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),result['review_sha256'])
            self.assertFalse(review['deployment_approved']);self.assertFalse(review['migration_approved'])
            self.assertEqual(review['baseline_sql_sha256'],BASELINE_MIGRATION_SHA256)
            with tarfile.open(path.parent/'sources.tar.gz','r:gz') as archive:
                names=archive.getnames()
                for module in ('__init__','contract','materials','runner','worker','effects'):
                    self.assertIn('source/render_engine/controlled_v15/'+module+'.py',names)
                self.assertFalse(any('.env.local' in name for name in names))
                sql=archive.extractfile('source/backend/database/migrations/001_rooms.sql').read()
                self.assertEqual(hashlib.sha256(sql).hexdigest(),BASELINE_MIGRATION_SHA256)
            self.assertTrue(list(path.parent.rglob('*.jsonl')))

    def test_changed_review_does_not_connect(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'review.json';path.write_text('{}',encoding='utf-8')
            with patch('subprocess.run',side_effect=AssertionError('SSH forbidden')):
                with self.assertRaisesRegex(ValueError,'SHA changed'):inspect(path,'0'*64)

    def test_readonly_probe_has_no_schema_or_bucket_mutation(self):
        source=inspection_source();compile(source,'<inspection>','exec')
        inner=storage_probe();compile(inner,'<storage>','exec')
        for word in ('make_bucket','put_object','migrate()','INSERT INTO','CREATE TABLE','UPDATE '):self.assertNotIn(word,inner)
        self.assertIn('SET TRANSACTION READ ONLY',inner)
