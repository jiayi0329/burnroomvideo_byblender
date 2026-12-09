"""V14 guarded construction adapter. Rebind fire scheduling, never smoke/style.

Temporary function bindings exist only during scene construction and are always
restored. Render callbacks retain the independently built field in closures.
"""
from contextlib import contextmanager,ExitStack
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from render_engine.jobs.operation_logging import traced


@contextmanager
def binding(module,name,value):
    previous=getattr(module,name);setattr(module,name,value)
    try:yield
    finally:setattr(module,name,previous)


@traced('room.guided_fire','construct_shared_timeline')
def construct(snapshot,recipe_path,placement_path,restoration_path,guided_path):
    path=Path(guided_path).resolve()
    if snapshot['guards'].get(str(path))!=hashlib.sha256(path.read_bytes()).hexdigest():
        raise ValueError('Guided timeline must be signed into snapshot')
    controls=json.loads(path.read_text(encoding='utf-8'))
    from experiments import continuous_field,visual_composition,front_fire_placement,blender_r3_front_fire,blender_edge_smoke
    from experiments.guided_fire_timeline import build
    from experiments.blender_reference_fire import construct as reference_construct
    c=snapshot['config'];ring=snapshot['polygon']
    original=continuous_field.field_from_config(c,ring,snapshot['seed_xy'])
    late=visual_composition.patch_layout(original,c)
    early=front_fire_placement.load(placement_path,c['candidate_sha256'],recipe_path)
    guides=[dict(g,family='early') for g in early]+[dict(g,family='reference') for g in late]
    plan=build(original,ring,c,controls,guides)
    fire=plan['fire_field'];new_late=[g for g in plan['guides'] if g['family']=='reference']
    new_early=[g for g in plan['guides'] if g['family']=='early']
    original_smoke_attach=blender_edge_smoke.attach;original_load=front_fire_placement.load
    def fire_field(config,polygon,seed):
        if config!=c or polygon!=ring or list(seed)!=list(snapshot['seed_xy']):raise ValueError('Unexpected field request')
        return fire
    def fixed_late(field,config):
        if field is not fire or config!=c:raise ValueError('Unexpected fire layout request')
        return deepcopy(new_late)
    def fixed_early(path,candidate_sha,recipe):
        # Preserve the original file/recipe verification before changing only
        # the returned timing fields; no existing snapshot or file is rewritten.
        verified=original_load(path,candidate_sha,recipe)
        if verified!=early:raise ValueError('Unexpected placement request')
        return deepcopy(new_early)
    def selected_smoke(bpy,collection,scene,field,polygon,config):
        return original_smoke_attach(bpy,collection,scene,original,polygon,config)
    with ExitStack() as stack:
        for module,name,value in ((continuous_field,'field_from_config',fire_field),
                (blender_r3_front_fire,'field_from_config',fire_field),
                (visual_composition,'patch_layout',fixed_late),
                (front_fire_placement,'load',fixed_early),
                (blender_edge_smoke,'attach',selected_smoke)):
            stack.enter_context(binding(module,name,value))
        scene,apply=reference_construct(snapshot,recipe_path,placement_path,restoration_path)
    scene['a2_v14_timeline_json']=json.dumps({'guides':plan['report'],'route_length_m':plan['route_length_m'],
        'completion_fire_s':plan['completion_fire_s'],'smoke_uses_original_field':True,'visual_approved':False})
    return scene,apply
