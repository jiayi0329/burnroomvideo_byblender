"""Fixed, independently approved 12s movie contract; no Blender imports."""
import hashlib
import json
import math
from pathlib import Path
import struct

from experiments.shortfilm_plan import frame_request
from render_engine.jobs.operation_logging import traced

LIMITS = {'threads': 4, 'timeout_s': 10800, 'rss_bytes': 8*1024**3,
          'gpu_used_mb': 4096, 'output_bytes': 5*1024**3, 'min_free_bytes': 512*1024**2}


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


@traced('room.shortfilm', 'validate_movie_authorization')
def validate(control, root):
    root = Path(root).resolve()
    if control['scope'] != 'room8_shortfilm_12s_288frames' or control['approved'] is not True:
        raise ValueError('Explicit full-movie authorization required')
    if control['limits'] != LIMITS:
        raise ValueError('Resource budget changed')
    if control['story']['authorization'] != {'gpu_preview': False, 'full_video': True}:
        raise ValueError('Full movie authorization differs')
    if control['story']['output'] != {'duration_s': 12, 'fps': 24, 'resolution': [1280,720],
                                    'samples': 64, 'format': 'MP4/H264/yuv420p'}:
        raise ValueError('Only 12s/24fps/720p approved')
    if control['story']['shots'] != control['frozen_story']['shots']:
        raise ValueError('Approved shots changed')
    closed = dict(control['story'], authorization={'gpu_preview': False, 'full_video': False})
    if closed != control['frozen_story']:
        raise ValueError('Timeline/effect parameters changed')
    if set(control['cameras']) != {'ignition', 'overview'}:
        raise ValueError('Unexpected camera set')
    for name, expected in control['files'].items():
        p = (root/name).resolve()
        if not p.is_relative_to(root) or sha(p) != expected:
            raise ValueError('Frozen movie input differs: '+name)
    effect = read(root/'approved-first3.json')
    if effect['fps'] != 12 or effect['key_times_s'] != [3,6] or not effect['render_authorized']:
        raise ValueError('Frozen preview effect binding differs')
    return [frame_request(control['story'], i, 12) for i in range(1,289)]


def verify_camera(actual, expected, name):
    if actual['object'] != 'Story_'+name or actual['type'] != expected['type']:
        raise ValueError('Render camera changed')
    for key in ('position','target','lens','ortho_scale','sensor_width','clip_start','clip_end'):
        av = actual[key] if isinstance(actual[key],list) else [actual[key]]
        ev = expected[key] if isinstance(expected[key],list) else [expected[key]]
        if len(av) != len(ev) or any(not math.isfinite(x) or abs(x-y)>1e-5 for x,y in zip(av,ev)):
            raise ValueError('Render camera differs: '+key)
    if actual['sensor_fit'] != expected['sensor_fit'] or actual['dof'] is not False:
        raise ValueError('Render camera optics differ')


def png_size(path):
    with Path(path).open('rb') as stream:
        head = stream.read(24)
    if len(head)!=24 or head[:8]!=b'\x89PNG\r\n\x1a\n' or head[12:16]!=b'IHDR':
        raise ValueError('Invalid rendered PNG')
    return list(struct.unpack('>II',head[16:24]))


@traced('room.shortfilm', 'validate_image_sequence')
def verify_frames(out, records, schedule, cameras):
    out = Path(out)
    if len(records)!=288 or len(schedule)!=288:
        raise ValueError('Exactly 288 rendered frames required')
    expected_files = {f'frame_{i:06d}.png' for i in range(1,289)}
    if {p.name for p in (out/'frames').iterdir()} != expected_files:
        raise ValueError('Unexpected/missing frame files')
    for record,request in zip(records,schedule):
        if record['request'] != request:
            raise ValueError('Frame clock differs')
        relative = f"frames/frame_{request['output_frame']:06d}.png"
        if record['file'] != relative:
            raise ValueError('Frame path differs')
        path = out/relative
        if png_size(path)!=[1280,720] or sha(path)!=record['sha256']:
            raise ValueError('Rendered frame corrupt')
        verify_camera(record['effective_camera'],cameras[request['camera']],request['camera'])
    # Initial static scene may naturally match; late fire/smoke must keep moving.
    late = [r['sha256'] for r in records[216:]]
    if len(set(late)) != len(late):
        raise ValueError('Late movie has duplicate rendered frames')


def verify_video(probe):
    streams = probe.get('streams',[])
    if len(streams)!=1:
        raise ValueError('Exactly one video stream required')
    stream = streams[0]
    if any(stream.get(k)!=v for k,v in {'codec_name':'h264','width':1280,'height':720,
                                      'pix_fmt':'yuv420p','avg_frame_rate':'24/1'}.items()):
        raise ValueError('Movie format differs')
    if int(stream.get('nb_read_frames',0))!=288 or abs(float(stream.get('duration',0))-12)>.001:
        raise ValueError('Movie frame count/duration differs')
    return {'frames':288,'fps':24,'duration_s':12,'resolution':[1280,720]}
