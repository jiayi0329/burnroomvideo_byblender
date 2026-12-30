import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from tools.integration.vendor_local_scene_picker import obj_counts,gallery,compare


class PickerTests(unittest.TestCase):
    def test_obj_counts_distinguish_faces_and_triangles(self):
        result=obj_counts(b'v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nvt 0 0\nf 1 2 3 4\n')
        self.assertEqual(result['face_records'],1);self.assertEqual(result['triangles_after_fan_count'],2)
        self.assertFalse(result['full_geometry_validation'])

    def test_gallery_escapes_vendor_text(self):
        text=gallery([{'scene_code':'TEST','name':'<script>alert(1)</script>','obj':{}}])
        self.assertNotIn('<script>',text)

    @patch('tools.integration.vendor_local_scene_picker.run_preview')
    def test_unlisted_or_excess_scenes_never_download(self,preview):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):compare('secret',[{'scene_code':'A'}],['B'],Path(tmp))
            with self.assertRaises(ValueError):compare('secret',[{'scene_code':'A'}],['A']*4,Path(tmp))
        preview.assert_not_called()
