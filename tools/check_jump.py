import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_anim.bvh(filepath=r"D:\claude\anim\motions\run_jump_dance_seed0\run_jump_dance.bvh", rotate_mode="QUATERNION", update_scene_fps=False, update_scene_duration=False)
a=bpy.context.selected_objects[0]; sc=bpy.context.scene; mw=a.matrix_world
def z(n): return (mw @ a.pose.bones[n].head).z
rows=[]
for f in range(1,301):
    sc.frame_set(f); rows.append((f, z("Hips"), min(z("LeftToeBase"),z("RightToeBase"),z("LeftFoot"),z("RightFoot"))))
base=min(r[2] for r in rows)
for f,h,t in rows:
    if f%5==0 or (70<=f<=140 and f%2==0): print("SRC",f,round(h,1),round(t-base,1))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.open_mainfile(filepath=r"D:\claude\anim\retarget\torch_run_jump_dance.blend")
t=bpy.data.objects["Mini_rig"]; sc=bpy.context.scene
for f in range(70,141,5):
    sc.frame_set(f); pb=t.pose.bones
    print("TGT",f, round((t.matrix_world@pb["hips"].head).z,2), round(min((t.matrix_world@pb["foot.L"].head).z,(t.matrix_world@pb["foot.R"].head).z),2))