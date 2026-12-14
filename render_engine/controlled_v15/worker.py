"""Blender-only extension of the immutable V15 worker, inside its original GPU lock."""
import json,sys
from pathlib import Path

def main():
    root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
    from controlled_v15.contract import validate_control
    from controlled_v15.materials import attach
    from controlled_v15.effects import worker_clock
    args=sys.argv[sys.argv.index('--')+1:];control=Path(args[args.index('--control')+1])
    settings=validate_control(json.loads(control.read_text(encoding='utf-8')),root)
    import bpy
    from experiments import blender_shortfilm,blender_story18_worker
    original=blender_shortfilm.attach
    def controlled_attach(scene,apply,story,cameras,frame_handlers=None):
        if frame_handlers is not None:raise ValueError('Unexpected custom frame handlers')
        return attach(scene,apply,story,cameras,original,bpy.data.materials,settings,bpy.app.handlers.frame_change_pre)
    blender_shortfilm.attach=controlled_attach
    try:
        with worker_clock(settings):blender_story18_worker.main()
    finally:blender_shortfilm.attach=original

if __name__=='__main__':main()
