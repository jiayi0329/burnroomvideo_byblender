"""Independent runner derived from the guarded frozen launcher, changing worker only."""
import argparse,inspect,signal,textwrap,json
from pathlib import Path
from .contract import validate_control

def derived_execute(frozen):
    source=textwrap.dedent(inspect.getsource(frozen.execute))
    before="str(ROOT/'experiments/blender_story18_worker.py')"
    if source.count(before)!=1:raise ValueError('Frozen launcher worker binding changed')
    source=source.replace(before,"str(ROOT/'controlled_v15/worker.py')")
    namespace=dict(frozen.__dict__)
    exec(compile(source,frozen.__file__+' [controlled worker]','exec'),namespace)
    return namespace['execute']

def main():
    from experiments import story18_runner as frozen
    parser=argparse.ArgumentParser()
    parser.add_argument('--control',type=Path,required=True);parser.add_argument('--output-root',type=Path,required=True)
    parser.add_argument('--execute-approved-story18',action='store_true');args=parser.parse_args()
    if not args.execute_approved_story18:parser.error('Explicit approved render required')
    validate_control(frozen.read(args.control),frozen.ROOT)
    def interrupted(signum,frame):raise RuntimeError('Controlled runner interrupted; no retry')
    signal.signal(signal.SIGTERM,interrupted)
    settings=validate_control(frozen.read(args.control),frozen.ROOT)
    from .effects import verify_frames
    execute=derived_execute(frozen)
    execute.__globals__['verify_frames']=lambda *a:verify_frames(settings,*a)
    out=execute(args)
    print(json.dumps({'output':str(out),'rendered':True}),flush=True)

if __name__=='__main__':main()
