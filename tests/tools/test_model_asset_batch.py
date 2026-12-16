"""Offline executor safety tests. Never SSH/Docker/build/backup/render."""
import ast
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from tools.integration import model_asset_batch as batch
from tools.integration.model_asset_batch_payload import HOST


class ModelAssetBatch(unittest.TestCase):
    def resume_plan(self,root,new_backup=False,trial_only=False,build_authorized=False):
        cfg={'scope':'trial_existing_candidate_only' if trial_only else 'resume_candidate_build_cpu_trial','runtime':{},'compose_sha256':{},
             'reuse_backup':{'receipt_sha256':'b'*64}}
        if trial_only:cfg.update(existing_image_id='sha256:'+'a'*64,trial_identity={'uid':1009,'gid':1009})
        raw={'candidate-context.tar.gz':b'candidate','trial-package.tar.gz':b'trial',
             'batch-config.json':json.dumps(cfg).encode(),'host.py':b'not-executed-test-host'}
        for name,content in raw.items():(root/name).write_bytes(content)
        plan={'scope':cfg['scope'],'production_switch_authorized':False,'gpu_authorized':False,
              'blender_build_authorized':False,'materials':{n:batch.sha(b) for n,b in raw.items()},
              'executor_sources':{n:batch.sha((batch.ROOT/n).read_bytes()) for n in batch.SOURCES},
              'expected_runtime':{},'compose_sha256':{},'new_backup_authorized':new_backup,
              'reuse_backup_receipt_sha256':'b'*64}
        if trial_only:plan.update(candidate_build_authorized=build_authorized,existing_image_id=cfg['existing_image_id'],trial_identity=cfg['trial_identity'])
        path=root/'plan.json';path.write_text(json.dumps(plan));return path,batch.sha(path.read_bytes())

    def test_trial_only_binds_existing_image_and_forbids_build(self):
        with tempfile.TemporaryDirectory() as temporary:
            path,sha=self.resume_plan(Path(temporary),trial_only=True)
            _,plan,cfg=batch.configuration(path,sha)
            self.assertFalse(plan['candidate_build_authorized'])
            self.assertEqual(cfg['existing_image_id'],'sha256:'+'a'*64)
            self.assertEqual(cfg['trial_identity']['gid'],1009)

    def test_trial_only_rejects_build_authorization(self):
        with tempfile.TemporaryDirectory() as temporary:
            path,sha=self.resume_plan(Path(temporary),trial_only=True,build_authorized=True)
            with self.assertRaisesRegex(ValueError,'Existing-image'):
                batch.configuration(path,sha)

    def test_resume_flag_cannot_run_trial_only_plan(self):
        with tempfile.TemporaryDirectory() as temporary:
            path,sha=self.resume_plan(Path(temporary),trial_only=True)
            with patch.object(batch.subprocess,'run') as run:
                with self.assertRaisesRegex(ValueError,'flag scope'):
                    batch.execute(path,sha,expected_scope='resume_candidate_build_cpu_trial')
                run.assert_not_called()

    def test_resume_materials_exclude_backup_execution_payload(self):
        with tempfile.TemporaryDirectory() as temporary:
            path,sha=self.resume_plan(Path(temporary))
            _,plan,cfg=batch.configuration(path,sha)
            self.assertNotIn('backup-host.py',plan['materials'])
            self.assertFalse(plan['new_backup_authorized'])
            self.assertEqual(cfg['scope'],'resume_candidate_build_cpu_trial')

    def test_resume_cannot_authorize_new_backup(self):
        with tempfile.TemporaryDirectory() as temporary:
            path,sha=self.resume_plan(Path(temporary),new_backup=True)
            with self.assertRaisesRegex(ValueError,'backup binding'):
                batch.configuration(path,sha)

    def test_old_execution_flag_cannot_run_resume_plan(self):
        with tempfile.TemporaryDirectory() as temporary:
            path,sha=self.resume_plan(Path(temporary))
            with patch.object(batch.subprocess,'run') as run:
                with self.assertRaisesRegex(ValueError,'flag scope'):
                    batch.execute(path,sha,expected_scope='backup_build_cpu_trial_no_switch')
                run.assert_not_called()
            self.assertFalse((path.parent/'execution-requested.json').exists())

    def test_remote_sources_compile_for_server_python(self):
        ast.parse(HOST,feature_version=(3,10))
        ast.parse((batch.ROOT/'tools/integration/model_asset_batch_trial.py').read_text(),feature_version=(3,10))
        self.assertNotIn("'compose','up'",HOST)
        self.assertIn("'--runtime','runc','--network','none','--read-only'",HOST)
        self.assertIn("'--cpus','4','--memory','8g','--memory-swap','8g'",HOST)
        self.assertNotIn('dst=/app/data',HOST)

    def test_trial_mounts_have_group_access_without_dac_override(self):
        self.assertIn("'--user','0:'+str(trial_gid)",HOST)
        self.assertIn("path.chmod(0o750 if path.is_dir() else 0o640)",HOST)
        self.assertIn("(target/'trial-data').chmod(0o770)",HOST)
        self.assertIn("'--env','PYTHONPATH=/app'",HOST)
        self.assertIn("'--cap-drop','ALL'",HOST)
        self.assertNotIn('DAC_OVERRIDE',HOST)
        self.assertNotIn('chmod(0o777)',HOST)
        driver=(batch.ROOT/'tools/integration/model_asset_batch_trial.py').read_text()
        self.assertIn('os.umask(0o007)',driver)

    def test_bad_scope_stops_before_subprocess_or_writes(self):
        stream=io.StringIO()
        with patch.dict(sys.modules,{'fcntl':SimpleNamespace()}),patch.object(sys,'stdin',io.StringIO(json.dumps({'scope':'not_approved'}))),contextlib.redirect_stdout(stream),patch('subprocess.run') as run,patch('subprocess.check_output') as query:
            with self.assertRaises(SystemExit):exec(HOST,{})
            run.assert_not_called();query.assert_not_called()
        value=json.loads(stream.getvalue())
        self.assertFalse(value['deployed']);self.assertFalse(value['render_started'])

    def test_plan_tamper_prevents_ssh(self):
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'plan.json';path.write_text('{}')
            with patch.object(batch.subprocess,'run') as run:
                with self.assertRaisesRegex(ValueError,'SHA mismatch'):
                    batch.execute(path,'0'*64)
                run.assert_not_called()

    def test_existing_request_is_preserved_without_retry(self):
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'plan.json';path.write_text('{}')
            marker=path.parent/'execution-requested.json';marker.write_text('{"report_directory":"existing"}')
            with patch.object(batch,'configuration',return_value=(path,{},{})),patch.object(batch.subprocess,'run') as run:
                with self.assertRaisesRegex(RuntimeError,'already has an execution'):
                    batch.execute(path,'reviewed-test')
                run.assert_not_called()
            self.assertEqual(len(list(path.parent.iterdir())),2)
            self.assertIn('existing',marker.read_text())

    def test_archive_rejects_symlink(self):
        import tarfile
        stream=io.BytesIO()
        with tarfile.open(fileobj=stream,mode='w:gz') as archive:
            entry=tarfile.TarInfo('escape');entry.type=tarfile.SYMTYPE;entry.linkname='/app/data'
            archive.addfile(entry)
        with self.assertRaisesRegex(ValueError,'Unsafe archive'):
            batch.archive_files(stream.getvalue())

    def test_execution_requires_explicit_pause_before_loading_plan(self):
        with patch.object(sys,'argv',['batch','--execute-approved-batch']),patch.object(batch,'execute') as execute,contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):batch.main()
            execute.assert_not_called()


if __name__=='__main__':unittest.main()
