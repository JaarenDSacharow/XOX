"""World-space rotation retarget of a skeleton-only clip onto the Fighter Skeleton (Blender), for sources UE's IK
auto-characterisation doesn't handle (e.g. Meshy text-to-motion, SMPL-style names).

  blender -b --factory-startup --python Tools/blender/retarget_world.py -- <src.fbx> <FighterSkeleton_Ref.blend> <map> <out.fbx>
map: "meshy" (built in). Per frame, for every mapped bone (parent -> child order):
  target_world_rot = source_world_rot(frame) @ (source_rest_world_rot^-1 @ target_rest_world_rot)
so the source rest pose lands exactly on the target rest pose. Pelvis translation = delta from the source's first
frame x height ratio; horizontal travel goes to the root (the armature object = `root` bone) as root motion.
Writes <out.fbx> on the Fighter Skeleton and <out>_check.json (end-frame hand/neck positions) + preview PNGs.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(__file__))
from xox_pose import export_clip  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, REF, MAP, OUT = argv[0], argv[1], argv[2], argv[3]
MAPS = {
    "meshy": {
        "Pelvis": "pelvis", "Spine1": "spine_01", "Spine2": "spine_03", "Spine3": "spine_05", "Neck": "neck_01",
        "Head": "head",
        **{f"{p}_{a}": f"{b}_{s}" for p, s in (("L", "l"), ("R", "r")) for a, b in (
            ("Collar", "clavicle"), ("Shoulder", "upperarm"), ("Elbow", "lowerarm"), ("Wrist", "hand"),
            ("Hip", "thigh"), ("Knee", "calf"), ("Ankle", "foot"), ("Foot", "ball"))},
        **{f"{p}_{f}{i}": f"{f.lower()}_0{i}_{s}" for p, s in (("L", "l"), ("R", "r"))
           for f in ("Index", "Middle", "Ring", "Pinky", "Thumb") for i in (1, 2, 3)},
    }
}
M = MAPS[MAP]

bpy.ops.wm.open_mainfile(filepath=REF)
tgt = bpy.data.objects["root"]
tgt_mesh = next(o for o in bpy.data.objects if o.type == "MESH")
bpy.ops.import_scene.fbx(filepath=SRC, automatic_bone_orientation=False, ignore_leaf_bones=False)
src = next(o for o in bpy.data.objects if o.type == "ARMATURE" and o is not tgt)
act = src.animation_data.action
f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
sc = bpy.context.scene
sc.render.fps = 30

pairs = [(s, t) for s, t in M.items() if s in src.data.bones and t in tgt.data.bones]
order = [b.name for b in tgt.data.bones]                     # parent-before-child order
pairs.sort(key=lambda p: order.index(p[1]))


def rest_world_rot(obj, bone):
    return (obj.matrix_world @ obj.data.bones[bone].matrix_local).to_quaternion()


# Rest poses differ (Meshy: T-pose; Fighter: A-pose with bent elbows). Mapping rest-to-rest would stack every
# source arm motion on top of the A-pose (arms cross through the body / twist behind the back), so first swing each
# target bone so it points the way its source bone points at rest, then carry the source's world rotation delta.
CHILD = {"meshy": {
    "Pelvis": "Spine1", "Spine1": "Spine2", "Spine2": "Spine3", "Spine3": "Neck", "Neck": "Head",
    **{f"{p}_{a}": f"{p}_{b}" for p in "LR" for a, b in (("Collar", "Shoulder"), ("Shoulder", "Elbow"), ("Elbow", "Wrist"),
                                                         ("Wrist", "Middle1"), ("Hip", "Knee"), ("Knee", "Ankle"),
                                                         ("Ankle", "Foot"))},
    **{f"{p}_{f}{i}": f"{p}_{f}{i + 1}" for p in "LR" for f in ("Index", "Middle", "Ring", "Pinky", "Thumb") for i in (1, 2)},
}}[MAP]
TCHILD = {s: M[c] for s, c in CHILD.items() if c in M}       # same chain on the target


def head_w(obj, bone):
    return obj.matrix_world @ obj.data.bones[bone].head_local


offs, aligned = {}, []
for s, t in pairs:
    tgt_rest = rest_world_rot(tgt, t)
    c = CHILD.get(s)
    if c and c in src.data.bones and TCHILD.get(s) and TCHILD[s] in tgt.data.bones:
        sd = head_w(src, c) - head_w(src, s)
        td = head_w(tgt, TCHILD[s]) - head_w(tgt, t)
        if sd.length > 1e-4 and td.length > 1e-4:
            tgt_rest = td.rotation_difference(sd) @ tgt_rest       # target bone swung onto the source rest direction
            aligned.append(t)
    offs[t] = rest_world_rot(src, s).inverted() @ tgt_rest
sc.frame_set(f0)
src_pelvis0 = src.matrix_world @ src.pose.bones["Pelvis"].head
tgt_pelvis_rest = tgt.matrix_world @ tgt.data.bones["pelvis"].head_local
k = tgt_pelvis_rest.z / max(src_pelvis0.z, 1e-3)              # height ratio from standing pelvis heights

ankle_rest_z = min((tgt.matrix_world @ tgt.data.bones[b].head_local).z for b in ("foot_l", "foot_r"))


def P(b):
    return tgt.matrix_world @ tgt.pose.bones[b].head


bpy.context.view_layer.objects.active = tgt
bpy.ops.object.mode_set(mode="POSE")
for pb in tgt.pose.bones:
    pb.rotation_mode = "QUATERNION"
tgt.animation_data_create()
tgt.animation_data.action = bpy.data.actions.new("A_Retarget")
for f in range(f0, f1 + 1):
    sc.frame_set(f)
    for pb in tgt.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    tgt.location = (0, 0, 0)
    bpy.context.view_layer.update()
    sp = src.matrix_world @ src.pose.bones["Pelvis"].head
    d = (sp - src_pelvis0) * k
    root_xy = Vector((d.x, d.y, 0))
    for s, t in pairs:
        q = (src.matrix_world @ src.pose.bones[s].matrix).to_quaternion() @ offs[t]
        pb = tgt.pose.bones[t]
        loc = pb.matrix.to_translation()
        if t == "pelvis":
            loc = tgt.matrix_world.inverted() @ (tgt_pelvis_rest + Vector((0, 0, d.z)))
        pb.matrix = Matrix.LocRotScale(loc, q, Vector((1, 1, 1)))
        bpy.context.view_layer.update()
    # ground contact: bent-knee source stances + rest-height pelvis leave the feet floating; drop/raise the pelvis
    # so the lower ankle sits at the target's rest ankle height (no airborne frames in grapple clips)
    lift = min(P("foot_l").z, P("foot_r").z) - ankle_rest_z
    pp = tgt.pose.bones["pelvis"]
    pp.matrix = Matrix.Translation(Vector((0, 0, -lift))) @ pp.matrix
    bpy.context.view_layer.update()
    tgt.location = root_xy                                    # root motion
    bpy.context.view_layer.update()
    kf = f - f0
    for pb in tgt.pose.bones:
        pb.keyframe_insert("rotation_quaternion", frame=kf)
        pb.keyframe_insert("location", frame=kf)
    tgt.keyframe_insert("location", frame=kf)
bpy.ops.object.mode_set(mode="OBJECT")
sc.frame_start, sc.frame_end = 0, f1 - f0
bpy.data.objects.remove(src)

check = {}
for lab, fr in (("start", 0), ("mid", (f1 - f0) // 2), ("end", f1 - f0)):
    sc.frame_set(fr)
    check[lab] = {b: [round(c, 1) for c in P(b)] for b in ("pelvis", "head", "neck_01", "hand_l", "hand_r", "foot_l", "foot_r")}
    check[lab]["root"] = [round(c, 1) for c in tgt.location]
# previews on the reference mesh
for o in list(bpy.data.objects):          # preview: only the posed target mesh
    if o.type == "MESH" and o is not tgt_mesh:
        o.hide_render = True
sc.render.engine = "BLENDER_WORKBENCH"
sc.render.resolution_x, sc.render.resolution_y = 400, 500
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
cam.data.type = "ORTHO"
cam.data.ortho_scale = 260
sc.collection.objects.link(cam)
sc.camera = cam
tgt.hide_render = True
for i, fr in enumerate((0, (f1 - f0) // 3, 2 * (f1 - f0) // 3, f1 - f0)):
    sc.frame_set(fr)
    c = tgt.location + Vector((0, 0, 95))
    cam.location = c + Vector((400, -300, 0))
    cam.rotation_euler = Vector((-400, 300, 0)).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.splitext(OUT)[0] + f"_f{i}.png"
    bpy.ops.render.render(write_still=True)
sc.frame_set(0)
export_clip(tgt, OUT)
json.dump({"pairs": len(pairs), "rest_aligned_bones": len(aligned), "height_ratio": round(k, 3), "frames": f1 - f0 + 1, "check": check},
          open(os.path.splitext(OUT)[0] + "_check.json", "w"), indent=1)
print("[XOX] retarget:", json.dumps({"pairs": len(pairs), "k": round(k, 3), "end": check["end"]}))
