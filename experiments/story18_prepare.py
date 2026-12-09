"""Versioned replacement for the successful bundle's staged prepare additions.

The generic experiment planner and historical R3 presets stay unchanged.
"""
from pathlib import Path
import json
from experiments.run_visual import prepare as prepare_base
from experiments.shortfilm_contract import read,sha
from render_engine.jobs.room_animation_job import fingerprint,check_guards
from render_engine.jobs.operation_logging import traced

ROOT=Path(__file__).resolve().parents[1]


@traced('room.story18','prepare_frozen_visual_inputs')
def prepare(*args,**kwargs):
    manifest=read(ROOT/'configs/experiments/room8_v15_baseline.json')
    extra={str((ROOT/n).resolve()):h for n,h in manifest['prepare_guards'].items()}
    check_guards({'guards':extra})
    run,snapshot=prepare_base(*args,**kwargs)
    # These same guards were injected before signing by the successful staged
    # planner. Add them to the new snapshot BEFORE any Blender launch.
    snapshot['guards'].update(extra)
    snapshot.pop('signature');snapshot['signature']=fingerprint(snapshot)
    (run/'snapshot.json').write_text(json.dumps(snapshot,indent=2),encoding='utf-8')
    check_guards({'guards':snapshot['guards']})
    return run,snapshot
