"""Normalise a skeleton-only motion FBX (e.g. Meshy text-to-motion) through Blender so UE reads it like our own
exports: armature rotation/scale baked into the data, cm units, armature node named "Armature" (dropped by UE).

  blender -b --factory-startup --python Tools/blender/reexport_motion.py -- <in.fbx> <out.fbx>
Prints a check: root/head/wrist world positions (cm) at 5 frames before and after (re-imported) - must match.
"""
import json
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = argv[0], argv[1]
PROBE = ("Head", "L_Wrist", "L_Ankle")


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path, automatic_bone_orientation=False, ignore_leaf_bones=False)
    return next(o for o in bpy.data.objects if o.type == "ARMATURE")


def sample(arm):
    act = arm.animation_data.action
    f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
    root = next(b.name for b in arm.data.bones if b.parent is None)
    out = {}
    for f in (f0, (f0 + f1) // 2, f1):
        bpy.context.scene.frame_set(f)
        out[f] = {b: [round(c * (100 if arm.scale[0] < 0.1 else 1), 1) for c in (arm.matrix_world @ arm.pose.bones[b].head)]
                  for b in (root,) + PROBE if b in arm.pose.bones}
    return out, (f0, f1)


arm = load(SRC)
before, rng = sample(arm)
bpy.context.scene.frame_start, bpy.context.scene.frame_end = rng
arm.name = "Armature"
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.export_scene.fbx(filepath=OUT, use_selection=True, object_types={"ARMATURE"}, add_leaf_bones=False,
                         primary_bone_axis="Y", secondary_bone_axis="X", use_armature_deform_only=False,
                         apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True,
                         axis_forward="-Z", axis_up="Y", bake_anim=True, bake_anim_use_all_bones=True,
                         bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
                         bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0)
arm2 = load(OUT)
after, _ = sample(arm2)
B, A = [before[k] for k in sorted(before)], [after[k] for k in sorted(after)]   # compare by order (frame numbering may shift)
err = max(abs(a - b) for fb, fa in zip(B, A) for bn in fb if bn in fa for a, b in zip(fb[bn], fa[bn]))
print("[XOX] reexport:", json.dumps({"frames": rng, "max_world_error_cm": round(err, 2),
                                     "after_scale": list(arm2.scale), "sample_after": after}))
