import base64
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zlib

from tools.integration import vendor_scene_preview as preview
from backend.services.model_assets import AssetError

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aGioAAAAASUVORK5CYII=')


class Response:
    status_code=200
    headers={}
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def iter_content(self,size):yield PNG


class PreviewTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)

    def test_download_limit_gallery_and_no_credentials_in_files_or_logs(self):
        links=['https://4dkk.4dage.com/'+str(i)+'.png?signature=private' for i in range(8)]
        calls=[]
        class Session:
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def get(self,url,**kwargs):calls.append(kwargs);return Response()
        with patch.object(preview.cloud,'vendor_json',return_value=links) as api, \
             patch.object(preview.cloud,'new_session',return_value=Session()), \
             patch.object(preview.cloud.socket,'getaddrinfo',return_value=[(2,1,6,'',('8.8.8.8',443))]), \
             patch.object(preview.cloud,'import_scene',side_effect=AssertionError('no imports')):
            result=preview.run_preview('offline-secret-key','NEW-SCAN',self.root)
        self.assertTrue(result['preview_ready']);self.assertEqual(len(calls),3)
        api.assert_called_once_with('/scene/getScenePanorama',{'sceneCode':'NEW-SCAN'})
        self.assertTrue(all(c['allow_redirects'] is False and 'headers' not in c for c in calls))
        self.assertFalse(result['asset_registered']);self.assertFalse(result['model_downloaded'])
        self.assertEqual(Path(result['gallery']).read_text(encoding='utf-8').count('<img '),3)
        text='\n'.join(p.read_text(encoding='utf-8') for p in self.root.rglob('*') if p.suffix in ('.html','.json','.jsonl'))
        self.assertNotIn('offline-secret-key',text);self.assertNotIn('signature=private',text)
        self.assertFalse(result['images'][0]['browser_decode_verified'])

    def test_unknown_host_stops_without_download(self):
        with patch.object(preview.cloud,'vendor_json',return_value=['https://evil.example/a.jpg']), \
             patch.object(preview.cloud,'new_session') as session:
            result=preview.run_preview('offline-secret-key','NEW-SCAN',self.root)
        self.assertFalse(result['preview_ready']);session.return_value.__enter__.return_value.get.assert_not_called()
        self.assertEqual(result['error_code'],'preview_download_host_rejected')
        self.assertFalse(list(self.root.rglob('index.html')))

    def test_json_failure_is_saved_once_and_logged(self):
        with patch.object(preview.cloud,'vendor_json',side_effect=AssetError(502,'vendor_api_rejected')) as api:
            result=preview.run_preview('offline-secret-key','NEW-SCAN',self.root)
        self.assertEqual(api.call_count,1);self.assertFalse(result['automatic_retry'])
        self.assertEqual(result['error_code'],'vendor_api_rejected')
        events=[json.loads(line) for p in self.root.rglob('*.jsonl') for line in p.read_text().splitlines()]
        self.assertTrue(any(e['event']=='failure' and e['trace_id']==result['trace_id'] for e in events))

    def test_png_and_jpeg_headers_without_new_image_dependency(self):
        self.assertEqual(preview.image_header(PNG),{'width':1,'height':1,'extension':'.png'})
        jpeg=b'\xff\xd8\xff\xc0'+struct.pack('>HBHHB',8,8,100,200,1)
        self.assertEqual(preview.image_header(jpeg),{'width':200,'height':100,'extension':'.jpg'})
        for raw in (b'<html>not an image</html>',b'\xff\xd8',PNG[:20]):
            with self.assertRaises(AssetError):preview.image_header(raw)

    def test_large_dimensions_rejected(self):
        header=b'IHDR'+struct.pack('>IIBBBBB',65535,65535,8,2,0,0,0)
        raw=b'\x89PNG\r\n\x1a\n'+struct.pack('>I',13)+header+struct.pack('>I',zlib.crc32(header)&0xffffffff)
        with self.assertRaises(AssetError):preview.image_header(raw)

    def test_no_network_opt_in_no_prompt(self):
        with patch.object(preview.getpass,'getpass') as prompt:
            with self.assertRaises(SystemExit):preview.main(['--scene-code','NEW-SCAN'])
        prompt.assert_not_called()

    def test_bad_scene_stops_before_network(self):
        with patch.object(preview.cloud,'vendor_json') as api:
            with self.assertRaises(AssetError):preview.run_preview('offline-secret-key','../bad',self.root)
        api.assert_not_called()


if __name__=='__main__':unittest.main()
