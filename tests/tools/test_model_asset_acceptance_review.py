import ast
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from tools.integration import model_asset_acceptance_review as review


class AssetAcceptanceReviewTests(unittest.TestCase):
    def test_zip_is_deterministic_and_preserves_source_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            data = {name: ('synthetic '+name).encode() for name in review.SOURCE_HASHES}
            for name, raw in data.items():
                (root/name).write_bytes(raw)
            hashes = {name: review.digest(raw) for name, raw in data.items()}
            first = review.scan_zip(root, hashes)
            self.assertEqual(first, review.scan_zip(root, hashes))
            with zipfile.ZipFile(io.BytesIO(first)) as archive:
                self.assertEqual(set(archive.namelist()), set(data))
                for name, raw in data.items():
                    self.assertEqual(archive.read(name), raw)
                    self.assertEqual((root/name).read_bytes(), raw)
            (root/'mesh.obj').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'SHA differs'):
                review.scan_zip(root, hashes)

    def test_zip_rejects_missing_or_extra_files(self):
        with self.assertRaisesRegex(ValueError, 'Exactly four'):
            review.scan_zip(Path('.'), {'unreviewed.obj': '0'*64})

    def test_changed_review_prevents_ssh(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(review.subprocess, 'run') as ssh:
            path = Path(temporary)/'review.json';path.write_text('{}', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'evidence changed'):
                review.inspect(path, '0'*64)
            ssh.assert_not_called()

    def test_readonly_payload_python310_compatible_and_has_no_mutations(self):
        ast.parse(review.HOST, feature_version=(3, 10))
        for text in ('docker compose', "'up'", "'build'", "'restart'", "'chmod'", "'chown'", 'requests.post', 'urlopen'):
            self.assertNotIn(text, review.HOST)
        self.assertIn('LOCK_EX|fcntl.LOCK_NB', review.HOST)
        self.assertIn('protected_inputs', review.HOST)
        self.assertIn('pending_uploads', review.HOST)

    def test_local_prepare_is_logged_and_not_an_execution_plan(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root/'original';source.mkdir()
            hashes = {}
            for name in review.SOURCE_HASHES:
                raw = ('synthetic '+name).encode();(source/name).write_bytes(raw);hashes[name]=review.digest(raw)
            source_receipt = root/'source-receipt.json'
            source_receipt.write_text(json.dumps({'all_sha_verified': True, 'source_sha256': hashes}))
            glb = root/'data/cpu/trial/output/scene.glb';glb.parent.mkdir(parents=True);glb.write_bytes(b'synthetic glb')
            cpu_receipt = root/'cpu.json';cpu_receipt.write_text(json.dumps({'artifact_sha_verified': True, 'new_build_started': False, 'glb': str(glb), 'outputs': [{'file':'scene.glb','size_bytes':glb.stat().st_size,'sha256':review.digest(glb.read_bytes())}]}))
            compose = {f'/synthetic/compose-{i}.yml': 'a'*64 for i in range(10)}
            runtime = {'image':'old','image_id':'oldid','compose_files':','.join(compose),'working_dir':'/synthetic','project':'synthetic'}
            config = root/'config.json';config.write_text(json.dumps({'manifest': {'runtime':runtime,'image_id':'newid','compose_sha256':compose,'evidence_hashes':{},'sources':{}},'override':'synthetic override\n','lock_inode':1}))
            deployed = root/'deployed.json';deployed.write_text(json.dumps({'deployed':True,'readonly_acceptance_passed':True,'rollback_performed':False,'image':'new','image_id':'newid','compose_files':','.join([*compose,'/synthetic/override.yml'])}))
            budget = root/'configs/processing/model_scene_build_v1.json';budget.parent.mkdir(parents=True);budget.write_text('{}')
            for name in ('tools/integration/model_asset_acceptance_review.py','tools/integration/model_scene_build_review.py','tools/integration/model_asset_update_payload.py'):
                path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('# synthetic source')
            with patch.multiple(review, ROOT=root, SOURCE=source, SOURCE_HASHES=hashes, SOURCE_RECEIPT=source_receipt, CPU_RECEIPT=cpu_receipt, GLB_SHA=review.digest(glb.read_bytes()), DEPLOYMENT=deployed, DEPLOYMENT_SHA=review.digest(deployed.read_bytes()), UPDATE_CONFIG=config), patch.object(review, 'spatial_candidate', return_value={'scope':'synthetic_candidate','requires_user_confirmation':True}):
                result = review.prepare(root/'out')
                path = Path(result['review'])
                actual, request = review.configuration(path, result['review_sha256'])
            self.assertFalse(actual['execution_approved'])
            self.assertFalse(actual['runtime_bound'])
            self.assertFalse(actual['remote_files_written'])
            self.assertEqual(actual['proposed_limits']['cpu_builds'], 1)
            self.assertEqual(len(actual['expected_runtime']['compose_files']), 11)
            self.assertTrue(actual['spatial_configuration']['requires_user_confirmation'])
            self.assertEqual(actual['original_files'], hashes)
            self.assertEqual(request['review'], {k: v for k, v in actual.items() if k != 'inspect_request_sha256'})
            self.assertTrue(all(not v for k, v in actual['proposed_window_gates'].items() if k.startswith('ROOM_')))
            events = [json.loads(line) for p in (path.parent/'operations').glob('*.jsonl') for line in p.read_text(encoding='utf-8').splitlines()]
            self.assertTrue(any(e.get('operation') == 'model.asset.acceptance' for e in events))
            serialized = json.dumps(events)
            self.assertNotIn('source_sha256', serialized)
            self.assertNotIn('Idempotency-Key', serialized)


if __name__ == '__main__':unittest.main()
