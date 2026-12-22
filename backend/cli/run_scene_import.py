"""Explicit Linux worker, one task per invocation. Run under an external supervisor."""
import argparse
import json
import os
import signal
import subprocess
import sys
from backend.adapters.postgres.database import connect
from backend.adapters.postgres import scene_import_repository as repo
from backend.services.scene_import_service import options
from render_engine.jobs.operation_logging import cli_operation,bind_context,stage,child_environment


@cli_operation('scene.import.worker')
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--once',action='store_true')
    parser.add_argument('--claimed-job',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    if sys.platform!='linux' or not options()['import_enabled']:raise RuntimeError('Explicit enabled Linux worker required')
    if args.claimed_job:
        import resource
        resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,8*1024**3))
        from backend.services.scene_import_worker import run_claimed
        job=json.load(sys.stdin)
        with bind_context(job_id=job['import_id'],trace_id=job.get('trace_id')):
            run_claimed(job)
        return 0
    if not args.once:parser.error('Explicit --once required')
    with connect() as conn:
        repo.interrupt_expired(conn)
        job=repo.claim(conn)
    if not job:return 0
    with bind_context(job_id=job['import_id'],trace_id=job.get('trace_id')),stage('scene.import.worker','supervised_process'):
        process=subprocess.Popen([sys.executable,'-B','-m','backend.cli.run_scene_import','--claimed-job'],
            stdin=subprocess.PIPE,text=True,env={**os.environ,**child_environment()},start_new_session=True)
        try:
            payload={key:job.get(key) for key in ('import_id','worker_token','scene_code','trace_id')}
            process.communicate(json.dumps(payload),timeout=600)
            if process.returncode:raise RuntimeError('Import worker failed; no retry')
        except (subprocess.TimeoutExpired,RuntimeError):
            if process.poll() is None:
                os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=15)
            try:
                with connect() as conn:repo.fail(conn,job['import_id'],job['worker_token'],'worker_process_stopped')
            except Exception:pass  # Already terminal or lease lost; never overwrite a new owner.
            raise RuntimeError('Import worker stopped; inspect original task, no retry') from None
        finally:
            if process.poll() is None:
                os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=15)
    return 0


if __name__=='__main__':raise SystemExit(main())
