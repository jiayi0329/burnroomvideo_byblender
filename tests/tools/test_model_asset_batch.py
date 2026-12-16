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
    def test_remote_sources_compile_for_server_python(self):
        ast.parse(HOST,feature_version=(3,10))
        ast.parse((batch.ROOT/'tools/integration/model_asset_batch_trial.py').read_text(),feature_version=(3,10))
        self.assertNotIn("'compose','up'",HOST)
        self.assertIn("'--runtime','runc','--network','none','--read-only'",HOST)
        self.assertIn("'--cpus','4','--memory','8g','--memory-swap','8g'",HOST)
        self.assertNotIn('dst=/app/data',HOST)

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
