"""Kimodo root2d constraint that holds the hips still during the sentences marked hold_root in story.json.

  kimodo-venv\\Scripts\\python.exe hold_root.py STORY.json PREV_RUN OUT_constraints.json

The hips are pinned where PREV_RUN's motion was when the held sentence started (loop.py passes a prepass with the
same sentences and seed, so the walk before it keeps its own length). Frame 0 is pinned too. Coordinates: npz
smooth_root_pos (x, z): the same system as root2d (root2d_test 2026-10-10: within 0.06 m).
Generated with: kgen_cached.py ... --constraints OUT (kimodo 1.0.0 generate.py, root2d in kimodo\\constraints.py).
Writes nothing and exits 0 when no sentence is held.
"""
import json
import os
import sys

import numpy as np

FPS = 30


def starts(secs):
    out, t = [], 0.0
    for s in secs:
        out.append(t)
        t += s
    return out, t


def main(story_path, prev_run, out_path):
    story = json.load(open(story_path, encoding="utf-8"))
    sents = [(b["id"], k, s) for sc in story["scenes"] for b in sc["beats"] for k, s in enumerate(b["sentences"])]
    if not any(s.get("hold_root") for _, _, s in sents):
        return 0
    new_t, total = starts([float(s["sec"]) for _, _, s in sents])
    if total > 60.0:  # script2video splits longer plans into several clips; frames would not line up
        print("hold_root: plan longer than one clip, no constraint", flush=True)
        return 0
    plan = json.load(open(os.path.join(prev_run, "beats.json"), encoding="utf-8"))
    ranges = json.load(open(os.path.join(prev_run, "beat_ranges.json"), encoding="utf-8"))
    prev_t, _ = starts([float(s["sec"]) for c in plan["clips"][:1] for s in c["sentences"]])
    root = np.load(os.path.join(prev_run, "clip01.npz"))["smooth_root_pos"]
    xz = lambda f: [round(float(root[f, 0]), 4), round(float(root[f, 2]), 4)]  # noqa: E731
    frames, points = [0], [xz(0)]
    for i, (bid, k, s) in enumerate(sents):
        if not s.get("hold_root"):
            continue
        a = ranges.get(bid, [None])[0]
        t_prev = prev_t[a + k] if a is not None and a + k < len(prev_t) else new_t[i]
        p = xz(min(int(round(t_prev * FPS)), len(root) - 1))
        f0 = int(round(new_t[i] * FPS))
        f1 = min(int(round((new_t[i] + float(s["sec"])) * FPS)), int(round(total * FPS)) - 1)
        for f in range(max(f0, 1), f1 + 1):
            if f not in frames:
                frames.append(f)
                points.append(p)
        print(f"hold_root: {bid} '{s['text']}' frames {f0}-{f1} at {p}", flush=True)
    json.dump([{"type": "root2d", "frame_indices": frames, "smooth_root_2d": points}],
              open(out_path, "w", encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
