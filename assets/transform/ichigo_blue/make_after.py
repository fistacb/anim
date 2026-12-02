# make_after.py - the stand-in after form "ichigo_blue" (仮): ichigo's own points, cream dress -> light blue,
# skirt flared on the proxy (shape key "after"). Same points -> morph changes colour on the same points.
#   blender -b CLIP.blend --python make_after.py
import bpy, os, sys
import numpy as np
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__))
C0 = 0.28209479
SA = next(o for o in bpy.data.objects if "mouth_inputs" in o.keys())
PA = SA.modifiers["splat_bind"].node_group.nodes
PA = next(n for n in PA if n.bl_idname == "GeometryNodeObjectInfo").inputs["Object"].default_value

def get(attrs, name, w, kind="vector"):
    d = attrs[name].data; v = np.empty(len(d) * w, np.float32); d.foreach_get(kind, v); return v.reshape(-1, w)

pos = get(SA.data.attributes, "position", 3)
rad = get(SA.data.attributes, "radiance:base", 4)
rest = get(PA.data.attributes, "rest_co", 3)
kd = KDTree(len(rest))
for i, p in enumerate(rest): kd.insert(p, i)
kd.balance()
W = np.zeros((len(PA.data.vertices), len(PA.vertex_groups)), np.float32)
for v in PA.data.vertices:
    for g in v.groups: W[v.index, g.group] = g.weight
gi = {g.name: g.index for g in PA.vertex_groups}
DRESS = [gi[n] for n in ("skirt", "skirt.L", "skirt.R", "hips", "spine", "chest")]
SKIRT = [gi[n] for n in ("skirt", "skirt.L", "skirt.R")]
wsum = W.sum(1) + 1e-6
dress_v = W[:, DRESS].sum(1) / wsum; skirt_v = W[:, SKIRT].sum(1) / wsum
near = np.array([kd.find(p)[1] for p in pos])
rgb = np.clip(0.5 + C0 * rad[:, :3], 0, 1.5)
r, g_, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
cream = (dress_v[near] > 0.6) & ~((r - g_) > 0.30) & (g_ / np.maximum(r, 1e-3) > 0.86) \
    & (b / np.maximum(g_, 1e-3) < 0.97) & (pos[:, 2] > 0.12)
if "eye_part" in SA.data.attributes:
    cream &= get(SA.data.attributes, "eye_part", 1, "value")[:, 0] == 0
L = 0.3 * r + 0.59 * g_ + 0.11 * b
new = rgb.copy(); new[cream] = np.clip(L[cream, None] * np.array([0.66, 0.86, 1.10]), 0, 1.2)
radB = rad.copy(); radB[:, :3] = (new - 0.5) / C0

Z0, Z1 = 0.42, 0.20
t = np.clip((Z0 - rest[:, 2]) / (Z0 - Z1), 0, 1) ** 1.3 * skirt_v
d = rest[:, :2] - np.array([-0.004, 0.0]); d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
off = np.zeros_like(rest); off[:, :2] = d * (0.065 * t)[:, None]; off[:, 2] = 0.025 * t

# after_splat: a bare copy of the points (no parent, modifiers or materials), in SA's own space
data = SA.data.copy(); data.materials.clear()
for nm in [a.name for a in data.attributes if a.name not in ("position", "radiance:base", "scale", "rotation")
           and not a.name.startswith("radiance:")]:
    data.attributes.remove(data.attributes[nm])
data.attributes["radiance:base"].data.foreach_set("vector", np.ascontiguousarray(radB, np.float32).ravel())
S = bpy.data.objects.new("after_splat", data)
# after_proxy: the proxy's vertices (rest) with shape key "after"
me = bpy.data.meshes.new("after_proxy")
me.from_pydata(rest.tolist(), [], [])
P = bpy.data.objects.new("after_proxy", me)
P.shape_key_add(name="Basis")
kb = P.shape_key_add(name="after")
kb.data.foreach_set("co", np.ascontiguousarray(rest + off, np.float32).ravel())
for o in (S, P): o.name = o.name.split(".")[0]
bpy.data.libraries.write(os.path.join(HERE, "after.blend"), {S, P}, fake_user=False, compress=True)
print("AFTERINFO", {"points": len(pos), "recoloured": int(cream.sum()), "proxy_moved": int((t > 0.05).sum()),
                    "attrs": [a.name for a in data.attributes]})
