import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from tools.integration import vendor_local_validation as local
from tests.backend.test_model_assets import bundle


class LocalSourceValidationTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve(); self.probe=self.root/'probe.json'; self.preview=self.root/'preview.json'
        scene={'scene_code':'KK-Y1RwtQm8g89','files':['mesh.mtl','mesh.obj','texture1.jpg'],'point_count':3,
               'point_schema':'scanner_pose_device_v1','download_hosts':['4dkk.4dage.com']}
        self.probe.write_text(json.dumps({'probe_passed':True,'scene':scene}))
        self.preview.write_text(json.dumps({'scene_code':scene['scene_code'],'preview_ready':True,'images':[]}))
        patches=[patch.object(local,'PROBE',self.probe),patch.object(local,'PREVIEW',self.preview),
                 patch.object(local,'PROBE_SHA',local.digest(self.probe)),
                 patch.object(local,'verify_read_preflight',return_value={'endpoint':'/scene/getSceneList','accepted':True,'http_status':200}),
                 patch.object(local.shutil,'disk_usage',return_value=type('Disk',(),{'free':10**12})())]
        for p in patches:p.start();self.addCleanup(p.stop)
        review=local.prepare(self.root/'reviews');self.plan=Path(review['plan']);self.sha=review['plan_sha256']

    def fetch(self,code,path,expected):
        self.assertEqual(code,'KK-Y1RwtQm8g89');self.assertEqual(expected['point_count'],3)
        with zipfile.ZipFile(io.BytesIO(bundle())) as archive:files={n:archive.read(n) for n in archive.namelist()}
        files['points.json']=json.dumps([{'device':i,'pose':{'translation':{'x':i*.1,'y':.1,'z':1}}} for i in range(3)]).encode()
        source=path/'source';source.mkdir()
        target=path/'scan.zip'
        with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_STORED) as archive:
            for name,raw in files.items():
                archive.writestr(name,raw);(source/name).write_bytes(raw)
        return target,[{'path':name,'size_bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()} for name,raw in files.items()]

    def test_real_validator_checks_bytes_without_registry_or_worker(self):
        with patch.object(local.cloud,'fetch_scan_bundle',side_effect=self.fetch) as fetch, \
             patch.object(local.assets,'reserve',side_effect=AssertionError('registry forbidden')), \
             patch.object(local.cloud,'import_scene',side_effect=AssertionError('formal import forbidden')):
            result=local.execute(self.plan,self.sha,'offline-secret-value')
        self.assertTrue(result['validation_passed']);self.assertEqual(result['point_count'],3)
        self.assertFalse(result['asset_registered']);self.assertFalse(result['blender_started'])
        self.assertFalse(result['units_verified']);self.assertFalse(result['spatial_approved'])
        self.assertEqual(fetch.call_count,1)
        with self.assertRaises(ValueError):local.execute(self.plan,self.sha,'offline-secret-value')
        text=Path(result['report']).read_text();self.assertNotIn('offline-secret-value',text)

    def test_changed_source_or_evidence_blocks_before_network(self):
        self.probe.write_text('{}')
        with patch.object(local.cloud,'fetch_scan_bundle') as fetch:
            with self.assertRaises(ValueError):local.execute(self.plan,self.sha,'offline-secret-value')
        fetch.assert_not_called()

    def test_failed_fetch_retains_report_marker_and_no_retry(self):
        with patch.object(local.cloud,'fetch_scan_bundle',side_effect=RuntimeError('not exposed')) as fetch:
            result=local.execute(self.plan,self.sha,'offline-secret-value')
        self.assertFalse(result['validation_passed']);self.assertEqual(fetch.call_count,1)
        self.assertTrue((self.plan.parent/'execution-requested.json').exists())
        self.assertNotIn('not exposed',Path(result['report']).read_text())
        with self.assertRaises(ValueError):local.execute(self.plan,self.sha,'offline-secret-value')

    def test_changed_metadata_binding_stops(self):
        self.preview.write_text(json.dumps({'scene_code':'OTHER','preview_ready':True}))
        with self.assertRaises(ValueError):local.prepare(self.root/'new')

    def test_no_explicit_network_no_secret_prompt(self):
        with patch.object(local.getpass,'getpass') as prompt:
            with self.assertRaises(SystemExit):local.main(['--execute-local-validation'])
        prompt.assert_not_called()

    def recovery_fixture(self):
        from backend.services.model_assets import AssetError
        with patch.object(local.cloud,'fetch_scan_bundle',side_effect=AssetError(502,'vendor_api_rejected')):
            failed=local.execute(self.plan,self.sha,'offline-secret-value')
        diagnostic=self.root/'diagnostic.json'
        diagnostic.write_text(json.dumps({'scope':'vendor_api_readonly_diagnosis','scene_code':'KK-Y1RwtQm8g89',
            'all_read_apis_accepted':True,'model_downloaded':False,'asset_registered':False,
            'production_modified':False,'render_started':False,
            'checks':[{'endpoint':p,'accepted':True,'http_status':200} for p in
                ['/scene/getSceneList','/scene/getSceneObj','/scene/getScenePointInfo']]}))
        return Path(failed['report']),failed['report_sha256'],diagnostic,local.digest(diagnostic)

    def test_manual_recovery_binds_failure_and_diagnosis_preserves_original(self):
        failure,sha,diagnostic,diag_sha=self.recovery_fixture()
        marker=self.plan.parent/'execution-requested.json';old=marker.read_bytes()
        report=local.prepare_recovery(failure,sha,diagnostic,diag_sha,self.root/'recovery')
        new=Path(report['plan']);plan=local.read(new)
        self.assertNotEqual(new,self.plan);self.assertEqual(marker.read_bytes(),old)
        self.assertEqual(plan['scene'],local.read(self.plan)['scene'])
        self.assertEqual(plan['recovery']['diagnostic_report_sha256'],diag_sha)
        self.assertFalse(plan['recovery']['previous_root_cause_confirmed'])
        self.assertFalse((new.parent/'execution-requested.json').exists())

    def test_recovery_rejects_partial_source_files(self):
        failure,sha,diagnostic,diag_sha=self.recovery_fixture()
        (failure.parent/'source').mkdir()
        with self.assertRaises(ValueError):local.prepare_recovery(failure,sha,diagnostic,diag_sha,self.root/'recovery')

    def test_recovery_rejects_failed_or_other_scene_diagnosis(self):
        failure,sha,diagnostic,_=self.recovery_fixture()
        for change in ({'all_read_apis_accepted':False},{'scene_code':'OTHER'}):
            value=local.read(diagnostic);value.update(change);diagnostic.write_text(json.dumps(value))
            with self.assertRaises(ValueError):local.prepare_recovery(failure,sha,diagnostic,local.digest(diagnostic),self.root/'recovery')

    def test_recovery_detects_altered_evidence(self):
        failure,sha,diagnostic,diag_sha=self.recovery_fixture()
        diagnostic.write_text('{}')
        with self.assertRaises(ValueError):local.prepare_recovery(failure,sha,diagnostic,diag_sha,self.root/'recovery')

    def test_read_preflight_failure_stops_before_fetch_and_keeps_vendor_code(self):
        error=local.cloud.VendorResponseError('/scene/getSceneList',200,{'code':1003,'success':False,'message':'授权失败'})
        with patch.object(local,'verify_read_preflight',side_effect=error), \
             patch.object(local.cloud,'fetch_scan_bundle') as fetch:
            result=local.execute(self.plan,self.sha,'offline-secret-value')
        fetch.assert_not_called()
        self.assertEqual(result['vendor_diagnostic']['vendor_code'],1003)
        self.assertFalse(result['model_downloaded'])

    def test_sequence_is_list_then_single_shared_fetch(self):
        calls=[]
        def preflight():calls.append('list');return {'accepted':True}
        def fetch(*args,**kwargs):calls.append('single_fetch');return self.fetch(*args,**kwargs)
        with patch.object(local,'verify_read_preflight',side_effect=preflight), \
             patch.object(local.cloud,'fetch_scan_bundle',side_effect=fetch):
            result=local.execute(self.plan,self.sha,'offline-secret-value')
        self.assertEqual(calls,['list','single_fetch']);self.assertTrue(result['validation_passed'])

    def test_no_further_1003_recovery_after_aligned_sequence_failed(self):
        error=local.cloud.VendorResponseError('/scene/getSceneObj',200,{'code':1003,'success':False})
        with patch.object(local.cloud,'fetch_scan_bundle',side_effect=error):
            failed=local.execute(self.plan,self.sha,'offline-secret-value')
        diagnostic=self.root/'unused-diagnostic.json';diagnostic.write_text('{}')
        with self.assertRaisesRegex(ValueError,'vendor review'):
            local.prepare_recovery(Path(failed['report']),failed['report_sha256'],diagnostic,local.digest(diagnostic),self.root/'again')


if __name__=='__main__':unittest.main()
