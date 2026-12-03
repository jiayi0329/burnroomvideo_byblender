"""Extend V09 using the exact same mesh and material, with a separate budget."""
import json
from experiments.blender_smoke_billows import attach as attach_base
from experiments.upper_smoke import controls,additional_packets,report


def attach(bpy,collection,scene,field,ring,config):
    p=controls(config)
    base_apply=attach_base(bpy,collection,scene,field,ring,config)
    prototype=collection.objects['A2_Billow_000']
    objects=[]
    for index in range(p['max_additional_packets']):
        obj=bpy.data.objects.new(f'A2_UpperSmoke_{index:03d}',prototype.data)
        collection.objects.link(obj);obj.hide_render=True;objects.append(obj)
    def apply(seconds):
        base_apply(seconds)
        audit=json.loads(scene['a2_billow_smoke_json']);base=audit['packets']
        extra=additional_packets(field,ring,config,seconds,base)
        for obj in objects:obj.hide_render=True
        for obj,packet in zip(objects,extra):
            obj.location=packet['position'];obj.scale=packet['scale']
            obj.color=(1,1,1,packet['alpha']);obj.hide_render=False
        audit['upper_smoke']=report(config,base,extra);audit['additional_upper_packets']=extra
        audit['upper_smoke']['base_mesh_shared']=True
        audit['upper_smoke']['material']=prototype.data.materials[0].name
        scene['a2_billow_smoke_json']=json.dumps(audit)
    return apply
