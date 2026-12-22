import unittest
from tools.integration.controlled_v15_cpu_recovery import remote_source


class RecoveryTests(unittest.TestCase):
    def test_exact_tmp_directory_only(self):
        for path in ('/app/data','/tmp/other','/tmp/controlled-v15-cpu-x/../data'):
            with self.assertRaises(ValueError):remote_source(path)

    def test_readonly_source_compiles(self):
        source=remote_source('/tmp/controlled-v15-cpu-sj037_yt')
        compile(source,'<recovery>','exec')
        self.assertNotIn('subprocess',source)
        self.assertNotIn('write_text',source)
        self.assertIn('131072',source)
