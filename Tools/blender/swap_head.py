"""Swap a detailed head (e.g. a Meshy bust) onto a body, seamed at the narrowest point of the neck (choker line).

  blender -b --factory-startup --python Tools/blender/swap_head.py -- <body.glb> <head.glb> <height_cm> <out.glb>
Body: cm, feet Z=0, facing -Y, crown at height_cm (fit_to_blockout.py output). Head: any scale; assumed to face the
same way as Meshy output (-Y after glTF import). Overlap of 2 cm hides under the choker.
"""
import json
import sys

import bmesh
import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
BODY, HEAD, H, OUT = argv[0], argv[1], float(argv[2]), argv[3]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.scale_length = 0.01


def load(path, name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    objs = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.parent = None
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    o.name = name
    return o


def verts(o):
    a = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def neck(V, z0, z1, xlim):
    """Narrowest horizontal slice in [z0, z1] (step and slice thickness relative to the mesh's height)."""
    st = max(np.ptp(V[:, 2]) / 300.0, 1e-4)
    best = None
    for z in np.arange(z0, z1, st):
        sl = V[(np.abs(V[:, 2] - z) < st) & (np.abs(V[:, 0] - np.median(V[:, 0])) < xlim)]
        if len(sl) < 10:
            continue
        w = np.ptp(sl[:, 0])
        if best is None or w < best[0]:
            best = (w, z, (sl[:, 0].max() + sl[:, 0].min()) / 2, (sl[:, 1].max() + sl[:, 1].min()) / 2)
    return best


body = load(BODY, "Body")
head = load(HEAD, "Head")
B, Hd = verts(body), verts(head)
# glTF round-trips through the 0.01 scene unit scale: re-normalise the body to H cm, feet on Z=0
B = (B - np.array([0, 0, B[:, 2].min()])) * (H / np.ptp(B[:, 2]))
body.data.vertices.foreach_set("co", B.ravel())
body.data.update()
arms = [z for z in np.arange(H * 0.6, H * 0.95, 0.5) if (np.abs(B[np.abs(B[:, 2] - z) < 0.5, 0]) > 45).any()]
nb = neck(B, max(arms) + 2, H - 16, 14)             # body: between the shoulder line and the jaw
hz0, hz1 = Hd[:, 2].min(), Hd[:, 2].max()
nh = neck(Hd, hz0 + 0.30 * (hz1 - hz0), hz0 + 0.70 * (hz1 - hz0), np.ptp(Hd[:, 0]) * 0.3)
s = (H - nb[1]) / (hz1 - nh[1])                      # match crown-to-neck length
T = np.array([nb[2], nb[3], nb[1]])
Hd2 = (Hd - np.array([nh[2], nh[3], nh[1]])) * s + T
head.data.vertices.foreach_set("co", Hd2.ravel())
head.data.update()


def delete(o, mask):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.nonzero(mask)[0]], context="VERTS")
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()


# remove the old head: everything above the seam inside a cylinder around the neck. A smaller radius keeps a hood
# or collar behind the neck (XOX_HEAD_CUT_RADIUS, default 22 cm = whole head width)
R = float(__import__("os").environ.get("XOX_HEAD_CUT_RADIUS", "22"))
rad = np.hypot(B[:, 0] - nb[2], B[:, 1] - nb[3])
delete(body, (B[:, 2] > nb[1] + 1.0) & (rad < R))
delete(head, Hd2[:, 2] < nb[1] - 1.0)
bpy.ops.object.select_all(action="DESELECT")
body.select_set(True)
head.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT, use_selection=True, export_format="GLB")
rep = {"body_neck_z_cm": round(float(nb[1]), 1), "body_neck_width_cm": round(float(nb[0]), 1),
       "head_scale": round(float(s), 4), "head_crown_z_cm": round(float(Hd2[:, 2].max()), 2),
       "head_triangles": sum(len(p.vertices) - 2 for p in head.data.polygons)}
print("[XOX] swap:", json.dumps(rep))
