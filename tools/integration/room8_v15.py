"""V15 source verification, closed packaging and private archival only.

No render command, API write, database, MinIO or deployment operation.
"""
import argparse,json
from pathlib import Path
import uuid
from experiments.story18_package import verify_sources,prepare
from tools.integration.room8_v15_archive import archive_local,archive_remote,inspect_runtime
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage

ROOT=Path(__file__).resolve().parents[2]


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--log-root',type=Path,default=ROOT/'data/logs/v15-baseline')
    sub=parser.add_subparsers(dest='command',required=True)
    sub.add_parser('verify')
    p=sub.add_parser('inspect-runtime');p.add_argument('--output-root',type=Path,default=ROOT/'data/v15-archive-requests')
    p=sub.add_parser('prepare')
    p.add_argument('--inputs',type=Path,required=True);p.add_argument('--output-root',type=Path,required=True)
    p.add_argument('--asset-root',required=True);p.add_argument('--points',required=True)
    for name in ('archive-local','archive-remote'):
        p=sub.add_parser(name);p.add_argument('--evidence',type=Path,required=True);p.add_argument('--output-root',type=Path,required=True)
        if name=='archive-remote':p.add_argument('--execute-archive',action='store_true')
    args=parser.parse_args(argv)
    if args.command=='archive-remote' and not args.execute_archive:parser.error('Explicit archive execution flag required')
    with bind_context(trace_id='v15-baseline-'+uuid.uuid4().hex,sink=JsonlSink(args.log_root)),stage('room.v15.baseline',args.command):
        if args.command=='verify':
            m=verify_sources(ROOT);report={'baseline_id':m['baseline_id'],'source_files_verified':len(m['source_files']),'render_started':False}
        elif args.command=='prepare':report=prepare(ROOT,args.inputs,args.output_root,args.asset_root,args.points)
        elif args.command=='archive-local':report=archive_local(args.evidence,args.output_root)
        elif args.command=='inspect-runtime':report=inspect_runtime(args.output_root)
        else:report=archive_remote(args.evidence,args.output_root)
        print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
    return report


if __name__=='__main__':main()
