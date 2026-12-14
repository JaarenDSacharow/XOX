"""6.6 S1: the C001 street outfit (hoodie, cargo pants, sneakers) as garment shells built from Rin's own body mesh.

  blender -b --python Tools/blender/build_street_outfit.py -- <work>/C001_Fight_baked.blend <C001_Street_meshy_v2.blend> <out_dir> [name]

Why body copies: each garment is a copy of the body faces it covers, pushed outward onto the street Meshy model's
garment surface (which already lines up with the game body to a few mm: same head, same fit to the blockout). A
garment vertex keeps the index of the body vertex it came from, so it inherits that vertex's skin weights (the body's
MakeHuman weights are copied by index) and moves with the body it covers: clipping stays low by construction, and the
body under it can be hidden by the same index.

1. Street Meshy faces are classed by texel colour: hoodie (pink, not the top's more saturated stripe), pants (grey,
   below the waist), shoes (white, at the feet).
2. Each body vertex (Body material, T pose) casts a ray along its normal (from 3 cm inside: Meshy cloth that hugs the
   skin can sit just inside ours) and takes the first outward-facing hit on that garment within reach (on the chest
   front the hoodie must be >= 0.9 cm out: closer pink is the top's stripe). A face is
   kept when at least 3 of its corners hit; small islands are dropped and pinholes filled.
   Shoes: the body's feet (below 12 cm) capped, voxel-remeshed and smoothed into closed shoe-like volumes (the toes
   would crumple under projection, and Meshy's sneaker surface is too holed to cut out), pushed out onto the Meshy
   sneaker the same way, collapse-decimated to XOX_SHOE_TRIS, kept 0.3 cm outside the foot; body_index = nearest foot
   vertex. The pants hem is pushed 0.4 cm outside the shoes.
3. Relax + reproject (XOX_OUTFIT_RELAX rounds): Laplacian smoothing of the garment, then each vertex snaps back onto
   the garment surface (nearest point within 1.5 cm; only vertices that hit), so Meshy's fold noise does not crumple
   the quads. Vertices that never hit (filled holes: shoulder tops stand out of Meshy's hoodie; pants under the hoodie)
   are carried by their neighbours' smoothed displacement.
Writes <out_dir>/<name>_T.blend (objects <name>_Hoodie/_Pants/_Shoes with an int attribute `body_index` and a vertex
colour `meshy` sampled from the Meshy texture), <name>_T.json and preview renders <name>_T_{front,side,back,34}.png.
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xox_hood  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, STREET, OUT = argv[0], argv[1], argv[2]
NAME = argv[3] if len(argv) > 3 else "C001_Street"
RELAX = int(os.environ.get("XOX_OUTFIT_RELAX", 8))
rep = {"source": os.path.basename(STREET)}

# garment: reach (cm) along the body normal, minimum offset, kept body height range (z, T pose)
GARMENTS = {
    "Hoodie": {"reach": 14.0, "clear": 0.5, "z": (80.0, 142.0), "depth": 6.0, "smooth": 8},
    "Pants": {"reach": 16.0, "clear": 0.4, "z": (3.0, 100.0)},
}
SHOE_TRIS = int(os.environ.get("XOX_SHOE_TRIS", 2400))   # both shoes
SHOE_TOP = 12.0                                           # foot proxy: body faces below this height (cm)
DEPTH = 3.0          # rays start this far inside the body: Meshy cloth that hugs the skin can sit just inside ours
                     # (hoodie: 6 cm, Rin's shoulders and upper back stand up to ~5 cm out of the Meshy hoodie)
SHOULDER_SMOOTH = int(os.environ.get("XOX_OUTFIT_SHOULDER_SMOOTH", 12))
CLEAN_MIN, CLEAN_MAX = 0.8, 2.0          # hoodie offset (cm) in the shoulder / collar clean zone
DESPIKE = float(os.environ.get("XOX_OUTFIT_DESPIKE", 1.2))   # cm from the neighbours' median offset
CHEST_DMIN = float(os.environ.get("XOX_OUTFIT_CHEST_DMIN", 0.9))    # on the chest front, pink closer than this is the top's stripe, not the hoodie


# ---------- body (T pose) ----------
bpy.ops.wm.open_mainfile(filepath=SRC)
sc = bpy.context.scene
for o in [o for o in bpy.data.objects if o.name.startswith(("TGT_", "SRC_")) or o.name == "body"]:
    bpy.data.objects.remove(o)
body = next(o for o in bpy.data.objects if o.name.endswith("_Base_T"))
bme = body.data
nV = len(bme.vertices)
BV = np.zeros(nV * 3)
bme.vertices.foreach_get("co", BV)
BV = BV.reshape(-1, 3) @ np.array(body.matrix_world)[:3, :3].T + np.array(body.matrix_world)[:3, 3]
BN = np.zeros(nV * 3)
bme.vertices.foreach_get("normal", BN)
BN = BN.reshape(-1, 3)
BF = [list(p.vertices) for p in bme.polygons]
BFM = np.array([p.material_index for p in bme.polygons])
body_slot = [i for i, m in enumerate(bme.materials) if m and m.name.endswith("_Body")][0]
UVB = np.zeros(len(bme.loops) * 2)
bme.uv_layers["UVMap"].data.foreach_get("uv", UVB)
UVB = UVB.reshape(-1, 2)
face_loops = [list(p.loop_indices) for p in bme.polygons]

# vertex adjacency (body)
nbrs = [set() for _ in range(nV)]
for f in BF:
    for a, b in zip(f, f[1:] + f[:1]):
        nbrs[a].add(b)
        nbrs[b].add(a)
nbrs = [np.array(sorted(s)) for s in nbrs]

# ---------- street Meshy ----------
with bpy.data.libraries.load(STREET) as (src, dst):
    dst.objects = ["Body"]
mo = dst.objects[0]
sc.collection.objects.link(mo)
mo.name = "MESHY_Street"
mme = mo.data
nP = len(mme.polygons)
MV = np.zeros(len(mme.vertices) * 3)
mme.vertices.foreach_get("co", MV)
MV = MV.reshape(-1, 3)
MF = np.zeros(nP * 3, np.int64)
mme.polygons.foreach_get("vertices", MF)
MF = MF.reshape(-1, 3)
mi = np.zeros(nP, np.int32)
mme.polygons.foreach_get("material_index", mi)
uv = np.zeros(len(mme.loops) * 2)
mme.uv_layers.active.data.foreach_get("uv", uv)
uv = uv.reshape(-1, 2)
LUV = uv.reshape(nP, 3, 2)                     # triangles only (Meshy)
cen = MV[MF].mean(1)
tex = []
for m in mme.materials:
    node = next(n for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and
                any(l.to_socket.name == "Base Color" for l in n.outputs[0].links))
    w, h = node.image.size
    tex.append(np.array(node.image.pixels[:], np.float32).reshape(h, w, 4)[..., :3])


def sample(fi, bary):
    """Meshy base colour at barycentric bary on face fi (arrays)."""
    u = (LUV[fi] * bary[:, :, None]).sum(1)
    out = np.zeros((len(fi), 3), np.float32)
    for k, t in enumerate(tex):
        m = mi[fi] == k
        h, w = t.shape[:2]
        out[m] = t[(np.clip(u[m, 1], 0, .9999) * h).astype(int), (np.clip(u[m, 0], 0, .9999) * w).astype(int)]
    return out


fcol = sample(np.arange(nP), np.full((nP, 3), 1 / 3))
mx, mn = fcol.max(1), fcol.min(1)
sat = (mx - mn) / np.maximum(mx, 1e-6)
r, g, b = fcol.T
hue = np.degrees(np.arctan2(np.sqrt(3) * (g - b), 2 * r - g - b)) % 360
z = cen[:, 2]
pink = ((hue > 320) | (hue < 5)) & (sat > 0.2) & (mx > 0.3)
stripe = pink & (sat > 0.47) & (hue < 339.5)
CLASS = {
    "Hoodie": pink & ~stripe & (z > 78),
    "Pants": (sat < 0.16) & (mx > 0.16) & (mx < 0.58) & (z < 102) & (z > 2) & ~((z < 16) & (sat < 0.04) & (mx > 0.25)),
    # shoes: neutral white/grey (the pants' grey is slightly blue, saturation ~0.06); the shaded uppers are dark too
    "Shoes": (z < 16) & (((sat < 0.04) & (mx > 0.25)) | ((sat < 0.16) & (mx >= 0.58))) | ((sat < 0.16) & (z < 2.5)),
}
rep["meshy_faces"] = {k: int(v.sum()) for k, v in CLASS.items()}
rep["meshy_faces"]["total"] = nP


def bary_of(p, tri):
    a, b_, c = tri
    v0, v1, v2 = b_ - a, c - a, p - a
    d00, d01, d11 = v0 @ v0, v0 @ v1, v1 @ v1
    d20, d21 = v2 @ v0, v2 @ v1
    den = d00 * d11 - d01 * d01
    if abs(den) < 1e-12:
        return np.array([1 / 3, 1 / 3, 1 / 3])
    v = (d11 * d20 - d01 * d21) / den
    w = (d00 * d21 - d01 * d20) / den
    return np.clip(np.array([1 - v - w, v, w]), 0, 1)


def smooth01(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def smooth_field(F, verts, fixed, iters):
    """Average F over vertex neighbours within `verts` (set mask), keeping `fixed` rows."""
    F = F.copy()
    for _ in range(iters):
        G = F.copy()
        for i in np.where(verts & ~fixed)[0]:
            nb = nbrs[i][verts[nbrs[i]]]
            if len(nb):
                G[i] = F[nb].mean(0)
        F = G
    return F


fadj = {}
for fi_, f in enumerate(BF):
    for a, b_ in zip(f, f[1:] + f[:1]):
        fadj.setdefault((min(a, b_), max(a, b_)), []).append(fi_)
fn_all = [[] for _ in BF]
for fl in fadj.values():
    if len(fl) == 2:
        fn_all[fl[0]].append(fl[1])
        fn_all[fl[1]].append(fl[0])
objs, GEO = {}, {}
for gname, cfg in GARMENTS.items():
    sel = np.where(CLASS[gname])[0]
    gtri = MF[sel]
    gbvh = BVHTree.FromPolygons([Vector(v) for v in MV], gtri.tolist(), all_triangles=True)
    reach, clear = cfg["reach"], cfg["clear"]
    zlo, zhi = cfg["z"]
    # candidate body vertices: Body slot, in the height band
    bodyv = np.zeros(nV, bool)
    for f, m in zip(BF, BFM):
        if m == body_slot:
            bodyv[f] = True
    cand = bodyv & (BV[:, 2] > zlo) & (BV[:, 2] < zhi)
    hit = np.zeros(nV, bool)
    HP = BV.copy()
    HF = np.full(nV, -1)
    for i in np.where(cand)[0]:
        n = Vector(BN[i])
        depth = cfg.get("depth", DEPTH)
        bx, by, bz = BV[i]
        dmin = CHEST_DMIN if (gname == "Hoodie" and abs(bx) < 13 and by < 0 and 110 < bz < 136 and BN[i, 1] < -0.3) \
            else -depth
        dirs = [n]
        if gname == "Hoodie" and by < -3 and abs(bx) < 22 and 85 < bz < 138:
            dirs.append(Vector((0, -1, 0)))   # the open front's lapels hang straight down, past the abdomen's normals
        for dv in dirs:
            o = Vector(BV[i]) - dv * depth
            travelled = 0.0
            for _ in range(4):
                loc, hn, fi, d = gbvh.ray_cast(o, dv, reach + depth - travelled)
                if loc is None:
                    break
                travelled += d
                off = travelled - depth
                if hn.dot(dv) > 0.15 and off >= dmin:
                    hit[i], HP[i], HF[i] = True, np.array(loc), sel[fi]
                    break
                o = loc + dv * 0.01
                travelled += 0.01
            if hit[i]:
                break
    # faces: >= 3 corners hit
    keep = np.array([m == body_slot and sum(hit[v] for v in f) >= min(3, len(f)) for f, m in zip(BF, BFM)])
    if gname == "Pants":
        # Meshy has no pants surface under the hoodie's hem: fill up to the waistline, per 15-degree sector round the
        # pelvis (waist = highest pants hit in that sector above 80 cm, torso only)
        th = (np.degrees(np.arctan2(BV[:, 1], BV[:, 0])) % 360 // 15).astype(int)
        tors = (np.abs(BV[:, 0]) < 22) & (BV[:, 2] > 80)
        hz = [BV[hit & tors & (th == k), 2] for k in range(24)]
        waist = np.array([h_.max() if len(h_) else np.nan for h_ in hz])
        waist = np.where(np.isnan(waist), np.nanmedian(waist), waist)
        rep["pants_waist_cm_min_max"] = [round(float(waist.min()), 1), round(float(waist.max()), 1)]
        fc = np.array([BV[f].mean(0) for f in BF])
        fth = (np.degrees(np.arctan2(fc[:, 1], fc[:, 0])) % 360 // 15).astype(int)
        keep |= (BFM == body_slot) & (np.abs(fc[:, 0]) < 22) & (fc[:, 2] > 80) & (fc[:, 2] <= waist[fth])
    # fill pinholes / drop specks by face adjacency
    fn = fn_all
    if gname == "Hoodie":
        # holes: body faces in the hoodie's band that miss (shoulder tops stand out of Meshy's hoodie, the hood lump
        # hides the upper back) are filled when their uncovered patch does not reach an opening (front of the chest,
        # neck, below the hem, hands)
        fc = np.array([BV[f].mean(0) for f in BF])
        band = (BFM == body_slot) & (fc[:, 2] > zlo) & (fc[:, 2] < zhi)
        opening = (~band) | ((fc[:, 1] < -3) & (np.abs(fc[:, 0]) < 14) & (fc[:, 2] > 85)) | (np.abs(fc[:, 0]) > 59)
        seen = np.zeros(len(BF), bool)
        filled = 0
        for s0 in np.where(band & ~keep)[0]:
            if seen[s0]:
                continue
            st, comp, opn = [s0], [], False
            seen[s0] = True
            while st:
                k = st.pop()
                comp.append(k)
                for j in fn_all[k]:
                    if keep[j]:
                        continue
                    if opening[j]:
                        opn = True
                        continue
                    if not seen[j]:
                        seen[j] = True
                        st.append(j)
            if not opn:
                keep[comp] = True
                filled += len(comp)
        rep["hoodie_holes_filled_faces"] = filled
    for _ in range(4):
        cnt = np.array([sum(keep[j] for j in fn[k]) for k in range(len(BF))])
        deg = np.array([len(fn[k]) for k in range(len(BF))])
        keep = (keep & (cnt >= 2)) | (~keep & (BFM == body_slot) & (cnt >= deg - 1) & (deg >= 3))
    # connected components: keep ones >= 2% of the garment's faces
    comp = -np.ones(len(BF), int)
    sizes = []
    for s in np.where(keep)[0]:
        if comp[s] >= 0:
            continue
        stack, c = [s], len(sizes)
        comp[s] = c
        n_ = 0
        while stack:
            k = stack.pop()
            n_ += 1
            for j in fn[k]:
                if keep[j] and comp[j] < 0:
                    comp[j] = c
                    stack.append(j)
        sizes.append(n_)
    sizes = np.array(sizes)
    big = set(np.where(sizes >= 0.02 * sizes.sum())[0])
    keep &= np.array([comp[k] in big for k in range(len(BF))])
    faces = np.where(keep)[0]
    gv = np.zeros(nV, bool)
    for k in faces:
        gv[BF[k]] = True
    # displacement: hits fixed, others carried by neighbours
    D = np.where(hit[:, None], HP - BV, 0.0)
    D = smooth_field(D, gv, hit & gv, 40)
    P = BV + D
    # relax + reproject onto the garment surface
    for _ in range(RELAX):
        Q = P.copy()
        for i in np.where(gv)[0]:
            nb = nbrs[i][gv[nbrs[i]]]
            if len(nb) >= 2:
                Q[i] = 0.5 * P[i] + 0.5 * P[nb].mean(0)
        for i in np.where(gv & hit)[0]:                      # filled vertices follow their neighbours only
            loc, hn, fi, d = gbvh.find_nearest(Vector(Q[i]), 1.5)
            if loc is not None:
                Q[i] = np.array(loc)
                HF[i] = sel[fi]
        P = Q
    # despike: an offset far from its neighbours' median (stray hits on Meshy's hood lump / folds) takes the median,
    # then a gentle smoothing of the offset field (clean cel bands; big folds survive)
    D = P - BV
    nsp = 0
    for _ in range(3):
        for i in np.where(gv)[0]:
            nb = nbrs[i][gv[nbrs[i]]]
            if len(nb) >= 3:
                med = np.median(D[nb], axis=0)
                if np.linalg.norm(D[i] - med) > DESPIKE:
                    D[i] = med
                    nsp += 1
    for _ in range(cfg.get("smooth", 2)):
        G = D.copy()
        for i in np.where(gv)[0]:
            nb = nbrs[i][gv[nbrs[i]]]
            if len(nb) >= 2:
                G[i] = 0.5 * D[i] + 0.5 * D[nb].mean(0)
        D = G
    if gname == "Hoodie":
        # shoulder caps and collar: Meshy is unreliable there (its sleeve tops sit inside Rin's shoulders, its collar
        # is a crumpled lump under the head), and big noisy offsets rotate badly on the way to the bind pose. There
        # the hoodie becomes a clean even layer: offset along the body normal = the smoothed normal offset, clamped to
        # 0.8-2.0 cm, blended in by a feathered zone weight (shoulders |x| 8-36 cm above 118 cm; collar within 13 cm
        # of the neck axis above 132 cm, not the hood's lapel line)
        ax = np.abs(BV[:, 0])
        w_sh = smooth01((ax - 6) / 4) * (1 - smooth01((ax - 36) / 8)) * smooth01((BV[:, 2] - 116) / 6)
        w_nk = (1 - smooth01((np.hypot(BV[:, 0], BV[:, 1]) - 11) / 4)) * smooth01((BV[:, 2] - 130) / 4)
        wz = np.maximum(w_sh, w_nk) * gv
        on = (D * BN).sum(1)
        on_s = smooth_field(on[:, None], gv, np.zeros(nV, bool), 10)[:, 0]
        Dn = BN * np.clip(on_s, CLEAN_MIN, CLEAN_MAX)[:, None]
        D = D * (1 - wz[:, None]) + Dn * wz[:, None]
        zone = gv & (wz > 0)
        for _ in range(SHOULDER_SMOOTH):
            G = D.copy()
            for i in np.where(zone)[0]:
                nb = nbrs[i][gv[nbrs[i]]]
                if len(nb) >= 2:
                    G[i] = D[i] + wz[i] * (D[nb].mean(0) - D[i])
            D = G
        rep["hoodie_clean_zone_vertices"] = int((wz > 0.5).sum())
    P = BV + D
    rep[f"{gname}_despiked"] = nsp
    # clearance: never inside the body's own offset (pushed out along the body normal)
    out_d = ((P - BV) * BN).sum(1)
    low = gv & (out_d < clear)
    P[low] += BN[low] * (clear - out_d[low])[:, None]
    if gname == "Hoodie":
        # the open front's edge follows the body quads (a sawtooth): snap it to Meshy's lapel line. x_edge(z) = the
        # inner edge of Meshy's front hoodie faces per 2 cm band (3rd percentile of |x|, per side, smoothed); boundary
        # vertices of the opening go onto it, other front vertices are kept outside it
        zb = np.arange(84, 142, 2.0)
        fr = CLASS["Hoodie"] & (cen[:, 1] < -4)
        xe = {}
        for sgn in (1, -1):
            e = []
            for z0 in zb:
                m = fr & (np.abs(cen[:, 2] - z0) < 1.0) & (np.sign(cen[:, 0]) == sgn)
                e.append(np.percentile(np.abs(cen[m, 0]), 3) if m.sum() > 20 else np.nan)
            e = np.array(e)
            e = np.where(np.isnan(e), np.nanmedian(e), e)
            for _ in range(3):
                e[1:-1] = 0.25 * e[:-2] + 0.5 * e[1:-1] + 0.25 * e[2:]
            xe[sgn] = e
        rep["lapel_edge_cm"] = {"z": zb[::4].tolist(), "x_left": np.round(xe[1][::4], 1).tolist(),
                                "x_right": np.round(-xe[-1][::4], 1).tolist()}
        ecount = {}
        for k in faces:
            f = BF[k]
            for a, b_ in zip(f, f[1:] + f[:1]):
                key = (min(a, b_), max(a, b_))
                ecount[key] = ecount.get(key, 0) + 1
        bnd = np.zeros(nV, bool)
        for (a, b_), c in ecount.items():
            if c == 1:
                bnd[a] = bnd[b_] = True
        front = gv & (BV[:, 1] < -2) & (np.abs(BV[:, 0]) < 20) & (BV[:, 2] > 84) & (BV[:, 2] < 140)
        nsn = 0
        for i in np.where(front)[0]:
            sgn = 1 if P[i, 0] >= 0 else -1
            x_e = np.interp(P[i, 2], zb, xe[sgn])
            if bnd[i] or abs(P[i, 0]) < x_e:
                P[i, 0] = sgn * x_e
                nsn += 1
        rep["lapel_vertices_snapped"] = nsn
    GEO[gname] = dict(faces=faces, gv=gv, P=P, gbvh=gbvh, sel=sel, hit=hit, cand=cand, big=big)

# ---------- layering: hoodie outside the pants (same body vertex, offset along its normal) ----------
GAP = 0.5
for outer, inner in (("Hoodie", "Pants"),):
    o_, i_ = GEO[outer], GEO[inner]
    both = o_["gv"] & i_["gv"]
    oo = ((o_["P"] - BV) * BN).sum(1)
    io = ((i_["P"] - BV) * BN).sum(1)
    push = both & (oo < io + GAP)
    o_["P"][push] += BN[push] * (io + GAP - oo)[push][:, None]
    rep[f"layer_{outer}_over_{inner}"] = {"shared_vertices": int(both.sum()), "pushed": int(push.sum())}

for gname in GARMENTS:
    faces, gv, P, gbvh, sel, hit, cand, big = (GEO[gname][k] for k in
                                               ("faces", "gv", "P", "gbvh", "sel", "hit", "cand", "big"))
    # build the object (garment vertex k <- body vertex vmap[k])
    vmap = np.where(gv)[0]
    inv = -np.ones(nV, int)
    inv[vmap] = np.arange(len(vmap))
    me = bpy.data.meshes.new(f"{NAME}_{gname}")
    me.from_pydata(P[vmap].tolist(), [], [[int(inv[v]) for v in BF[k]] for k in faces])
    me.update()
    att = me.attributes.new("body_index", "INT", "POINT")
    att.data.foreach_set("value", vmap.astype(np.int32))
    # body UVs carried (repacked per garment later)
    uvl = me.uv_layers.new(name="UVMap")
    luv = np.concatenate([UVB[face_loops[k]] for k in faces])
    uvl.data.foreach_set("uv", luv.ravel())
    # Meshy colour per vertex (nearest garment texel)
    colv = np.zeros((len(vmap), 4), np.float32)
    colv[:, 3] = 1
    for j, i in enumerate(vmap):
        loc, hn, fi, d = gbvh.find_nearest(Vector(P[i]), 5.0)
        if loc is None:
            continue
        f = sel[fi]
        colv[j, :3] = sample(np.array([f]), bary_of(np.array(loc), MV[MF[f]])[None])[0]
    ca = me.color_attributes.new("meshy", "FLOAT_COLOR", "POINT")
    ca.data.foreach_set("color", colv.ravel())
    ob = bpy.data.objects.new(f"{NAME}_{gname}", me)
    sc.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    objs[gname] = ob
    off = np.linalg.norm(P[vmap] - BV[vmap], axis=1)
    rep[gname] = {"body_vertices_hit": int((hit & cand).sum()), "candidates": int(cand.sum()),
                  "faces": int(len(faces)), "vertices": int(len(vmap)),
                  "triangles": int(sum(len(BF[k]) - 2 for k in faces)),
                  "offset_cm_p50_p95_max": [round(float(x), 2) for x in np.percentile(off, [50, 95, 100])],
                  "components": int(len(big))}
    print("[XOX]", gname, rep[gname], flush=True)

# ---------- hood (director 2026-12-14: a real hood instead of Meshy's bump; see xox_hood.py). Built here only to
# reserve its UV space; outfit_to_bind.py rebuilds it on the bind-pose hoodie (same grid, same vertex order).
hoodie = objs["Hoodie"]
hbvh = BVHTree.FromObject(hoodie, bpy.context.evaluated_depsgraph_get())
hidx = np.zeros(len(hoodie.data.vertices), np.int32)
hoodie.data.attributes["body_index"].data.foreach_get("value", hidx)
HVc = np.array([tuple(v.co) for v in hoodie.data.vertices])
HP_, hhits, miss = xox_hood.grid(hbvh, HVc, [list(p_.vertices) for p_ in hoodie.data.polygons])
hbi = [int(hidx[int(np.argmin(((HVc - q) ** 2).sum(1)))]) for q in hhits]
hfaces = xox_hood.faces()
hme = bpy.data.meshes.new(f"{NAME}_Hood")
hme.from_pydata(HP_.tolist(), [], hfaces)
hme.update()
# winding: outward (away from the neck axis)
hcen = np.array([HP_[f].mean(0) for f in hfaces])
fl = sum(1 for p_, c_ in zip(hme.polygons, hcen) if Vector(p_.normal).dot(Vector((c_[0], c_[1], 0))) < 0)
if fl > len(hfaces) / 2:
    hme.flip_normals()
hme.attributes.new("body_index", "INT", "POINT").data.foreach_set("value", np.array(hbi, np.int32))
hcolv = np.tile(np.array([[0.91, 0.56, 0.63, 1.0]], np.float32), (len(HP_), 1))
hme.color_attributes.new("meshy", "FLOAT_COLOR", "POINT").data.foreach_set("color", hcolv.ravel())
hme.uv_layers.new(name="UVMap")
for p_ in hme.polygons:
    p_.use_smooth = True
hood = bpy.data.objects.new(f"{NAME}_Hood", hme)
sc.collection.objects.link(hood)
objs["Hood"] = hood
rep["Hood"] = {"triangles": 2 * len(hfaces), "vertices": len(HP_), "rays_missed": miss,
               "theta_deg": xox_hood.THETA, "drape_bottom_cm": xox_hood.DRAPE_BOT, "roll_cm": xox_hood.ROLL}
print("[XOX] Hood", rep["Hood"], flush=True)

# ---------- shoes: a closed, smoothed foot proxy pushed out onto the Meshy sneaker (the body foot's toes crumple when
# projected, and Meshy's sneaker surface is too holed to cut out directly)
sel = np.where(CLASS["Shoes"])[0]
sbvh = BVHTree.FromPolygons([Vector(v) for v in MV], MF[sel].tolist(), all_triangles=True)


def apply_mod(o, m):
    with bpy.context.temp_override(object=o, active_object=o, selected_editable_objects=[o]):
        bpy.ops.object.modifier_apply(modifier=m.name)


bm = bmesh.new()
vmap_ = {}
for f, m_ in zip(BF, BFM):
    if m_ == body_slot and (BV[f, 2] < SHOE_TOP).all():
        vs = []
        for k in f:
            if k not in vmap_:
                vmap_[k] = bm.verts.new(BV[k])
            vs.append(vmap_[k])
        bm.faces.new(vs)
bmesh.ops.holes_fill(bm, edges=bm.edges, sides=0)       # cap the ankle opening: closed feet
sme = bpy.data.meshes.new(f"{NAME}_Shoes")
bm.to_mesh(sme)
bm.free()
shoes = bpy.data.objects.new(f"{NAME}_Shoes", sme)
sc.collection.objects.link(shoes)
m = shoes.modifiers.new("vox", "REMESH")
m.mode, m.voxel_size = "VOXEL", 0.5
apply_mod(shoes, m)
m = shoes.modifiers.new("sm", "SMOOTH")
m.factor, m.iterations = 1.0, 12                         # toes merge into one shoe-like volume
apply_mod(shoes, m)
sm_ = shoes.data
SV = np.array([tuple(v.co) for v in sm_.vertices])
SN = np.array([tuple(v.normal) for v in sm_.vertices])
snb = [set() for _ in SV]
for e in sm_.edges:
    a, b_ = e.vertices
    snb[a].add(b_)
    snb[b_].add(a)
snb = [np.array(sorted(x)) for x in snb]
shit = np.zeros(len(SV), bool)
SH = SV.copy()
for k in range(len(SV)):
    n = Vector(SN[k])
    o = Vector(SV[k]) - n * 2.0
    t = 0.0
    for _ in range(4):
        loc, hn, fi, d = sbvh.ray_cast(o, n, 8.0 - t)
        if loc is None:
            break
        t += d
        if hn.dot(n) > 0.15:
            shit[k], SH[k] = True, np.array(loc)
            break
        o, t = loc + n * 0.01, t + 0.01
D = np.where(shit[:, None], SH - SV, 0.0)
for _ in range(30):                                       # carry misses by the neighbours' displacement
    G = D.copy()
    for k in np.where(~shit)[0]:
        if len(snb[k]):
            G[k] = D[snb[k]].mean(0)
    D = G
SP = SV + D
for _ in range(6):                                        # relax + reproject
    Q = SP.copy()
    for k in range(len(SP)):
        if len(snb[k]):
            Q[k] = 0.5 * SP[k] + 0.5 * SP[snb[k]].mean(0)
    for k in range(len(SP)):
        loc, hn, fi, d = sbvh.find_nearest(Vector(Q[k]), 2.0)
        if loc is not None and shit[k]:
            Q[k] = np.array(loc)
    SP = Q
sm_.vertices.foreach_set("co", SP.ravel())
sm_.update()
m = shoes.modifiers.new("calm", "LAPLACIANSMOOTH")         # calm Meshy's lace / stitch noise: clean cel bands
m.iterations, m.lambda_factor, m.use_volume_preserve = 6, 0.6, True
apply_mod(shoes, m)
shoe_hit_frac = float(shit.mean())
dec = shoes.modifiers.new("dec", "DECIMATE")
dec.decimate_type = "COLLAPSE"
dec.ratio = min(1.0, SHOE_TRIS / max(sum(len(p_.vertices) - 2 for p_ in sm_.polygons), 1))
dec.use_collapse_triangulate = True
apply_mod(shoes, dec)
islands = []
SP = np.array([tuple(v.co) for v in shoes.data.vertices])
# outside the body's foot by 0.3 cm (pushed along the nearest foot normal)
footv = np.where((BV[:, 2] < 18))[0]
fbvh = BVHTree.FromPolygons([Vector(v) for v in BV], [f for f, m_ in zip(BF, BFM) if m_ == body_slot and
                                                       (BV[f, 2] < 18).all()])
for k in range(len(SP)):
    loc, n_, fi, d = fbvh.find_nearest(Vector(SP[k]), 10.0)
    if loc is None:
        continue
    o_ = (Vector(SP[k]) - loc).dot(n_)
    if o_ < 0.3:
        SP[k] += np.array(n_) * (0.3 - o_)
shoes.data.vertices.foreach_set("co", SP.ravel())
# body_index = nearest body foot vertex (its weights: foot / ball)
d2 = ((SP[:, None, :] - BV[footv][None, :, :]) ** 2).sum(2)
sidx = footv[d2.argmin(1)].astype(np.int32)
shoes.data.attributes.new("body_index", "INT", "POINT").data.foreach_set("value", sidx)
colv = np.zeros((len(SP), 4), np.float32)
colv[:, 3] = 1
for k in range(len(SP)):
    loc, hn, fi, d = sbvh.find_nearest(Vector(SP[k]), 3.0)
    if loc is not None:
        f = sel[fi]
        colv[k, :3] = sample(np.array([f]), bary_of(np.array(loc), MV[MF[f]])[None])[0]
shoes.data.color_attributes.new("meshy", "FLOAT_COLOR", "POINT").data.foreach_set("color", colv.ravel())
shoes.data.uv_layers.new(name="UVMap")
for p_ in shoes.data.polygons:
    p_.use_smooth = True
objs["Shoes"] = shoes
rep["Shoes"] = {"meshy_faces": int(len(sel)), "triangles": len(shoes.data.polygons), "vertices": len(SP),
                "proxy_vertices_hit": round(shoe_hit_frac, 3)}
# pants hem over the shoes: pants vertices near/inside a shoe pushed out along the shoe's normal (0.4 cm)
pants = objs["Pants"]
PP = np.array([tuple(v.co) for v in pants.data.vertices])
shbvh = BVHTree.FromObject(shoes, bpy.context.evaluated_depsgraph_get())
npush = 0
for k in np.where(PP[:, 2] < 18)[0]:
    loc, n_, fi, d = shbvh.find_nearest(Vector(PP[k]), 4.0)
    if loc is None:
        continue
    o_ = (Vector(PP[k]) - loc).dot(n_)
    if o_ < 0.4:
        PP[k] += np.array(n_) * (0.4 - o_)
        npush += 1
pants.data.vertices.foreach_set("co", PP.ravel())
pants.data.update()
rep["layer_Pants_over_Shoes"] = {"pushed": npush}
print("[XOX] Shoes", rep["Shoes"], flush=True)

rep["triangles_total"] = sum(rep[g]["triangles"] for g in ("Hoodie", "Hood", "Pants", "Shoes"))


# ---------- previews: Meshy colours on the garments over the grey body ----------
sc.render.engine = "BLENDER_WORKBENCH"
sh = sc.display.shading
sh.light, sh.show_cavity = "STUDIO", False
sh.color_type = "VERTEX"
for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_render = o.name not in [x.name for x in objs.values()] and o != body
if body.data.color_attributes.get("meshy") is None:
    ca = body.data.color_attributes.new("meshy", "FLOAT_COLOR", "POINT")
    ca.data.foreach_set("color", np.tile([0.75, 0.7, 0.68, 1.0], nV).astype(np.float32))
for o in list(objs.values()) + [body]:
    o.data.color_attributes.active_color = o.data.color_attributes["meshy"]
    o.data.color_attributes.render_color_index = o.data.color_attributes.active_color_index
mo.hide_render = True
sc.render.resolution_x, sc.render.resolution_y = 1000, 1000
cam = sc.camera or bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
if cam.name not in sc.collection.objects:
    sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = "ORTHO"
cam.data.ortho_scale = 175
for view, loc, tgt, osc in (("front", (0, -600, 85), (0, 0, 85), 175), ("side", (600, 0, 85), (0, 0, 85), 175),
                            ("back", (0, 600, 85), (0, 0, 85), 175), ("34", (420, -420, 95), (0, 0, 85), 175),
                            ("chest", (150, -400, 118), (0, 0, 115), 60), ("feet", (120, -300, 40), (0, 0, 10), 50),
                            ("hood", (250, 350, 150), (0, 0, 132), 60), ("hood_side", (400, 0, 132), (0, 0, 132), 60)):
    cam.data.ortho_scale = osc
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(OUT, f"{NAME}_T_{view}.png")
    bpy.ops.render.render(write_still=True)
bpy.data.objects.remove(mo)
sc.unit_settings.scale_length = 0.01
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{NAME}_T.blend"))
json.dump(rep, open(os.path.join(OUT, f"{NAME}_T.json"), "w"), indent=1)
print("[XOX] street outfit:", json.dumps(rep))
