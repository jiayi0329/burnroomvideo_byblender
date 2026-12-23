from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools.integration.scene_import_admin_review import SQL,source,execute


class AdminReviewTests(unittest.TestCase):
    def test_only_readonly_sql_in_program(self):
        code=source({});compile(code,'<admin-readonly>','exec')
        self.assertTrue(SQL.startswith('SELECT '))
        self.assertIn('SET TRANSACTION READ ONLY',code)
        self.assertNotIn('GRANT ',code);self.assertNotIn('CREATE ',code);self.assertNotIn('make_bucket',code)
        self.assertIn('connect(admin=True)',code)

    def test_changed_request_never_connects(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'request.json';p.write_text('{}',encoding='utf-8')
            with patch('subprocess.run',side_effect=AssertionError('SSH forbidden')):
                with self.assertRaisesRegex(ValueError,'SHA mismatch'):execute(p,'0'*64)
