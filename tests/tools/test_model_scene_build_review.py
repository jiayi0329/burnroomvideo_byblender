"""Review preparation only; no SSH, Docker or Blender execution."""
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import ast

from tools.integration import model_scene_build_review as review


class SceneReview(unittest.TestCase):
    def test_package_is_source_only_and_synthetic_inputs_are_bound(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(review.subprocess,'run') as run:
            result=review.prepare(Path(temporary))
            run.assert_not_called()
            folder=Path(result['directory'])
            self.assertEqual(review.digest((folder/'review.json').read_bytes()),result['review_sha256'])
            manifest=json.loads((folder/'review.json').read_text())
            self.assertFalse(manifest['execution_approved']);self.assertFalse(manifest['runtime_bound'])
            self.assertEqual(manifest['source_triangles'],8)
            self.assertGreater(manifest['expected_clipped_triangles'],0)
            self.assertFalse(manifest['container_policy']['gpu_devices'])
            self.assertEqual(manifest['container_policy']['network'],'none')
            with tarfile.open(folder/'trial-package.tar.gz','r:gz') as archive:
                self.assertEqual(set(archive.getnames()),set(manifest['files'])|{'review.json'})
                for member in archive.getmembers():
                    self.assertTrue(member.isfile());self.assertNotIn('..',Path(member.name).parts)
                    self.assertFalse(member.name.endswith(('.sql','.env','.blend','.glb','.mp4')))
                    if member.name!='review.json':self.assertEqual(review.digest(archive.extractfile(member).read()),manifest['files'][member.name])

    def test_bad_review_hash_stops_before_ssh(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(review.subprocess,'run') as run:
            path=Path(temporary)/'review.json';path.write_text('{}')
            with self.assertRaises(ValueError):review.inspect_runtime(path,'0'*64)
            run.assert_not_called()

    def test_probe_is_valid_python_and_readonly(self):
        source=review.remote_probe();compile(source,'probe','exec')
        for forbidden in ('docker restart','docker run','chmod','unlink(','rmtree(','pg_dump','os.environ'):
            self.assertNotIn(forbidden,source)
        self.assertIn("'docker','exec'",source);self.assertIn("'--version'",source)
        self.assertIn("'/usr/bin/python3'",source)
        self.assertIn('probe_failed_stage',source)
        tree=ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='code' for t in node.targets):
                compile(ast.literal_eval(node.value),'container-probe','exec')

    def test_remote_substage_failure_is_saved_and_visible_without_stderr(self):
        detail={'readonly':True,'failed_stage':'container_readonly_probe','probe_failed_stage':'blender_version',
                'exception_type':'CalledProcessError','command_exit_code':127,'container_exit_code':2,
                'remote_files_written':False,'render_started':False}
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'review.json';path.write_text('{}')
            with patch.object(review.subprocess,'run',return_value=SimpleNamespace(returncode=1,stdout=json.dumps(detail))) as run:
                with self.assertRaises(RuntimeError) as caught:review.inspect_runtime(path,review.digest(b'{}'))
                self.assertIn('blender_version',str(caught.exception));self.assertIn('127',str(caught.exception))
                run.assert_called_once()
            saved=list(Path(temporary).glob('inspect-*/runtime.json'))
            self.assertEqual(len(saved),1);self.assertEqual(json.loads(saved[0].read_text()),detail)
