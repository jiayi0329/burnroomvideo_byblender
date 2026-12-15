"""Seal a private real-source static CPU candidate. No SSH or Blender execution."""
import argparse,ast,gzip,io,json,tarfile,uuid,zipfile
from pathlib import Path
from backend.paths import PACKAGE_FILES
from render_engine.paths import CODE_FILES
from experiments.story18_package import verify_sources
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage
from tools.integration import model_scene_build_review as base


def prepare(source,compatibility,output_root=None):
    source=Path(source).resolve();compatibility=Path(compatibility);report=json.loads(compatibility.read_text(encoding='utf-8'))
    if not report['source_unchanged'] or not report['id_xyz_rotation_preserved'] or not report['uv_complete'] or report['material_issues']:raise ValueError('Passed real source compatibility required')
    frozen=verify_sources(base.ROOT);files={}
    for entry in report['source_files']:
        if entry['file'] not in ('mesh.obj','mesh.mtl','texture1.jpg','points.json'):raise ValueError('Source file allowlist')
        path=source/entry['file'];raw=path.read_bytes()
        if path.resolve()!=path or base.digest(raw)!=entry['sha256'] or len(raw)!=entry['size_bytes']:raise ValueError('Source changed')
        files[entry['file']]=raw
    if len(files)!=4:raise ValueError('Four source files required')
    folder=Path(output_root or base.ROOT/'release/out/static-scan-review')/uuid.uuid4().hex;folder.mkdir(parents=True)
    with bind_context(sink=JsonlSink(folder/'operations')),stage('model.build.review','seal_real_static_candidate'):
        names={p for p in PACKAGE_FILES if p.endswith('.py')}|set(CODE_FILES)|{'tools/integration/model_static_trial.py','configs/processing/model_scene_build_v1.json'}
        names.update(p.relative_to(base.ROOT).as_posix() for p in (base.ROOT/'render_engine/controlled_v15').glob('*.py'))
        payload={}
        for name in sorted(names):
            raw=(base.ROOT/name).read_bytes()
            if name.endswith('.py'):ast.parse(raw.decode('utf-8-sig'),feature_version=(3,10))
            payload['code/'+name]=raw
        zipped=io.BytesIO()
        with zipfile.ZipFile(zipped,'w',compression=zipfile.ZIP_DEFLATED) as archive:
            for name,raw in sorted(files.items()):
                entry=zipfile.ZipInfo(name,(2026,1,1,0,0,0));entry.compress_type=zipfile.ZIP_DEFLATED;archive.writestr(entry,raw)
        payload['source-scan.zip']=zipped.getvalue()
        manifest={'schema_version':1,'scope':'one_real_static_scan_cpu_build_no_render','review_id':uuid.uuid4().hex,
            'driver':'tools/integration/model_static_trial.py','synthetic_fixture':False,'private_source_included':True,
            'source_triangles':report['faces'],'point_count':report['point_count'],
            'source_files':report['source_files'],'compatibility_sha256':base.digest(compatibility.read_bytes()),
            'static_request':{'mode':'static_scan','units':'metres','units_confirmed':True,'confirmed':True},
            'unit_approval_required':'Explicitly confirm historical Room8 metre convention; no rescaling',
            'files':{name:base.digest(raw) for name,raw in payload.items()},
            'budget':json.loads((base.ROOT/'configs/processing/model_scene_build_v1.json').read_text()),
            'frozen_files_verified':len(frozen['source_files']),'runtime_bound':False,'execution_approved':False,'blender_started':False}
        raw=json.dumps(manifest,sort_keys=True,indent=2).encode();payload['review.json']=raw
        output=io.BytesIO()
        with tarfile.open(fileobj=output,mode='w') as archive:
            for name,data in sorted(payload.items()):
                entry=tarfile.TarInfo(name);entry.size=len(data);entry.mode=0o444;archive.addfile(entry,io.BytesIO(data))
        package=gzip.compress(output.getvalue(),mtime=0);(folder/'trial-package.tar.gz').write_bytes(package);(folder/'review.json').write_bytes(raw)
        result={'directory':str(folder),'review_sha256':base.digest(raw),'package_sha256':base.digest(package),
            'package_bytes':len(package),'files':len(payload),'source_triangles':report['faces'],'point_count':report['point_count'],
            'runtime_bound':False,'execution_approved':False,'blender_started':False}
        (folder/'preparation.json').write_text(json.dumps(result,indent=2),encoding='utf-8');return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--source',required=True,type=Path);parser.add_argument('--compatibility',required=True,type=Path)
    args=parser.parse_args();print(json.dumps(prepare(args.source,args.compatibility),indent=2),flush=True)


if __name__=='__main__':main()
