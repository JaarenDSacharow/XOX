"""Evaluate an external model (e.g. Meshy GLB) against the reference: scale to height, renders, stats.

  blender -b --factory-startup --python Tools/blender/evaluate_model.py -- <model.glb|fbx> <height_cm> <out_dir> <name>
Writes <out_dir>/<name>_{front,side,34,face}.png (textured workbench), <name>_blockout_report.json (stats in the
format Tools/blockout_silhouette_check.py reads) and <name>.blend (normalised: cm, feet on Z=0, facing -Y).
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, HEIGHT, OUT, NAME = argv[0], float(argv[1]), argv[2], argv[3]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.scale_length = 0.01
if SRC.lower().endswith((".glb", ".gltf")):
    bpy.ops.import_scene.gltf(filepath=SRC)
else:
    bpy.ops.import_scene.fbx(filepath=SRC)
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
m = bpy.context.view_layer.objects.active
m.parent = None
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
co = np.array([v.co[:] for v in m.data.vertices])
native_h = co[:, 2].max() - co[:, 2].min()
k = HEIGHT / native_h
for v in m.data.vertices:
    v.co = Vector(((v.co.x) * k, (v.co.y) * k, (v.co.z - co[:, 2].min()) * k))
co = np.array([v.co[:] for v in m.data.vertices])
cx, cy = (co[:, 0].max() + co[:, 0].min()) / 2, (co[:, 1].max() + co[:, 1].min()) / 2
for v in m.data.vertices:
    v.co.x -= cx
    v.co.y -= cy
co = np.array([v.co[:] for v in m.data.vertices])
m.data.calc_loop_triangles()
# facing: the face/chest side is the one with more forward-protruding geometry at chest height (z 60-80%)
# facing: toes stick out forward of the shins (chest/back is ambiguous: breasts vs shoulder blades)
shin_y = co[(co[:, 2] > HEIGHT * 0.15) & (co[:, 2] < HEIGHT * 0.2), 1].mean()
foot = co[co[:, 2] < HEIGHT * 0.025, 1]
facing = "-Y" if (shin_y - foot.min()) > (foot.max() - shin_y) else "+Y"
if facing == "+Y":  # rotate to the project's Blender convention (faces -Y)
    for v in m.data.vertices:
        v.co.x, v.co.y = -v.co.x, -v.co.y
    co = np.array([v.co[:] for v in m.data.vertices])
rep = {
    "source": os.path.basename(SRC), "native_height_units": round(float(native_h), 4), "scale_applied": round(k, 4),
    "blockout_height_cm": round(float(co[:, 2].max() - co[:, 2].min()), 2), "arm_span_cm": round(float(co[:, 0].max() - co[:, 0].min()), 1),
    "depth_cm": round(float(co[:, 1].max() - co[:, 1].min()), 1),
    "triangles": len(m.data.loop_triangles), "vertices": len(m.data.vertices),
    "materials": [mt.name for mt in m.data.materials], "uv_layers": len(m.data.uv_layers), "original_facing": facing,
    "non_manifold_edges": None,
}
import bmesh  # noqa: E402
bm = bmesh.new()
bm.from_mesh(m.data)
rep["non_manifold_edges"] = sum(1 for e in bm.edges if not e.is_manifold)
rep["loose_parts"] = None
bm.free()

# renders: same camera conventions as build_blockout.py (so the silhouette check lines up)
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "TEXTURE"
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
cam.data.type = "ORTHO"
sc.collection.objects.link(cam)
sc.camera = cam
H = HEIGHT
views = [("front", (0, -400, H / 2), (math.radians(90), 0, 0), max(H, rep["arm_span_cm"]) * 1.1, (1200, 1200)),
         ("side", (400, 0, H / 2), (math.radians(90), 0, math.radians(90)), H * 1.15, (900, 1200)),
         ("34", (280, -280, H / 2), (math.radians(90), 0, math.radians(45)), H * 1.15, (900, 1200)),
         ("face", (0, -400, H - 13), (math.radians(90), 0, 0), 32, (1000, 1000))]
for label, loc, rot, ortho, res in views:
    cam.location, cam.rotation_euler = loc, rot
    cam.data.ortho_scale = ortho
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = os.path.join(OUT, f"{NAME}_{label}.png")
    bpy.ops.render.render(write_still=True)
os.makedirs(os.path.join(OUT, "work"), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "work", f"{NAME}.blend"))  # intermediate: not committed
json.dump(rep, open(os.path.join(OUT, f"{NAME}_blockout_report.json"), "w"), indent=1)
print("[XOX] eval:", json.dumps(rep))
