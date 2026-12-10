"""Author keyframed RigGym test clips on the Fighter Skeleton (task 5.2 placeholders).

Placeholders until mocap / marketplace clips are sourced; they exercise the pipeline (export, import,
root motion, sockets) with poses verified numerically.
  blender -b --factory-startup --python Tools/blender/author_test_clips.py -- <FighterSkeleton_Ref.blend> <out_dir>
Writes <out_dir>/A_Test_<Clip>.fbx, test_clips_checks.json, previews clip_<Clip>.png (key frame).
"""
import json
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(__file__))
from xox_pose import Rig, export_clip  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
REF, OUT = argv[0], argv[1]
os.makedirs(OUT, exist_ok=True)


def fresh():
    bpy.ops.wm.open_mainfile(filepath=REF)
    arm = bpy.data.objects["root"]
    bpy.context.scene.render.fps = 30
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    r = Rig(arm)
    arm.animation_data_create()
    return arm, r


def clip_guard(r):      # 2 s idle loop: breathing bounce
    keys = []
    for f, c in ((0, 5), (30, 7), (60, 5)):
        r.rest(); r.guard(crouch=c); r.key(f); keys.append(f)
    return keys, 30


def clip_punch(r, s):   # jab (s=+1, lead/left) or cross (s=-1, rear/right): guard -> extend -> guard
    r.rest(); r.guard(); r.key(0)
    r.rest(); r.guard(); r.punch(s); r.key(6)
    r.rest(); r.guard(); r.punch(s, 0.3); r.key(12)
    r.rest(); r.guard(); r.key(18)
    return [0, 6, 12, 18], 6


def clip_roundhouse(r):  # right roundhouse: chamber -> extend at head height -> recover
    L, U, F, FWD = r.LEFT, r.UP, r.F, r.FWD
    r.rest(); r.guard(); r.key(0)
    r.rest(); r.guard()
    r.rot("thigh_r", L, F * 85); r.rot("calf_r", L, -F * 110); r.key(8)            # chamber
    r.rest(); r.guard()
    for b in ("pelvis",):
        r.rot(b, U, r.YAW_TO(-1) * 45)                                                # hips turn over
    r.rot("thigh_r", FWD, -95)                                                         # abduct to the side
    r.rot("thigh_r", L, F * 20)
    r.rot("spine_02", FWD, 20)                                                         # lean away
    r.key(14)                                                                          # impact
    r.rest(); r.guard()
    r.rot("thigh_r", L, F * 85); r.rot("calf_r", L, -F * 110); r.key(20)
    r.rest(); r.guard(); r.key(28)
    return [0, 8, 14, 20, 28], 14


def clip_sidestep(r, s):  # lateral step towards side s with root motion (40 cm)
    L = r.LEFT
    t_lead, t_trail = r.side(s), r.side(-s)
    r.rest(); r.guard(); r.key(0)
    r.rest(); r.guard(); r.root(L * s * 20)
    r.rot(f"thigh_{t_lead}", r.FWD, s * 12); r.rot(f"calf_{t_lead}", L, -r.F * 25); r.key(6)   # lead foot lifts out
    r.rest(); r.guard(); r.root(L * s * 32)
    r.rot(f"thigh_{t_trail}", r.FWD, -s * 10); r.key(10)                                       # trail foot follows
    r.rest(); r.guard(); r.root(L * s * 40); r.key(14)
    return [0, 6, 10, 14], 14


def clip_clinch(r):      # step in and reach both hands to the opponent's neck (collar tie)
    L, F, FWD = r.LEFT, r.F, r.FWD
    r.rest(); r.guard(); r.key(0)
    r.rest(); r.guard(); r.root(FWD * 30)
    for s in (1, -1):
        t = r.side(s)
        r.rot(f"upperarm_{t}", L, F * 45)
        r.rot(f"lowerarm_{t}", L, -F * 85)
        r.rot(f"upperarm_{t}", r.UP, -r.SW(s) * 10)   # hands come together behind the neck
    r.key(12)
    r.key(20)
    return [0, 12, 20], 12


CLIPS = {
    "Guard": (clip_guard, lambda r: r.p("hand_l").z > r.p("neck_01").z - 25),
    "Jab": (lambda r: clip_punch(r, 1), lambda r: (r.p("hand_l") - r.p("upperarm_l")).dot(r.FWD) > 40),
    "Cross": (lambda r: clip_punch(r, -1), lambda r: (r.p("hand_r") - r.p("upperarm_r")).dot(r.FWD) > 40),
    "Roundhouse": (clip_roundhouse, lambda r: r.p("ball_r").z > 95 and abs((r.p("ball_r") - r.p("pelvis")).dot(r.LEFT)) > 35),
    "SidestepL": (lambda r: clip_sidestep(r, 1), lambda r: r.arm.location.dot(r.LEFT) > 35),
    "SidestepR": (lambda r: clip_sidestep(r, -1), lambda r: r.arm.location.dot(r.LEFT) < -35),
    "ClinchEntry": (clip_clinch, lambda r: all((r.p(f"hand_{t}") - r.p("pelvis")).dot(r.FWD) > 35 and r.p(f"hand_{t}").z > 125 for t in "lr")),
}

report = {}
for name, (fn, check) in CLIPS.items():
    arm, r = fresh()
    act = bpy.data.actions.new(f"A_Test_{name}")
    arm.animation_data.action = act
    keys, check_frame = fn(r)
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 0, keys[-1]
    sc.frame_set(check_frame)
    bpy.context.view_layer.update()
    ok = bool(check(r))
    report[name] = {"frames": keys[-1] + 1, "check_frame": check_frame, "check_s": round(check_frame / 30, 4),
                    "pass": ok, "root_end_cm": [round(c, 1) for c in arm.location]}
    # preview at the check frame
    bpy.ops.object.mode_set(mode="OBJECT")
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = 400, 500
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 240
    sc.collection.objects.link(cam)
    sc.camera = cam
    d = r.FWD * 500 + r.LEFT * 300
    cam.location = d + Vector((0, 0, 95))
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    arm.hide_render = True
    sc.render.filepath = os.path.join(OUT, f"clip_{name}.png")
    bpy.ops.render.render(write_still=True)
    sc.frame_set(0)
    export_clip(arm, os.path.join(OUT, f"A_Test_{name}.fbx"))
json.dump(report, open(os.path.join(OUT, "test_clips_checks.json"), "w"), indent=1)
print("[XOX] clips:", json.dumps({k: v["pass"] for k, v in report.items()}))
