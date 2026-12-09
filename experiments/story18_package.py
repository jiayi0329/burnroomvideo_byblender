"""CPU-only V15 source/input package. No SSH, Blender or task submission.

Private inputs are supplied explicitly. No release/out script is imported.
"""
from copy import deepcopy
from pathlib import Path,PurePosixPath
import hashlib
import json
import uuid
from experiments.shortfilm_contract import read,sha
from render_engine.jobs.operation_logging import traced

BASELINE_ID='room8-v15-18s-movie03'
MANIFEST='configs/experiments/room8_v15_baseline.json'


def confined(root,name):
    raw=PurePosixPath(name)
    if raw.is_absolute() or '..' in raw.parts or '\\' in name or ':' in name:raise ValueError('Unsafe baseline relative path')
    path=(Path(root).resolve()/name).resolve()
    if not path.is_relative_to(Path(root).resolve()):raise ValueError('Baseline path escapes root')
    return path


def source_bytes(path,entry):
    """Restore frozen text bytes after checkout EOL conversion, then HASH them.

    Never rewrite the working tree, SQL or historical R3 preset bytes. This is
    deterministic packaging, not relaxing a runtime guard to accept new code.
    """
    path=Path(path);raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()==entry['sha256']:return raw
    eligible=path.suffix=='.py' or (path.suffix=='.json' and 'experiments' in path.parts)
    if eligible and entry.get('checkout_eol') in ('lf','crlf'):
        raw=raw.replace(b'\r\n',b'\n')
        if entry['checkout_eol']=='crlf':raw=raw.replace(b'\n',b'\r\n')
    if hashlib.sha256(raw).hexdigest()!=entry['sha256']:raise ValueError('Frozen source changed: '+path.name)
    return raw


@traced('room.v15.baseline','verify_versioned_sources')
def verify_sources(root):
    root=Path(root).resolve();manifest=read(root/MANIFEST)
    if manifest['baseline_id']!=BASELINE_ID or manifest['user_visual_confirmation'] is not True:raise ValueError('Wrong baseline')
    if manifest['mentor_visual_approval'] is not False:raise ValueError('Mentor approval has not been recorded')
    for name,entry in manifest['source_files'].items():source_bytes(confined(root,name),entry)
    return manifest


@traced('room.v15.baseline','prepare_closed_reproduction')
def prepare(root,private_inputs,output_root,asset,points):
    root=Path(root).resolve();private_inputs=Path(private_inputs).resolve();output_root=Path(output_root).resolve()
    manifest=verify_sources(root)
    originals=[private_inputs,Path(asset).resolve(),Path(points).resolve().parent,root/'configs',root/'experiments',root/'render_engine']
    if any(output_root.is_relative_to(p) or p.is_relative_to(output_root) for p in originals):raise ValueError('Separate package output required')
    if not all(Path(v).is_absolute() or PurePosixPath(str(v)).is_absolute() for v in (asset,points)):raise ValueError('Explicit absolute runtime asset paths required')
    inputs={}
    for name,h in manifest['private_inputs'].items():
        path=confined(private_inputs,name)
        if sha(path)!=h:raise ValueError('Private baseline input differs: '+name)
        inputs[name]=path
    output_root.mkdir(parents=True,exist_ok=True)
    run=output_root/('v15-package-'+uuid.uuid4().hex);run.mkdir();code=run/'code';code.mkdir()
    files={}
    for name,entry in manifest['source_files'].items():
        path=confined(code,name);path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(source_bytes(root/name,entry));files[name]=sha(path)
    for name,path in inputs.items():
        target=confined(code,name);target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(path.read_bytes());files[name]=sha(target)
    target=code/MANIFEST;target.write_bytes((root/MANIFEST).read_bytes());files[MANIFEST]=sha(target)
    spec=read(code/'story-spec.json')
    control={'scope':'room8_v15_18s_432frames','approved':False,'trace_id':'v15-package-'+uuid.uuid4().hex,
        'limits':deepcopy(manifest['limits']),'parent_story':manifest['parent_story'],'story':spec,
        'cameras':read(code/'story-cameras.json')['cameras'],'asset':str(asset),'points':str(points),'files':files}
    (code/'movie-control.json').write_text(json.dumps(control,indent=2),encoding='utf-8')
    report={'baseline_id':BASELINE_ID,'source_files':len(manifest['source_files']),'private_inputs':len(inputs),
        'render_authorized':False,'render_started':False,'runtime_entry':'python -m experiments.story18_runner',
        'control_sha256':sha(code/'movie-control.json'),'code_root':str(code),
        'note':'New package, not the original execution snapshot; API/approval integration still required.'}
    (run/'package-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report
