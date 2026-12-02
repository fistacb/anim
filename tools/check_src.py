import bpy, sys
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_anim.bvh(filepath=r"D:\claude\anim\motions\walk_wave_seed0\walk_wave.bvh", rotate_mode="QUATERNION", update_scene_fps=False, update_scene_duration=False)
a=bpy.context.selected_objects[0]; sc=bpy.context.scene; mw=a.matrix_world
def P(n,tail=False):
    pb=a.pose.bones[n]; return mw @ (pb.tail if tail else pb.head)
for f in [1]+list(range(25,301,25)):
    sc.frame_set(f)
    hd=(P("Head",True)-P("Head")).normalized(); nd=(P("Neck1",True)-P("Neck1")).normalized()
    print(f, "hip", tuple(round(x,2) for x in P("Hips")), "RHand_z", round(P("RightHand").z,2), "LHand_z", round(P("LeftHand").z,2), "head_dir", tuple(round(x,2) for x in hd), "neck_dir", tuple(round(x,2) for x in nd))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.open_mainfile(filepath=r"D:\claude\anim\retarget\torch_walk_wave.blend")
t=bpy.data.objects["Mini_rig"]; sc=bpy.context.scene
for f in [1,150,225]:
    sc.frame_set(f)
    pb=t.pose.bones
    print("T",f, "hip", tuple(round(x,2) for x in t.matrix_world @ pb["hips"].head), "handR_z", round((t.matrix_world @ pb["hand.R"].head).z,2), "head_dir", tuple(round(x,2) for x in (pb["head"].tail-pb["head"].head).normalized()))