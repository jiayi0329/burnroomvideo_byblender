"""Download at most three panorama images for local selection; never import a model."""
from __future__ import annotations

import argparse
import getpass
import hashlib
import html
import json
import os
from pathlib import Path
import struct
import sys
import time
from urllib.parse import urlsplit
import uuid
import zlib

from backend.services import vendor_cloud as cloud, model_assets as assets
from render_engine.jobs.operation_logging import bind_context, JsonlSink, stage
from tools.integration.vendor_cloud_probe import readonly_environment

ROOT = Path(__file__).resolve().parents[2]
ALLOWED_HOST = '4dkk.4dage.com'
MAX_IMAGES = 3
MAX_IMAGE_BYTES = 12 * 1024**2
MAX_PIXELS = 64 * 1024**2


def image_header(raw):
    """Bound dimensions without a new decoder dependency; browser decoding is separate."""
    if raw.startswith(b'\x89PNG\r\n\x1a\n'):
        cloud.require(len(raw) >= 33 and raw[8:16] == b'\0\0\0\rIHDR' and
                      zlib.crc32(raw[12:29]) & 0xffffffff == struct.unpack('>I', raw[29:33])[0], 'preview_image_invalid')
        width, height = struct.unpack('>II', raw[16:24]); extension = '.png'
    elif raw.startswith(b'\xff\xd8'):
        offset = 2; width = height = 0; extension = '.jpg'
        while offset < len(raw):
            cloud.require(raw[offset] == 255, 'preview_image_invalid')
            while offset < len(raw) and raw[offset] == 255: offset += 1
            cloud.require(offset < len(raw), 'preview_image_invalid')
            marker = raw[offset]; offset += 1
            if marker in (0xd9, 0xda): break
            if marker == 1 or 0xd0 <= marker <= 0xd7: continue
            cloud.require(offset + 2 <= len(raw), 'preview_image_invalid')
            length = int.from_bytes(raw[offset:offset+2], 'big')
            cloud.require(length >= 2 and offset + length <= len(raw), 'preview_image_invalid')
            if marker in (0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf):
                cloud.require(length >= 8, 'preview_image_invalid')
                height, width = struct.unpack('>HH', raw[offset+3:offset+7]); break
            offset += length
        cloud.require(bool(width and height), 'preview_image_invalid')
    else:
        raise assets.AssetError(422, 'preview_image_invalid')
    cloud.require(width > 0 and height > 0 and width * height <= MAX_PIXELS, 'preview_image_dimensions_exceeded')
    return {'width': width, 'height': height, 'extension': extension}


def gallery(code, images):
    cards = ''.join('<article><h2>全景图 '+str(i+1)+'</h2><p>'+str(row['width'])+' × '+str(row['height'])+
        ' · 点击原图放大</p><a href="'+row['file']+'"><img alt="场景全景图 '+str(i+1)+'" src="'+row['file']+'"></a></article>'
        for i, row in enumerate(images))
    return '<!doctype html><html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">'+\
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src \'self\' file:; style-src \'unsafe-inline\'">'+\
        '<title>场景预览 '+html.escape(code)+'</title><style>body{margin:24px auto;padding:0 16px;max-width:1100px;background:#141a20;color:#edf0f4;font:16px/1.7 system-ui}article{background:#202832;border:1px solid #48515e;padding:16px;margin:24px 0;border-radius:10px}img{display:block;width:100%;height:auto}h1,code{overflow-wrap:anywhere}p{color:#c8d1df}a{color:#ffc17d}</style></head><body>'+\
        '<h1>场景预览：<code>'+html.escape(code)+'</code></h1><p>仅供选择场景。已下载少量全景图，没有导入三维模型、登记资产或渲染。</p>'+\
        '<p>全景图为展开画面，会有畸变。请观察房间用途、空间大小、地面可见性、墙顶完整度和遮挡；不能仅凭照片认定三维模型或空间核验已通过。</p>'+cards+'</body></html>'


def run_preview(secret, code, output_root):
    cloud.scene_code(code)
    cloud.require(isinstance(secret, str) and bool(secret.strip()) and not any(c in secret for c in '\r\n'), 'preview_authorization_invalid')
    folder = Path(output_root).resolve()/('preview-'+uuid.uuid4().hex); folder.mkdir(parents=True, exist_ok=False)
    result = {'scope':'local_panorama_selection_only','scene_code':code,'model_downloaded':False,
        'asset_registered':False,'render_started':False,'production_modified':False,'automatic_retry':False,'images':[]}
    trace = 'vendor-preview-'+uuid.uuid4().hex; result['trace_id'] = trace
    with readonly_environment(secret), bind_context(trace_id=trace, sink=JsonlSink(folder/'operations')):
        try:
            with stage('vendor.cloud.preview', 'query_panorama_links'):
                links = cloud.vendor_json('/scene/getScenePanorama', {'sceneCode':code})
                cloud.require(isinstance(links, list) and 1 <= len(links) <= 64, 'preview_panorama_list_invalid')
                result['available_image_links'] = len(links)
                cloud.require(all(isinstance(url,str) for url in links[:MAX_IMAGES]), 'preview_panorama_list_invalid')
                result['observed_download_hosts'] = sorted({urlsplit(url).hostname or '' for url in links[:MAX_IMAGES]})
                cloud.require(result['observed_download_hosts'] == [ALLOWED_HOST], 'preview_download_host_rejected')
            deadline = time.monotonic() + 120
            with stage('vendor.cloud.preview', 'download_limited_panorama_images'), cloud.new_session() as session:
                for index, url in enumerate(links[:MAX_IMAGES]):
                    cloud.require(isinstance(url, str) and urlsplit(url).hostname == ALLOWED_HOST, 'preview_download_host_rejected')
                    name = cloud.download_name(url, resolve=True, enforce_hosts=False)
                    cloud.require(Path(name).suffix.lower() in ('.jpg','.jpeg','.png'), 'preview_image_format_unsupported')
                    with session.get(url, timeout=(10,20), allow_redirects=False, stream=True) as response:
                        raw = cloud.bounded(response, MAX_IMAGE_BYTES, deadline)
                    info = image_header(raw)
                    filename = 'panorama-'+str(index+1).zfill(2)+info['extension']
                    with (folder/filename).open('xb') as output: output.write(raw)
                    result['images'].append({'file':filename,'width':info['width'],'height':info['height'],
                        'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'source_host':ALLOWED_HOST,
                        'image_header_verified':True,'browser_decode_verified':False})
            with stage('vendor.cloud.preview', 'write_offline_gallery'):
                target = folder/'index.html'; target.write_text(gallery(code,result['images']), encoding='utf-8')
                result.update(preview_ready=True,gallery=str(target))
        except Exception as error:
            result.update(preview_ready=False,error_code=error.code if isinstance(error,assets.AssetError) else 'preview_failed',
                          exception_type=type(error).__name__)
    report = folder/'preview-report.json'
    result['downloaded_panorama_images'] = len(result['images'])
    report.write_text(json.dumps(result,indent=2,ensure_ascii=True),encoding='utf-8')
    return {'report':str(report),'report_sha256':hashlib.sha256(report.read_bytes()).hexdigest(),**result}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-network',action='store_true')
    parser.add_argument('--scene-code',required=True)
    parser.add_argument('--output-root',type=Path,default=ROOT/'release/out/vendor-scene-preview')
    args=parser.parse_args(argv)
    if not args.allow_network: parser.error('No request made; --allow-network required')
    try:
        cloud.scene_code(args.scene_code)
        if not sys.stdin.isatty():
            print(json.dumps({'error_code':'interactive_terminal_required','request_sent':False}),flush=True); return 2
        secret=getpass.getpass('Authorization code (hidden; Enter cancels): ')
        if not secret:
            print(json.dumps({'cancelled':True,'request_sent':False}),flush=True); return 0
        result=run_preview(secret,args.scene_code,args.output_root)
        print(json.dumps(result,indent=2,ensure_ascii=True),flush=True)
        return 0 if result['preview_ready'] else 2
    except (KeyboardInterrupt,EOFError):
        print(json.dumps({'cancelled':True,'automatic_retry':False}),flush=True); return 2
    except Exception:
        print(json.dumps({'error_code':'preview_stopped','automatic_retry':False}),flush=True); return 2


if __name__=='__main__': sys.exit(main())
