"""Read-only candidate preparation tests, no SSH or rendering."""
import json
import io
import tarfile
from types import SimpleNamespace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools.integration import model_real_asset_review as review


class RealAssetReview(unittest.TestCase):
    def test_known_candidate_is_pending_choice_not_authorized(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(review.subprocess,'run') as run:
            result=review.prepare(output_root=Path(tmp));run.assert_not_called()
            raw=Path(result['request']).read_bytes();record=json.loads(raw)
            self.assertEqual(review.digest(raw),result['request_sha256'])
            self.assertFalse(record['asset_choice_confirmed']);self.assertFalse(record['build_authorized'])
            self.assertEqual(set(record['files']),set(review.REQUIRED))

    def test_request_hash_prevents_unreviewed_ssh(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(review.subprocess,'run') as run:
            path=Path(tmp)/'request.json';path.write_text('{}')
            with self.assertRaises(ValueError):review.inspect_source(path,'0'*64)
            run.assert_not_called()

    def test_source_probe_has_no_mutation_or_blender_execution(self):
        compile(review.CONTAINER_PROBE,'container','exec');compile(review.HOST_PROBE,'host','exec')
        for text in (review.CONTAINER_PROBE,review.HOST_PROBE):
            for forbidden in ('write_text','mkdir','unlink','chmod','bpy','docker run','pg_dump'):
                self.assertNotIn(forbidden,text)

    def test_download_is_a_separate_local_copy_with_sha_checks_no_registration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);data={name:('fixture '+name).encode() for name in review.REQUIRED}
            request=root/'request.json';request.write_text(json.dumps({'files':{k:review.digest(v) for k,v in data.items()},'scene_code':'fixture'}))
            stream=io.BytesIO()
            with tarfile.open(fileobj=stream,mode='w') as archive:
                for name,raw in data.items():
                    entry=tarfile.TarInfo(name);entry.size=len(raw);archive.addfile(entry,io.BytesIO(raw))
            def reply(*args,**kwargs):kwargs['stdout'].write(stream.getvalue());return SimpleNamespace(returncode=0)
            with patch.object(review,'ROOT',root),patch.object(review.subprocess,'run',side_effect=reply) as run:
                result=review.download_source(request,review.digest(request.read_bytes()));run.assert_called_once()
            self.assertTrue(result['all_sha_verified']);self.assertFalse(result['asset_registered']);self.assertFalse(result['remote_files_written'])
            for name,raw in data.items():self.assertEqual((Path(result['local_source'])/name).read_bytes(),raw)
