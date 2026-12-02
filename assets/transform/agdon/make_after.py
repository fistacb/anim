# make_after.py - the test after form "agdon" (仮, for a different-model transform): the felt rabbit doll
# inputs/splat_test/agdon.spz (65,536 points) fitted into ichigo's proxy in a provisional "werewolf" shape
# (shape key "after": arms 25 % longer, legs 15 % longer, shoulders 2 cm wider each side).
#   blender -b CLIP.blend --python make_after.py [-- YAW_DEG]   (agdon: -90 = front)
import bpy, os, sys, math
import numpy as np
from mathutils import Quaternion, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
SPZ = os.path.normpath(os.path.join(HERE, "..", "..", "..", "inputs", "splat_test", "agdon.spz"))  # anim\runs\splat_test
YAW = float(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv else 0.0
SA = next(o for o in bpy.data.objects if "mouth_inputs" in o.keys())
PA = next(n for n in SA.modifiers["splat_bind"].node_group.nodes
          if n.bl_idname == "GeometryNodeObjectInfo").inputs["Object"].default_value
arm = SA.parent

def get(attrs, name, w, kind="vector"):
    d = attrs[name].data; v = np.empty(len(d) * w, np.float32); d.foreach_get(kind, v); return v.reshape(-1, w)

# ---------------------------------------------------------------- the after shape on the proxy
rest = get(PA.data.attributes, "rest_co", 3)
W = np.zeros((len(rest), len(PA.vertex_groups)), np.float32)
for v in PA.data.vertices:
    for g in v.groups: W[v.index, g.group] = g.weight
W /= W.sum(1, keepdims=True) + 1e-6
gi = {g.name: g.index for g in PA.vertex_groups}
inv = PA.matrix_world.inverted() @ arm.matrix_world
bone = {b.name: (np.array(inv @ b.head_local), np.array(inv @ b.tail_local)) for b in arm.data.bones}
off = np.zeros_like(rest)
for side, sx in (("L", 1.0), ("R", -1.0)):
    w_arm = sum(W[:, gi[f"{n}.{side}"]] for n in ("upper_arm", "forearm", "hand"))
    sh, hand = bone[f"upper_arm.{side}"][0], bone[f"hand.{side}"][1]
    d = (hand - sh) / np.linalg.norm(hand - sh)
    along = np.clip((rest - sh) @ d, 0, None)
    off += (0.25 * along)[:, None] * d[None, :] * w_arm[:, None]            # longer arms
    shoulder = w_arm + np.clip((rest[:, 2] - 0.56) / 0.08, 0, 1) * np.clip(sx * rest[:, 0] / 0.08, 0, 1) \
        * W[:, gi["chest"]]
    off[:, 0] += sx * 0.02 * np.clip(shoulder, 0, 1)                         # wider shoulders
z = rest[:, 2]
HIP = 0.30
off[:, 2] += np.where(z < HIP, 0.15 * np.clip(z, 0, None), 0.15 * HIP)       # longer legs (feet stay on the ground)
after = rest + off

# ---------------------------------------------------------------- the doll, fitted into the after shape
bpy.ops.wm.spz_import(filepath=SPZ)
ag = bpy.context.selected_objects[0]
A = ag.data.attributes
pos = get(A, "position", 3)
rot = get(A, "rotation", 4, "value")
scl = get(A, "scale", 3)
R = Matrix.Rotation(math.radians(YAW), 4, "Z") @ Matrix.Rotation(math.pi, 4, "X")   # it comes in upside down
Rq = R.to_quaternion()
Rn = np.array(R.to_3x3(), np.float32)
pos = pos @ Rn.T
rot = np.array([(Rq @ Quaternion(q)).normalized()[:] for q in rot], np.float32)
lo_a, hi_a = after.min(0), after.max(0)
lo_p, hi_p = np.percentile(pos, 0.5, 0), np.percentile(pos, 99.5, 0)      # ignore stray floaters
k = (hi_a[2] - lo_a[2]) / (hi_p[2] - lo_p[2])
c_a = np.array([np.median(after[:, 0]), np.median(after[:, 1])])
c_p = np.array([np.median(pos[:, 0]), np.median(pos[:, 1])])
pos = (pos - np.array([c_p[0], c_p[1], lo_p[2]])) * k + np.array([c_a[0], c_a[1], lo_a[2]])
scl = scl * k
A["position"].data.foreach_set("vector", np.ascontiguousarray(pos, np.float32).ravel())
A["rotation"].data.foreach_set("value", np.ascontiguousarray(rot, np.float32).ravel())
A["scale"].data.foreach_set("vector", np.ascontiguousarray(scl, np.float32).ravel())
ag.matrix_world = Matrix.Identity(4)
ag.data.materials.clear()
ag.name = "after_splat"

me = bpy.data.meshes.new("after_proxy")
me.from_pydata(rest.tolist(), [], [])
P = bpy.data.objects.new("after_proxy", me)
P.shape_key_add(name="Basis")
P.shape_key_add(name="after").data.foreach_set("co", np.ascontiguousarray(after, np.float32).ravel())
for o in (ag, P): o.name = o.name.split(".")[0]
bpy.data.libraries.write(os.path.join(HERE, "after.blend"), {ag, P}, fake_user=False, compress=True)
print("AFTERINFO", {"points": len(pos), "scale_k": round(float(k), 3), "yaw": YAW,
                    "after_bbox": [lo_a.round(3).tolist(), hi_a.round(3).tolist()],
                    "doll_bbox": [pos.min(0).round(3).tolist(), pos.max(0).round(3).tolist()],
                    "max_off": round(float(np.linalg.norm(off, axis=1).max()), 3)})
