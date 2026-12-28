"""Bounded loopback HTTP GET/HEAD acceptance; never submits work."""
import json
import urllib.request
import urllib.error
from render_engine.jobs.operation_logging import traced


@traced('scene.import.release','readonly_http_acceptance')
def check(requests,request_id):
    results=[]
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    for item in requests:
        method=item['method'];path=item['path'];status=item['status']
        if method not in ('GET','HEAD') or not path.startswith('/api/') or path.startswith('//') or '\\' in path or '#' in path:
            raise ValueError('Read-only API request required')
        if any(c in path for c in ('\r','\n')):raise ValueError('Invalid HTTP path')
        headers={'X-Trace-ID':request_id}
        if item.get('range')=='bytes=0-0':headers['Range']='bytes=0-0'
        req=urllib.request.Request('http://127.0.0.1:8000'+path,method=method,headers=headers)
        try: response=opener.open(req,timeout=10)
        except urllib.error.HTTPError as exc:response=exc
        with response:
            if response.status!=status:raise ValueError('HTTP acceptance status differs')
            if not response.headers.get('x-request-id') or not response.headers.get('x-trace-id'):
                raise ValueError('HTTP context missing')
            limit=1048576 if item.get('json') else 1
            raw=response.read(limit+1) if method!='HEAD' else b''
            if len(raw)>limit:raise ValueError('Acceptance response exceeds budget')
            if item.get('json'):
                value=json.loads(raw)
                for key,expected in item.get('equals',{}).items():
                    if value.get(key)!=expected:raise ValueError('HTTP contract differs')
            if item.get('range') and (response.status!=206 or not response.headers.get('Content-Range','').startswith('bytes 0-0/')):
                raise ValueError('Range contract differs')
            results.append({'method':method,'status':response.status,'request_id':response.headers['x-request-id']})
    return {'verified':True,'checks':results,'write_requests':0}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
