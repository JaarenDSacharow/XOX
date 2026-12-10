"""Grapple-station alignment solve (task 5.3): can an attacker's hands reach the defender's grab sockets across
the 160-205 cm range, with a motion-warp of the attacker's root + 2-bone arm IK?

  blender -b --factory-startup --python Tools/blender/grapple_solve.py -- <FighterSkeleton_Ref.blend> <out_dir>
For each pairing (attacker, defender) in {(160,205), (205,160), (160,160), (205,205)}:
  1. both fighters start from the clinch-entry pose, facing each other at the clip's spacing,
  2. warp: slide the attacker's root along its facing so each target sits at 80-90% of arm reach,
  3. IK: 2-bone IK (upperarm/lowerarm, pole behind the elbow) drives each hand's grip point onto the target
     (collar tie: both hands to grab_neck, offset ±4 cm laterally),
  4. measure |grip - target| per hand.
Writes grapple_report.json and grapple_<a>_<d>.png renders.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(__file__))
from xox_pose import Rig  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
REF, OUT = argv[0], argv[1]
os.makedirs(OUT, exist_ok=True)
REF_H = 180.17   # reference mesh height
PAIRS = [(160, 205), (205, 160), (160, 160), (205, 205)]
TOL_CM = 3.0


def load_pair():
    bpy.ops.wm.open_mainfile(filepath=REF)
    a_arm = bpy.data.objects["root"]
    a_mesh = next(o for o in bpy.data.objects if o.type == "MESH")
    # duplicate armature + mesh for the defender
    d_arm = a_arm.copy()
    d_arm.data = a_arm.data.copy()
    bpy.context.scene.collection.objects.link(d_arm)
    d_mesh = a_mesh.copy()
    d_mesh.data = a_mesh.data.copy()
    d_mesh.parent = d_arm
    for m in d_mesh.modifiers:
        if m.type == "ARMATURE":
            m.object = d_arm
    bpy.context.scene.collection.objects.link(d_mesh)
    return a_arm, d_arm


def grip(r, t):
    return (r.p(f"hand_{t}") + r.p(f"middle_01_{t}")) * 0.5


def two_bone_ik(r, t, target, pole_dir):
    """Analytic 2-bone IK in world space for upperarm_t/lowerarm_t so that the grip point hits target."""
    arm = r.arm
    up, lo = arm.pose.bones[f"upperarm_{t}"], arm.pose.bones[f"lowerarm_{t}"]
    for _ in range(6):  # iterate: grip point is offset from the wrist, so refine
        S = r.p(f"upperarm_{t}")
        E = r.p(f"lowerarm_{t}")
        G = grip(r, t)
        a = (E - S).length
        b = (G - E).length
        to_t = target - S
        dist = min(to_t.length, (a + b) * 0.999)
        # elbow angle from the law of cosines
        cos_s = max(-1, min(1, (a * a + dist * dist - b * b) / (2 * a * dist)))
        ang_s = math.acos(cos_s)
        axis_dir = to_t.normalized()
        bend_n = axis_dir.cross(pole_dir).normalized()
        if bend_n.length < 1e-6:
            bend_n = Vector((0, 0, 1))
        elbow_dir = Matrix.Rotation(-ang_s, 3, bend_n) @ axis_dir
        E_goal = S + elbow_dir * a
        # rotate upperarm so the elbow goes to E_goal
        cur = (E - S).normalized()
        q = cur.rotation_difference((E_goal - S).normalized())
        r.rot_q(f"upperarm_{t}", q)
        # rotate lowerarm so the grip goes to target
        E = r.p(f"lowerarm_{t}")
        G = grip(r, t)
        q2 = (G - E).normalized().rotation_difference((target - E).normalized())
        r.rot_q(f"lowerarm_{t}", q2)


def rot_q(self, bone, q):
    pb = self.arm.pose.bones[bone]
    h = self.arm.matrix_world.inverted() @ (self.arm.matrix_world @ pb.head)
    R = Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h)
    pb.matrix = R @ pb.matrix
    bpy.context.view_layer.update()


Rig.rot_q = rot_q
results = {}
for ah, dh in PAIRS:
    a_arm, d_arm = load_pair()
    for o, h in ((a_arm, ah), (d_arm, dh)):
        k = h / REF_H
        o.scale = (k, k, k)
    bpy.context.view_layer.update()
    ra, rd = Rig(a_arm), Rig(d_arm)
    # defender faces the attacker: rotate 180 deg about Z and place in front
    d_arm.rotation_euler = (0, 0, math.pi)
    d_arm.location = ra.FWD * 70
    bpy.context.view_layer.update()
    for r in (ra, rd):
        bpy.context.view_layer.objects.active = r.arm
        bpy.ops.object.mode_set(mode="POSE")
        for pb in r.arm.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
        bpy.context.view_layer.update()
        r.guard()
        bpy.ops.object.mode_set(mode="OBJECT")
    # defender's collar-tie target: back of the neck (grab_neck = neck_01 - 5 cm along the defender's facing)
    d_fwd = (rd.arm.matrix_world.to_3x3() @ rd.FWD).normalized()
    d_left = (rd.arm.matrix_world.to_3x3() @ rd.LEFT).normalized()
    neck = rd.p("neck_01") - d_fwd * (5 * dh / REF_H)
    targets = {"l": neck - d_left * 4, "r": neck + d_left * 4}  # attacker's left hand goes to defender's right side
    # warp: slide attacker so the mean target sits at ~85% of arm reach from the shoulders
    a_fwd = ra.FWD
    reach = ((ra.p("lowerarm_l") - ra.p("upperarm_l")).length + (grip(ra, "l") - ra.p("lowerarm_l")).length)
    sh = (ra.p("upperarm_l") + ra.p("upperarm_r")) * 0.5
    tgt_mid = (targets["l"] + targets["r"]) * 0.5
    want = 0.85 * reach
    horiz = (tgt_mid - sh).dot(a_fwd)
    vert = math.sqrt(max(0.0, (tgt_mid - sh).length ** 2 - horiz ** 2))
    new_h = math.sqrt(max(0.0, want ** 2 - vert ** 2))
    warp = horiz - new_h
    # bodies may not interpenetrate: keep chest-to-chest (spine_05) separation >= combined half chest depths
    min_sep = 0.11 * (ah + dh) / 2      # ~20 cm at 180 cm: two half chest-depths, i.e. chests touching
    chest_gap = (rd.p("spine_05") - ra.p("spine_05")).dot(a_fwd)
    max_warp = chest_gap - min_sep
    clamped = warp > max_warp
    warp = min(warp, max_warp)
    a_arm.location = a_arm.location + a_fwd * warp
    bpy.context.view_layer.update()
    # IK each arm; pole points back/down so elbows drop outside
    bpy.context.view_layer.objects.active = a_arm
    bpy.ops.object.mode_set(mode="POSE")
    for t, s in (("l", 1), ("r", -1)):
        pole = (-a_fwd * 0.4 + Vector((0, 0, -1)) * 0.8 + ra.LEFT * s * 0.6).normalized()
        two_bone_ik(ra, t, targets[t], pole)
    bpy.ops.object.mode_set(mode="OBJECT")
    err = {t: round((grip(ra, t) - targets[t]).length, 2) for t in "lr"}
    res = {"attacker_cm": ah, "defender_cm": dh, "warp_cm": round(warp, 1), "warp_clamped_by_body_contact": clamped,
           "arm_reach_cm": round(reach, 1), "collar_tie_hand_error_cm": err, "pass": max(err.values()) <= TOL_CM}
    if not res["pass"]:
        # fallback grip: grab_collar (top of the defender's chest: spine_05 + 8 up + 8 forward, scaled)
        k = dh / REF_H
        collar = rd.p("spine_05") + Vector((0, 0, 8 * k)) + d_fwd * (8 * k)
        fb = {"l": collar - d_left * 6, "r": collar + d_left * 6}
        bpy.ops.object.mode_set(mode="POSE")
        for t, sgn_ in (("l", 1), ("r", -1)):
            pole = (-a_fwd * 0.4 + Vector((0, 0, -1)) * 0.8 + ra.LEFT * sgn_ * 0.6).normalized()
            two_bone_ik(ra, t, fb[t], pole)
        bpy.ops.object.mode_set(mode="OBJECT")
        ferr = {t: round((grip(ra, t) - fb[t]).length, 2) for t in "lr"}
        res["fallback_grab_collar_error_cm"] = ferr
        res["fallback_pass"] = max(ferr.values()) <= TOL_CM
    results[f"{ah}_vs_{dh}"] = res
    # render
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = 600, 450
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 260
    sc.collection.objects.link(cam)
    sc.camera = cam
    mid = (a_arm.location + d_arm.location) * 0.5
    side = ra.LEFT * 500
    cam.location = mid + side + Vector((0, 0, 110))
    cam.rotation_euler = (-side).to_track_quat("-Z", "Y").to_euler()
    for o in (a_arm, d_arm):
        o.hide_render = True
    sc.render.filepath = os.path.join(OUT, f"grapple_{ah}_{dh}.png")
    bpy.ops.render.render(write_still=True)

json.dump(results, open(os.path.join(OUT, "grapple_report.json"), "w"), indent=1)
print("[XOX] grapple:", json.dumps(results))
