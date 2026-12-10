"""Eye-zone mask for a likeness head texture, found on the 3D head (not by colour).

  blender -b --factory-startup --python Tools/blender/eye_zone_mask.py -- <model.glb> <height_cm> <out_mask.png> [radius_cm]
Normalises the model (cm, feet Z=0), takes the mesh whose material has the head texture (the part above the neck),
estimates the eye centres (eye line at 50% of the crown-to-chin height, +-3.3 cm, front-most surface), selects faces
within radius_cm (default 3.0) and rasterises their UV triangles into a mask the size of that texture.
"""
import json
import sys

import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, H, OUT = argv[0], float(argv[1]), argv[2]
RAD = float(argv[3]) if len(argv) > 3 else 3.0
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
objs = [o for o in bpy.data.objects if o.type == "MESH"]
for o in objs:
    o.parent = None
bpy.ops.object.select_all(action="DESELECT")
for o in objs:
    o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
allv = np.concatenate([np.array([v.co[:] for v in o.data.vertices]) for o in objs])
k = H / np.ptp(allv[:, 2])
z0 = allv[:, 2].min()
cx = (allv[:, 0].max() + allv[:, 0].min()) / 2
# head part = the mesh with the highest vertex
head = max(objs, key=lambda o: max(v.co.z for v in o.data.vertices))
V = (np.array([v.co[:] for v in head.data.vertices]) - np.array([cx, 0, z0])) * k
crown = V[:, 2].max()
neck = V[:, 2].min()
chin = neck + 0.08 * (crown - neck)                  # bust is trimmed at the neck seam just below the chin
eye_z = chin + 0.50 * (crown - chin)
centres = []
for sx in (-1, 1):
    band = V[(np.abs(V[:, 2] - eye_z) < 1.0) & (np.abs(V[:, 0] - sx * 3.3) < 1.0)]
    front = band[np.argmin(band[:, 1])]               # faces -Y: front-most = minimum Y
    centres.append(np.array([sx * 3.3, front[1] + 0.8, eye_z]))
img = next(nd.image for m in head.data.materials for nd in m.node_tree.nodes if nd.type == "TEX_IMAGE" and nd.image)
W, Hh = img.size
mask = np.zeros((Hh, W), np.uint8)
uv = head.data.uv_layers.active.data
n = 0
for p in head.data.polygons:
    c = np.mean([V[i] for i in p.vertices], axis=0)
    if min(np.linalg.norm(c - e) for e in centres) >= RAD:
        continue
    n += 1
    pts = np.array([(uv[li].uv[0] * W, (1 - uv[li].uv[1]) * Hh) for li in p.loop_indices])
    for t in range(1, len(pts) - 1):                 # fan-triangulate and rasterise
        tri = pts[[0, t, t + 1]]
        x0, y0 = np.floor(tri.min(0)).astype(int)
        x1, y1 = np.ceil(tri.max(0)).astype(int)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W - 1), min(y1, Hh - 1)
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        (ax, ay), (bx, by), (cx2, cy2) = tri
        d = (by - cy2) * (ax - cx2) + (cx2 - bx) * (ay - cy2)
        if abs(d) < 1e-9:
            continue
        l1 = ((by - cy2) * (xs - cx2) + (cx2 - bx) * (ys - cy2)) / d
        l2 = ((cy2 - ay) * (xs - cx2) + (ax - cx2) * (ys - cy2)) / d
        inside = (l1 >= -0.01) & (l2 >= -0.01) & (1 - l1 - l2 >= -0.01)
        mask[y0:y1 + 1, x0:x1 + 1][inside] = 255
out = bpy.data.images.new("eye_mask", W, Hh, alpha=False)
px = np.repeat(mask[::-1].astype(np.float32)[..., None] / 255.0, 4, axis=2)
px[..., 3] = 1.0
out.pixels.foreach_set(px.ravel())
out.filepath_raw = OUT
out.file_format = "PNG"
out.save()
print("[XOX] eye mask:", json.dumps({"faces": n, "eye_z_cm": round(float(eye_z), 1), "crown_cm": round(float(crown), 1),
                                    "centres": [[round(float(x), 1) for x in e] for e in centres], "texture": img.name,
                                    "mask_px": int((mask > 0).sum()), "size": [W, Hh]}))
