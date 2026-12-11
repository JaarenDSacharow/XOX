"""M3: separate low-poly parts for the C001 game mesh: choker, gloves, hair (shell).

  blender -b --python Tools/blender/build_parts.py -- <name>_head.blend <out_dir> [name]

Every part is driven by the approved Meshy likeness (TGT_* objects in the blend) and its texture:
* Choker: the black band around the neck. Its outer radius is ray-cast from the neck axis at 32 angles x 3 heights,
  then built as a closed band (outer wall, 0.3 cm thick, top/bottom lips): ~250 triangles.
* Gloves: body-hand faces whose nearest Meshy texel is glove (black / pink pad), duplicated (same topology, so they
  bend with the fingers and wrist), snapped onto the Meshy glove surface, thickened to 0.25 cm. The body hand under
  the glove is pulled 0.2 cm inside so the two never z-fight.
* Hair: Meshy head faces whose texel is hair (chestnut), cut out and collapse-decimated to a ~6k-triangle shell that
  keeps the strand silhouette and the Meshy UVs (for the M4 bake). Rendered two-sided in UE.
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
HAIR_TRIS = int(os.environ.get("XOX_HAIR_TRIS", 6000))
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
head_t = next(o for o in tparts if o.name.lower().startswith("tgt_head"))
hm = head_t.data
uvl = hm.uv_layers.active.data
img = next(n.image for s in head_t.material_slots for n in s.material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image)
pix, W_, H_ = tex[img.name]
hair_faces = []
for p in hm.polygons:
    u = sum(uvl[l].uv[0] for l in p.loop_indices) / p.loop_total
    v = sum(uvl[l].uv[1] for l in p.loop_indices) / p.loop_total
    if is_hair(pix[int(min(max(v, 0), 0.9999) * H_), int(min(max(u, 0), 0.9999) * W_), :3]):
        hair_faces.append(p.index)
hair = head_t.copy()
hair.data = hm.copy()
hair.name = f"{NAME}_Hair"
sc.collection.objects.link(hair)
bm = bmesh.new()
bm.from_mesh(hair.data)
bm.faces.ensure_lookup_table()
hs = set(hair_faces)
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in hs], context="FACES")
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.01)
n_before = len(bm.faces)
bm.to_mesh(hair.data)
bm.free()
dec = hair.modifiers.new("dec", "DECIMATE")
dec.decimate_type, dec.ratio = "COLLAPSE", min(1.0, HAIR_TRIS / max(sum(len(p.vertices) - 2 for p in hair.data.polygons), 1))
dec.use_collapse_triangulate = True
bpy.context.view_layer.objects.active = hair
bpy.ops.object.modifier_apply(modifier="dec")
for p in hair.data.polygons:
    p.use_smooth = True
rep["hair"] = {"meshy_hair_faces": n_before, "triangles": sum(len(p.vertices) - 2 for p in hair.data.polygons),
               "keeps_meshy_uvs": bool(hair.data.uv_layers)}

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
