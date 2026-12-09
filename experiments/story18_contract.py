"""Independent 18s/432-frame contract. Does not relax historical movie gates."""
from fractions import Fraction
from pathlib import Path
from experiments.shortfilm_contract import read,sha,png_size,verify_camera,LIMITS
from experiments.story18_clock import interpolate,story_from
from render_engine.jobs.operation_logging import traced


def requests():
    result=[]
    for i in range(1,433):
        t=Fraction(i-1,24);frame=t*12
        result.append({'output_frame':i,'seconds':float(t),'seconds_fraction':str(t),
            'effect_frame':int(frame)+1,'effect_subframe':float(frame%1),
            'camera':'ignition' if t<5 else 'overview'})
    return result


@traced('room.story18','validate_authorization')
def validate(control,root):
    root=Path(root).resolve()
    if control['scope']!='room8_v15_18s_432frames' or control.get('approved') is not True:raise ValueError('18s authorization required')
    if control['limits']!=LIMITS:raise ValueError('18s resource limits differ')
    for name,h in control['files'].items():
        p=(root/name).resolve()
        if not p.is_relative_to(root) or sha(p)!=h:raise ValueError('18s input fingerprint differs')
    c=read(root/'configs/experiments/room8_story18_v15.json')
    story=story_from(control['parent_story'],c)
    if control['story']!=story or story!=read(root/'story-spec.json'):raise ValueError('18s storyboard changed')
    if control['cameras']!=read(root/'story-cameras.json')['cameras']:raise ValueError('Frozen camera changed')
    base=read(root/'approved-first3.json')
    if base['key_times_s']!=[5.5,7] or base['fps']!=12 or not base['render_authorized']:raise ValueError('Underlying V14 signature differs')
    return requests()


@traced('room.story18','verify_432_frames')
def verify_frames(out,records,schedule,cameras):
    out=Path(out)
    if schedule!=requests() or len(records)!=432:raise ValueError('Exactly 432 frames required')
    if {p.name for p in (out/'frames').iterdir()}!={f'frame_{i:06d}.png' for i in range(1,433)}:raise ValueError('Incomplete sequence')
    for record,request in zip(records,schedule):
        relative=f"frames/frame_{request['output_frame']:06d}.png"
        if record['request']!=request or record['file']!=relative:raise ValueError('Frame clock differs')
        if png_size(out/relative)!=[1280,720] or sha(out/relative)!=record['sha256']:raise ValueError('Frame corrupt')
        verify_camera(record['effective_camera'],cameras[request['camera']],request['camera'])
        clock=record['story18_clock'];t=request['seconds']
        if abs(clock['seconds']-t)>1e-6 or abs(clock['motion_seconds']-t)>1e-6 or abs(clock['progress_seconds']-interpolate(t))>1e-6:
            raise ValueError('Progression/motion clock differs')
        if clock['smoke_transport']!='real_age_after_retimed_source_start' or not clock['motion_materials']:raise ValueError('Dynamic adapter inactive')
    if len({r['sha256'] for r in records[288:]})!=144:raise ValueError('Late fire frames frozen/repeated')


def verify_video(probe):
    streams=probe.get('streams',[])
    if len(streams)!=1:raise ValueError('One video stream required')
    s=streams[0]
    if any(s.get(k)!=v for k,v in {'codec_name':'h264','width':1280,'height':720,'pix_fmt':'yuv420p','avg_frame_rate':'24/1'}.items()):raise ValueError('Wrong 18s output format')
    if int(s.get('nb_read_frames',0))!=432 or abs(float(s.get('duration',0))-18)>.001:raise ValueError('Wrong duration/frame count')
    return {'frames':432,'fps':24,'duration_s':18,'resolution':[1280,720]}
