"""Stage rules (舞台): the place of each scene, the things standing in it, and what they do when used.

Called by camera_rules.apply() after the motion is sampled and before the camera is placed (the camera then
keeps out of the rocks and walls):
    stage_rules.apply(spec, s, path, floor, H)
spec["stage"] (written by script2video.write_shots; seconds are of the video):
    {"sets": [{"start": 0.0, "set": "cave"}, {"start": 42.0, "set": "field"}],          one per scene, in order
     "props": [{"kind": "chest", "start": 12.0, "where": "front", "from": 0.0, "to": 42.0, "use": 15.0, "sec": 1.2}]}
A prop stands where the character is at "start", on the side "where"; it shows from "from" to "to" (its scene)
and changes at "use" over "sec" seconds.

One set = one word in stage_vocab.py + one function here: rule(b) with a Builder that knows the scene's stretch
of the path and scatters things beside it. The set of a scene shows only during that scene; the stage that came
with the character file is hidden while another set shows.
One prop = one word + one function: rule(name, root, H) builds it around the origin with its front toward -Y
(apply() turns that side to the character) and returns its objects and use(f0, f1), which keys its change (or None).
Everything is low-poly and built from boxes, cones and bumpy balls; sizes are shares of the body height H.
Everything added is named "Rule_Stage...", so scenery_rules.reset() takes it out again.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scenery_rules  # noqa: E402
import stage_vocab  # noqa: E402

PREFIX = scenery_rules.PREFIX + "Stage_"
CLEAR = 1.3  # body heights kept free on both sides of the path
REACH = 14.0  # body heights the set reaches out from the path
SCATTER_MAX = 2500  # tries per scatter call (each is one small shape)
COLORS = {
    "earth": (0.2, 0.15, 0.1), "rock": (0.3, 0.28, 0.25), "grass": (0.1, 0.27, 0.06), "moss": (0.08, 0.16, 0.06),
    "leaf": (0.06, 0.2, 0.06), "trunk": (0.2, 0.12, 0.06), "slab": (0.3, 0.3, 0.32), "wall": (0.34, 0.33, 0.32),
    "plain": (0.4, 0.4, 0.4), "wood": (0.33, 0.19, 0.08), "iron": (0.12, 0.12, 0.13), "gold": (0.85, 0.6, 0.15),
    "crystal": (0.25, 0.65, 0.9), "flame": (1.0, 0.5, 0.1),
}


def _mat(name, emit=0.0):
    m = bpy.data.materials.get(PREFIX + name)
    if m is None:
        m = bpy.data.materials.new(PREFIX + name)
        m.use_nodes = True
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = (*COLORS[name], 1.0)
        bsdf.inputs["Roughness"].default_value = 0.4 if name in ("gold", "crystal") else 0.9
        bsdf.inputs["Metallic"].default_value = 1.0 if name in ("gold", "iron") else 0.0
        bsdf.inputs["Emission Color"].default_value = (*COLORS[name], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit
    return m


def _emission(mat):
    return next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Emission Strength"]


class Builder:
    """Collects shapes into one mesh, each shape with its material. Positions are world positions on the floor
    (z up from it)."""

    def __init__(self, name, floor_z, H, pts=None, seed=0):
        self.name, self.z, self.H, self.pts, self.rnd = name, floor_z, H, pts or [], random.Random(seed)
        self.bm, self.mats = bmesh.new(), []

    def _add(self, mat, make, matrix):
        if mat not in self.mats:
            self.mats.append(mat)
        geom = make(self.bm)
        bmesh.ops.transform(self.bm, matrix=matrix, verts=geom["verts"])
        for f in {f for v in geom["verts"] for f in v.link_faces}:
            f.material_index = self.mats.index(mat)

    def box(self, mat, p, size, yaw=0.0):
        """A box standing on p: size = (x, y, z)."""
        m = Matrix.Translation(Vector((p.x, p.y, self.z + p.z + size[2] / 2))) @ Matrix.Rotation(yaw, 4, "Z") @ \
            Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        self._add(mat, lambda bm: bmesh.ops.create_cube(bm, size=1.0), m)

    def cone(self, mat, p, r, h, r_top=0.0, sides=7):
        m = Matrix.Translation(Vector((p.x, p.y, self.z + p.z + h / 2)))
        self._add(mat, lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=r, radius2=r_top, depth=h), m)

    def rock(self, mat, p, r):
        """A bumpy ball, a fifth of it under the floor."""
        rnd = self.rnd

        def make(bm):
            g = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
            for v in g["verts"]:
                v.co *= rnd.uniform(0.75, 1.2)
            return g
        m = Matrix.Translation(Vector((p.x, p.y, self.z + p.z + 0.45 * r))) @ Matrix.Rotation(rnd.uniform(0, 6.28), 4, "Z") @ \
            Matrix.Diagonal((r * rnd.uniform(0.8, 1.3), r * rnd.uniform(0.8, 1.3), r * rnd.uniform(0.6, 0.9), 1.0))
        self._add(mat, make, m)

    def tree(self, p, h):
        self.cone("trunk", p, 0.07 * h, 0.35 * h, 0.05 * h, sides=6)
        self.cone("leaf", p + Vector((0, 0, 0.25 * h)), 0.3 * h, 0.5 * h)
        self.cone("leaf", p + Vector((0, 0, 0.55 * h)), 0.2 * h, 0.45 * h)

    def ground(self, mat, margin=None):
        lo, hi = self.bounds(margin if margin is not None else REACH + 4)
        mid = (lo + hi) / 2
        m = Matrix.Translation(Vector((mid.x, mid.y, self.z))) @ Matrix.Diagonal((hi.x - lo.x, hi.y - lo.y, 1.0, 1.0))
        self._add(mat, lambda bm: bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5), m)

    def bounds(self, margin):
        """(lo, hi) of the path's stretch, wider by margin body heights."""
        m = margin * self.H
        return (Vector((min(p.x for p in self.pts) - m, min(p.y for p in self.pts) - m)),
                Vector((max(p.x for p in self.pts) + m, max(p.y for p in self.pts) + m)))

    def scatter(self, per_h2, near, far):
        """Random spots beside the path: about per_h2 of them per square body height, between near and far body
        heights from the path. Yields (position on the floor, distance from the path in body heights)."""
        H, rnd = self.H, self.rnd
        step = max(1, len(self.pts) // 300)
        pts = self.pts[::step] + [self.pts[-1]]
        length = sum(math.hypot(b.x - a.x, b.y - a.y) for a, b in zip(pts, pts[1:])) / H
        # the strip beside the path, not its bounding box: a long walk on a diagonal has a huge, mostly empty box
        n = min(SCATTER_MAX, int(per_h2 * (2 * far * length + math.pi * far * far)))
        for _ in range(n):
            q, a, r = rnd.choice(pts), rnd.uniform(0, math.tau), far * H * math.sqrt(rnd.random())
            p = Vector((q.x + r * math.cos(a), q.y + r * math.sin(a), 0.0))
            d = min(math.hypot(p.x - q.x, p.y - q.y) for q in pts) / H
            if near <= d <= far:
                yield p, d

    def finish(self):
        """The mesh as one object ([] when nothing was added)."""
        if not self.mats:
            self.bm.free()
            return []
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for mat in self.mats:
            mesh.materials.append(_mat(mat))
        ob = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        return [ob]


# ---------------------------------------------------------------- sets

def set_keep(b):
    """キャラのファイルの舞台のまま（既定）。"""


def set_cave(b):
    """洞窟：土の床。道の両脇に岩、ところどころ石筍、離れると大きな岩が壁になる。"""
    H = b.H
    b.ground("earth")
    for p, d in b.scatter(0.13, CLEAR, 6.0):
        if b.rnd.random() < 0.25:
            b.cone("rock", p, 0.15 * H * b.rnd.uniform(0.7, 1.4), H * b.rnd.uniform(0.5, 1.6), sides=6)
        else:
            b.rock("rock", p, H * b.rnd.uniform(0.2, 0.55))
    for p, d in b.scatter(0.035, 6.0, REACH):
        b.rock("rock", p, H * b.rnd.uniform(1.6, 3.2))


def set_field(b):
    """草原：緑の地面。草の株と小さな岩がまばらに、遠くに木。"""
    H = b.H
    b.ground("grass")
    for p, d in b.scatter(0.12, 0.5, 9.0):
        b.cone("moss", p, 0.07 * H, 0.14 * H * b.rnd.uniform(0.7, 1.6), sides=5)
    for p, d in b.scatter(0.03, CLEAR, 9.0):
        b.rock("rock", p, H * b.rnd.uniform(0.12, 0.35))
    for p, d in b.scatter(0.006, 5.0, REACH):
        b.tree(p, H * b.rnd.uniform(2.2, 3.5))


def set_forest(b):
    """森：道の両脇から木が並ぶ。下草と小さな岩。"""
    H = b.H
    b.ground("moss")
    for p, d in b.scatter(0.09, 3.6, REACH):  # trees stand back: a camera 2.7 body heights away must not end up inside one
        b.tree(p, H * b.rnd.uniform(2.4, 4.2))
    for p, d in b.scatter(0.1, 0.6, 7.0):
        b.cone("grass", p, 0.08 * H, 0.18 * H * b.rnd.uniform(0.7, 1.5), sides=5)
    for p, d in b.scatter(0.01, CLEAR, 7.0):
        b.rock("rock", p, H * b.rnd.uniform(0.15, 0.4))


def set_room(b):
    """石造りの部屋：石の床、歩く範囲を囲む四方の壁、隅に柱。"""
    H = b.H
    b.ground("slab", margin=7.5)
    lo, hi = b.bounds(7.0)  # room for a camera 3 body heights in front of the character at either end of its walk
    t, h = 0.3 * H, 3.2 * H
    for x0, y0, sx, sy in ((lo.x, (lo.y + hi.y) / 2, t, hi.y - lo.y), (hi.x, (lo.y + hi.y) / 2, t, hi.y - lo.y),
                           ((lo.x + hi.x) / 2, lo.y, hi.x - lo.x, t), ((lo.x + hi.x) / 2, hi.y, hi.x - lo.x, t)):
        b.box("wall", Vector((x0, y0, 0.0)), (sx, sy, h))
    for x in (lo.x + 0.5 * H, hi.x - 0.5 * H):
        for y in (lo.y + 0.5 * H, hi.y - 0.5 * H):
            b.cone("slab", Vector((x, y, 0.0)), 0.28 * H, h, 0.24 * H, sides=8)


def set_empty(b):
    """何もない場所：平らな灰色の床だけ。"""
    b.ground("plain")


SETS = {"keep": set_keep, "cave": set_cave, "field": set_field, "forest": set_forest, "room": set_room, "empty": set_empty}


# ---------------------------------------------------------------- props
# Built around the origin on the floor, its front toward -Y (apply() turns that side to the character).
# A rule returns (objects, use): use(f0, f1) keys the change between two frames, or None when it never changes.

def _part(name, mat, make, H, parent=None, loc=(0, 0, 0)):
    b = Builder(name, 0.0, H)
    make(b)
    ob = b.finish()[0]
    ob.location = loc
    ob.parent = parent
    return ob


def _turn(ob, axis, deg, f0, f1):
    i = "XYZ".index(axis)
    for frame, a in ((f0, 0.0), (f1, math.radians(deg))):
        ob.rotation_euler[i] = a
        ob.keyframe_insert("rotation_euler", index=i, frame=frame)


def _glow(name, color, energy, H, parent, loc, f0=None, f1=None):
    """A point lamp that is dark until the prop is used."""
    ld = bpy.data.lights.new(name, "POINT")
    ld.color, ld.energy, ld.shadow_soft_size = color, 0.0, 0.15 * H
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent, ob.location = parent, loc
    return ob, energy * H * H


def _ramp(owner, prop, v0, v1, f0, f1):
    for frame, v in ((f0, v0), (f1, v1)):
        setattr(owner, prop, v)
        owner.keyframe_insert(prop, frame=frame)


def prop_door(name, root, H):
    """扉：枠（柱2本と横木）と、左の柱を軸に開く板。使うと100度開く。"""
    w, h, t = 0.9 * H, 1.5 * H, 0.08 * H
    objs = [_part(name + "_frame", "trunk", lambda b: (
        b.box("trunk", Vector((-w / 2 - t / 2, 0, 0)), (t * 1.5, t * 1.5, h + t)),
        b.box("trunk", Vector((w / 2 + t / 2, 0, 0)), (t * 1.5, t * 1.5, h + t)),
        b.box("trunk", Vector((0, 0, h)), (w + 3 * t, t * 1.5, t * 1.5))), H, root)]
    leaf = _part(name + "_leaf", "wood", lambda b: (b.box("wood", Vector((w / 2, 0, 0)), (w, t, h)),
                                                    b.box("iron", Vector((0.82 * w, -t, 0.45 * h)), (t, t, t))), H, root,
                 (-w / 2, 0, 0))
    objs.append(leaf)
    return objs, lambda f0, f1: _turn(leaf, "Z", 100, f0, f1)


def prop_chest(name, root, H):
    """宝箱：箱と、奥を軸に開くふた。使うとふたが開き、中の金色の光がともる。"""
    w, d, h = 0.6 * H, 0.4 * H, 0.28 * H
    body = _part(name + "_body", "wood", lambda b: (b.box("wood", Vector((0, 0, 0)), (w, d, h)),
                                                    b.box("iron", Vector((0, -d / 2, 0.6 * h)), (0.1 * w, 0.03 * H, 0.3 * h))), H, root)
    lid = _part(name + "_lid", "wood", lambda b: (b.box("wood", Vector((0, -d / 2, 0)), (w * 1.04, d * 1.04, 0.12 * H)),), H, root,
                (0, d / 2, h))
    gold = _part(name + "_gold", "gold", lambda b: (b.box("gold", Vector((0, 0, 0)), (w * 0.9, d * 0.9, 0.02 * H)),), H, root,
                 (0, 0, h * 0.9))
    gold.data.materials[0] = gm = _mat("gold").copy()
    lamp, energy = _glow(name + "_light", (1.0, 0.8, 0.35), 70.0, H, root, (0, 0, h * 1.6))

    def use(f0, f1):
        _turn(lid, "X", -105, f0, f1)  # the front edge goes up (a positive turn pushed the lid down into the box)
        _ramp(lamp.data, "energy", 0.0, energy, f0, f1)
        _ramp(_emission(gm), "default_value", 0.0, 12.0, f0, f1)
    return [body, lid, gold, lamp], use


def prop_brazier(name, root, H):
    """かがり火：三角の台と火皿。使うと炎が立ち、暖色の光がともる。"""
    stand = _part(name + "_stand", "iron", lambda b: (b.cone("iron", Vector((0, 0, 0)), 0.16 * H, 0.75 * H, 0.05 * H, sides=3),
                                                      b.cone("iron", Vector((0, 0, 0.72 * H)), 0.1 * H, 0.14 * H, 0.22 * H, sides=8)), H, root)
    flame = _part(name + "_flame", "flame", lambda b: (b.cone("flame", Vector((0, 0, 0)), 0.14 * H, 0.42 * H, sides=6),), H, root,
                  (0, 0, 0.84 * H))
    flame.data.materials[0] = fm = _mat("flame").copy()
    _emission(fm).default_value = 25.0
    flame.scale = (0, 0, 0)
    lamp, energy = _glow(name + "_light", (1.0, 0.55, 0.22), 30.0, H, root, (0, 0, 1.15 * H))

    def use(f0, f1):
        _ramp(flame, "scale", (0, 0, 0), (1, 1, 1), f0, f1)
        _ramp(lamp.data, "energy", 0.0, energy, f0, f1)
    return [stand, flame, lamp], use


def prop_crystal(name, root, H):
    """水晶：六角の結晶が大小3本。使うと内側から光りだす。"""
    ob = _part(name + "_body", "crystal", lambda b: (b.cone("crystal", Vector((0, 0, 0)), 0.16 * H, 1.0 * H, 0.02 * H, sides=6),
                                                     b.cone("crystal", Vector((0.2 * H, 0.05 * H, 0)), 0.1 * H, 0.6 * H, 0.01 * H, sides=6),
                                                     b.cone("crystal", Vector((-0.17 * H, -0.06 * H, 0)), 0.09 * H, 0.45 * H, 0.01 * H, sides=6)), H, root)
    ob.data.materials[0] = cm = _mat("crystal").copy()
    lamp, energy = _glow(name + "_light", (0.4, 0.75, 1.0), 4.0, H, root, (0, -0.6 * H, 0.9 * H))

    def use(f0, f1):
        _ramp(_emission(cm), "default_value", 0.0, 0.5, f0, f1)  # 8.0, then 1.5 with a lamp of 12, burnt out to a white shape (機能紹介4)
        _ramp(lamp.data, "energy", 0.0, energy, f0, f1)
    return [ob, lamp], use


def prop_pillar(name, root, H):
    """石の柱：台座と柱頭つき。"""
    return [_part(name + "_body", "slab", lambda b: (b.box("slab", Vector((0, 0, 0)), (0.5 * H, 0.5 * H, 0.15 * H)),
                                                     b.cone("slab", Vector((0, 0, 0.15 * H)), 0.19 * H, 2.2 * H, 0.16 * H, sides=8),
                                                     b.box("slab", Vector((0, 0, 2.35 * H)), (0.5 * H, 0.5 * H, 0.15 * H))), H, root)], None


def prop_rock(name, root, H):
    """大きな岩：腰の高さほど。"""
    return [_part(name + "_body", "rock", lambda b: (b.rock("rock", Vector((0, 0, 0)), 0.5 * H),), H, root)], None


PROPS = {"door": prop_door, "chest": prop_chest, "brazier": prop_brazier, "crystal": prop_crystal, "pillar": prop_pillar,
         "rock": prop_rock}
WHERE_DEG = {"front": 0.0, "front_left": 45.0, "front_right": -45.0, "left": 90.0, "right": -90.0, "behind": 180.0}
DIST = {"door": 2.0}  # body heights from the character; the others stand at DIST_DEFAULT
DIST_DEFAULT = 1.4
REST_SPEED = 0.15  # body heights a second: slower than this is standing


# ---------------------------------------------------------------- entry point

def _show_between(ob, f0, f1, first, last):
    """Seen only from frame f0 to f1 (not keyed when that is the whole clip). The span is also written on the
    object ("rule_show"), so the camera's sight lines can leave it out at other times."""
    ob["rule_show"] = [int(f0), int(f1)]
    if f0 <= first and f1 >= last:
        return
    for frame, hide in ((max(first, f0) - 1, True), (f0, False), (f1 + 1, True)):
        if first - 1 <= frame <= last + 1:
            ob.hide_render = hide
            ob.keyframe_insert("hide_render", frame=frame)
    if f0 > first:
        ob.hide_render = True  # the value outside of playback


def _rest_frame(path, f, f_to, fps, H):
    """The frame from f on at which the character has come to rest (slower than REST_SPEED body heights a second
    for half a second); f itself when it never does before f_to. A prop is put where the character stands, and
    a "stands still" after a walk goes on walking for a second or two (機能紹介4 2026-10-11: the chest was put
    in front of where the stop began, and the character walked into it)."""
    win = max(2, int(0.5 * fps))
    for k in range(f, max(f, f_to - win)):
        if (path[k + win] - path[k]).length / H < REST_SPEED * win / fps:
            return k + win
    return f


def reset():
    """The file's own stage visible again (the things built here go with scenery_rules.reset())."""
    sc = bpy.context.scene
    for name in sc.get("rule_stage_hidden", []):
        ob = bpy.data.objects.get(name)
        if ob is not None:
            ob.animation_data_clear()
            ob.hide_render = False
            if "rule_hide" in ob:
                del ob["rule_hide"]
    if "rule_stage_hidden" in sc:
        del sc["rule_stage_hidden"]


def apply(spec, s, path, floor, H, own_stage):
    """s: the motion samples, path: the smoothed hips per frame, floor: (floor object or None, its height),
    own_stage: the objects of the file's own stage. Returns a log line ("" when the stage is left as it is)."""
    assert set(SETS) == set(stage_vocab.SETS) and set(PROPS) == set(stage_vocab.PROPS), "stage_vocab.py and the rules differ"
    assert set(WHERE_DEG) == set(stage_vocab.WHERE)
    st = spec.get("stage") or {}
    sets = [x for x in st.get("sets") or [] if x.get("set") in SETS]
    props = [x for x in st.get("props") or [] if x.get("kind") in PROPS]
    if not props and all(x["set"] == "keep" for x in sets):
        return ""
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base
    first, last, n = sc.frame_start, sc.frame_end, len(path)
    z = floor[1]

    def frame(sec):
        return min(n - 1, max(0, int(round(float(sec) * fps))))
    # the place of every scene, along that scene's stretch of the path
    starts = [frame(x["start"]) for x in sets] + [n]
    hidden_own = []
    for i, x in enumerate(sets):
        a, b_ = starts[i], starts[i + 1]
        if b_ <= a:
            continue
        if x["set"] != "keep":
            b = Builder(f"{PREFIX}{i:02d}_{x['set']}", z, H, [p for p in path[a:b_]], seed=i)
            SETS[x["set"]](b)
            for ob in b.finish():
                _show_between(ob, first + a, first + b_ - 1, first, last)
            hidden_own.append((a, b_))
    if hidden_own:  # the file's own stage is out of sight while another set shows
        sc["rule_stage_hidden"] = [o.name for o in own_stage]
        for ob in own_stage:
            keys = [(first - 1, False)] + [k for a, b_ in hidden_own for k in ((first + a, True), (first + b_, False))]
            for f, hide in keys:
                ob.hide_render = hide
                ob.keyframe_insert("hide_render", frame=f)
            ob.hide_render = hidden_own[0][0] == 0
            ob["rule_hide"] = [[first + a, first + b_] for a, b_ in hidden_own]  # for the camera's sight lines
    # the things standing in it
    done = []
    for i, x in enumerate(props):
        f_to = frame(x["to"]) - 1 if x.get("to") is not None else n - 1
        f = _rest_frame(path, frame(x["start"]), f_to, fps, H)
        fwd, c = s[f]["fwd"], path[f]
        yaw = math.atan2(fwd.y, fwd.x) + math.radians(WHERE_DEG.get(x.get("where"), 0.0))
        d = Vector((math.cos(yaw), math.sin(yaw), 0.0))
        root = bpy.data.objects.new(f"{PREFIX}prop{i:02d}_{x['kind']}", None)
        sc.collection.objects.link(root)
        root.location = Vector((c.x, c.y, z)) + d * DIST.get(x["kind"], DIST_DEFAULT) * H
        root.rotation_euler[2] = math.atan2(d.y, d.x) - math.pi / 2  # its front (-Y) toward the character
        objs, use = PROPS[x["kind"]](root.name, root, H)
        f0, f1 = first + frame(x.get("from", 0)), first + (frame(x["to"]) - 1 if x.get("to") is not None else n - 1)
        for ob in objs:
            _show_between(ob, f0, f1, first, last)
        if use is not None and x.get("use") is not None:
            u0 = first + frame(x["use"])
            use(u0, u0 + max(2, int(round(float(x.get("sec") or stage_vocab.USE_SEC[x["kind"]]) * fps))))
        done.append(f"{x['kind']}@{float(x['start']):.1f}s/{x.get('where', 'front')}" + (f" use@{float(x['use']):.1f}s" if x.get("use") is not None else ""))
    return "stage " + " -> ".join(f"{x['set']}@{float(x['start']):.1f}s" for x in sets) + (" | props " + ", ".join(done) if done else "")
