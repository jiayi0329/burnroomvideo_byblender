"""CPU storyboard preparation. No Blender, SSH, encoding or render entry point."""
import argparse
from copy import deepcopy
from fractions import Fraction
import hashlib
import html
import json
import math
from pathlib import Path
import uuid

from experiments.run_visual import prepare,read,sha
from experiments.continuous_field import field_from_config
from experiments.visual_state import geometry,sightline_hit
from experiments.scenario_timeline import footprint
from experiments.smoke_billows import packets,sources
from render_engine.jobs.operation_logging import bind_context,JsonlSink,stage,traced

ROOT=Path(__file__).resolve().parents[1]


def validate(plan,effect):
    output=plan['output']
    if output!={'duration_s':12,'fps':24,'resolution':[1280,720],'samples':64,'format':'MP4/H264/yuv420p'}:
        raise ValueError('Unexpected formal output contract')
    if plan['authorization']!={'gpu_preview':False,'full_video':False}:raise ValueError('CPU-only plan required')
    if sha(ROOT/plan['effect_config'])!=plan['effect_config_sha256']:raise ValueError('Selected effect config changed')
    if effect!=read(ROOT/plan['effect_config']):raise ValueError('Effect parameters differ from frozen master')
    if effect['render_authorized'] or 'merged_smoke' in effect or 'edge_smoke' not in effect:
        raise ValueError('Selected closed procedural V09 edge preset required')
    t=plan['timeline']
    if t['cut_s']!=4 or t['fire_hold_until_s']!=12 or t['spread_complete_by_s']!=9 or t['clip_end_s']!=12:
        raise ValueError('Unexpected timeline contract')
    if t['smoke_start_s']!=.5 or t['fire_start_s']!=1.5:raise ValueError('Frozen onset contract differs')
    if plan['camera1']['target_height_m']<=0 or not 18<=plan['camera1']['lens_mm']<=40:raise ValueError('Invalid local framing')
    if [(s['start_s'],s['end_s'],s['camera']) for s in plan['shots']]!=[(0,4,'ignition'),(4,9,'overview'),(9,12,'overview')]:
        raise ValueError('Shot ranges differ from absolute-time contract')


def frame_request(plan,index,effect_fps=12):
    count=plan['output']['fps']*plan['output']['duration_s']
    if type(index) is not int or not 1<=index<=count:raise ValueError('Video frame outside 1..288')
    seconds=Fraction(index-1,plan['output']['fps']);legacy=seconds*effect_fps
    return {'output_frame':index,'seconds':float(seconds),'seconds_fraction':str(seconds),
            'effect_frame':legacy.numerator//legacy.denominator+1,'effect_subframe':float(legacy%1),
            'camera':'ignition' if seconds<plan['timeline']['cut_s'] else 'overview'}


def camera_at(plan,seconds):
    if not 0<=seconds<=plan['timeline']['clip_end_s']:raise ValueError('Outside storyboard')
    return 'ignition' if seconds<plan['timeline']['cut_s'] else 'overview'


def basis(camera):
    forward=[b-a for a,b in zip(camera['position'],camera['target'])]
    norm=math.sqrt(sum(v*v for v in forward));forward=[v/norm for v in forward]
    h=math.hypot(forward[0],forward[1]);right=[forward[1]/h,-forward[0]/h,0]
    up=[right[1]*forward[2],-right[0]*forward[2],right[0]*forward[1]-right[1]*forward[0]]
    return forward,right,up


def project(camera,point,aspect=16/9):
    forward,right,up=basis(camera);delta=[a-b for a,b in zip(point,camera['position'])]
    dot=lambda axis:sum(v*w for v,w in zip(delta,axis))
    depth=dot(forward)
    if camera['type']=='ORTHO':sx=camera['ortho_scale'];sy=sx/aspect
    else:
        if depth<=.03:return None
        sx=depth*camera['sensor_width']/camera['lens'];sy=sx/aspect
    return [.5+dot(right)/sx,.5+dot(up)/sy,depth]


def cameras(plan,snapshot,effective_camera,candidate):
    effect=snapshot['config'];seed=snapshot['seed_xy'];base=effect['seed']['proposed_base_z_m']
    local={'type':'PERSP','position':[seed[k]+effect['cameras']['low']['offset'][k] for k in (0,1)]+[base+effect['cameras']['low']['offset'][2]],
           'target':[*seed,base+plan['camera1']['target_height_m']],
           'lens':plan['camera1']['lens_mm'],'sensor_width':36.,'sensor_fit':'HORIZONTAL','ortho_scale':10.,
           'clip_start':.03,'clip_end':1000.,'dof':False}
    overview={k:deepcopy(effective_camera[k]) for k in ('type','position','target','lens','sensor_width','sensor_fit','ortho_scale','clip_start','clip_end','dof')}
    targets={'seed_floor':[*seed,base+.08],'low_flame':[*seed,base+.35],
             'local_flame':[*seed,base+.65],'initial_smoke':[*seed,base+1.2]}
    audit={}
    for name,point in targets.items():
        p=project(local,point)
        if p is None or not .06<=p[0]<=.94 or not .06<=p[1]<=.94:raise ValueError('Local target clipped: '+name)
        hit=sightline_hit(local['position'],point,candidate['geometry']['faces'],effect['display_cut_z_m'])
        if hit:raise ValueError('Scan blocks local target: '+name)
        audit[name]={'normalized_xy':p[:2],'candidate_ray_clear':True}
    points=[project(overview,[x,y,z]) for x,y in snapshot['polygon'] for z in (base,effect['visual']['roof_z_m'])]
    bounds=[[min(p[k] for p in points),max(p[k] for p in points)] for k in (0,1)]
    return {'ignition':local,'overview':overview}, {'local_targets':audit,'overview_floor_roof_bounds':bounds,
        'overview_width_fraction':bounds[0][1]-bounds[0][0],'overview_height_fraction':bounds[1][1]-bounds[1][0],
        'actual_blender_check_pending':True,'smoke_visibility_not_proven':True}


@traced('room.shortfilm','sustained_absolute_timeline')
def state_report(plan,snapshot):
    config=snapshot['config'];field=field_from_config(config,snapshot['polygon'],snapshot['seed_xy'])
    base=config['seed']['proposed_base_z_m'];delay=config['visual']['smoke_lead_s']
    if abs(min(field.arrival_s.values())-plan['timeline']['smoke_start_s'])>1e-8 or abs(min(field.arrival_s.values())+delay-plan['timeline']['fire_start_s'])>1e-8:
        raise ValueError('Frozen onset differs from storyboard')
    if max(field.arrival_s.values())+delay>plan['timeline']['spread_complete_by_s']:raise ValueError('Propagation deadline not met')
    samples=[];times=[0,1,1.5,3,float(Fraction(47,12)),float(Fraction(95,24)),4,6,9,float(Fraction(217,24)),10,11,12]
    for seconds in times:
        meshes=geometry(field,snapshot['polygon'],config,seconds);body=meshes['body']
        smoke=packets(field,snapshot['polygon'],config,seconds)
        from experiments.upper_smoke import additional_packets
        upper=additional_packets(field,snapshot['polygon'],config,seconds,smoke)
        digest=hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest()
        samples.append({'seconds':seconds,'camera':camera_at(plan,seconds),
            'burning_cells':sum(seconds>a+delay for a in field.arrival_s.values()),
            'body':footprint(body,snapshot['seed_xy'],base),'body_faces':len(body['faces']),
            'body_geometry_sha256':digest,'base_smoke_packets':len(smoke),'upper_smoke_packets':len(upper),
            'smoke_noise_W':config['visual']['seed']+seconds*config['billowing_smoke']['noise_speed'],
            'smoke_packet_state_sha256':hashlib.sha256(json.dumps(smoke,sort_keys=True).encode()).hexdigest()})
    denominator=max(v['body']['area_m2'] for v in samples)
    for sample in samples:sample['body']['support_fraction']=sample['body']['area_m2']/denominator if denominator else 0
    schedule=[frame_request(plan,i,config['fps']) for i in range(1,289)]
    counts=[sum(v['seconds']>a+delay for a in field.arrival_s.values()) for v in schedule]
    if counts!=sorted(counts):raise ValueError('Burning support shrinks')
    late=[v for v in samples if v['seconds']>=9]
    if any(v['body']['support_fraction']<.999 for v in late):raise ValueError('Late fire support shrinks')
    if len({v['body_geometry_sha256'] for v in late})!=len(late):raise ValueError('Late fire geometry frozen')
    if any(not v['base_smoke_packets'] for v in late):raise ValueError('Late smoke missing')
    return {'kind':'procedural_absolute_seconds','mantaflow_cache_required':False,'cache_manifest':[],
        'seed_raw_xy_m':snapshot['seed_xy'],'seed_surface_z_m':config['seed']['scan_surface_z_m'],'seed_base_z_m':base,
        'first_smoke_s':min(field.arrival_s.values()),'first_fire_threshold_s':min(field.arrival_s.values())+delay,
        'last_cell_fire_threshold_s':max(field.arrival_s.values())+delay,
        'reachable_cells':len(field.arrival_s),'allowed_visual_support_m2':denominator,
        'support_not_real_fuel_map':True,'support_monotone_all_288_samples':True,'late_geometry_changes':True,
        'late_smoke_present':True,'camera_cut_does_not_reset_time':True,
        'old_local_R3_decay_used_by_main_body':False,'old_R3_fire_curve':read(ROOT/'configs/render/room_fire_round3.json')['events']['fire_curve'],
        'new_finite_fuel_duration_not_added':True,'actual_shader_motion_pending_gpu_check':True,
        'note':'Hold/spread/end values are separately checked contracts, not new fire controls. No extinction event at clip end.',
        'samples':samples,'schedule':schedule}


def preview_html(run,shots,snapshot,report,baseline_image):
    floor=snapshot['config']['seed']['proposed_base_z_m'];roof=snapshot['config']['visual']['roof_z_m']
    ring=snapshot['polygon'];seed=snapshot['seed_xy']
    def svg(camera,title):
        def xy(p):
            q=project(camera,p)
            return f'{q[0]*960:.2f},{(1-q[1])*540:.2f}' if q else None
        lines=[]
        for z,color in ((floor,'#91a6b7'),(roof,'#5aa1bf')):
            points=[xy([*v,z]) for v in ring]
            if all(points):lines.append(f'<polygon points="{" ".join(points)}" fill="none" stroke="{color}" stroke-width="2"/>')
        for v in ring:
            a,b=xy([*v,floor]),xy([*v,roof])
            if a and b:lines.append(f'<polyline points="{a} {b}" stroke="#48525c"/>')
        target=xy([*seed,floor+.35])
        if target:lines.append(f'<circle cx="{target.split(",")[0]}" cy="{target.split(",")[1]}" r="7" fill="#ff8c33"/>')
        return f'<section><h2>{title}</h2><svg viewBox="0 0 960 540">'+''.join(lines)+'</svg></section>'
    import os
    relative=os.path.relpath(baseline_image,run).replace('\\','/')
    page='<meta charset="utf-8"><title>Room8 12秒分镜审查</title><style>body{background:#20252b;color:#eee;font:16px sans-serif;margin:24px}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:18px}svg,img{width:100%;background:#30363d}a{color:#9bd}table{border-collapse:collapse}td,th{padding:8px;border:1px solid #607080}</style>'
    page+='<h1>Room8 12秒分镜审查</h1><p>以下三组是CPU线框投影布局，不是Blender渲染；不能证明纹理、烟雾、遮挡或运动已通过。</p><main>'
    page+=svg(shots['ignition'],'镜头一：0—4秒，22号起火区域中近景')
    page+=svg(shots['overview'],'镜头二：4—9秒，沿用已确认总览')
    page+=svg(shots['overview'],'镜头三：9—12秒，保持总览，不强行切镜')
    page+='</main><h2>已确认9秒真实参考（非新预览）</h2><img src="'+html.escape(relative,quote=True)+'">'
    page+='<p>橙点为22号附近低位火焰目标；蓝线是工程屋顶边界，不代表烟层。相机一仅修改位置观察方向/焦距，火烟状态不改。</p><h2>CPU时间检查</h2><table><tr><th>秒</th><th>火体支持域㎡</th><th>支持域比例</th><th>原V9烟团</th><th>镜头</th></tr>'
    for v in report['samples']:page+=f'<tr><td>{v["seconds"]:.4f}</td><td>{v["body"]["area_m2"]:.3f}</td><td>{v["body"]["support_fraction"]:.1%}</td><td>{v["base_smoke_packets"]}</td><td>{v["camera"]}</td></tr>'
    page+='</table><p>面积是视觉支持域，不是真实可燃物面积或画面火焰覆盖率；9—12秒形态变化仅通过CPU检查，实际运动待逐帧预览。</p>'
    (run/'storyboard-preview.html').write_text(page,encoding='utf-8')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',type=Path,default=ROOT/'configs/experiments/room8_shortfilm_v01.json')
    for name in ('candidate','asset','points','v1-job','baseline-run','output-root'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args(argv);plan=read(args.plan);effect=read(ROOT/plan['effect_config']);validate(plan,effect)
    receipt=read(args.baseline_run/'execution-receipt.json')
    if receipt['config_sha256']!=plan['selected_checkpoint']['runtime_config_sha256'] or receipt.get('rendered') is not True:raise ValueError('Wrong selected visual run')
    for name,digest in receipt['artifacts'].items():
        if sha(args.baseline_run/name)!=digest:raise ValueError('Selected evidence changed')
    image=next((args.baseline_run/'outputs').glob('*/key-9s.png'))
    if sha(image)!=plan['selected_checkpoint']['image_sha256']:raise ValueError('Selected visual image differs')
    package=ROOT/plan['selected_checkpoint']['package']
    if sha(package)!=plan['selected_checkpoint']['package_sha256']:raise ValueError('Selected source package changed')
    bundle=read(package)['case']['bundle']
    runtime=read(next((args.baseline_run/'outputs').glob('*/snapshot.json')))['config']
    expected=deepcopy(effect);expected.update(render_authorized=True,key_times_s=[9])
    if runtime!=expected:raise ValueError('Selected runtime differs from the effect master')
    for name,item in bundle.items():
        if name.startswith(('experiments/','render_engine/','configs/render/')) and sha(ROOT/name)!=item['sha256']:
            raise ValueError('Selected visual source changed: '+name)
    args.output_root.mkdir(parents=True,exist_ok=True)
    with bind_context(trace_id='shortfilm-'+uuid.uuid4().hex),stage('room.shortfilm','cpu_plan'):
        run,snapshot=prepare(ROOT/plan['effect_config'],args.candidate,args.asset,args.points,args.output_root,v1_job=args.v1_job)
    with bind_context(trace_id=run.name,sink=JsonlSink(run/'operations')),stage('room.shortfilm','storyboard_and_sustain'):
        shots,audit=cameras(plan,snapshot,receipt['frames'][0]['effective_camera'],read(args.candidate))
        state=state_report(plan,snapshot)
        (run/'shortfilm-plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf-8')
        (run/'shot-cameras.json').write_text(json.dumps({'cameras':shots,'audit':audit},indent=2),encoding='utf-8')
        (run/'sustain-report.json').write_text(json.dumps(state,indent=2),encoding='utf-8')
        script=['Room8 12秒假设火灾分镜脚本（GPU预览/正式渲染均未执行）',
            '输出目标：1280×720 / 24fps / 288张唯一时间采样；正式视频帧1—288，最后11.958333秒。12秒为独立端点诊断，不是熄灭事件。',
            '当前方法：程序化绝对时间火烟；没有Mantaflow模拟缓存，也无需烘焙。',
            '0—0.5秒：原扫描场景，无火烟；起火参考为22号低位表面。',
            '0.5—1.5秒：局部烟羽首先产生；1.5秒为火焰启动阈值，阈值后逐渐形成可见低火，真实可见性待预览。',
            '1.5—3秒：局部低火渐强；镜头一固定32mm，降低瞄准高度使火源居中，保留周围扫描结构。',
            '3—4秒：按既有邻接到达场向周围推进，不重置火烟状态。',
            '4秒：第97帧直接切已确认9秒总览机位；第96帧3.958333秒为最后切镜前采样。3.916667秒另保留检查。',
            '4—6秒：相邻燃烧区域连接为火带、大火主体长高；不改变冻结材质及火烟算法。',
            '6—9秒：主要视觉支持域进入强烈燃烧，持续生成黑烟；顶部和侧缘烟沿既有时间规则展开。',
            '9—12秒：保持同一总览镜头，持续燃烧与形态变化；不循环单张图、不人为熄灭。',
            '火焰持续到12秒、传播在9秒前完成、剪辑结束12秒是独立校验契约；本轮没有新增或假称底层燃料时长控制。',
            '底层R3动画时钟保持原12fps，24fps输出逐张以半帧采样+绝对秒求值，不复制帧，不修改材质FCurve时间。',
            '初期和镜头切换仍需真实GPU关键帧审查；CPU线框不等于渲染预览。']
        (run/'分镜脚本.txt').write_text('\n'.join(script)+'\n',encoding='utf-8')
        preview_html(run,shots,snapshot,state,image)
        (run/'selected-visual-freeze.json').write_text(json.dumps({'user_selected_for_storyboard':True,'mentor_visual_approval':False,
            'input_artifacts_verified':len(receipt['artifacts']),'frozen_bundle_sources':{n:v['sha256'] for n,v in bundle.items() if n!='approved-first3.json'},
            'effect_config_sha256':sha(ROOT/plan['effect_config']),'image_sha256':sha(image),'runtime_config_sha256':receipt['config_sha256'],
            'output_video_rendered':False,'storyboard_plan_sha256':sha(args.plan),
            'simulation_cache':'not applicable: procedural absolute time'},indent=2),encoding='utf-8')
        baseline=receipt['frames'][0]['render_seconds'];ratio=(1280*720)/(960*540)
        budget={'estimate_only':True,'baseline_cold_frame_seconds':baseline,'baseline_resolution':[960,540],
            'pixel_ratio':ratio,'linear_cold_frame_estimate_minutes':baseline*ratio*288/60,
            'planning_range_minutes':[45,150],'proposed_hard_stop_minutes':180,
            'vram_planning_gib':[2,4],'cpu_threads':4,'rss_limit_gib':8,'minimum_free_disk_gib':5,
            'warning':'One cold frame is not a reliable warm-animation benchmark; measure a small approved contiguous preview first.',
            'simulation_bake_required':False,'full_video_authorized':False,'frame_count':288}
        (run/'resource-budget.json').write_text(json.dumps(budget,indent=2),encoding='utf-8')
    print(json.dumps({'output':str(run),'rendered':False,'kind':'CPU storyboard and sustainability only','frames_planned':288,
                      'cut_frame':97,'last_pre_cut_s':95/24,'encoded_last_s':287/24,'endpoint_12s_is_separate_diagnostic':True}),flush=True)

if __name__=='__main__':main()
