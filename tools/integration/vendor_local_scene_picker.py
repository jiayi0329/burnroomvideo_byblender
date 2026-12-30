"""Developer-only local panorama/OBJ comparison. No web-product or server changes."""
import argparse
import getpass
import hashlib
import html
import json
from pathlib import Path
import sys
import time
import uuid
from unittest.mock import patch
from backend.services import vendor_cloud as cloud
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage
from tools.integration.vendor_cloud_probe import readonly_environment
from tools.integration.vendor_scene_preview import run_preview,ALLOWED_HOST

ROOT=Path(__file__).resolve().parents[2]
MAX_OBJ=32*1024**2


def obj_counts(raw):
    vertices=faces=triangles=uv=0
    for line in raw.decode('utf-8-sig').splitlines():
        parts=line.split()
        if not parts:continue
        if parts[0]=='v':vertices+=1
        elif parts[0]=='vt':uv+=1
        elif parts[0]=='f':
            if len(parts)<4:raise ValueError('Invalid OBJ face')
            faces+=1;triangles+=len(parts)-3
    if not vertices or not faces:raise ValueError('Empty OBJ')
    return {'vertex_records':vertices,'face_records':faces,'triangles_after_fan_count':triangles,'uv_records':uv,
            'full_geometry_validation':False}


def compare(secret,rows,codes,folder):
    allowed={r['scene_code']:r for r in rows}
    if not 1<=len(codes)<=3 or len(set(codes))!=len(codes) or any(c not in allowed for c in codes):
        raise ValueError('Choose one to three distinct scenes on displayed page')
    for code in codes:cloud.scene_code(code)
    results=[]
    for code in codes:
        result={'scene_code':code,'name':allowed[code].get('name',''),'asset_registered':False,'production_modified':False}
        with readonly_environment(secret),patch.dict('os.environ',{'DK_DOWNLOAD_HOSTS':ALLOWED_HOST}),bind_context(sink=JsonlSink(folder/'operations')):
            try:
                preview=run_preview(secret,code,folder/'previews')
                if preview.get('preview_ready'):result['gallery']=str(Path(preview['gallery']).relative_to(folder))
                else:result['preview_error']=preview.get('error_code','preview_failed')
                with stage('vendor.local_selection','bounded_obj_statistics'):
                    # Same-session read preflight matches the working vendor access order.
                    cloud.scenes(1)
                    links,names=cloud.source_files(code)
                    index=next(i for i,n in enumerate(names) if n.lower().endswith('.obj'))
                    cloud.download_name(links[index],resolve=True)
                    with cloud.new_session() as session,session.get(links[index],stream=True,timeout=(10,20),allow_redirects=False) as response:
                        raw=cloud.bounded(response,MAX_OBJ,time.monotonic()+120)
                    source=folder/(code+'.obj');source.write_bytes(raw)
                    result.update(obj=obj_counts(raw),obj_bytes=len(raw),obj_sha256=hashlib.sha256(raw).hexdigest())
            except Exception as exc:
                result.update(error_type=type(exc).__name__,error_code=getattr(exc,'code','local_selection_failed'))
        results.append(result)
    return results


def gallery(results):
    cards=[]
    for row in results:
        code=html.escape(row['scene_code']);name=html.escape(row['name'])
        info=html.escape(json.dumps(row.get('obj',{'error':row.get('error_code','unavailable')}),ensure_ascii=False,indent=2))
        link='<a href="'+html.escape(row['gallery'],quote=True)+'">查看真实全景照片</a>' if 'gallery' in row else '<p>全景预览未成功</p>'
        cards.append(f'<section><h2>{name} · {code}</h2>{link}<pre>{info}</pre></section>')
    return '<!doctype html><meta charset="utf-8"><title>开发侧场景对比</title><h1>本地选景：全景与OBJ统计</h1><p>不登记资产；面数多不等于模型质量合格，仍需检查纹理、完整性和实际比例。</p>'+''.join(cards)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--allow-network',action='store_true');p.add_argument('--page',type=int,default=1)
    p.add_argument('--scene-code',help='Explicitly selected scene; skip interactive candidate selection')
    a=p.parse_args()
    if not a.allow_network or not 1<=a.page<=10000:p.error('Explicit network permission and valid page required')
    if a.scene_code:cloud.scene_code(a.scene_code)
    if not sys.stdin.isatty():raise ValueError('Interactive terminal required')
    secret=getpass.getpass('Authorization code (hidden; Enter cancels): ')
    if not secret:return
    folder=ROOT/'release/out/local-scene-picker'/uuid.uuid4().hex[:12];folder.mkdir(parents=True)
    try:
        with readonly_environment(secret),bind_context(sink=JsonlSink(folder/'operations')),stage('vendor.local_selection','list_scenes'):
            rows=cloud.scenes(a.page)['scenes']
            if a.scene_code:
                metadata=cloud.inspect_scene(a.scene_code)
                (folder/'selected-metadata.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
                rows=[next((r for r in rows if r['scene_code']==a.scene_code),{'scene_code':a.scene_code,'name':a.scene_code})]
        rows=[{k:str(row.get(k,'')).replace(secret,'[redacted]') for k in ('scene_code','name')} for row in rows]
        print(json.dumps({'scenes':rows},ensure_ascii=False,indent=2),flush=True)
        selected=a.scene_code or input('Enter up to 3 scene codes separated by commas (Enter = list only): ').strip()
        if not selected:return
        results=compare(secret,rows,[c.strip() for c in selected.split(',')],folder)
        (folder/'comparison.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
        page=folder/'index.html';page.write_text(gallery(results),encoding='utf-8')
        print(json.dumps({'gallery':str(page),'report':str(folder/'comparison.json'),'scenes':results,
                          'production_modified':False,'asset_registered':False,'render_started':False},ensure_ascii=False,indent=2),flush=True)
    except Exception as exc:
        print(json.dumps({'error_type':type(exc).__name__,'error_code':getattr(exc,'code','local_picker_failed'),'automatic_retry':False}),flush=True)


if __name__=='__main__':main()
