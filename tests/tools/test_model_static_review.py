"""Static review package regression with explicit tiny fixtures; no execution."""
import io,json,tarfile,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from tools.integration import model_static_review as review


class StaticReview(unittest.TestCase):
    def fixture(self,root):
        source=root/'source';source.mkdir()
        files={'mesh.obj':b'fixture OBJ','mesh.mtl':b'fixture MTL','texture1.jpg':b'fixture JPEG','points.json':b'fixture points'}
        for name,raw in files.items():(source/name).write_bytes(raw)
        report={'source_unchanged':True,'id_xyz_rotation_preserved':True,'uv_complete':True,'material_issues':[],
            'faces':1,'point_count':1,'source_files':[{'file':name,'size_bytes':len(raw),'sha256':review.base.digest(raw)} for name,raw in files.items()]}
        path=root/'compatibility.json';path.write_text(json.dumps(report));return source,path,files

    def test_static_candidate_has_original_bytes_and_no_fire_configuration(self):
        with tempfile.TemporaryDirectory() as temporary,patch('subprocess.run') as run:
            root=Path(temporary);source,report,files=self.fixture(root)
            result=review.prepare(source,report,root/'reviews');run.assert_not_called()
            folder=Path(result['directory']);manifest=json.loads((folder/'review.json').read_bytes())
            self.assertFalse(manifest['synthetic_fixture']);self.assertFalse(manifest['execution_approved'])
            self.assertEqual(manifest['driver'],'tools/integration/model_static_trial.py')
            self.assertEqual(manifest['static_request'],{'mode':'static_scan','units':'metres','units_confirmed':True,'confirmed':True})
            self.assertNotIn('spatial_configuration',manifest);self.assertNotIn('context_configuration',manifest)
            with tarfile.open(folder/'trial-package.tar.gz','r:gz') as archive:
                raw=archive.extractfile('source-scan.zip').read()
                with zipfile.ZipFile(io.BytesIO(raw)) as zipped:
                    self.assertEqual(set(zipped.namelist()),set(files))
                    for name,data in files.items():self.assertEqual(zipped.read(name),data)
                for entry in archive.getmembers():
                    if entry.name!='review.json':self.assertEqual(review.base.digest(archive.extractfile(entry).read()),manifest['files'][entry.name])

    def test_changed_source_stops_sealing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);source,report,_=self.fixture(root);(source/'points.json').write_text('changed')
            with self.assertRaises(ValueError):review.prepare(source,report,root/'reviews')

    def test_static_driver_has_no_room_configuration_posts(self):
        source=(review.base.ROOT/'tools/integration/model_static_trial.py').read_text(encoding='utf-8')
        compile(source,'driver','exec')
        self.assertNotIn('/spatial-versions',source);self.assertNotIn('roof_z',source)
        self.assertIn("json=review['static_request']",source)
