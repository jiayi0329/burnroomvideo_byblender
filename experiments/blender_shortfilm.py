"""Camera/output adapter only. No rendering or alternate GPU launch entry."""
import math
from experiments.shortfilm_plan import camera_at,frame_request
from render_engine.jobs.operation_logging import traced


@traced('room.shortfilm','attach_cameras')
def attach(scene,apply_effect,story,cameras,frame_handlers=None):
    # Lazy import, only usable inside an already guarded Blender process.
    from render_engine.blender.F8_room_animation import independent_camera
    objects={}
    for key,spec in cameras.items():
        obj=independent_camera(scene,'Story_'+key,spec['position'],spec['target'],spec['type']=='ORTHO',spec['ortho_scale'])
        for name in ('lens','sensor_width','sensor_fit','clip_start','clip_end','ortho_scale'):setattr(obj.data,name,spec[name])
        obj.data.dof.use_dof=False;objects[key]=obj
    scene.render.resolution_x,scene.render.resolution_y=story['output']['resolution'];scene.render.resolution_percentage=100
    # Preserve the frozen 12fps FCurve clock. Final MP4 is a separately encoded
    # 24fps image sequence, sampling unique times at 0.5 legacy-frame intervals.
    effect_fps=scene.render.fps
    def apply(seconds):
        apply_effect(seconds)
        scene.camera=objects[camera_at(story,seconds)]
    # Rendering can re-evaluate the frame after the explicit apply() call.
    # Replace only construct()'s callback for THIS effect closure, at its original
    # position; leave all unrelated handlers intact. The replacement applies the
    # same fire/smoke state first, then selects the storyboard camera every time.
    if frame_handlers is None:
        import bpy
        frame_handlers=bpy.app.handlers.frame_change_pre
    def owns_effect(handler):
        if getattr(handler,'__module__',None)!='experiments.blender_visual' or getattr(handler,'__name__',None)!='frame_change':return False
        for cell in getattr(handler,'__closure__',None) or ():
            try:
                if cell.cell_contents is apply_effect:return True
            except ValueError:pass
        return False
    matches=[i for i,handler in enumerate(frame_handlers) if owns_effect(handler)]
    if len(matches)!=1:raise ValueError('Exactly one selected effect frame callback required')
    def story_frame_change(current,*args):
        if current!=scene:return
        seconds=(current.frame_current-1+current.frame_subframe)/effect_fps
        apply(seconds)
    frame_handlers[matches[0]]=story_frame_change
    def frame(index):
        request=frame_request(story,index,effect_fps)
        scene.frame_set(request['effect_frame'],subframe=request['effect_subframe'])
        apply(request['seconds'])
        return request
    apply(0)
    return apply,frame


@traced('room.shortfilm','actual_blender_camera_gate')
def audit_view(scene,snapshot,story,seconds):
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    trees=[];depsgraph=bpy.context.evaluated_depsgraph_get()
    for obj in scene.objects:
        if obj.type!='MESH' or obj.hide_render or obj.name not in ('A2_ScanDisplay','DemoFloorApproximation'):continue
        evaluated=obj.evaluated_get(depsgraph);mesh=evaluated.to_mesh()
        try:
            mesh.calc_loop_triangles()
            vertices=[obj.matrix_world@v.co for v in mesh.vertices]
            triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
            trees.append((obj.name,BVHTree.FromPolygons(vertices,triangles,all_triangles=True)))
        finally:evaluated.to_mesh_clear()
    if not trees:raise ValueError('Actual scan visibility evidence unavailable')
    seed=snapshot['seed_xy'];base=snapshot['config']['seed']['proposed_base_z_m']
    targets={'seed_low_flame':[*seed,base+.35],'seed_local_flame':[*seed,base+.65]}
    if camera_at(story,seconds)=='ignition':targets['early_smoke']=[*seed,base+1.2]
    result={};origin=scene.camera.matrix_world.translation.copy()
    for name,value in targets.items():
        point=Vector(value);q=world_to_camera_view(scene,scene.camera,point)
        if not .04<=q.x<=.96 or not .04<=q.y<=.96 or q.z<=.03:raise ValueError('Story camera target clipped: '+name)
        direction=point-origin;length=direction.length;direction.normalize()
        for owner,tree in trees:
            location,_,_,distance=tree.ray_cast(origin,direction,length-.025)
            if location is not None:raise ValueError('Story camera target blocked by '+owner+': '+name)
        result[name]={'image_xy':[q.x,q.y],'actual_scan_ray_clear':True}
    return {'camera':scene.camera.name,'seconds':seconds,'targets':result,
            'scan_meshes_checked':[name for name,_ in trees],'scope':'scan geometry only; smoke visual acceptance pending'}
