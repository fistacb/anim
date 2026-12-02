import bpy, sys
for seed in sys.argv[sys.argv.index("--")+1:]:  # seed number or a .bvh path
    bpy.ops.wm.read_factory_settings(use_empty=True)
    p = seed if seed.endswith(".bvh") else rf"D:\claude\anim\motions\run_jump_dance_seed{seed}\run_jump_dance.bvh"
    bpy.ops.import_anim.bvh(filepath=p, rotate_mode="QUATERNION", update_scene_fps=False, update_scene_duration=False)
    a=bpy.context.selected_objects[0]; sc=bpy.context.scene; mw=a.matrix_world
    def z(n): return (mw @ a.pose.bones[n].head).z
    feet=[]; hips=[]
    n=int(bpy.context.object.animation_data.action.frame_range[1]) if bpy.context.object and bpy.context.object.animation_data else 300
    for f in range(1,n+1):
        sc.frame_set(f); feet.append(min(z(n) for n in ("LeftToeBase","RightToeBase","LeftFoot","RightFoot"))); hips.append(z("Hips"))
    g=min(feet); air=[i+1 for i,v in enumerate(feet) if v-g>3.0]
    # longest airborne run
    best=(0,0); cur=None
    for f in air:
        cur = (cur[0], f) if cur and f==cur[1]+1 else (f,f)
        if cur[1]-cur[0] > best[1]-best[0]: best=cur
    seg=feet[best[0]-1:best[1]] if best[0] else [g]
    print("SEED", seed, "longest_air_frames", (best[1]-best[0]+1) if best[0] else 0, "range", best, "max_clear_cm", round(max(seg)-g,1), "hips_max_in_75_135", round(max(hips),1), "hips_min", round(min(hips),1))