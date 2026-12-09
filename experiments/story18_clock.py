"""V15 artistic progression clock. Motion and smoke advection keep real time.

No rendering or asset mutation. Old V14 functions remain byte-for-byte intact.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
import inspect
import textwrap
from experiments.continuous_field import finite
from render_engine.jobs.operation_logging import traced

KNOTS=((0,0),(2,1.5),(5,4),(12,8),(18,12))
_motion=ContextVar('room8_story18_motion',default=None)


def interpolate(value,inverse=False):
    t=finite(value);knots=[(b,a) if inverse else (a,b) for a,b in KNOTS]
    if not knots[0][0]<=t<=knots[-1][0]:raise ValueError('Outside independent 18s timeline')
    for (a,b),(c,d) in zip(knots,knots[1:]):
        if t<=c:return b+(t-a)*(d-b)/(c-a)
    raise ValueError('Timeline segment missing')


def motion_time(fallback):
    value=_motion.get()
    return fallback if value is None else value


@contextmanager
def motion_clock(seconds):
    token=_motion.set(finite(seconds))
    try:yield
    finally:_motion.reset(token)


def motion_variant(function,replacements):
    """Clone only explicit motion expressions; fail if the frozen source drifts.

    Separate globals avoid modifying the original function or source file.
    Existing traced decorators remain on the derived function.
    """
    raw=inspect.unwrap(function);source=textwrap.dedent(inspect.getsource(raw))
    for before,after in replacements:
        if source.count(before)!=1:raise ValueError('Motion adapter source changed: '+before)
        source=source.replace(before,after)
    namespace=dict(raw.__globals__,motion_time=motion_time)
    exec(compile(source,raw.__code__.co_filename+' [V15 motion clock]','exec'),namespace)
    return namespace[raw.__name__]


@traced('room.story18','retimed_smoke_transport')
def smoke_packets(original,field,ring,config,progress_s,emitters):
    """Retarget source onset only; interval/rise/spread/lifetime stay unchanged.

    Original packet evaluator accepts 0..12. A translated local clock preserves
    real packet ages without relaxing that original evaluator's input gate.
    """
    actual=motion_time(progress_s);shift=progress_s-actual
    sources=[dict(s,arrival_s=interpolate(s['arrival_s'],True)+shift) for s in emitters]
    result=original(field,ring,config,progress_s,sources)
    return [dict(p,emitted_at_s=p['emitted_at_s']-shift) for p in result]


def story_from(original,config):
    if config['progress_knots']!=[list(p) for p in KNOTS] or config['motion_clock']!='video_seconds':
        raise ValueError('Unreviewed 18s clock')
    if config['render_authorized'] is not False:raise ValueError('Source preset must stay closed')
    if (config['duration_s'],config['fps'],config['resolution'],config['samples'],config['cut_s'])!=(18,24,[1280,720],64,5):
        raise ValueError('Unreviewed output specification')
    if config['smoke_transport']!='real_age_after_retimed_source_start':raise ValueError('Wrong smoke transport clock')
    result=deepcopy(original)
    result['output'].update(duration_s=18,fps=24,resolution=[1280,720],samples=64)
    result['timeline'].update(smoke_start_s=interpolate(.5,True),fire_start_s=2,
        cut_s=5,spread_complete_by_s=12,fire_hold_until_s=18,clip_end_s=18)
    result['shots']=[{'start_s':0,'end_s':5,'camera':'ignition'},
                     {'start_s':5,'end_s':12,'camera':'overview'},
                     {'start_s':12,'end_s':18,'camera':'overview'}]
    result['authorization']={'gpu_preview':False,'full_video':True}
    return result
