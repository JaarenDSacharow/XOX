"""Build the XOX Fighter Skeleton (task 3.1).

Fighter Skeleton = UE5 Mannequin hierarchy (exact bone names/parents) + FACIAL_jaw, FACIAL_eye_l, FACIAL_eye_r.
Source: Quinn (SKM_Quinn_Simple) exported from UE by Tools/ue/setup_project.py.

Run:
  blender -b --factory-startup --python Tools/blender/build_fighter_skeleton.py -- <in_fbx> <out_dir>
Writes:
  <out_dir>/FighterSkeleton_Ref.blend
  <out_dir>/SK_FighterRef_F.fbx      (armature + Quinn reference mesh, for UE import -> SKEL_Fighter)
  <out_dir>/fighter_skeleton_report.json
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
IN_FBX, OUT_DIR = argv[0], argv[1]
os.makedirs(OUT_DIR, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)

# --- import (legacy python importer keeps UE bone orientations intact) ---
# NOTE: ignore_leaf_bones must stay False: head, ball_l/r and *_03 fingers are real leaf bones.
bpy.ops.import_scene.fbx(filepath=IN_FBX, ignore_leaf_bones=False, automatic_bone_orientation=False,
                         use_anim=False)

arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
# The importer turns UE's `root` bone into the armature object. Keep the object named "root" so the
# exporter writes it back as the `root` bone. Remove the 0.01-scale empty wrapper and bake to metres.
wrapper = arm.parent
bpy.ops.object.select_all(action="DESELECT")
for o in [arm] + meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = arm
if wrapper is not None:
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.data.objects.remove(wrapper)
for mo in meshes:  # re-parent meshes to the armature (keep transform), then apply scale everywhere
    mo.parent = arm
    mo.matrix_parent_inverse = arm.matrix_world.inverted()
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
# UE expects centimetres with NO scale on the root bone. Author in cm: scene unit scale 0.01 and
# scale the (metre) data x100, then apply, so 1 Blender unit = 1 cm and every object scale is 1.
bpy.context.scene.unit_settings.system = "METRIC"
bpy.context.scene.unit_settings.scale_length = 0.01
for o in [arm] + meshes:
    if o.parent is None:
        o.scale = (100.0, 100.0, 100.0)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
for mo in meshes:  # clean parenting: identity parent-inverse and world matrix, so FBX bind poses agree
    mw = mo.matrix_world.copy()
    mo.matrix_parent_inverse.identity()
    mo.matrix_world = mw
arm.name = "root"
M = arm.matrix_world


def wpos(bname, tail=False):
    b = arm.data.bones[bname]
    return M @ (b.tail_local if tail else b.head_local)


def to_cm(v):
    # world units -> cm, using known Quinn scale: measure via scene unit & object scale
    return v * CM_PER_UNIT


# Unit detection: pelvis height of the mannequin is ~90-100 cm
CM_PER_UNIT = 1.0  # authored in centimetres (see above)
report = {"in_fbx": IN_FBX, "units_cm_per_world_unit": CM_PER_UNIT, "armature_scale": list(arm.scale)}

# --- character height from mesh bounds ---
zs = []
for mo in meshes:
    for v in mo.data.vertices:
        zs.append((mo.matrix_world @ v.co).z)
report["mesh_height_cm"] = round((max(zs) - min(zs)) * CM_PER_UNIT, 2)

# --- bind pose check: upper arm angle below horizontal (A-pose ~45 deg) ---
ua, la = wpos("upperarm_l"), wpos("lowerarm_l")
d = la - ua
angle = math.degrees(math.atan2(-d.z, math.hypot(d.x, d.y)))
report["upperarm_l_angle_below_horizontal_deg"] = round(angle, 1)

# --- facing direction: foot -> ball ---
# Facing axis: the dominant horizontal axis of foot->ball (feet splay a few degrees, so snap to the axis)
fb = wpos("ball_l") - wpos("foot_l")
fwd = Vector((0, math.copysign(1, fb.y), 0)) if abs(fb.y) >= abs(fb.x) else Vector((math.copysign(1, fb.x), 0, 0))
up = Vector((0, 0, 1))
left = (wpos("upperarm_l") - wpos("upperarm_r"))
left.z = 0
left.normalize()
report["forward_world"] = [round(c, 3) for c in fwd]

# --- head metrics from mesh: top of head ---
head = wpos("head")
head_top = max(zs)
head_h_cm = (head_top - head.z) * CM_PER_UNIT
report["head_bone_to_crown_cm"] = round(head_h_cm, 2)

# Facial bone placement as proportions of head-bone->crown distance (typical human head)
u = (head_top - head.z)          # world units
# Placeholder positions for the reference mesh. Each character's mesh repositions these via its own
# reference pose (bone translations), exactly like body proportions (design D2).
jaw_pos = head + up * (0.08 * u) + fwd * (0.15 * u)
eye_c = head + up * (0.36 * u) + fwd * (0.50 * u)
eye_l = eye_c + left * (0.18 * u)
eye_r = eye_c - left * (0.18 * u)
blen = 0.12 * u

bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="EDIT")
eb = arm.data.edit_bones
inv = M.inverted()
head_eb = eb["head"]
added = []
for name, p, tail_dir in [("FACIAL_jaw", jaw_pos, fwd * 0.9 - up * 0.45),
                          ("FACIAL_eye_l", eye_l, fwd),
                          ("FACIAL_eye_r", eye_r, fwd)]:
    if name in eb:
        continue
    nb = eb.new(name)
    nb.head = inv @ p
    nb.tail = inv @ (p + tail_dir.normalized() * blen)
    nb.roll = 0.0
    nb.parent = head_eb
    nb.use_connect = False
    nb.use_deform = True
    added.append(name)
bpy.ops.object.mode_set(mode="OBJECT")
report["added_bones"] = added

bones = arm.data.bones
report["bone_count"] = len(bones)
report["object_matrices_identity"] = {o.name: [round(x, 4) for row in o.matrix_world for x in row] == [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1] for o in [arm] + meshes}
report["bones"] = [{"name": b.name, "parent": b.parent.name if b.parent else None} for b in bones]
report["facial_world_cm"] = {n: [round(c * CM_PER_UNIT, 2) for c in wpos(n)] for n in ("FACIAL_jaw", "FACIAL_eye_l", "FACIAL_eye_r", "head")}

for mo in meshes:
    mo.name = "SK_FighterRef_F"

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT_DIR, "FighterSkeleton_Ref.blend"))

# --- export for UE ---
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
for mo in meshes:
    mo.select_set(True)
bpy.ops.export_scene.fbx(
    filepath=os.path.join(OUT_DIR, "SK_FighterRef_F.fbx"),
    use_selection=True,
    object_types={"ARMATURE", "MESH"},
    add_leaf_bones=False,
    primary_bone_axis="Y",
    secondary_bone_axis="X",
    bake_anim=False,
    mesh_smooth_type="FACE",
    use_armature_deform_only=False,
    apply_unit_scale=True,
    apply_scale_options="FBX_SCALE_NONE",
    axis_forward="-Z",
    axis_up="Y",
)

with open(os.path.join(OUT_DIR, "fighter_skeleton_report.json"), "w") as f:
    json.dump(report, f, indent=1)
print("[XOX] report:", json.dumps({k: v for k, v in report.items() if k != "bones"}, indent=1))
