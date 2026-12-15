"""Pinned execution review tests only. No live Docker/SSH or Blender."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.integration import model_scene_build_execute as execute, model_scene_build_review as review


class ExecutionReview(unittest.TestCase):
    def runtime(self):
        return {'actual_runtime':{'image':'fixture:only','image_id':'sha256:'+'a'*64},
                'app_data_mount':{'Source':'/fixture/data/app-data'},'compose_sha256':{},'lock':{},'original_launcher_sha256':'b'*64}

    def prepared(self, temporary):
        source=review.prepare(Path(temporary));folder=Path(source['directory'])
        inspect=folder/'inspect';inspect.mkdir();runtime=inspect/'runtime.json'
        runtime.write_text(json.dumps(self.runtime()),encoding='utf-8')
        (inspect/'binding.json').write_text(json.dumps({'review_sha256':source['review_sha256'],
            'runtime_report_sha256':review.digest(runtime.read_bytes()),'blockers':[]}),encoding='utf-8')
        return execute.prepare(folder/'review.json',runtime)

    def test_plan_pins_image_lock_scope_and_executor_without_execution(self):
        with tempfile.TemporaryDirectory() as temporary,patch.object(execute.subprocess,'run') as run:
            result=self.prepared(temporary);run.assert_not_called()
            path=Path(result['plan']);plan=json.loads(path.read_text())
            self.assertFalse(plan['execution_approved'])
            self.assertEqual(review.digest(path.read_bytes()),result['plan_sha256'])
            self.assertEqual(execute.docker_args(plan),plan['docker_create_argv'])
            command=plan['docker_create_argv']
            for required in ('never','runc','none','--read-only','8g','--cap-drop','ALL'):self.assertIn(required,command)
            self.assertNotIn('--gpus',command);self.assertNotIn('--privileged',command)
            self.assertIn('sha256:'+'a'*64,command)
            self.assertTrue(plan['remote_directory'].startswith('/fixture/data/isolated-cpu-builds/'))
            self.assertTrue(any('src=/fixture/data/app-data/.room_animation_gpu.lock,' in part for part in command))
            self.assertFalse(any('src=/fixture/data/app-data,dst=' in part for part in command))
            compile(execute.host_code(),'host-code','exec')

    def test_modified_plan_rejected_before_marking_or_ssh(self):
        with tempfile.TemporaryDirectory() as temporary,patch.object(execute.subprocess,'run') as run:
            result=self.prepared(temporary);path=Path(result['plan'])
            with self.assertRaises(ValueError):execute.execute(path,'0'*64)
            self.assertFalse((path.parent/'execution-requested.json').exists());run.assert_not_called()

    def test_changed_executor_binding_cannot_run(self):
        with tempfile.TemporaryDirectory() as temporary,patch.object(execute.subprocess,'run') as run:
            result=self.prepared(temporary);path=Path(result['plan']);plan=json.loads(path.read_text())
            plan['executor_sha256']='0'*64;path.write_text(json.dumps(plan),encoding='utf-8')
            with self.assertRaises(ValueError):execute.execute(path,review.digest(path.read_bytes()))
            run.assert_not_called()
