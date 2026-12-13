"""M3: separate low-poly parts for the C001 game mesh: choker, gloves, hair (shell).

  blender -b --python Tools/blender/build_parts.py -- <name>_head.blend <out_dir> [name]

Every part is driven by the approved Meshy likeness (TGT_* objects in the blend) and its texture:
* Choker: the black band around the neck. Its outer radius is ray-cast from the neck axis at 32 angles x 3 heights,
  then built as a closed band (outer wall, 0.3 cm thick, top/bottom lips): ~250 triangles.
* Gloves: body-hand faces whose nearest Meshy texel is glove (black / pink pad), duplicated (same topology, so they
  bend with the fingers and wrist), snapped onto the Meshy glove surface, thickened to 0.25 cm. The body hand under
  the glove is pulled 0.2 cm inside so the two never z-fight.
* Hair: Meshy head faces whose texel is hair (chestnut), cut out (bmesh drops Meshy's split normals), smoothed and collapse-decimated to a ~10k-triangle
  shell that keeps the strand silhouette and the Meshy UVs (for the M4 bake), with smooth normals carried from a
  smoothed copy (clean cel bands). Rendered two-sided in UE.
Writes <out_dir>/<name>_parts.blend, <name>_parts.json and preview renders.
"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = argv[0], argv[1]
NAME = argv[2] if len(argv) > 2 else "C001_Fight"
HAIR_TRIS = int(os.environ.get("XOX_HAIR_TRIS", 10000))          # head 8.6k + eyes 0.9k + hair <= 20k (design)
HAIR_SMOOTH = int(os.environ.get("XOX_HAIR_SMOOTH", 4))
HAIR_PROXY_ITERS = int(os.environ.get("XOX_HAIR_PROXY_ITERS", 30))
HAIR_NORMAL_MIX = float(os.environ.get("XOX_HAIR_NORMAL_MIX", 0.85))
bpy.ops.wm.open_mainfile(filepath=SRC)
sc = bpy.context.scene
rep = {}
body = next(o for o in bpy.data.objects if o.name.endswith("_Base_T"))
tparts = [o for o in bpy.data.objects if o.name.startswith("TGT_") and o.name != "TGT_proxy" and o.type == "MESH"]

# ---------- target BVH + texel lookup ----------
tv, tp, tri_uv, owner = [], [], [], []
tex = {}
off = 0
for o in tparts:
    m = o.data
    uvl = m.uv_layers.active.data
    img = next(n.image for s in o.material_slots for n in s.material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image)
    if img.name not in tex:
        w, h = img.size
        tex[img.name] = (np.array(img.pixels[:]).reshape(h, w, 4), w, h)
    tv += [o.matrix_world @ v.co for v in m.vertices]
    for p in m.polygons:
        tp.append([i + off for i in p.vertices])
        tri_uv.append(([tuple(uvl[l].uv) for l in p.loop_indices], img.name))
        owner.append(o.name)
    off += len(m.vertices)
TVv = [Vector(v) for v in tv]
bvh = BVHTree.FromPolygons(TVv, tp, all_triangles=False)


def texel(loc, fi):
    uvs, iname = tri_uv[fi]
    pts = [TVv[j] for j in tp[fi]]
    w = np.array([1.0 / max((loc - q).length, 1e-4) for q in pts])
    w /= w.sum()
    u = sum(a * b[0] for a, b in zip(w, uvs))
    v = sum(a * b[1] for a, b in zip(w, uvs))
    pix, W_, H_ = tex[iname]
    return pix[int(min(max(v, 0), 0.9999) * H_), int(min(max(u, 0), 0.9999) * W_), :3]


def hsv(c):
    mx, mn = float(c.max()), float(c.min())
    s = (mx - mn) / mx if mx > 1e-6 else 0.0
    r, g, b = c
    h = math.degrees(math.atan2(math.sqrt(3) * (g - b), 2 * r - g - b)) % 360
    return h, s, mx


is_black = lambda c: hsv(c)[2] < 0.22
is_pink = lambda c: (lambda h, s, v: (h > 300 or h < 5) and s > 0.45 and v > 0.4)(*hsv(c))
is_hair = lambda c: (lambda h, s, v: 8 < h < 40 and s > 0.35 and 0.12 < v < 0.62)(*hsv(c))


def new_obj(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob


# ---------- choker ----------
cand = []
for fi, poly in enumerate(tp):
    c = TVv[poly[0]]
    if 130 < c.z < 143.5 and abs(c.x) < 10 and abs(c.y) < 10:   # below the chin (the lip line is dark too)
        cand.append((c, fi))
blk = [c for c, fi in cand if is_black(texel(c, fi))]
B = np.array([tuple(c) for c in blk])
# the black top's neckline + straps are black too: keep the topmost continuous black band (the choker under the chin)
# a choker goes all the way round: keep heights where black points exist both in front (y<0) and behind (y>0)
def ring_z(z):
    m = np.abs(B[:, 2] - z) < 0.3
    return (B[m, 1] < -2).any() and (B[m, 1] > 2).any()


B = B[np.array([ring_z(z) for z in B[:, 2]])]
zs = np.sort(B[:, 2])[::-1]
z1 = zs[0]
z0 = z1
for z in zs[1:]:
    if z0 - z > 0.6:                                        # a gap: the band ended
        break
    z0 = z
B = B[(B[:, 2] >= z0) & (B[:, 2] <= z1)]
z0, z1 = np.percentile(B[:, 2], 2), np.percentile(B[:, 2], 98)
cx, cy = float(np.median(B[:, 0])), float(np.median(B[:, 1]))
SEG, rows = 32, [z0 + 0.15, (z0 + z1) / 2, z1 - 0.15]
bdy_bvh = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
outer = []
for z in rows:
    ring = []
    for k in range(SEG):
        a = 2 * math.pi * k / SEG
        d = Vector((math.cos(a), math.sin(a), 0))
        o_ = Vector((cx, cy, z)) + d * 12.0
        h = bvh.ray_cast(o_, -d, 12.0)                  # from outside inward: first hit = choker outer surface
        hb = bdy_bvh.ray_cast(o_, -d, 12.0)             # our neck at this angle
        rb = (hb[0] - Vector((cx, cy, z))).length if hb[0] is not None else 5.0
        rm = (h[0] - Vector((cx, cy, z))).length if h[0] is not None else rb + 0.4
        r = min(max(rm + 0.05, rb + 0.2), rb + 0.8)      # hug our neck; follow the Meshy band where it agrees
        ring.append(Vector((cx, cy, z)) + d * r)
    outer.append(ring)
inner_top = [Vector((cx, cy, rows[-1])) + (p - Vector((cx, cy, rows[-1]))).normalized() * ((p - Vector((cx, cy, rows[-1]))).length - 0.3) for p in outer[-1]]
inner_bot = [Vector((cx, cy, rows[0])) + (p - Vector((cx, cy, rows[0]))).normalized() * ((p - Vector((cx, cy, rows[0]))).length - 0.3) for p in outer[0]]
loops = [inner_bot] + outer + [inner_top]
verts = [p for L in loops for p in L]
faces = []
for r in range(len(loops) - 1):
    for k in range(SEG):
        a, b = r * SEG + k, r * SEG + (k + 1) % SEG
        faces.append([a, b, b + SEG, a + SEG])
choker = new_obj(f"{NAME}_Choker", verts, faces)
rep["choker"] = {"z_cm": [round(float(z0), 2), round(float(z1), 2)], "triangles": 2 * len(faces),
                 "mean_radius_cm": round(float(np.mean([(p - Vector((cx, cy, p.z))).length for p in outer[1]])), 2)}

# ---------- gloves ----------
me = body.data
P = np.array([tuple(v.co) for v in me.vertices])
glove_v = np.zeros(len(P), bool)
for i, p in enumerate(P):
    if abs(p[0]) < 55 or abs(p[2] - 132) > 15:            # hands only (T-pose, arms along X)
        continue
    h = bvh.find_nearest(Vector(tuple(p)))
    if h[0] is not None and h[3] < 2.5:
        c = texel(h[0], h[2])
        glove_v[i] = is_black(c) or is_pink(c)
gfaces = [list(f.vertices) for f in me.polygons if all(glove_v[list(f.vertices)])]
# drop isolated specks: keep the two largest connected glove patches (left + right)
bm = bmesh.new()
used = sorted({i for f in gfaces for i in f})
remap = {v: k for k, v in enumerate(used)}
gv = [P[i] for i in used]
gf = [[remap[i] for i in f] for f in gfaces]
gl = new_obj(f"{NAME}_Gloves", gv, gf)
bm.from_mesh(gl.data)
islands, seen = [], set()
for f in bm.faces:
    if f.index in seen:
        continue
    stack, isl = [f], []
    while stack:
        x = stack.pop()
        if x.index in seen:
            continue
        seen.add(x.index)
        isl.append(x)
        for e in x.edges:
            for y in e.link_faces:
                if y.index not in seen:
                    stack.append(y)
    islands.append(isl)
islands.sort(key=len, reverse=True)
keep = {f.index for isl in islands[:2] for f in isl}
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep], context="FACES")
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
bm.normal_update()
for v in bm.verts:                                         # sit on the Meshy glove surface (+0.05 cm)
    h = bvh.find_nearest(v.co)
    if h[0] is not None and h[3] < 1.5:
        v.co = h[0] + v.normal * 0.05
bm.to_mesh(gl.data)
bm.free()
sol = gl.modifiers.new("thick", "SOLIDIFY")
sol.thickness, sol.offset, sol.use_rim = 0.25, -1.0, True
bpy.context.view_layer.objects.active = gl
bpy.ops.object.modifier_apply(modifier="thick")
# body hand under the glove: 0.2 cm inside
Nb = np.zeros_like(P)
for poly in me.polygons:
    for i in poly.vertices:
        Nb[i] += np.array(tuple(poly.normal))
Nb /= np.maximum(np.linalg.norm(Nb, axis=1, keepdims=True), 1e-9)
for i in np.nonzero(glove_v)[0]:
    me.vertices[i].co = Vector(tuple(P[i] - Nb[i] * 0.2))
me.update()
rep["gloves"] = {"body_verts_under_glove": int(glove_v.sum()), "patches_kept": min(2, len(islands)),
                 "patches_dropped": max(0, len(islands) - 2),
                 "triangles": sum(len(p.vertices) - 2 for p in gl.data.polygons)}

# ---------- hair ----------
# Rebuilt 2026-12-13 (VN close-up: the old 6k collapse-decimated shell showed facets). Now: hair faces classified
# with numpy, specks (brow / lash texels) dropped by island size, Meshy split normals cleared, a light Laplacian
# smooth (calms Meshy's surface noise before decimation, so the collapse makes fewer slivers), decimated to
# HAIR_TRIS, relaxed, then smooth normals carried from a heavily smoothed copy (clean cel bands, the anime-hair
# normal trick; the strand silhouette stays in the geometry). uv_layout gives it real islands (not one per face).
head_t = next(o for o in tparts if o.name.lower().startswith("tgt_head"))
hm = head_t.data
img = next(n.image for s in head_t.material_slots for n in s.material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image)
pix, W_, H_ = tex[img.name]
_uv = np.zeros(len(hm.loops) * 2, np.float32)
hm.uv_layers.active.data.foreach_get("uv", _uv)
_uv = _uv.reshape(-1, 2)
_ls = np.zeros(len(hm.polygons), np.int32)
_lt = np.zeros(len(hm.polygons), np.int32)
hm.polygons.foreach_get("loop_start", _ls)
hm.polygons.foreach_get("loop_total", _lt)
_fu = np.add.reduceat(_uv[:, 0], _ls) / _lt
_fv = np.add.reduceat(_uv[:, 1], _ls) / _lt
_c = pix[np.clip((_fv * H_).astype(int), 0, H_ - 1), np.clip((_fu * W_).astype(int), 0, W_ - 1), :3]
_mx, _mn = _c.max(1), _c.min(1)
_s = np.where(_mx > 1e-6, (_mx - _mn) / np.maximum(_mx, 1e-6), 0.0)
_h = np.degrees(np.arctan2(np.sqrt(3) * (_c[:, 1] - _c[:, 2]), 2 * _c[:, 0] - _c[:, 1] - _c[:, 2])) % 360
hair_mask = (_h > 8) & (_h < 40) & (_s > 0.35) & (_mx > 0.12) & (_mx < 0.62)     # = is_hair, vectorised
bm = bmesh.new()
bm.from_mesh(hm)
bm.faces.ensure_lookup_table()
bmesh.ops.delete(bm, geom=[f for f in bm.faces if not hair_mask[f.index]], context="FACES")
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.01)
n_before = len(bm.faces)
seen, islands = set(), []
for f in bm.faces:
    if f in seen:
        continue
    st, comp = [f], []
    seen.add(f)
    while st:
        g = st.pop()
        comp.append(g)
        for e in g.edges:
            for k in e.link_faces:
                if k not in seen:
                    seen.add(k)
                    st.append(k)
    islands.append(comp)
drop = [f for comp in islands if len(comp) < 0.002 * n_before for f in comp]
bmesh.ops.delete(bm, geom=drop, context="FACES")
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
hme = bpy.data.meshes.new(f"{NAME}_Hair")
bm.to_mesh(hme)
bm.free()
hme.materials.append(head_t.data.materials[0])
hair = bpy.data.objects.new(f"{NAME}_Hair", hme)
sc.collection.objects.link(hair)
hair.matrix_world = head_t.matrix_world


def apply_mod(o, m):
    with bpy.context.temp_override(object=o, active_object=o, selected_editable_objects=[o]):
        bpy.ops.object.modifier_apply(modifier=m.name)


m = hair.modifiers.new("sm", "LAPLACIANSMOOTH")
m.iterations, m.lambda_factor, m.lambda_border, m.use_volume_preserve = HAIR_SMOOTH, 0.5, 0.0, True
apply_mod(hair, m)
dec = hair.modifiers.new("dec", "DECIMATE")
dec.decimate_type, dec.ratio = "COLLAPSE", min(1.0, HAIR_TRIS / max(sum(len(p.vertices) - 2 for p in hme.polygons), 1))
dec.use_collapse_triangulate = True
apply_mod(hair, dec)
m = hair.modifiers.new("relax", "SMOOTH")
m.factor, m.iterations = 0.5, 2
apply_mod(hair, m)
for p in hair.data.polygons:
    p.use_smooth = True
# face winding: outward from the head centre (an open shell; two-sided in UE, but the outline and normals need it)
hc = sum((hair.matrix_world @ v.co for v in hair.data.vertices), Vector()) / len(hair.data.vertices)
bm = bmesh.new()
bm.from_mesh(hair.data)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
inward = sum(1 for f in bm.faces if f.normal.dot(f.calc_center_median() - hc) < 0)
if inward > len(bm.faces) / 2:
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
bm.to_mesh(hair.data)
bm.free()
proxy = hair.copy()
proxy.data = hair.data.copy()
sc.collection.objects.link(proxy)
m = proxy.modifiers.new("ps", "SMOOTH")
m.factor, m.iterations = 1.0, HAIR_PROXY_ITERS
apply_mod(proxy, m)
m = hair.modifiers.new("dt", "DATA_TRANSFER")
m.object, m.use_loop_data, m.data_types_loops = proxy, True, {"CUSTOM_NORMAL"}
m.loop_mapping, m.mix_factor = "NEAREST_POLYNOR", HAIR_NORMAL_MIX
apply_mod(hair, m)
bpy.data.objects.remove(proxy)
rep["hair"] = {"meshy_hair_faces": n_before, "specks_dropped": len(drop),
               "triangles": sum(len(p.vertices) - 2 for p in hair.data.polygons),
               "keeps_meshy_uvs": bool(hair.data.uv_layers), "smooth_iters": HAIR_SMOOTH,
               "normal_proxy_iters": HAIR_PROXY_ITERS, "normal_mix": HAIR_NORMAL_MIX}

# ---------- budget + previews ----------
def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


helpers = [o for o in bpy.data.objects if o.name.startswith("helper-")]
rep["triangles"] = {"body": tris(body), "eyes_teeth_tongue": sum(tris(o) for o in helpers), "hair": tris(hair),
                    "gloves": tris(gl), "choker": tris(choker)}
rep["triangles"]["total"] = sum(rep["triangles"].values())
rep["budget_lod0"] = 60000
sh = sc.display.shading
sh.light, sh.color_type, sh.show_cavity = "STUDIO", "OBJECT", True
cols = {body.name: (0.86, 0.78, 0.72, 1), hair.name: (0.45, 0.28, 0.2, 1), gl.name: (0.08, 0.08, 0.1, 1),
        choker.name: (0.08, 0.08, 0.1, 1)}
for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_render = not (o.name in cols or o in helpers)
        o.color = cols.get(o.name, (0.95, 0.95, 0.95, 1))
sc.render.resolution_x = sc.render.resolution_y = 900
cam = sc.camera
for tag, loc, tgt, osc in (("head34", (160, -200, 152), (0, 0, 150), 32), ("head_back", (0, 250, 152), (0, 0, 150), 32),
                           ("full", (300, -450, 95), (0, 0, 88), 190), ("hand", (72, -60, 200), (72, 0, 132), 26)):
    cam.data.ortho_scale = osc
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(OUT, f"{NAME}_parts_{tag}.png")
    bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{NAME}_parts.blend"))
json.dump(rep, open(os.path.join(OUT, f"{NAME}_parts.json"), "w"), indent=1)
print("[XOX] parts:", json.dumps(rep))
