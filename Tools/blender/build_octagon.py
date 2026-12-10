"""Dev octagon for the RigGym (task 5.1): 30 ft (914 cm) across the flats, floor top at Z=0.

  blender -b --factory-startup --python Tools/blender/build_octagon.py -- <out_dir>
Writes <out_dir>/SM_Octagon_Floor.fbx and SM_Octagon_Fence.fbx (cm, Z up, flats facing ±X/±Y).
"""
import math
import os
import sys

import bmesh
import bpy

OUT = sys.argv[sys.argv.index("--") + 1]
os.makedirs(OUT, exist_ok=True)
ACROSS_FLATS = 914.4
FENCE_H = 175.0
R = (ACROSS_FLATS / 2) / math.cos(math.radians(22.5))   # circumradius
ROT = math.radians(22.5)                                  # flats face the axes

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.scale_length = 0.01
corners = [(R * math.cos(ROT + i * math.pi / 4), R * math.sin(ROT + i * math.pi / 4)) for i in range(8)]


def obj(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    return o


# floor: octagonal slab (canvas top at Z=0) + apron ring
bm = bmesh.new()
top = [bm.verts.new((x, y, 0)) for x, y in corners]
bot = [bm.verts.new((x, y, -15)) for x, y in corners]
bm.faces.new(top)
bm.faces.new(bot[::-1])
for i in range(8):
    j = (i + 1) % 8
    bm.faces.new((top[i], bot[i], bot[j], top[j]))
apron_o = [bm.verts.new((x * 1.18, y * 1.18, -15)) for x, y in corners]
for i in range(8):
    j = (i + 1) % 8
    bm.faces.new((bot[i], apron_o[i], apron_o[j], bot[j])[::-1])
floor = obj("SM_Octagon_Floor", bm)

# fence: posts, top rail, panels (panels get a see-through material in UE later)
bm = bmesh.new()
for x, y in corners:
    bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=7, radius2=7, depth=FENCE_H + 10,
                          matrix=__import__("mathutils").Matrix.Translation((x, y, (FENCE_H + 10) / 2)))
for i in range(8):
    (x0, y0), (x1, y1) = corners[i], corners[(i + 1) % 8]
    # panel (single quad, slightly inside the posts)
    v = [bm.verts.new((x0 * 0.995, y0 * 0.995, 5)), bm.verts.new((x1 * 0.995, y1 * 0.995, 5)),
         bm.verts.new((x1 * 0.995, y1 * 0.995, FENCE_H)), bm.verts.new((x0 * 0.995, y0 * 0.995, FENCE_H))]
    bm.faces.new(v)
    # top rail as a box between posts
    ln = math.hypot(x1 - x0, y1 - y0)
    ang = math.atan2(y1 - y0, x1 - x0)
    M = __import__("mathutils").Matrix
    mat = M.Translation(((x0 + x1) / 2, (y0 + y1) / 2, FENCE_H + 4)) @ M.Rotation(ang, 4, "Z") @ M.Diagonal((ln, 8, 8, 1))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
fence = obj("SM_Octagon_Fence", bm)

for o in (floor, fence):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"{o.name}.fbx"), use_selection=True, object_types={"MESH"},
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", axis_forward="-Z", axis_up="Y",
                             mesh_smooth_type="FACE")
print(f"[XOX] octagon: across_flats={ACROSS_FLATS} circumradius={R:.1f} fence_h={FENCE_H}")
