"""Local archives/temporary fixtures only; no SSH, Docker, DB or Blender."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from tools.integration import room8_v15_release as release
from render_engine.jobs.operation_logging import bind_context

ROOT = Path(__file__).resolve().parents[2]


class ReleaseReview(unittest.TestCase):
    def test_readonly_preflight_adds_compose_hashes_and_dump_version_not_database_dump(self):
        self.assertIn("result['compose_sha256']", release.REMOTE_HOST)
        self.assertIn("'pg_dump','--version'", release.REMOTE_HOST)
        self.assertNotIn('.Config.Env', release.REMOTE_HOST)
        self.assertNotIn('pg_restore', release.REMOTE_HOST)
        self.assertNotIn('pg_dump -', release.REMOTE_HOST)

    def test_private_root_matches_persistent_archive_evidence_layout(self):
        from pathlib import PurePosixPath
        from tools.integration import room8_v15_archive as archive
        import inspect
        root = PurePosixPath(release.PRIVATE_ROOT)
        self.assertEqual(root.parts[-2:], ('evidence', 'code'))
        self.assertEqual(root.parent.parent.name, 'archive-cc9a67e8ceda462c89f410c918ff264d')
        self.assertIn("dst=target/'evidence'/name", inspect.getsource(archive.remote_archive))

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def tar(self, name, kind=tarfile.REGTYPE):
        target = self.root / 'input.tar'
        with tarfile.open(target, 'w') as stream:
            member = tarfile.TarInfo(name)
            member.type = kind
            if kind == tarfile.SYMTYPE:
                member.linkname = '../outside'
            member.size = 1 if kind == tarfile.REGTYPE else 0
            stream.addfile(member, io.BytesIO(b'x') if member.size else None)
        return target

    def test_unpack_refuses_traversal_absolute_and_links(self):
        for index, (name, kind) in enumerate((('../escape', tarfile.REGTYPE),
                ('/absolute', tarfile.REGTYPE), ('a\\b', tarfile.REGTYPE),
                ('link', tarfile.SYMTYPE), ('device', tarfile.CHRTYPE))):
            with self.subTest(name=name), self.assertRaises(ValueError):
                release.unpack(self.tar(name, kind), self.root / f'out{index}')

    def test_unpack_never_overwrites_existing_destination(self):
        target = self.root / 'out';target.mkdir()
        (target / 'keep').write_bytes(b'keep')
        with self.assertRaises(FileExistsError):
            release.unpack(self.tar('keep'), target)
        self.assertEqual((target / 'keep').read_bytes(), b'keep')

    def test_frozen_bytes_never_convert_newlines_or_accept_drift(self):
        source = self.root / 'r1.json';source.write_bytes(b'{"test":1}\n')
        expected = b'{"test":1}\r\n'
        entry = {'sha256': hashlib.sha256(expected).hexdigest(), 'checkout_eol': None}
        with self.assertRaises(ValueError):
            release.frozen_bytes(source, 'configs/render/room_fire_round1.json', entry)
        self.assertEqual(source.read_bytes(), b'{"test":1}\n')
        with self.assertRaises(ValueError):
            release.frozen_bytes(source, 'backend/database/migrations/001_rooms.sql', entry)
        source.write_bytes(b'{"test":2}\n')
        with self.assertRaises(ValueError):
            release.frozen_bytes(source, 'configs/render/room_fire_round1.json', entry)
        source.write_bytes(expected)
        self.assertEqual(release.frozen_bytes(source, 'configs/render/room_fire_round1.json', entry), expected)

    def test_collect_frozen_uses_exact_git_or_existing_bytes_only(self):
        commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
        blobs, origins = release.collect_frozen(ROOT, commit)
        manifest = json.loads((ROOT / release.MANIFEST).read_text(encoding='utf-8'))
        self.assertEqual(len(blobs), 75)
        self.assertEqual(origins['configs/render/room_fire_round1.json'], 'working_tree_exact_sha')
        for name, raw in blobs.items():
            self.assertEqual(hashlib.sha256(raw).hexdigest(), manifest['source_files'][name]['sha256'])

    def test_real_assembly_keeps_legacy_r1_and_frozen_v15_separate_and_logs(self):
        canonical = self.root / 'canonical';canonical.mkdir()
        for name in dict.fromkeys((*release.PACKAGE_FILES, *release.CODE_FILES)):
            target = canonical / name;target.parent.mkdir(parents=True, exist_ok=True)
            raw = (ROOT / name).read_bytes()
            if name in ('backend/database/migrations/001_rooms.sql', 'configs/render/room_fire_round1.json'):
                raw = subprocess.check_output(['git', 'show', 'HEAD:' + name], cwd=ROOT)
            target.write_bytes(raw)
        events = []
        with bind_context(trace_id='release-test-trace', sink=SimpleNamespace(write=events.append)):
            files = release.assemble(ROOT, canonical, self.root / 'install')
        install = self.root / 'install'
        name = 'configs/render/room_fire_round1.json'
        manifest = json.loads((ROOT / release.MANIFEST).read_text(encoding='utf-8'))
        self.assertEqual((install / name).read_bytes(), (canonical / name).read_bytes())
        self.assertEqual(release.digest(install / 'v15-runtime' / name), manifest['source_files'][name]['sha256'])
        self.assertNotEqual(release.digest(install / name), release.digest(install / 'v15-runtime' / name))
        self.assertEqual(len(release.verify_sources(install / 'v15-runtime')['source_files']), 75)
        self.assertFalse(any((install / 'v15-runtime' / name).exists() for name in manifest['private_inputs']))
        self.assertIn('backend/services/room_job_report.py', files)
        self.assertTrue(any(e.get('operation') == 'room.v15.release' and e.get('event') == 'success' for e in events))
        self.assertTrue(all(e.get('trace_id') == 'release-test-trace' for e in events))
        self.assertNotIn('Authorization', json.dumps(events))

    def test_output_outside_release_is_rejected_before_subprocess(self):
        with patch.object(release.subprocess, 'check_output') as process, self.assertRaises(ValueError):
            release.prepare(ROOT, self.root / 'outside')
        process.assert_not_called()

    def test_candidate_and_rollback_overrides_keep_both_submission_gates_closed(self):
        for image in (release.BASE_IMAGE, 'burnroom-app:v15-web-test'):
            text = release.closed_override(image)
            self.assertIn('    image: ' + image, text)
            self.assertIn('ROOM_JOB_RENDER_ENABLED: "0"', text)
            self.assertIn('ROOM_JOB_V15_ENABLED: "0"', text)
            self.assertNotIn('volumes:', text)
            self.assertNotIn('postgres', text)
            self.assertNotIn('minio', text)

    def test_remote_inspection_invalid_output_never_opens_ssh(self):
        with patch.object(release.subprocess, 'run') as process, self.assertRaises(ValueError):
            release.inspect_remote(self.root / 'outside')
        process.assert_not_called()

    def test_remote_inspection_uses_fixed_readonly_scope_and_correlated_log(self):
        from types import SimpleNamespace
        events = []
        output = ROOT / 'release/out/v15-release-review/test-fixtures'
        response = {'_test_fixture': True, 'readonly': True, 'deployed': False, 'render_started': False,
            'remote_files_written': False, 'private_inputs_verified': True}
        with patch.object(release.subprocess, 'run', return_value=SimpleNamespace(returncode=0, stdout=json.dumps(response))) as remote, \
             bind_context(trace_id='readonly-probe-test', sink=SimpleNamespace(write=events.append)):
            report = release.inspect_remote(output)
        command = remote.call_args.args[0]
        self.assertEqual(command[0], 'ssh')
        self.assertIn('StrictHostKeyChecking=yes', command)
        payload = json.loads(remote.call_args.kwargs['input'])
        self.assertEqual(payload['expected_image_id'], release.BASE_IMAGE_ID)
        self.assertEqual(payload['private_root'], release.PRIVATE_ROOT)
        self.assertEqual(len(payload['private_inputs']), 8)
        for forbidden in ('docker compose', 'docker restart', 'docker build', 'docker stop'):
            self.assertNotIn(forbidden, release.REMOTE_HOST)
        self.assertTrue(report['readonly'])
        self.assertTrue(any(e.get('operation') == 'room.v15.release' and e.get('event') == 'success' for e in events))
        # Preserve the tiny local test receipt as evidence, never remote writes.

    def test_ssh_failure_is_not_retried_and_logs_failure(self):
        from types import SimpleNamespace
        events = []
        with patch.object(release.subprocess, 'run', return_value=SimpleNamespace(returncode=255, stdout='')) as remote, \
             bind_context(trace_id='readonly-failure-test', sink=SimpleNamespace(write=events.append)), self.assertRaises(RuntimeError):
            release.inspect_remote(ROOT / 'release/out/v15-release-review')
        self.assertEqual(remote.call_count, 1)
        self.assertTrue(any(e.get('event') == 'failure' for e in events))

    def test_container_failure_reports_stage_without_private_stderr(self):
        import sys
        script = "def container_probe(cfg):\n cfg['_probe_stage']='blender_version'\n raise FileNotFoundError(2,'private diagnostic text')\n" + release.PROBE_ENTRY
        reply = subprocess.run([sys.executable, '-B', '-c', script], input='{}',
            text=True, capture_output=True, check=False)
        self.assertEqual(reply.returncode, 2)
        result = json.loads(reply.stdout)
        self.assertEqual(result['failed_stage'], 'blender_version')
        self.assertEqual(result['exception_type'], 'FileNotFoundError')
        self.assertEqual(result['errno'], 2)
        self.assertNotIn('private diagnostic text', reply.stdout + reply.stderr)

    def test_runtime_directory_selected_and_broken_copy_never_falls_back(self):
        from backend.services import room_v15_service as service
        with patch.object(service, 'project_root', return_value=self.root):
            self.assertEqual(service.runtime_source_root(), self.root)
            candidate = self.root / 'v15-runtime';candidate.mkdir()
            self.assertEqual(service.runtime_source_root(), candidate)
            self.assertFalse(service.capability()['code_available'])
            candidate.rmdir();candidate.write_text('not a directory', encoding='utf-8')
            with self.assertRaises(ValueError):service.runtime_source_root()
            self.assertFalse(service.capability()['code_available'])


if __name__ == '__main__':
    unittest.main()
