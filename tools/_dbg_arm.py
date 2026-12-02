import bpy
from mathutils import Vector, Matrix
bpy.ops.wm.open_mainfile(filepath=r"D:\claude\anim\retarget\torch_run_leap_dance.blend")
t=bpy.data.objects["Mini_rig"]; sc=bpy.context.scene
crest=t.data.bones["chest"].matrix_local.to_3x3()
for f in (1,40,95,150,200,260):
    sc.frame_set(f); P=t.pose.bones
    cd=P["chest"].matrix.to_3x3()@crest.inverted(); r=cd@Vector((1,0,0))
    hb=t.data.bones["head"]; hc=(P["head"].matrix@Matrix.Translation((0,hb.length*0.5,0))).translation
    for s in "RL":
        h=P[f"hand.{s}"].head; sg=1 if s=="R" else -1
        print("F",f,s,"lat",round(sg*(h-P["chest"].head).dot(r),2),"headdist",round((h-hc).length,2),"headr",round(hb.length*0.5*1.15,2))