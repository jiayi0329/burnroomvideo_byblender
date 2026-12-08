"""Read-only sampled surface audit; not full mesh collision/visual approval."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid

from experiments.r3_front_fire import load_recipe,layout,evaluate
from experiments.continuous_field import field_from_config
from experiments.run_visual import projection_hits
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage,traced


def root_clearance(candidate,xy,root_z,ceiling):
    hits=projection_hits(candidate,*xy,ceiling)
    if not hits:return {'supported':False,'reason':'no_projected_scan_surface'}
    distance=root_z-hits[-1]
    return {'supported':True,'surface_z':hits[-1],'clearance_m':distance,
            'reason':'below_scan_surface' if distance<-.001 else
                     'floating_above_surface' if distance>.05 else None}


@traced('room.fire_revision','audit_scan_root_surfaces')
def audit(candidate,config,recipe,placements=None):
    field=field_from_config(config,candidate['polygon_raw_xy'],config['seed']['raw_camera_xyz_m'][:2])
    patches=layout(field,config,candidate['polygon_raw_xy']) if placements is None else placements
    frames=[]
    for seconds in (3,6):
        state=evaluate(field,candidate['polygon_raw_xy'],config,recipe,seconds,patches)
        groups=[]
        for group in state['tongues']:
            mesh=group['mesh'];z=min(v[2] for v in mesh['vertices'])
            probes=[root_clearance(candidate,xy,z,config['display_cut_z_m']) for xy in mesh['root_points']]
            values=[q['clearance_m'] for q in probes if q['supported']]
            groups.append({'id':group['id'],'root_z_m':z,'probe_count':len(probes),
                'unsupported_count':sum(not q['supported'] for q in probes),
                'penetrating_count':sum(q.get('reason')=='below_scan_surface' for q in probes),
                'floating_count':sum(q.get('reason')=='floating_above_surface' for q in probes),
                'min_clearance_m':min(values,default=None),'max_clearance_m':max(values,default=None),
                'sampled_surface_gate_passed':all(q.get('reason') is None for q in probes)})
        frames.append({'seconds':seconds,'groups':groups,'sampled_surface_gate_passed':
                       bool(groups) and all(g['sampled_surface_gate_passed'] for g in groups)})
    return {'rendered':False,'visual_approved':False,'anchor':patches[0],
            'scope':'vertical root samples against displayed scan triangles; not full mesh collision proof',
            'frames':frames,'two_frame_surface_gate_passed':all(f['sampled_surface_gate_passed'] for f in frames)}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate',type=Path,required=True)
    parser.add_argument('--recipe',type=Path,required=True)
    parser.add_argument('--output-root',type=Path,required=True)
    parser.add_argument('--placements',type=Path)
    args=parser.parse_args(argv)
    recipe,config=load_recipe(args.recipe)
    before=hashlib.sha256(args.candidate.read_bytes()).hexdigest()
    if before!=config['candidate_sha256']:raise ValueError('Candidate fingerprint differs')
    output=args.output_root.resolve()
    if output==args.candidate.resolve().parent or output.is_relative_to(args.candidate.resolve().parent):
        raise ValueError('Audit output must be separate from source assets')
    run=output/('audit-'+uuid.uuid4().hex);run.mkdir(parents=True,exist_ok=False)
    with bind_context(trace_id=run.name,sink=JsonlSink(run/'operations')),stage('room.fire_revision','readonly_surface_check'):
        placements=None
        if args.placements:
            from experiments.front_fire_placement import load
            placements=load(args.placements,before,args.recipe)
        report=audit(json.loads(args.candidate.read_text(encoding='utf-8')),config,recipe,placements)
        if args.placements:report['placements_sha256']=hashlib.sha256(args.placements.read_bytes()).hexdigest()
        after=hashlib.sha256(args.candidate.read_bytes()).hexdigest()
        if before!=after:raise ValueError('Candidate changed during read-only audit')
        report.update(candidate_sha256=before,recipe_sha256=hashlib.sha256(args.recipe.read_bytes()).hexdigest(),inputs_unchanged=True)
        (run/'surface-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({'report':str(run/'surface-audit.json'),'two_frame_surface_gate_passed':report['two_frame_surface_gate_passed'],
                     'render_started':False}),flush=True)
    return 0 if report['two_frame_surface_gate_passed'] else 2


if __name__=='__main__':raise SystemExit(main())
