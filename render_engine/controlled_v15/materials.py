"""Bind actual accepted smoke density sockets and camera exposure, no bpy import."""
import json,math
from .contract import validate_snapshot

TARGETS={'A2_BillowSmoke':('ScatterDensity','AbsorptionDensity'),
         'A2_CeilingContinuity':('CeilingScatterDensity','CeilingAbsorptionDensity'),
         'A2_EdgeSmoke':('ScatterDensity','AbsorptionDensity')}

class MaterialControls:
    def __init__(self,scene,materials,settings):
        self.scene=scene;self.settings=validate_snapshot(settings);self.base_exposure=float(scene.view_settings.exposure)
        self.sockets=[]
        for name,nodes in TARGETS.items():
            material=materials.get(name)
            if material is None or not material.use_nodes:raise ValueError('Accepted smoke material missing: '+name)
            for node_name in nodes:
                node=material.node_tree.nodes.get(node_name)
                if node is None or node.operation!='MULTIPLY':raise ValueError('Smoke density node changed: '+node_name)
                socket=node.inputs[1]
                if socket.is_linked:raise ValueError('Smoke density scale must be a constant input')
                base=float(socket.default_value)
                if not math.isfinite(base) or base<=0:raise ValueError('Invalid baseline smoke optics')
                self.sockets.append((name,node_name,socket,base))

    def apply(self):
        p=self.settings['parameters']
        for _,_,socket,base in self.sockets:socket.default_value=base*p['smoke_density_scale']
        self.scene.view_settings.exposure=self.base_exposure+p['exposure_ev']
        evidence={'snapshot':self.settings,'material_inputs':len(self.sockets),'base_exposure_ev':self.base_exposure,
            'effective_exposure_ev':self.scene.view_settings.exposure}
        self.scene['controlled_parameters_json']=json.dumps(evidence)
        clock=json.loads(self.scene['a2_v15_clock_json']);clock['controlled_parameters']=self.settings
        self.scene['a2_v15_clock_json']=json.dumps(clock)
        return evidence

def attach(scene,apply_effect,story,cameras,original_attach,materials,settings,handlers):
    apply,frame=original_attach(scene,apply_effect,story,cameras)
    controls=MaterialControls(scene,materials,settings)
    from .effects import FireControls
    fire=FireControls(scene,materials,settings)
    matches=[]
    for i,h in enumerate(handlers):
        if h.__module__!='experiments.blender_shortfilm' or h.__name__!='story_frame_change':continue
        if any(c.cell_contents is apply for c in h.__closure__ or ()):matches.append(i)
    if len(matches)!=1:raise ValueError('Exactly one original storyboard handler required')
    original=handlers[matches[0]]
    def changed(current,*args):
        original(current,*args)
        if current==scene:fire.apply();controls.apply()
    handlers[matches[0]]=changed
    def controlled_apply(t):apply(t);fire.apply();controls.apply()
    def controlled_frame(index):result=frame(index);fire.apply();controls.apply();return result
    fire.apply();controls.apply()
    return controlled_apply,controlled_frame
