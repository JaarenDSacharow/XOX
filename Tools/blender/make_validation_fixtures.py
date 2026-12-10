"""Build validator test fixtures from the Fighter Skeleton reference (task 4.1 verification).

  blender -b --factory-startup --python Tools/blender/make_validation_fixtures.py -- <ref.blend> <out_dir>
Writes <out_dir>/SK_C900_Body_TestGood.fbx (meets every standard) and
       <out_dir>/body_final_v3.fbx           (violates every geometry standard on purpose).
"""
import random
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
REF, OUT = argv[0], argv[1]

ARKIT = ["eyeBlinkLeft", "eyeLookDownLeft", "eyeLookInLeft", "eyeLookOutLeft", "eyeLookUpLeft", "eyeSquintLeft",
         "eyeWideLeft", "eyeBlinkRight", "eyeLookDownRight", "eyeLookInRight", "eyeLookOutRight", "eyeLookUpRight",
         "eyeSquintRight", "eyeWideRight", "jawForward", "jawLeft", "jawRight", "jawOpen", "mouthClose",
         "mouthFunnel", "mouthPucker", "mouthLeft", "mouthRight", "mouthSmileLeft", "mouthSmileRight",
         "mouthFrownLeft", "mouthFrownRight", "mouthDimpleLeft", "mouthDimpleRight", "mouthStretchLeft",
         "mouthStretchRight", "mouthRollLower", "mouthRollUpper", "mouthShrugLower", "mouthShrugUpper",
         "mouthPressLeft", "mouthPressRight", "mouthLowerDownLeft", "mouthLowerDownRight", "mouthUpperUpLeft",
         "mouthUpperUpRight", "browDownLeft", "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight",
         "cheekPuff", "cheekSquintLeft", "cheekSquintRight", "noseSneerLeft", "noseSneerRight", "tongueOut"]
assert len(ARKIT) == 52


def load():
    bpy.ops.wm.open_mainfile(filepath=REF)
    arm = bpy.data.objects["root"]
    mesh = next(o for o in bpy.data.objects if o.type == "MESH")
    return arm, mesh


def export(arm, mesh, path):
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE", "MESH"},
                             add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X",
                             bake_anim=False, mesh_smooth_type="FACE", use_armature_deform_only=False,
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                             axis_forward="-Z", axis_up="Y")


def activate(o):
    bpy.ops.object.mode_set(mode="OBJECT") if bpy.context.object and bpy.context.object.mode != "OBJECT" else None
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


# ---------------- GOOD ----------------
arm, mesh = load()
activate(mesh)
mesh.name = "SK_C900_Body_TestGood"
dec = mesh.modifiers.new("dec", "DECIMATE")
dec.ratio = 0.45
bpy.ops.object.modifier_apply(modifier=dec.name)
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.quads_convert_to_tris()
bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.01)
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=8)
bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
# ARKit shape keys: small, non-zero deltas on head vertices (UE drops zero-delta morphs)
mesh.shape_key_add(name="Basis")
head_z = max(v.co.z for v in mesh.data.vertices) - 22.0
head = [v.index for v in mesh.data.vertices if v.co.z > head_z]
rng = random.Random(7)
for name in ARKIT:
    k = mesh.shape_key_add(name=name, from_mix=False)
    for i in rng.sample(head, min(40, len(head))):
        k.data[i].co.z += 0.3
export(arm, mesh, f"{OUT}/SK_C900_Body_TestGood.fbx")

# ---------------- BAD ----------------
arm, mesh = load()
activate(mesh)
mesh.name = "body_final_v3"
# scale x1.1 (height ~198 cm vs 180 expected)
for v in mesh.data.vertices:
    v.co *= 1.1
# 7 material slots
for i in range(5):
    m = bpy.data.materials.new(f"Extra_{i}")
    mesh.data.materials.append(m)
for p in mesh.data.polygons:
    if p.index % 7 >= 2:
        p.material_index = 2 + (p.index % 5)
# overlapping UVs: crush every UV island onto the same small square
for l in mesh.data.uv_layers[0].data:
    l.uv = (l.uv[0] * 0.05, l.uv[1] * 0.05)
# > 8 influences on 200 vertices
bones = [b.name for b in arm.data.bones if b.use_deform][:12]
groups = [mesh.vertex_groups.get(b) or mesh.vertex_groups.new(name=b) for b in bones]
for vi in range(200):
    for g in groups:
        g.add([vi], 0.08, "REPLACE")
export(arm, mesh, f"{OUT}/body_final_v3.fbx")
print("[XOX] fixtures written")
