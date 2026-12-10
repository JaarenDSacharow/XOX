"""Make a UE preview copy of a likeness model: normalise (cm, feet Z=0, facing -Y), decimate, export FBX with textures.

  blender -b --factory-startup --python Tools/blender/prep_ue_preview.py -- <in.glb> <height_cm> <target_tris> <out.fbx>
"""
import os
import sys

import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, H, TRIS, OUT = argv[0], float(argv[1]), int(argv[2]), argv[3]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
objs = [o for o in bpy.data.objects if o.type == "MESH"]
bpy.ops.object.select_all(action="DESELECT")
for o in objs:
    o.select_set(True)
    o.parent = None
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
# common normalisation across all parts (body + head stay registered)
allv = np.concatenate([np.array([v.co[:] for v in o.data.vertices]) for o in objs])
k = H / np.ptp(allv[:, 2])
z0 = allv[:, 2].min()
cx, cy = (allv[:, 0].max() + allv[:, 0].min()) / 2, (allv[:, 1].max() + allv[:, 1].min()) / 2
total = 0
for o in objs:
    a = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get("co", a)
    a = a.reshape(-1, 3)
    a = np.column_stack([(a[:, 0] - cx) * k, (a[:, 1] - cy) * k, (a[:, 2] - z0) * k])
    o.data.vertices.foreach_set("co", a.ravel())
    o.data.update()
    total += sum(len(p.vertices) - 2 for p in o.data.polygons)
ratio = min(1.0, TRIS / total)
for o in objs:
    bpy.context.view_layer.objects.active = o
    d = o.modifiers.new("dec", "DECIMATE")
    d.ratio = ratio
    bpy.ops.object.modifier_apply(modifier="dec")
# units: 1 BU = 1 cm for the UE FBX profile
bpy.context.scene.unit_settings.scale_length = 0.01
bpy.ops.object.select_all(action="DESELECT")
for o in objs:
    o.select_set(True)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.ops.export_scene.fbx(filepath=OUT, use_selection=True, object_types={"MESH"}, apply_unit_scale=True,
                         apply_scale_options="FBX_SCALE_NONE", axis_forward="-Z", axis_up="Y", mesh_smooth_type="FACE",
                         path_mode="COPY", embed_textures=True)
# UE's FBX importer doesn't extract embedded textures: save each material's base colour as a PNG + a slot map
texmap = {}
for o in objs:
    for mat in o.data.materials:
        if not mat or not mat.use_nodes:
            continue
        img = next((nd.image for nd in mat.node_tree.nodes if nd.type == "TEX_IMAGE" and nd.image), None)
        if img:
            fn = os.path.join(os.path.dirname(OUT), f"T_{os.path.splitext(os.path.basename(OUT))[0]}_{len(texmap)}.png")
            img.filepath_raw = fn
            img.file_format = "PNG"
            img.save()
            texmap[mat.name.replace(".", "_")] = fn
import json  # noqa: E402
json.dump(texmap, open(os.path.splitext(OUT)[0] + "_textures.json", "w"), indent=1)
after = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs)
print(f"[XOX] preview: parts={len(objs)} tris {total} -> {after} materials={[m.name for o in objs for m in o.data.materials]}")
