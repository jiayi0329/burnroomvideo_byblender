"""Read-only recovery regression; no live SSH or Blender."""
import io
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from tools.integration import model_scene_build_download as download


class Download(unittest.TestCase):
    def archive(self,root,name,kind=tarfile.REGTYPE):
        path=root/'fixture.tar'
        with tarfile.open(path,'w') as out:
            item=tarfile.TarInfo(name);item.type=kind;item.size=2 if kind==tarfile.REGTYPE else 0
            item.linkname='outside';out.addfile(item,io.BytesIO(b'{}') if item.size else None)
        return path

    def test_short_destination_extracts_nested_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=self.archive(root,'./uploaded_assets/test/status.json')
            download.unpack(archive,root/'files')
            self.assertEqual((root/'files/uploaded_assets/test/status.json').read_bytes(),b'{}')

    def test_traversal_absolute_and_links_refused(self):
        for name,kind in (('../outside',tarfile.REGTYPE),('/outside',tarfile.REGTYPE),('C:/outside',tarfile.REGTYPE),('link',tarfile.SYMTYPE)):
            with self.subTest(name=name),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);archive=self.archive(root,name,kind)
                with self.assertRaises(ValueError):download.unpack(archive,root/'files')

    def test_wrong_plan_hash_never_connects(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(download.subprocess,'run') as run:
            path=Path(tmp)/'plan.json';path.write_text('{}')
            with self.assertRaises(ValueError):download.recover(path,'0'*64,Path(tmp)/'missing.json')
            run.assert_not_called()
