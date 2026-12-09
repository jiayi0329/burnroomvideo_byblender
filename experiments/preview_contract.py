"""Fixed 4..8s V14 preview contract, independent of the full-movie gate."""
from fractions import Fraction
from pathlib import Path
from experiments.shortfilm_contract import read,sha,png_size,verify_camera
from render_engine.jobs.operation_logging import traced

LIMITS={'threads':4,'timeout_s':900,'rss_bytes':8*1024**3,'gpu_used_mb':4096,
        'output_bytes':2*1024**3,'min_free_bytes':512*1024**2}
PREVIEW={'start_s':4,'end_s':8,'fps':12,'frame_count':48,'resolution':[960,540],
         'samples':64,'volume_steps':96,'tile':'2'}


def requests():
    result=[]
    for i in range(1,49):
        t=Fraction(4)+Fraction(i-1,12)
        result.append({'output_frame':i,'seconds':float(t),'seconds_fraction':str(t),
                       'effect_frame':int(t*12)+1,'effect_subframe':0.,'camera':'overview'})
    return result


@traced('room.preview','validate_authorization')
def validate(control,root):
    root=Path(root).resolve()
    if control['scope']!='v14_preview_4_to_8s_48frames' or control.get('approved') is not True:
        raise ValueError('Explicit preview approval required')
    if control['preview']!=PREVIEW or control['limits']!=LIMITS:raise ValueError('Preview scope/budget changed')
    for name,h in control['files'].items():
        path=(root/name).resolve()
        if not path.is_relative_to(root) or sha(path)!=h:raise ValueError('Frozen preview input changed')
    if control['story']!=read(root/'story-spec.json') or control['cameras']!=read(root/'story-cameras.json')['cameras']:
        raise ValueError('Preview story/camera differs')
    if control['story']['authorization']!={'gpu_preview':True,'full_video':False}:
        raise ValueError('Full video not authorized')
    c=read(root/'approved-first3.json')
    if c['key_times_s']!=[5.5,7] or c['fps']!=12 or c['resolution']!=[960,540] or not c['render_authorized']:
        raise ValueError('Wrong underlying experiment')
    return requests()


@traced('room.preview','verify_48_frames')
def verify_frames(out,records,schedule,cameras):
    out=Path(out)
    if schedule!=requests() or len(records)!=48:raise ValueError('Exactly 48 preview frames required')
    names={f'frame_{i:06d}.png' for i in range(1,49)}
    if {p.name for p in (out/'frames').iterdir()}!=names:raise ValueError('Preview sequence incomplete')
    for record,request in zip(records,schedule):
        relative=f"frames/frame_{request['output_frame']:06d}.png"
        if record['request']!=request or record['file']!=relative:raise ValueError('Preview clock/path differs')
        p=out/relative
        if png_size(p)!=[960,540] or sha(p)!=record['sha256']:raise ValueError('Preview PNG corrupt')
        verify_camera(record['effective_camera'],cameras['overview'],'overview')
        if not record['guided']['smoke_uses_original_field'] or abs(record['guided']['completion_fire_s']-8)>1e-7:
            raise ValueError('V14 timeline/smoke not active')
    if len({r['sha256'] for r in records[36:]})!=12:raise ValueError('Preview late frames duplicated')


def verify_video(probe):
    streams=probe.get('streams',[])
    if len(streams)!=1:raise ValueError('One preview video stream required')
    s=streams[0]
    if any(s.get(k)!=v for k,v in {'codec_name':'h264','width':960,'height':540,
                                  'pix_fmt':'yuv420p','avg_frame_rate':'12/1'}.items()):
        raise ValueError('Preview format differs')
    if int(s.get('nb_read_frames',0))!=48 or abs(float(s.get('duration',0))-4)>.001:
        raise ValueError('Preview duration/frame count differs')
    return {'frames':48,'fps':12,'duration_s':4,'resolution':[960,540],'global_start_s':4,'global_end_s':8}
