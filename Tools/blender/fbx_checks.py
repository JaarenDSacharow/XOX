"""Geometry checks on an exported character FBX (validator helper, task 4.1).

UE's Python API doesn't expose UV layouts or per-vertex influence counts, so these run on the
export FBX (the exact file that ships into UE) and validate_character.py reads the JSON.

  blender -b --factory-startup --python Tools/blender/fbx_checks.py -- <in.fbx> <out.json>
"""
import json
import sys

import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
IN_FBX, OUT_JSON = argv[0], argv[1]
GRID = 1024            # UV raster resolution for overlap detection
MAX_INFLUENCES = 8

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=IN_FBX, ignore_leaf_bones=False, automatic_bone_orientation=False, use_anim=False)

arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
deform = {b.name for b in arm.data.bones if b.use_deform} if arm else set()
result = {"fbx": IN_FBX, "meshes": {}}


def uv_overlap(me):
    """Per material: rasterise UV0 triangles at pixel centres; a pixel claimed by two different
    triangles that don't share a vertex is an overlap. Returns {material_index: overlapping_pixels}."""
    if not me.uv_layers:
        return None
    uv = me.uv_layers[0].data
    me.calc_loop_triangles()
    per_mat = {}
    for tri in me.loop_triangles:
        per_mat.setdefault(tri.material_index, []).append(tri)
    out = {}
    for mi, tris in per_mat.items():
        owner = np.full((GRID, GRID), -1, dtype=np.int64)
        owner_verts = {}
        overlap = 0
        for ti, tri in enumerate(tris):
            p = np.array([uv[li].uv[:] for li in tri.loops]) * GRID
            owner_verts[ti] = set(tri.vertices)
            x0, x1 = int(max(0, np.floor(p[:, 0].min()))), int(min(GRID - 1, np.ceil(p[:, 0].max())))
            y0, y1 = int(max(0, np.floor(p[:, 1].min()))), int(min(GRID - 1, np.ceil(p[:, 1].max())))
            if x1 < x0 or y1 < y0:
                continue
            xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            (ax, ay), (bx, by), (cx, cy) = p
            d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(d) < 1e-12:
                continue
            l1 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / d
            l2 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / d
            l3 = 1 - l1 - l2
            eps = 1e-4  # strictly inside: shared edges between neighbours are not overlaps
            inside = (l1 > eps) & (l2 > eps) & (l3 > eps)
            iy, ix = np.nonzero(inside)
            iy, ix = iy + y0, ix + x0
            prev = owner[iy, ix]
            clash = prev >= 0
            if clash.any():
                for pv in np.unique(prev[clash]):
                    if not (owner_verts[int(pv)] & owner_verts[ti]):
                        overlap += int((prev[clash] == pv).sum())
            owner[iy, ix] = ti
        out[str(mi)] = overlap
    return out


for o in bpy.data.objects:
    if o.type != "MESH":
        continue
    me = o.data
    me.calc_loop_triangles()
    names = {g.index: g.name for g in o.vertex_groups}
    max_inf, over = 0, 0
    for v in me.vertices:
        n = sum(1 for g in v.groups if g.weight > 1e-4 and (not deform or names.get(g.group) in deform))
        max_inf = max(max_inf, n)
        over += n > MAX_INFLUENCES
    ov = uv_overlap(me)
    result["meshes"][o.name] = {
        "triangles": len(me.loop_triangles),
        "materials": [m.name if m else None for m in me.materials],
        "uv_channels": len(me.uv_layers),
        "uv0_overlap_pixels_per_material": ov,
        "uv0_overlap": (ov is None) or any(v > 0 for v in ov.values()),
        "max_influences": max_inf,
        "vertices_over_influence_limit": over,
        "shape_keys": [k.name for k in me.shape_keys.key_blocks[1:]] if me.shape_keys else [],
    }

with open(OUT_JSON, "w") as f:
    json.dump(result, f, indent=1)
print("[XOX] fbx_checks:", json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "shape_keys"} for k, v in result["meshes"].items()}))
