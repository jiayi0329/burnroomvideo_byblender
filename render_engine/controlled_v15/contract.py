"""Strict, versioned parameter contract shared by API and isolated workers."""
import hashlib,json,math

PROFILE='room8-v15-controls-v2'
STYLE='v15_controlled'
SCHEMA={
    'smoke_density_scale':{'default':1.0,'min':0.75,'max':1.25,'step':0.05,'unit':'multiplier'},
    'exposure_ev':{'default':0.0,'min':-0.5,'max':0.5,'step':0.1,'unit':'EV'},
    'flame_height_scale':{'default':1.0,'min':0.75,'max':1.25,'step':0.05,'unit':'multiplier'},
    'fire_emission_scale':{'default':1.0,'min':0.5,'max':1.5,'step':0.1,'unit':'multiplier'},
    'spread_duration_s':{'default':7.0,'min':5.0,'max':9.0,'step':0.5,'unit':'seconds'},
}

def parameters(value):
    if not isinstance(value,dict) or not {'smoke_density_scale','exposure_ev'}<=set(value) or set(value)-set(SCHEMA):raise ValueError('Controlled parameter keys required')
    result={}
    for key,rule in SCHEMA.items():
        x=value.get(key,rule['default'])
        if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x):raise ValueError('Finite numeric parameter required')
        if not rule['min']<=x<=rule['max'] or abs((x-rule['min'])/rule['step']-round((x-rule['min'])/rule['step']))>1e-7:
            raise ValueError('Parameter range or step invalid')
        result[key]=round(float(x),6)
    return result

def snapshot(value):
    p=parameters(value)
    body={'profile_id':PROFILE,'schema_version':1,'parameters':p,'units':{k:v['unit'] for k,v in SCHEMA.items()}}
    return {**body,'sha256':hashlib.sha256(json.dumps(body,sort_keys=True,separators=(',',':')).encode()).hexdigest()}

def validate_snapshot(value):
    if not isinstance(value,dict) or value!=snapshot(value.get('parameters')):raise ValueError('Parameter snapshot changed')
    return value

def validate_control(control,root):
    from pathlib import Path
    from experiments.shortfilm_contract import sha
    value=validate_snapshot(control.get('controlled_parameters'))
    for name in ('__init__.py','contract.py','materials.py','runner.py','worker.py','effects.py'):
        relative='controlled_v15/'+name;path=Path(root)/relative
        if path.resolve()!=path or control['files'].get(relative)!=sha(path):raise ValueError('Controlled adapter source changed')
    return value
