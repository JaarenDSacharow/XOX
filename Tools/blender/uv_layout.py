"""M4a: material slots + UV layout for the C001 game mesh (task 6.4).

  blender -b --python Tools/blender/uv_layout.py -- <name>_parts.blend <out_dir> [name]

Slots (design budget: 6 or fewer):
  MI_<name>_Body   body below the neck seam: the MakeHuman UVs, re-packed to fill the texture (4K)
  MI_<name>_Face   head above the neck seam (hidden under the choker): conformal unwrap, back-of-head seam, then made
                   exactly mirror-symmetric about u = 0.5 (the cel material's face shadow map mirrors UV.x) (2K)
  MI_<name>_Hair   hair shell: smart projection, folds cut out, packed (2K)
  MI_<name>_Gear   gloves + choker, packed together (2K)
  MI_<name>_Eyes   eyeballs + teeth + tongue, packed together (1K)
Checks: per-slot UV overlap (rasterised at 1024 px, texels covered twice), body texel density at 4K (px/cm).
Writes <out_dir>/<name>_uv.blend, <name>_uv.json and UV layout images.
"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = argv[0], argv[1]
NAME = argv[2] if len(argv) > 2 else "C001_Fight"
NECK_SEAM = float(os.environ.get("XOX_NECK_SEAM", 141.3))      # inside the choker band (139.97-142.83 cm)
bpy.ops.wm.open_mainfile(filepath=SRC)
sc = bpy.context.scene
rep = {}
body = next(o for o in bpy.data.objects if o.name.endswith("_Base_T"))
hair = bpy.data.objects[f"{NAME}_Hair"]
gloves = bpy.data.objects[f"{NAME}_Gloves"]
choker = bpy.data.objects[f"{NAME}_Choker"]
eyes = [bpy.data.objects[n] for n in ("helper-l-eye", "helper-r-eye", "helper-upper-teeth", "helper-lower-teeth",
                                      "helper-tongue") if n in bpy.data.objects]
for o in [o for o in bpy.data.objects if o.name.startswith("TGT_")]:
    bpy.data.objects.remove(o)                                    # the targets are not needed for UV work
RES = {"Body": 4096, "Face": 2048, "Hair": 2048, "Gear": 2048, "Eyes": 1024}


def mat(slot):
    m = bpy.data.materials.get(f"MI_{NAME}_{slot}") or bpy.data.materials.new(f"MI_{NAME}_{slot}")
    return m


def set_only(objs, active):
    bpy.ops.object.mode_set(mode="OBJECT") if bpy.context.object and bpy.context.object.mode != "OBJECT" else None
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active


def ensure_uv(o):
    if not o.data.uv_layers:
        o.data.uv_layers.new(name="UVMap")
    while len(o.data.uv_layers) > 1:
        o.data.uv_layers.remove(o.data.uv_layers[-1])
    o.data.uv_layers[0].name = "UVMap"


# ---------- body: split into Body / Face slots ----------
ensure_uv(body)
body.data.materials.clear()
body.data.materials.append(mat("Body"))
body.data.materials.append(mat("Face"))
me = body.data
is_face = []
for p in me.polygons:
    c = p.center
    f = c.z > NECK_SEAM and abs(c.x) < 14
    p.material_index = 1 if f else 0
    is_face.append(f)
is_face = np.array(is_face)
rep["face_polys"] = int(is_face.sum())

# face UV0 (colour): angle-based unwrap with seams along the back-of-head centre line and around the interior
# (mouth bag, eye-socket linings: faces a ray along the normal sees the head from inside), packed.
# face UV1 (face-shadow lookup): front projection u = x, v = z, symmetric about u = 0.5 by construction; overlaps are
# harmless in a lookup channel. M_XOX_Cel samples FaceShadowTex with UV1.
from mathutils.bvhtree import BVHTree  # noqa: E402
V = np.array([tuple(v.co) for v in me.vertices])
face_v = sorted({vi for p in me.polygons if is_face[p.index] for vi in p.vertices})
yc = float(np.mean(V[face_v, 1]))
_bvh = BVHTree.FromPolygons([v.co for v in me.vertices], [list(p.vertices) for p in me.polygons], all_triangles=False)
interior = set()
for p in me.polygons:
    if is_face[p.index]:
        h = _bvh.ray_cast(p.center + p.normal * 0.02, p.normal, 6.0)
        if h[0] is not None:
            interior.add(p.index)
bm = bmesh.new()
bm.from_mesh(me)
for e in bm.edges:
    a_, b_ = e.verts
    fs = [f.index for f in e.link_faces]
    back_line = abs(a_.co.x) < 0.05 and abs(b_.co.x) < 0.05 and a_.co.y > yc and b_.co.y > yc
    rim = len(fs) == 2 and bool(is_face[fs[0]]) and bool(is_face[fs[1]]) and ((fs[0] in interior) != (fs[1] in interior))
    e.seam = bool(back_line or rim)
bm.to_mesh(me)
bm.free()
set_only([body], body)
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="DESELECT")
bpy.ops.object.mode_set(mode="OBJECT")
for p in me.polygons:
    p.select = bool(is_face[p.index])
bpy.ops.object.mode_set(mode="EDIT")
sc.tool_settings.use_uv_select_sync = True
bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.004)
bpy.ops.uv.pack_islands(rotate=True, margin=0.004)
bpy.ops.object.mode_set(mode="OBJECT")
# lid folds (the eye socket under the upper lid) can still overlap: cut overlapping polys out as their own islands
def overlapping_polys(mat_index, grid=1024, mesh=None):
    mesh = mesh or me
    mesh.calc_loop_triangles()
    uvd = mesh.uv_layers[0].data
    tris = [t for t in mesh.loop_triangles if t.material_index == mat_index]
    owner = np.full((grid, grid), -1, np.int64)
    bad = set()
    for ti, t in enumerate(tris):
        p_ = np.array([uvd[li].uv[:] for li in t.loops]) * grid
        x0, x1 = int(max(0, np.floor(p_[:, 0].min()))), int(min(grid - 1, np.ceil(p_[:, 0].max())))
        y0, y1 = int(max(0, np.floor(p_[:, 1].min()))), int(min(grid - 1, np.ceil(p_[:, 1].max())))
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
        (ax, ay), (bx, by), (cx, cy) = p_
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-12:
            continue
        l1 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / d
        l2 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / d
        ins = (l1 > 1e-4) & (l2 > 1e-4) & (1 - l1 - l2 > 1e-4)
        iy, ix = np.nonzero(ins)
        prev = owner[iy + y0, ix + x0]
        for pv in np.unique(prev[prev >= 0]):
            if not (set(tris[pv].vertices) & set(t.vertices)):
                bad.add(tris[pv].polygon_index)
                bad.add(t.polygon_index)
        owner[iy + y0, ix + x0] = ti
    return bad


for rnd in range(3):
    bad = overlapping_polys(1)
    if not bad:
        break
    # grow by one ring so each cut-out island is a clean patch, seam its border, unwrap + pack the face again
    grow = set(bad)
    for e in me.edges:
        pass
    vset = {v for pi in bad for v in me.polygons[pi].vertices}
    grow |= {p.index for p in me.polygons if is_face[p.index] and any(v in vset for v in p.vertices)}
    bm = bmesh.new()
    bm.from_mesh(me)
    for e in bm.edges:
        fs = [f.index for f in e.link_faces]
        if len(fs) == 2 and bool(is_face[fs[0]]) and bool(is_face[fs[1]]) and ((fs[0] in grow) != (fs[1] in grow)):
            e.seam = True
    bm.to_mesh(me)
    bm.free()
    set_only([body], body)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    for p in me.polygons:
        p.select = bool(is_face[p.index])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.004)
    bpy.ops.uv.pack_islands(rotate=True, margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    rep.setdefault("face_fold_fix", []).append({"round": rnd, "overlapping_polys": len(bad), "cut_out": len(grow)})
rep["face_overlap_polys_final"] = len(overlapping_polys(1))

# UV1: front projection for the face shadow map
if len(me.uv_layers) < 2:
    me.uv_layers.new(name="UV1_FaceShadow")
uv1 = me.uv_layers[1].data
fx = V[face_v]
half = float(np.abs(fx[:, 0]).max())
z_lo, z_hi = float(fx[:, 2].min()), float(fx[:, 2].max())
span = max(2 * half, z_hi - z_lo)
for p in me.polygons:
    for li in p.loop_indices:
        co = V[me.loops[li].vertex_index]
        uv1[li].uv = (0.5 + co[0] / span, (co[2] - z_lo) / span) if is_face[p.index] else (0.0, 0.0)
rep["face_uv"] = {"uv0": "angle-based unwrap, back seam + interior rims, packed", "interior_polys": len(interior),
                  "uv1": "front projection (x, z), symmetric about u = 0.5", "uv1_span_cm": round(span, 2)}

# body: keep the MakeHuman islands, re-pack the body polys only to fill the 0-1 square
set_only([body], body)
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="DESELECT")
bpy.ops.object.mode_set(mode="OBJECT")
for p in me.polygons:
    p.select = not is_face[p.index]
bpy.ops.object.mode_set(mode="EDIT")
sc.tool_settings.use_uv_select_sync = True              # sync: the selected (body) faces are the UV selection
bpy.ops.uv.pack_islands(rotate=True, margin=0.004)       # (select_all here would also grab the face islands)
bpy.ops.object.mode_set(mode="OBJECT")


# ---------- hair, gear, eyes ----------
def unwrap_pack(objs, slot, smart=True, margin=0.006):
    for o in objs:
        ensure_uv(o)
        o.data.materials.clear()
        o.data.materials.append(mat(slot))
    set_only(objs, objs[0])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    if smart:
        bpy.ops.uv.smart_project(angle_limit=math.radians(72), island_margin=margin, area_weight=1.0)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")


# hair: the Meshy UVs span the whole head atlas; give it its own layout (the M4 bake reads the Meshy texture).
# Smart projection: ~1,200 islands (the strand tips fold sharply), each undistorted; tried 2026-12-13 and rejected: a
# seamless angle-based unwrap (~44 islands, but the folded main piece crumples: uneven texel density).
unwrap_pack([hair], "Hair", margin=0.003)
unwrap_pack([gloves, choker], "Gear")


def fix_folds(objs, slot, rounds=3):
    """Decimation / solidify folds: re-project the overlapping polys as their own islands, then re-pack the slot."""
    log = []
    for rnd in range(rounds):
        bad = {o.name: overlapping_polys(0, mesh=o.data) for o in objs}
        n_bad = sum(len(b) for b in bad.values())
        log.append(n_bad)
        if not n_bad:
            break
        set_only(objs, objs[0])
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.object.mode_set(mode="OBJECT")
        for o in objs:
            vset = {v for pi in bad[o.name] for v in o.data.polygons[pi].vertices}
            for p in o.data.polygons:
                p.select = p.index in bad[o.name] or any(v in vset for v in p.vertices)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(30), island_margin=0.003)
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.pack_islands(rotate=True, margin=0.003)
        bpy.ops.object.mode_set(mode="OBJECT")
    rep.setdefault("fold_fix", {})[slot] = log


# hair: real islands (2026-12-13). One island per face baked every triangle its own shade and showed as facets in
# the VN close-up. Folded faces that still overlap after smart projection are cut out as their own islands.
fix_folds([hair], "Hair", rounds=6)
# gear: the solidified meshes fold, and any projection-based unwrap overlaps somewhere. Lightmap pack gives every face
# its own island: no overlap by construction; gear colours are near-uniform, the bake margin hides the seams.
for objs in ([gloves, choker],):
    set_only(objs, objs[0])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.lightmap_pack(PREF_CONTEXT="ALL_FACES", PREF_PACK_IN_ONE=True, PREF_MARGIN_DIV=0.3)
    bpy.ops.object.mode_set(mode="OBJECT")
rep["hair_gear_uv"] = "hair: smart projection + fold fix; gear: lightmap pack (one island per face)"
unwrap_pack(eyes, "Eyes", smart=False)                 # MakeHuman eye/teeth UVs, packed side by side


# ---------- checks: UV overlap per slot, texel density ----------
def raster_overlap(objs, slot, res=1024):
    cnt = np.zeros((res, res), np.uint16)
    for o in objs:
        m = o.data
        uvd = m.uv_layers[0].data
        for p in m.polygons:
            if m.materials[p.material_index].name != f"MI_{NAME}_{slot}":
                continue
            pts = [np.array(uvd[li].uv) * res for li in p.loop_indices]
            for k in range(1, len(pts) - 1):
                a, b, c = pts[0], pts[k], pts[k + 1]
                x0, x1 = int(max(min(a[0], b[0], c[0]), 0)), int(min(max(a[0], b[0], c[0]) + 1, res))
                y0, y1 = int(max(min(a[1], b[1], c[1]), 0)), int(min(max(a[1], b[1], c[1]) + 1, res))
                if x1 <= x0 or y1 <= y0:
                    continue
                xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
                d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
                if abs(d) < 1e-12:
                    continue
                l1 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / d
                l2 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / d
                inside = (l1 > 1e-6) & (l2 > 1e-6) & (1 - l1 - l2 > 1e-6)
                cnt[y0:y1, x0:x1] += inside.astype(np.uint16)
    covered = int((cnt > 0).sum())
    over = int((cnt > 1).sum())
    return {"coverage": round(covered / res / res, 3), "overlap_texels": over,
            "overlap_pct": round(100 * over / max(covered, 1), 3)}, cnt


rep["uv"] = {}
masks = {}
for slot, objs in (("Body", [body]), ("Face", [body]), ("Hair", [hair]), ("Gear", [gloves, choker]), ("Eyes", eyes)):
    rep["uv"][slot], masks[slot] = raster_overlap(objs, slot)


def density(o, slot, res):
    m = o.data
    uvd = m.uv_layers[0].data
    a3 = a2 = 0.0
    for p in m.polygons:
        if m.materials[p.material_index].name != f"MI_{NAME}_{slot}":
            continue
        pts = [np.array(uvd[li].uv) for li in p.loop_indices]
        for k in range(1, len(pts) - 1):
            a2 += abs(np.cross(pts[k] - pts[0], pts[k + 1] - pts[0])) / 2
        a3 += p.area
    return round(math.sqrt(a2 * res * res / max(a3, 1e-9)), 2)


rep["texel_density_px_per_cm"] = {"Body@4K": density(body, "Body", 4096), "Face@2K": density(body, "Face", 2048),
                                  "Hair@2K": density(hair, "Hair", 2048)}
rep["texel_density_spec_body_min"] = 10.24
rep["texture_sizes"] = RES
rep["material_slots"] = sorted({m.name for o in [body, hair, gloves, choker] + eyes for m in o.data.materials})
for slot, cnt in masks.items():
    img = bpy.data.images.new(f"uv_{slot}", 1024, 1024)
    px = np.zeros((1024, 1024, 4), np.float32)
    px[..., 3] = 1
    px[cnt == 1, :3] = 0.8
    px[cnt > 1, 0] = 1.0
    img.pixels = px.ravel()
    img.filepath_raw = os.path.join(OUT, f"{NAME}_uv_{slot}.png")
    img.file_format = "PNG"
    img.save()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{NAME}_uv.blend"))
json.dump(rep, open(os.path.join(OUT, f"{NAME}_uv.json"), "w"), indent=1)
print("[XOX] uv:", json.dumps(rep))
