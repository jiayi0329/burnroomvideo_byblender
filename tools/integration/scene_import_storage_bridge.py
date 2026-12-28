"""Credential-isolated docker-exec bridge. No SSH/CLI; never exports environment."""
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
from render_engine.jobs.operation_logging import traced

ROOT=Path(__file__).resolve().parents[2]


def program():
    # Reviewed modules execute in memory; no files copied into production container.
    modules = [('tools.integration.scene_import_release_guards','scene_import_release_guards.py'),
               ('tools.integration.scene_import_migration_step','scene_import_migration_step.py'),
               ('tools.integration.scene_import_storage_adapter','scene_import_storage_adapter.py')]
    source='import sys,types,json,os,base64\n'
    source+='for name in ("tools","tools.integration"):\n m=types.ModuleType(name);m.__path__=[];sys.modules[name]=m\n'
    for name,file in modules:
        code=(ROOT/'tools/integration'/file).read_text(encoding='utf-8')
        source+=f'm=types.ModuleType({name!r});sys.modules[{name!r}]=m;exec(compile({code!r},{file!r},"exec"),m.__dict__)\n'
    source+='''
from backend.adapters.postgres.database import connect
from backend.adapters.minio.s3_io import get_minio_client
from tools.integration.scene_import_storage_adapter import configure_storage
cfg=json.load(sys.stdin)
events=[]
result=configure_storage(lambda:connect(admin=True),get_minio_client(),lambda r:events.append(dict(r)),
 raw_sql=base64.b64decode(cfg['sql'],validate=True),sql_sha=cfg['sql_sha'],role=os.environ.get('PGUSER','burnroom_app'),
 backup=cfg['backup'],runtime=cfg['runtime'],compose_sha256=cfg['compose_sha256'],authorized=True)
print(json.dumps({'result':result,'events':events}),flush=True)
if not result.get('success'):raise SystemExit(2)
'''
    return source


@traced('scene.import.release','container_storage_bridge')
def execute(container_id,cfg,expected_program_sha,verify_locked_runtime,save,*,authorized=False):
    if authorized is not True:raise ValueError('Production storage bridge not approved')
    if not re.fullmatch(r'[a-f0-9]{12,64}',container_id):raise ValueError('Invalid container ID')
    code=program()
    if hashlib.sha256(code.encode()).hexdigest()!=expected_program_sha:raise ValueError('Storage program changed')
    if verify_locked_runtime() is not True:raise ValueError('Original lock/runtime not verified')
    save({'pending_stage':'production_storage','outcome':'unknown_until_receipt'})
    reply=subprocess.run(['docker','exec','-i',container_id,'/usr/bin/python3','-B','-c',code],
                         input=json.dumps(cfg),stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=180)
    # Never forward stderr or arbitrary stdout to a public report.
    try: receipt=json.loads(reply.stdout)
    except ValueError:
        save({'storage_outcome':'unknown','command_exit_code':reply.returncode,'reconciliation_required':True})
        raise RuntimeError('Storage receipt unavailable; no retry') from None
    save(receipt)
    if reply.returncode or receipt.get('result',{}).get('success') is not True:
        raise RuntimeError('Storage configuration incomplete; reconcile stages; no retry')
    return receipt
