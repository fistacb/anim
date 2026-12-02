"""Apply a shot list to a retargeted clip and render it. Does not touch the motion.

  blender -b CLIP.blend --python apply_shots.py -- SHOTS.json --render OUT_PREFIX [--save OUT.blend] [--quality preview|final] [--own-camera]

Works on the .blend that retarget_kimodo.py saves, so camera and light can be changed and
re-rendered in seconds without generating the motion again (direction mode).
The rules themselves are in camera_rules.py and scenery_rules.py, the words in shot_vocab.py and scenery_vocab.py.
"""
import json
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import camera_rules  # noqa: E402
import cast_rules  # noqa: E402
import edit_rules  # noqa: E402
import render_quality  # noqa: E402
import scenery_rules  # noqa: E402
import stage_rules  # noqa: E402
import style_rules  # noqa: E402


def animated_armature():
    rig = bpy.data.objects.get("Mini_rig")  # the target rig of retarget_kimodo.py
    if rig is not None:
        return rig
    arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    if not arms:
        sys.exit("apply_shots: no armature in the scene")
    with_action = [o for o in arms if o.animation_data and o.animation_data.action]
    return (with_action or arms)[0]


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not argv:
        sys.exit(__doc__)
    spec = json.load(open(argv[0], encoding="utf-8"))
    render = argv[argv.index("--render") + 1] if "--render" in argv else None
    save = argv[argv.index("--save") + 1] if "--save" in argv else None
    quality = argv[argv.index("--quality") + 1] if "--quality" in argv else "preview"

    arm = animated_armature()
    print("apply_shots: armature", arm.name, "frames", bpy.context.scene.frame_start, bpy.context.scene.frame_end)
    # --own-camera: every shot is the default (follow / front / eye, light keep), which retarget_kimodo.py films
    # with the character file's own camera, not with the rules. Keep that camera, so a re-shoot at another
    # quality shows the same picture the judge saw.
    own = next((o for o in bpy.context.scene.objects if o.type == "CAMERA" and o.name != camera_rules.CAM_NAME), None)
    if "--own-camera" in argv and own is not None:
        bpy.context.scene.camera = own
        scenery_rules.reset()
        edit_rules.reset(arm)
        cast_rules.reset(arm)
        style_rules.reset(arm)
        stage_rules.reset()
        print("apply_shots: default shots, keeping camera", own.name)
    else:
        camera_rules.apply(arm, spec)
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=save)
    if render:
        render_quality.render(render, quality)  # same settings as the render in retarget_kimodo.py


main()
