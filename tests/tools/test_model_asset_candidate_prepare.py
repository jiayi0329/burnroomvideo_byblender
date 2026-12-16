"""Offline candidate staging; no SSH, Docker, production data or rendering."""
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from tools.integration import model_asset_candidate_prepare as candidate
from tools.integration import model_asset_release_review as review


class CandidatePreparation(unittest.TestCase):
    def test_buildkit_uses_local_tag_and_requires_bound_id(self):
        runtime={'image':'burnroom-app:test-local','image_id':'sha256:'+'a'*64}
        dockerfile=candidate.dockerfile_for(runtime).decode()
        self.assertTrue(dockerfile.startswith('FROM burnroom-app:test-local\n'))
        self.assertNotIn('FROM sha256:',dockerfile)
        with self.assertRaises(ValueError):
            candidate.dockerfile_for({**runtime,'image':runtime['image_id']})
    def test_sql_staging_keeps_guard_and_rejects_real_changes(self):
        raw = candidate.git_bytes('HEAD',candidate.SQL)
        self.assertEqual(candidate.approved_sql_bytes(raw.replace(b'\n',b'\r\n'),raw),raw)
        with self.assertRaisesRegex(ValueError,'beyond CRLF'):
            candidate.approved_sql_bytes(raw+b'-- changed\n',raw)
        with self.assertRaisesRegex(ValueError,'frozen SHA'):
            candidate.approved_sql_bytes(raw,raw+b'-- changed\n')

    def test_production_recovery_requires_exact_byte_sha(self):
        raw=b'first\nsecond\n'
        reply=type('Reply',(),{'stdout':'a'*40+'\n'})()
        with patch.object(candidate.subprocess,'run',return_value=reply),patch.object(candidate,'git_bytes',return_value=raw):
            found=candidate.recover_source('backend/paths.py',candidate.sha(raw.replace(b'\n',b'\r\n')))
            self.assertEqual(found['encoding'],'git_blob_crlf')
            with self.assertRaisesRegex(ValueError,'No historical'):
                candidate.recover_source('backend/paths.py','0'*64)

    def test_candidate_has_only_reviewed_files_and_keeps_authorization_false(self):
        sql_before=(candidate.ROOT/candidate.SQL).read_bytes()
        with tempfile.TemporaryDirectory() as temporary:
            prepared=review.prepare(Path(temporary))
            actual={'readonly':True,'remote_files_written':False,'active_tasks':0,'invalid_status_files':0,
                    'gates_enabled':{n:False for n in review.GATES},
                    'actual_runtime':{'image':'burnroom-app:synthetic-local','image_id':'sha256:'+'0'*64,'compose_files':['/synthetic/compose.yml']},
                    'compose_sha256':{'/synthetic/compose.yml':'a'*64},'app_data_mount':{},
                    'source_sha256':{name:None for name in review.FILES}}
            path=Path(temporary)/'runtime.json';path.write_text(json.dumps(actual))
            result=candidate.prepare(prepared['review'],path,candidate.sha(path.read_bytes()),Path(temporary))
            report=json.loads(Path(result['report']).read_bytes())
            self.assertFalse(report['execution_approved'])
            self.assertFalse(report['backup_complete'])
            self.assertFalse(report['sql']['included_in_image_update'])
            archive=Path(result['report']).parent/'candidate-context.tar.gz'
            with tarfile.open(fileobj=io.BytesIO(archive.read_bytes())) as stream:
                self.assertEqual(set(stream.getnames()),{'Dockerfile'}|{'install/'+n for n in review.FILES})
                self.assertNotIn('RUN ',stream.extractfile('Dockerfile').read().decode())
            events=[json.loads(line) for p in (Path(result['report']).parent/'operations').glob('*.jsonl') for line in p.read_text().splitlines()]
            self.assertTrue(any(e['event']=='success' and e['duration_ms']>=0 for e in events))
        self.assertEqual((candidate.ROOT/candidate.SQL).read_bytes(),sql_before)


if __name__ == '__main__':
    unittest.main()
