"""Build a motion-source skeletal mesh: the clip's rest skeleton + a tiny rigid dummy mesh, so UE has a skeleton
to import skeleton-only clips onto (Mixamo "without skin", Meshy text-to-motion, ...) (task 5.2).

  blender -b --factory-startup --python Tools/blender/make_mixamo_source.py -- <any_mixamo_clip.fbx> <out.fbx>
"""
import sys

import bmesh
import bpy
from mathutils import Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = argv[0], argv[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=SRC, ignore_leaf_bones=False, automatic_bone_orientation=False, use_anim=False)
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
for o in list(bpy.data.objects):
    if o is not arm and o.type != "ARMATURE":
        bpy.data.objects.remove(o)
if arm.animation_data:
    arm.animation_data_clear()
# same unit convention as the Fighter Skeleton: author in cm, no object scale, armature named "Armature" (UE drops it)
bpy.context.view_layer.objects.active = arm
arm.select_set(True)
bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)   # Mixamo is Y-up inside the armature
bpy.context.scene.unit_settings.scale_length = 0.01
arm.scale = (100, 100, 100)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
arm.name = "Armature"

# dummy mesh: one 1 cm cube per deform bone, rigidly weighted (UE needs a skinned mesh to create the skeleton)
bm = bmesh.new()
me = bpy.data.meshes.new("SK_MixamoSource")
ob = bpy.data.objects.new("SK_MixamoSource", me)
bpy.context.scene.collection.objects.link(ob)
groups = {}
for b in arm.data.bones:
    before = len(bm.verts)
    bmesh.ops.create_cube(bm, size=1.0, matrix=arm.matrix_world @ Matrix.Translation(b.head_local))
    groups[b.name] = list(range(before, len(bm.verts)))
bm.to_mesh(me)
bm.free()
for name, idx in groups.items():
    ob.vertex_groups.new(name=name).add(idx, 1.0, "REPLACE")
ob.parent = arm
ob.modifiers.new("Armature", "ARMATURE").object = arm

bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
ob.select_set(True)
bpy.ops.export_scene.fbx(filepath=OUT, use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False,
                         primary_bone_axis="Y", secondary_bone_axis="X", bake_anim=False, use_armature_deform_only=False,
                         apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", axis_forward="-Z", axis_up="Y")
root = next(b for b in arm.data.bones if b.parent is None)
print(f"[XOX] motion source: bones={len(arm.data.bones)} root={root.name} root_cm={tuple(round(c, 1) for c in root.head_local)}")
