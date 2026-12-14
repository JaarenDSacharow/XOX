"""6.6 S2: the C001 street outfit shells -> one skinned mesh in the Fighter bind pose, textured, exported to FBX.

  blender -b --python Tools/blender/outfit_to_bind.py -- <work>/C001_Street_T.blend <work>/C001_Fight_face.blend \
      <C001_Street_meshy_v2.blend> <03_Export>/SK_C001_Outfit_Street.fbx [name]

1. UVs: each piece (hoodie, hood, pants, shoes) smart-projected, joined into one mesh (face attribute `part`),
   islands packed into one 4K map (one material slot, MI_<name>_Outfit: the body has 5, the limit is 6).
2. BaseColor baked in the T pose from the street Meshy model (Cycles, selected-to-active, short rays). Texels whose
   colour does not belong to their piece (pants under the hoodie hem catch the hoodie; the hood catches Meshy's hair
   lump) take the piece's median colour. -> <work>/textures/T_<name>_Outfit_BC.png
3. T -> bind: every hoodie/hood/pants vertex rides its body vertex (`body_index`): offset carried by the body's local
   frame (normal + edge tangent) from the T body (<work>'s Base_T) to the bind body (C001_Fight_face.blend); shoes
   move rigidly with each foot (Kabsch); the hood is rebuilt on the finished bind-pose hoodie (xox_hood.py). The hoodie and hood above the chest are relaxed in the
   bind pose (the shoulders fold as the arms come down; an even offset on a fold crumples). Then clearance along the bind normals (hoodie and hood
   0.5 cm, pants 0.4 cm) and the hoodie kept 0.5 cm outside the pants.
4. Weights: each vertex copies its body vertex's weights (the body's MakeHuman weights; shoes: nearest foot vertex).
5. Export: armature `root` + SK_<name>_Outfit (same FBX settings as the body), <work>/<name>_A.blend, <name>_A.json,
   renders <work>/<name>_A_{front,34,back,side}.png (outfit textured over the fight body).
"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xox_hood  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
TBL, FACE, STREET, FBX = argv[:4]
NAME = argv[4] if len(argv) > 4 else "C001_Street"
WORK = os.path.dirname(os.path.abspath(TBL))
TEXD = os.path.join(WORK, "textures")
os.makedirs(TEXD, exist_ok=True)
RES = int(os.environ.get("XOX_OUTFIT_RES", 4096))
PARTS = ["Hoodie", "Hood", "Pants", "Shoes"]
CLEAR = {"Hoodie": 0.5, "Hood": 0.5, "Pants": 0.4}
RELAX_A = int(os.environ.get("XOX_OUTFIT_RELAX_A", 6))
rep = {"res": RES}

# ---------- bind body (face.blend) ----------
bpy.ops.wm.open_mainfile(filepath=FACE)
sc = bpy.context.scene
arm = bpy.data.objects["root"]
fbody = bpy.data.objects[next(o.name for o in bpy.data.objects if o.name.endswith("_Body") and o.type == "MESH")]
bm_ = fbody.data
nV = len(bm_.vertices)
BA = np.array([tuple(fbody.matrix_world @ v.co) for v in bm_.vertices])
gnames = {g.index: g.name for g in fbody.vertex_groups}
BW = [[(gnames[g.group], g.weight) for g in v.groups if g.weight > 1e-4] for v in bm_.vertices]
BF = [list(p.vertices) for p in bm_.polygons]
nbr = [set() for _ in range(nV)]
for f in BF:
    for a, b in zip(f, f[1:] + f[:1]):
        nbr[a].add(b)
        nbr[b].add(a)
nb0 = np.array([min(s) if s else i for i, s in enumerate(nbr)])


def vnormals(V):
    N = np.zeros_like(V)
    for f in BF:
        p = V[f]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        if len(f) == 4:
            n = n + np.cross(p[2] - p[0], p[3] - p[0])
        N[f] += n
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)


def frames(V):
    N = vnormals(V)
    t = V[nb0] - V
    t -= (t * N).sum(1)[:, None] * N
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    b = np.cross(N, t)
    return np.stack([t, b, N], axis=2), N       # columns t, b, n


# ---------- T objects ----------
with bpy.data.libraries.load(TBL) as (src, dst):
    dst.objects = [f"{NAME}_{p}" for p in PARTS] + [n for n in src.objects if n.endswith("_Base_T")]
tobjs = {}
for o in dst.objects:
    sc.collection.objects.link(o)
    tobjs[o.name] = o
bodyT = next(o for n, o in tobjs.items() if n.endswith("_Base_T"))
BT = np.array([tuple(bodyT.matrix_world @ v.co) for v in bodyT.data.vertices])
assert len(BT) == nV, "T body and bind body differ in vertex count"
bodyT.hide_render = True

# ---------- 1. UVs, join ----------
pieces = []
for k, p in enumerate(PARTS):
    o = tobjs[f"{NAME}_{p}"]
    o.data.attributes.new("part", "INT", "FACE").data.foreach_set("value", np.full(len(o.data.polygons), k, np.int32))
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.002, area_weight=0.0,
                             scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    if p == "Hood":
        # the hood is a regular grid (xox_hood): ONE island laid out from it (v = arc length down each column, u =
        # arc length around at mid-height); smart-project cut its hem into a dozen islands of a few texels each,
        # and the painted seam line came out in dashes
        G = np.array([tuple(v.co) for v in o.data.vertices]).reshape(xox_hood.NS, xox_hood.NT, 3)
        Vc = np.vstack([np.zeros((1, xox_hood.NT)), np.cumsum(np.linalg.norm(np.diff(G, axis=0), axis=2), axis=0)])
        mid = G[xox_hood.NS // 2]
        Uc = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(mid, axis=0), axis=1))])
        uvl = o.data.uv_layers.active.data
        for poly in o.data.polygons:
            for li in poly.loop_indices:
                vi = o.data.loops[li].vertex_index
                uvl[li].uv = (Uc[vi % xox_hood.NT] / 100.0, Vc[vi // xox_hood.NT, vi % xox_hood.NT] / 100.0)
    pieces.append(o)
bpy.ops.object.select_all(action="DESELECT")
for o in pieces:
    o.select_set(True)
bpy.context.view_layer.objects.active = pieces[0]
bpy.ops.object.join()
out = pieces[0]
out.name = out.data.name = f"SK_{NAME}_Outfit"
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.select_all(action="SELECT")
bpy.ops.uv.average_islands_scale()                      # one texel density for all pieces
bpy.ops.uv.pack_islands(rotate=True, margin=0.004)
bpy.ops.object.mode_set(mode="OBJECT")
me = out.data
nO = len(me.vertices)
part_f = np.zeros(len(me.polygons), np.int32)
me.attributes["part"].data.foreach_get("value", part_f)
bidx = np.zeros(nO, np.int32)
me.attributes["body_index"].data.foreach_get("value", bidx)
part_v = np.zeros(nO, np.int32)
for p in me.polygons:
    part_v[list(p.vertices)] = part_f[p.index]
OT = np.array([tuple(out.matrix_world @ v.co) for v in me.vertices])
rep["vertices"] = nO
rep["triangles"] = {PARTS[k]: int(sum(len(p.vertices) - 2 for p in me.polygons if part_f[p.index] == k))
                    for k in range(len(PARTS))}
rep["triangles"]["total"] = sum(rep["triangles"].values())
_uv = np.zeros(len(me.loops) * 2)
me.uv_layers.active.data.foreach_get("uv", _uv)
_uv = _uv.reshape(-1, 2)
_a3 = _au = 0.0
for p in me.polygons:
    li = list(p.loop_indices)
    for k in range(1, len(li) - 1):
        a, b, c = _uv[li[0]], _uv[li[k]], _uv[li[k + 1]]
        _au += abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])) / 2
    _a3 += p.area
rep["texel_density_px_per_cm"] = round(float(math.sqrt(_au / _a3) * RES), 2)

# ---------- 2. bake BaseColor from the street Meshy (T pose) ----------
mat = bpy.data.materials.new(f"MI_{NAME}_Outfit")
mat.use_nodes = True
me.materials.clear()
me.materials.append(mat)
img = bpy.data.images.new(f"T_{NAME}_Outfit_BC", RES, RES, alpha=True)
img.generated_color = (1, 0, 1, 1)
nt = mat.node_tree
tn = nt.nodes.new("ShaderNodeTexImage")
tn.image = img
nt.nodes.active = tn
with bpy.data.libraries.load(STREET) as (src, dst):
    dst.objects = ["Body"]
meshy = dst.objects[0]
sc.collection.objects.link(meshy)
meshy.hide_render = True
sc.render.engine = "CYCLES"
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dt in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = dt
            prefs.get_devices()
            if any(d.type == dt for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == dt
                sc.cycles.device = "GPU"
                rep["device"] = dt
                break
        except Exception:
            continue
except Exception:
    pass
sc.cycles.samples = 4
bk = sc.render.bake
bk.use_selected_to_active, bk.use_cage = True, False
bk.cage_extrusion, bk.max_ray_distance = 1.2, 2.5
bk.use_pass_direct = bk.use_pass_indirect = False
bk.use_pass_color = True
bpy.ops.object.select_all(action="DESELECT")
meshy.select_set(True)
out.select_set(True)
bpy.context.view_layer.objects.active = out
bpy.ops.object.bake(type="DIFFUSE", margin=0)
BC = np.array(img.pixels[:], np.float32).reshape(RES, RES, 4)


def raster(values_per_face):
    """Per-texel face value (-1 outside islands)."""
    lab = np.full((RES, RES), -1, np.int32)
    uvd = me.uv_layers.active.data
    for p in me.polygons:
        pts = [np.array(uvd[li].uv) * RES for li in p.loop_indices]
        for k in range(1, len(pts) - 1):
            a, b, c = pts[0], pts[k], pts[k + 1]
            x0, x1 = int(max(min(a[0], b[0], c[0]) - 1, 0)), int(min(max(a[0], b[0], c[0]) + 2, RES))
            y0, y1 = int(max(min(a[1], b[1], c[1]) - 1, 0)), int(min(max(a[1], b[1], c[1]) + 2, RES))
            if x1 <= x0 or y1 <= y0:
                continue
            xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
            d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(d) < 1e-12:
                continue
            l1 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / d
            l2 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / d
            inside = (l1 >= -0.02) & (l2 >= -0.02) & (1 - l1 - l2 >= -0.02)
            sub = lab[y0:y1, x0:x1]
            sub[inside] = values_per_face[p.index]
    return lab


def raster_v(vals, face_mask):
    """Per-texel interpolation of a per-vertex value over the faces in face_mask (NaN elsewhere)."""
    out_ = np.full((RES, RES), np.nan, np.float32)
    uvd = me.uv_layers.active.data
    for p in me.polygons:
        if not face_mask[p.index]:
            continue
        li = list(p.loop_indices)
        pts = [np.array(uvd[l].uv) * RES for l in li]
        vv = [vals[me.loops[l].vertex_index] for l in li]
        for k in range(1, len(pts) - 1):
            a, b, c = pts[0], pts[k], pts[k + 1]
            x0, x1 = int(max(min(a[0], b[0], c[0]) - 1, 0)), int(min(max(a[0], b[0], c[0]) + 2, RES))
            y0, y1 = int(max(min(a[1], b[1], c[1]) - 1, 0)), int(min(max(a[1], b[1], c[1]) + 2, RES))
            if x1 <= x0 or y1 <= y0:
                continue
            xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
            d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(d) < 1e-12:
                continue
            l1 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / d
            l2 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / d
            l3 = 1 - l1 - l2
            inside = (l1 >= -0.02) & (l2 >= -0.02) & (l3 >= -0.02)
            sub = out_[y0:y1, x0:x1]
            sub[inside] = (l1 * vv[0] + l2 * vv[k] + l3 * vv[k + 1])[inside]
    return out_


lab = raster(part_f)
rgb = BC[..., :3]
mx, mn = rgb.max(2), rgb.min(2)
sat = (mx - mn) / np.maximum(mx, 1e-6)
hue = np.degrees(np.arctan2(np.sqrt(3) * (rgb[..., 1] - rgb[..., 2]), 2 * rgb[..., 0] - rgb[..., 1] - rgb[..., 2])) % 360
miss = (rgb[..., 0] > 0.95) & (rgb[..., 1] < 0.05) & (rgb[..., 2] > 0.95)      # magenta = no hit
pinkish = ((hue > 318) | (hue < 8)) & (sat > 0.18) & (mx > 0.25)
greyish = (sat < 0.18) & (mx > 0.12) & (mx < 0.65)
white = (sat < 0.12) & (mx > 0.3)
ok_part = {0: pinkish, 1: pinkish, 2: greyish, 3: white}
fixed = {}
for k, okm in ok_part.items():
    m = lab == k
    if PARTS[k] == "Hood":
        okm = np.zeros_like(okm)                 # rebuilt in the bind pose: flat hoodie pink (median below)
    good = m & okm & ~miss
    med = np.median(rgb[good], axis=0) if good.any() else np.array(fixed.get("Hoodie", {}).get("median",
                                                                                            [0.9, 0.55, 0.6]))
    bad = m & ~good
    rgb[bad] = med
    fixed[PARTS[k]] = {"texels": int(m.sum()), "replaced": int(bad.sum()), "median": [round(float(x), 3) for x in med]}
rep["bake_fix"] = fixed
# hood lining: the rim's inner face and the inner half of the lip face the neck, where a real hood shows its lining;
# they take the lining colour (MI_C001_Street_Outfit LiningColor (0.356, 0.093, 0.133) linear, as sRGB)
LINING_SRGB = np.array([0.63, 0.34, 0.40], np.float32)
_hv = sorted({v for p_, k in zip(me.polygons, part_f) if k == PARTS.index("Hood") for v in p_.vertices})
_hv0 = _hv[0]
lin_f = np.zeros(len(me.polygons), np.int32)
for p_, k in zip(me.polygons, part_f):
    if k == PARTS.index("Hood") and max((v - _hv0) // xox_hood.NT for v in p_.vertices) <= xox_hood.LINING_ROWS - 1:
        lin_f[p_.index] = 1
    elif k == PARTS.index("Hood") and min((v - _hv0) // xox_hood.NT for v in p_.vertices) >= xox_hood.HEM_ROW and \
            max(abs(-xox_hood.THETA + ((v - _hv0) % xox_hood.NT) * 2 * xox_hood.THETA / (xox_hood.NT - 1))
                for v in p_.vertices) <= 62.0:                # the U only (over the shoulders the strip is patchy)
        lin_f[p_.index] = 2                                   # the drape's hem strip: seam colour (shaded pink)
# the U's seam line: the hem tucks under the lifted edge (unseen from behind), so the line is painted on the lower
# SEAM_FRAC of the last drape row instead, on the U (|theta| <= 62)
SEAM_FRAC = 0.35
NTh = xox_hood.NT
vrow = np.full(len(me.vertices), -1.0, np.float32)
for v in _hv:
    vrow[v] = (v - _hv0) // NTh
seam_m = np.zeros(len(me.polygons), bool)
for p_, k in zip(me.polygons, part_f):
    if k == PARTS.index("Hood"):
        rs = [(v - _hv0) // NTh for v in p_.vertices]
        th_ = [abs(-xox_hood.THETA + ((v - _hv0) % NTh) * 2 * xox_hood.THETA / (NTh - 1)) for v in p_.vertices]
        if min(rs) == xox_hood.HEM_ROW - 1 and max(th_) <= 62.0:
            seam_m[p_.index] = True
if seam_m.any():
    rv = raster_v(vrow, seam_m)
    sm = rv >= (xox_hood.HEM_ROW - SEAM_FRAC)
    rgb[sm] = np.array(fixed["Hood"]["median"], np.float32) * 0.62
    rep["hood_seam_texels"] = int(sm.sum())
if lin_f.any():
    lr = raster(lin_f)
    rgb[lr == 1] = LINING_SRGB
    rgb[lr == 2] = np.array(fixed["Hood"]["median"], np.float32) * 0.62
    rep["hood_lining_texels"] = int((lr == 1).sum())
    rep["hood_hem_texels"] = int((lr == 2).sum())
# dark streaks: Meshy painted creases into the hoodie (shoulders, collar, sleeves) and the cel lighting draws its own
# shadows over them. Above the pocket line (T-pose z > STREAK_Z), hoodie texels much darker than their surroundings
# (value < STREAK_K x the local mean of the hoodie's non-dark texels, box radius STREAK_R px) take that local colour.
# The pocket and hem seams below stay.
STREAK_Z = float(os.environ.get("XOX_OUTFIT_STREAK_Z", 100.0))
STREAK_K = float(os.environ.get("XOX_OUTFIT_STREAK_K", 0.9))
STREAK_R = int(os.environ.get("XOX_OUTFIT_STREAK_R", 24))
fidx = raster(np.arange(len(me.polygons)))
fz = np.array([OT[list(p.vertices), 2].mean() for p in me.polygons])
hz = (lab == PARTS.index("Hoodie")) & (fz[np.maximum(fidx, 0)] > STREAK_Z) & (fidx >= 0)


def boxmean(val, m, r):
    """Mean of val over the texels where m, in a (2r+1)^2 box (summed-area table)."""
    def box(x):
        c = np.pad(np.cumsum(np.cumsum(x, 0), 1), ((1, 0), (1, 0)))
        n = x.shape[0]
        i0 = np.clip(np.arange(n) - r, 0, n)
        i1 = np.clip(np.arange(n) + r + 1, 0, n)
        return c[i1][:, i1] - c[i0][:, i1] - c[i1][:, i0] + c[i0][:, i0]
    cnt = box(m.astype(np.float64))
    out_ = np.stack([box(val[..., k] * m) for k in range(val.shape[-1])], -1)
    return out_ / np.maximum(cnt, 1)[..., None], cnt


hm_ = lab == PARTS.index("Hoodie")
val = rgb.max(2)
loc1, _ = boxmean(rgb, hm_, STREAK_R)
keep_ = hm_ & (val >= STREAK_K * loc1.max(2))            # second pass: the mean without the dark texels
loc2, cnt2 = boxmean(rgb, keep_, STREAK_R)
dark = hz & (val < STREAK_K * loc2.max(2)) & (cnt2 > 0)
rgb[dark] = loc2[dark]
rep["streaks_replaced_texels"] = int(dark.sum())
# empty texture space: grow island colours outward (8 px) then the hoodie pink
filled = lab >= 0
for _ in range(8):
    grow = ~filled
    acc = np.zeros_like(rgb)
    cnt = np.zeros(filled.shape)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        sh_f = np.roll(filled, (dy, dx), (0, 1))
        sh_c = np.roll(rgb, (dy, dx), (0, 1))
        acc += sh_c * sh_f[..., None]
        cnt += sh_f
    new = grow & (cnt > 0)
    rgb[new] = acc[new] / cnt[new][:, None]
    filled |= new
rgb[~filled] = fixed["Hoodie"]["median"]
BC[..., :3] = rgb
BC[..., 3] = 1
img.pixels = BC.ravel()
img.filepath_raw = os.path.join(TEXD, f"T_{NAME}_Outfit_BC.png")
img.file_format = "PNG"
img.save()
rep["texture"] = img.filepath_raw
bpy.data.objects.remove(meshy)

# ---------- 3. T -> bind ----------
FT, NT_ = frames(BT)
FA, NA = frames(BA)
OA = OT.copy()
def kabsch(P, Q):
    pc, qc = P.mean(0), Q.mean(0)
    H = (P - pc).T @ (Q - qc)
    U, S, Vt = np.linalg.svd(H)
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ np.diag([1, 1, d]) @ U.T
    return R, qc - R @ pc


soft = ~np.isin(part_v, [PARTS.index("Shoes"), PARTS.index("Hood")])
for j in np.where(soft)[0]:
    i = bidx[j]
    local = FT[i].T @ (OT[j] - BT[i])
    OA[j] = BA[i] + FA[i] @ local




shoe = part_v == PARTS.index("Shoes")
rep["shoe_rigid_fit_cm"] = {}
for side, sgn in (("l", 1), ("r", -1)):
    fv = np.where((BT[:, 2] < 12) & (np.sign(BT[:, 0]) == sgn))[0]
    R, t = kabsch(BT[fv], BA[fv])
    res = np.linalg.norm((BT[fv] @ R.T + t) - BA[fv], axis=1)
    rep["shoe_rigid_fit_cm"][side] = round(float(np.percentile(res, 95)), 2)
    sj = shoe & (np.sign(OT[:, 0]) == sgn)
    OA[sj] = OT[sj] @ R.T + t
# the shoulders fold as the arms come down: an even offset on a fold overlaps itself (crumples). Relax the hoodie and
# hood above the chest (feathered from 118 to 126 cm) in the bind pose, then the clearance below puts it back outside.
onb = [set() for _ in range(nO)]
for e in me.edges:
    a, b = e.vertices
    onb[a].add(b)
    onb[b].add(a)
onb = [np.array(sorted(x)) for x in onb]
up = part_v == PARTS.index("Hoodie")
wr = np.clip((OA[:, 2] - 118) / 8, 0, 1) * up
for _ in range(RELAX_A):
    G = OA.copy()
    for j in np.where(wr > 0)[0]:
        if len(onb[j]) >= 2:
            G[j] = OA[j] + 0.5 * wr[j] * (OA[onb[j]].mean(0) - OA[j])
    OA = G
rep["bind_relax_iters"] = RELAX_A
# untangle: faces folded against the body under them (face normal . carrying body normals < 0.3) get their vertices
# relaxed, repeatedly, until none are left (or 20 rounds)
OF = [list(p.vertices) for p in me.polygons]
fpart = part_f
soft_f = ~np.isin(fpart, [PARTS.index("Shoes"), PARTS.index("Hood")])
folded_hist = []
for _ in range(20):
    bad = np.zeros(nO, bool)
    nf = 0
    for k, f in enumerate(OF):
        if not soft_f[k]:
            continue
        q = OA[f]
        n = np.cross(q[1] - q[0], q[2] - q[0])
        if len(f) == 4:
            n = n + np.cross(q[2] - q[0], q[3] - q[0])
        n /= max(np.linalg.norm(n), 1e-9)
        nb_ = NA[bidx[f]].mean(0)
        if n @ nb_ < 0.3:
            bad[f] = True
            nf += 1
    folded_hist.append(nf)
    if nf == 0:
        break
    G = OA.copy()
    grow = bad.copy()
    for j in np.where(bad)[0]:
        grow[onb[j]] = True
    for j in np.where(grow)[0]:
        if len(onb[j]) >= 2:
            G[j] = 0.3 * OA[j] + 0.7 * OA[onb[j]].mean(0)
    OA = G
rep["folded_faces_per_round"] = folded_hist
rep["folded_faces_by_part"] = {PARTS[k]: int(sum(1 for i_, f in enumerate(OF) if fpart[i_] == k and (bad[f].all())))
                               for k in range(len(PARTS))}
_bc = np.array([OA[f].mean(0) for i_, f in enumerate(OF) if soft_f[i_] and bad[f].all()])
rep["folded_face_centres_sample"] = np.round(_bc[::max(1, len(_bc) // 12)], 1).tolist() if len(_bc) else []
# clearance (along the bind normal of the carrying body vertex) + hoodie over pants
off = ((OA - BA[bidx]) * NA[bidx]).sum(1)
for k, p in enumerate(PARTS):
    if p in CLEAR:
        m = (part_v == k) & (off < CLEAR[p])
        OA[m] += NA[bidx[m]] * (CLEAR[p] - off[m])[:, None]
        rep[f"clearance_pushed_{p}"] = int(m.sum())
off = ((OA - BA[bidx]) * NA[bidx]).sum(1)
pants_off = np.full(nV, -1e9)
pm = part_v == PARTS.index("Pants")
np.maximum.at(pants_off, bidx[pm], off[pm])
hm = (part_v == PARTS.index("Hoodie")) & (off < pants_off[bidx] + 0.5)
OA[hm] += NA[bidx[hm]] * (pants_off[bidx[hm]] + 0.5 - off[hm])[:, None]
rep["hoodie_over_pants_pushed"] = int(hm.sum())
# legs (S5 found these crossings in the bind pose): the clearance pushes inner-leg pants along the body normal, i.e.
# towards the midline, so the two baggy legs crossed each other and the shoes touched. Keep each shoe and each pants leg
# on its own side of the midline (GAP cm off it; the pants feathered out over 6 cm below the crotch so the crotch seam
# stays joined), then push the pants hems back out of the shoes.
GAP = float(os.environ.get("XOX_OUTFIT_LEG_GAP", 0.1))
# crotch: 6 cm under the hip joints (her knees nearly touch in the bind pose, so the body midline can't tell)
CROTCH = float(np.mean([(arm.matrix_world @ arm.data.bones[b].head_local).z for b in ("thigh_l", "thigh_r")])) - 6.0
rep["crotch_z"] = round(CROTCH, 1)
# side of each garment vertex: by its body vertex's left/right leg weights (the knees cross the midline in bind)
def _lr(i):
    l = sum(w_ for g, w_ in BW[i] if g.endswith("_l"))
    r = sum(w_ for g, w_ in BW[i] if g.endswith("_r"))
    return 1.0 if l > r + 0.2 else (-1.0 if r > l + 0.2 else 0.0)
LR = np.array([_lr(i) for i in range(nV)])
side = LR[bidx]
for sgn in (1, -1):
    sj = shoe & (np.sign(OT[:, 0]) == sgn)                     # the foot each shoe vertex came from (as in the fit)
    need = GAP + 0.5 - (OA[sj, 0] * sgn).min()                 # 0.5 cm more: the pants hem goes between
    if need > 0:
        OA[sj, 0] += sgn * need
    rep[f"shoe_shift_{'l' if sgn > 0 else 'r'}_cm"] = round(float(max(need, 0)), 2)
w = np.clip((CROTCH - OA[:, 2]) / 6.0, 0, 1) * (part_v == PARTS.index("Pants")) * (side != 0)
# inner leg: the S1 rays from the inner leg went through the other pants leg and landed on its far side (each leg's inner
# wall reached 5-7 cm past the midline). Inner-facing pants (body normal towards the midline) are set back to D_IN cm
# off the skin, feathered by how much the normal faces the midline, then relaxed with their neighbours.
D_IN = float(os.environ.get("XOX_OUTFIT_INNER_LEG", 1.5))
facing = np.clip((-(NA[bidx, 0] * side) - 0.2) / 0.4, 0, 1) * w
tgt = BA[bidx] + NA[bidx] * D_IN
offn = ((OA - BA[bidx]) * NA[bidx]).sum(1)
mv = (facing > 0) & ((offn > D_IN) | (np.linalg.norm(OA - tgt, axis=1) > D_IN))
OA[mv] += facing[mv, None] * (tgt[mv] - OA[mv])
for _ in range(6):
    G = OA.copy()
    for j in np.where(facing > 0)[0]:
        if len(onb[j]) >= 2:
            G[j] = OA[j] + 0.5 * min(1.0, facing[j] * 1.5) * (OA[onb[j]].mean(0) - OA[j])
    OA = G
rep["pants_inner_leg_set_back"] = int(mv.sum())
lim = side * GAP
cross = (OA[:, 0] * side < GAP) & (w > 0)
OA[cross, 0] = OA[cross, 0] + w[cross] * (lim[cross] - OA[cross, 0])
rep["pants_midline_clamped"] = int(cross.sum())
shoe_f = [f for k, f in enumerate(OF) if fpart[k] == PARTS.index("Shoes")]
sbvh = BVHTree.FromPolygons([Vector(v) for v in OA], shoe_f)
pushed = 0
for j in np.where((part_v == PARTS.index("Pants")) & (OA[:, 2] < 16))[0]:
    loc, n, _, d = sbvh.find_nearest(Vector(OA[j]), 4.0)
    if loc is not None and (Vector(OA[j]) - loc).dot(n) < 0.4:
        OA[j] = np.array(loc + n * 0.4)
        if side[j] != 0 and OA[j, 0] * side[j] < GAP:            # the push must not take the hem across the midline
            OA[j, 0] = side[j] * GAP
        pushed += 1
rep["pants_out_of_shoes"] = pushed
# ragged edges: the open edges of the hoodie (cuffs, hem, front edge, collar) and of the pants (waist, hems) end in a
# sawtooth (S1 kept faces by their corners' hits); smooth each edge along itself (Taubin: no shrinking), then relax the
# row behind it. The shoes' top rims (projected onto Meshy's sneaker collar) are smoothed over their top 3 cm.
ecount = {}
for p in me.polygons:
    for e in p.edge_keys:
        ecount[e] = ecount.get(e, 0) + 1
bnb = {}
for (a_, b_), c in ecount.items():
    if c == 1 and part_v[a_] == part_v[b_] and PARTS[part_v[a_]] in ("Hoodie", "Pants"):
        bnb.setdefault(a_, []).append(b_)
        bnb.setdefault(b_, []).append(a_)
bv = np.array([v for v, n in bnb.items() if len(n) == 2])
EDGE_IT = int(os.environ.get("XOX_OUTFIT_EDGE_SMOOTH", 30))
for _ in range(EDGE_IT):
    for lam in (0.5, -0.53):
        M = np.array([OA[bnb[v]].mean(0) for v in bv])
        OA[bv] += lam * (M - OA[bv])
ring = np.array(sorted({k for v in bv for k in onb[v] if k not in bnb}))
for _ in range(3):
    if len(ring):
        M = np.array([OA[onb[k]].mean(0) for k in ring])
        OA[ring] += 0.5 * (M - OA[ring])
rep["edge_smoothed_verts"] = int(len(bv))
for sgn in (1, -1):
    sj = np.where(shoe & (np.sign(OT[:, 0]) == sgn))[0]
    top = OA[sj, 2].max()
    w_ = np.clip((OA[sj, 2] - (top - 3.0)) / 1.5, 0, 1)
    for _ in range(10):
        for lam in (0.5, -0.53):
            M = np.array([OA[onb[j]].mean(0) for j in sj])
            OA[sj] += lam * w_[:, None] * (M - OA[sj])
rep["shoe_top_smoothed"] = True
# the smoothing must not pull the soft pieces back under the skin
off = ((OA - BA[bidx]) * NA[bidx]).sum(1)
for k, p in enumerate(PARTS):
    if p in CLEAR:
        m = (part_v == k) & (off < CLEAR[p])
        OA[m] += NA[bidx[m]] * (CLEAR[p] - off[m])[:, None]
# ... and that push must not take the pants legs back across the midline (her thighs touch): clamp again
w = np.clip((CROTCH - OA[:, 2]) / 6.0, 0, 1) * (part_v == PARTS.index("Pants")) * (side != 0)
cross = (OA[:, 0] * side < GAP) & (w > 0)
OA[cross, 0] = OA[cross, 0] + w[cross] * (side[cross] * GAP - OA[cross, 0])
rep["pants_midline_clamped_after_smoothing"] = int(cross.sum())
# hood: rebuilt on the finished bind-pose hoodie (same grid and vertex order as the T copy that reserved its UVs)
hoodie_f = [f for k, f in enumerate(OF) if fpart[k] == PARTS.index("Hoodie")]
hbvh = BVHTree.FromPolygons([Vector(v) for v in OA], hoodie_f)


def _wbvh(o):
    return BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [list(p_.vertices) for p_ in o.data.polygons])


# kept outside the neck skin, the choker and the hair as well (the rim stands up around the neck)
bodyb = BVHTree.FromPolygons([Vector(v) for v in BA], BF)
avoid = [bodyb] + [_wbvh(o) for o in bpy.data.objects if o.type == "MESH" and o.name.endswith(("_Choker", "_Hair"))]
HPa, hhits, hmiss = xox_hood.grid(hbvh, OA, hoodie_f, avoid, push=[bodyb])
hood_idx = np.where(part_v == PARTS.index("Hood"))[0]
assert len(hood_idx) == len(HPa), "hood grid size changed"
OA[hood_idx] = HPa
hv = np.where(part_v == PARTS.index("Hoodie"))[0]
for q, j in zip(hhits, hood_idx):
    bidx[j] = bidx[hv[int(np.argmin(((OA[hv] - q) ** 2).sum(1)))]]
rep["hood_rays_missed"] = hmiss
for j, v in enumerate(me.vertices):
    v.co = out.matrix_world.inverted() @ Vector(OA[j])
me.update()

# ---------- 4. weights ----------
out.vertex_groups.clear()
# S5: hunched poses (guard, clinch) crumpled the hoodie's shoulders, collar and hood base, which copied the body's
# sharp skin weights. Cloth spans the body, so the hoodie and hood weights are smoothed over the garment
# (WSMOOTH rounds), faded to none within WS_EDGE cm of an opening (cuffs, hem, front edge, collar: there the cloth
# must keep following the skin under it).
WSMOOTH = int(os.environ.get("XOX_OUTFIT_WSMOOTH", 10))
WS_EDGE = float(os.environ.get("XOX_OUTFIT_WSMOOTH_EDGE", 4.0))
W = [dict(BW[bidx[j]]) for j in range(nO)]
if WSMOOTH:
    import heapq
    ecount = {}
    for p in me.polygons:
        for e in p.edge_keys:
            ecount[e] = ecount.get(e, 0) + 1
    edge_v = np.zeros(nO, bool)
    for (a, b), c in ecount.items():
        if c == 1:
            edge_v[a] = edge_v[b] = True
    cloth = np.isin(part_v, [PARTS.index("Hoodie"), PARTS.index("Hood")])
    edge_v &= cloth & (part_v == PARTS.index("Hoodie"))         # the hood's rim is no skin opening
    dist = np.full(nO, np.inf)
    hq = [(0.0, int(j)) for j in np.flatnonzero(edge_v)]
    dist[edge_v] = 0
    heapq.heapify(hq)
    while hq:
        d, j = heapq.heappop(hq)
        if d > dist[j]:
            continue
        for k in onb[j]:
            if not cloth[k]:
                continue
            nd = d + float(np.linalg.norm(OA[j] - OA[k]))
            if nd < dist[k]:
                dist[k] = nd
                heapq.heappush(hq, (nd, int(k)))
    a_ = np.clip(dist / WS_EDGE, 0, 1) * cloth * 0.5
    for _ in range(WSMOOTH):
        NW = []
        for j in range(nO):
            if a_[j] <= 0 or len(onb[j]) == 0:
                NW.append(W[j])
                continue
            acc = {}
            for k in onb[j]:
                for g, w_ in W[k].items():
                    acc[g] = acc.get(g, 0.0) + w_ / len(onb[j])
            m = {g: (1 - a_[j]) * W[j].get(g, 0.0) + a_[j] * acc.get(g, 0.0) for g in set(W[j]) | set(acc)}
            NW.append(m)
        W = NW
    for j in range(nO):
        m = {g: w_ for g, w_ in W[j].items() if w_ >= 0.01}
        t = sum(m.values()) or 1.0
        W[j] = {g: w_ / t for g, w_ in m.items()}
    rep["weight_smooth"] = {"rounds": WSMOOTH, "edge_cm": WS_EDGE, "smoothed_verts": int((a_ > 0).sum())}
# the hood's rim stands right against the neck: carried by the collar alone, a hard head turn tore the neck skin
# through it (cross punch, roundhouse). The inner face and lip blend toward the weights of the nearest neck / head
# skin vertex (NECK_W at the top of the inner face, half that at its foot, fading over the lip; none from the outer
# face down): the rim rides the neck partway, as a real hood's opening does.
NECK_W = float(os.environ.get("XOX_HOOD_NECK", 0.55))
if NECK_W > 0:
    from mathutils.kdtree import KDTree
    ncand = [i for i in range(nV) if sum(w_ for g, w_ in BW[i] if g.startswith(("neck", "head"))) > 0.3]
    kdn = KDTree(len(ncand))
    for k_, i in enumerate(ncand):
        kdn.insert(Vector(BA[i]), k_)
    kdn.balance()
    NIh, NLh, NTh_ = xox_hood.NI, xox_hood.NL, xox_hood.NT
    nblend = 0
    for q, j in enumerate(hood_idx):
        row = q // NTh_
        if row < NIh:
            a = NECK_W * (0.5 + 0.5 * row / (NIh - 1))
        elif row < NIh + NLh:
            a = NECK_W * (1.0 - (row - NIh + 1) / (NLh + 1))
        else:
            continue
        _, k_, _ = kdn.find(Vector(OA[j]))
        nw = dict(BW[ncand[k_]])
        m = {g: (1 - a) * W[j].get(g, 0.0) + a * nw.get(g, 0.0) for g in set(W[j]) | set(nw)}
        m = {g: w_ for g, w_ in m.items() if w_ >= 0.01}
        t = sum(m.values())
        W[j] = {g: w_ / t for g, w_ in m.items()}
        nblend += 1
    rep["hood_neck_blend"] = {"max": NECK_W, "verts": nblend, "neck_candidates": len(ncand)}
# the hood from the outer half of the lip down lies on the hoodie: it takes the final weights of the hoodie vertex
# under it, so it moves exactly with the hoodie (smoothed over the hood, its side bands lagged the shrugging
# shoulders and the skin under the hoodie came up through them). The drape's physics chain is applied after this.
from mathutils.kdtree import KDTree as _KDT
_hdv = np.where(part_v == PARTS.index("Hoodie"))[0]
_kdh = _KDT(len(_hdv))
for k_, i in enumerate(_hdv):
    _kdh.insert(Vector(OA[i]), k_)
_kdh.balance()
_ncopy = 0
for q, j in enumerate(hood_idx):
    if q // xox_hood.NT >= xox_hood.LINING_ROWS:
        _, k_, _ = _kdh.find(Vector(OA[j]))
        W[j] = dict(W[_hdv[k_]])
        _ncopy += 1
rep["hood_weights_from_hoodie"] = _ncopy
# hood physics bones (design D9/D11, 6.6 S6): a chain hood_01..hood_N down the hood's centre line, from HOOD_ROOT_ROW
# of the grid to the tip, parented to the body bone that carries the hood's top. Hood vertices below the chain root
# move to the chain (weight peaks mid-bone, blends across joints), faded in over the first half bone; the rim and
# the sides by the neck (above the root) keep the body weights. UE swings the chain (AnimDynamics, ABP_C001_Outfit).
HOOD_BONES = int(os.environ.get("XOX_HOOD_BONES", 3))
HOOD_ROOT_ROW = int(os.environ.get("XOX_HOOD_ROOT_ROW", xox_hood.ROOT_ROW))     # the bulge behind the neck
if HOOD_BONES:
    NT_, NS_ = xox_hood.NT, xox_hood.NS
    G_ = OA[hood_idx].reshape(NS_, NT_, 3)
    col = G_[:, NT_ // 2]
    rr = np.linspace(HOOD_ROOT_ROW, NS_ - 1, HOOD_BONES + 1)
    J_ = np.array([col[int(np.floor(r))] + (r - np.floor(r)) * (col[min(int(np.floor(r)) + 1, NS_ - 1)] -
                                                                 col[int(np.floor(r))]) for r in rr])
    root_v = hood_idx[HOOD_ROOT_ROW * NT_ + NT_ // 2]
    hparent = max(W[root_v].items(), key=lambda kv: kv[1])[0]
    bpy.context.view_layer.objects.active = arm
    for o in bpy.context.selected_objects:
        o.select_set(False)
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    inv = arm.matrix_world.inverted()
    prev = eb[hparent]
    hnames = []
    # ONE orientation for the whole chain (root -> tip direction): AnimDynamics takes a chained body's joint frame
    # as identity relative to its parent body (rest = straight chain), so bent rest joints get pulled straight and
    # clamped. The heads still sit on the hood's curve; the mesh does not care about bone orientation.
    cdir = (J_[-1] - J_[0]) / np.linalg.norm(J_[-1] - J_[0])
    for k in range(HOOD_BONES):
        b = eb.new(f"hood_{k + 1:02d}")
        b.head = inv @ Vector(J_[k])
        b.tail = inv @ Vector(J_[k] + cdir * np.linalg.norm(J_[k + 1] - J_[k]))
        b.align_roll(inv.to_3x3() @ Vector((0.0, 1.0, 0.0)))      # local Z = straight back (out of the back)
        b.parent, b.use_connect, b.use_deform = prev, False, True
        prev = b
        hnames.append(b.name)
    bpy.ops.object.mode_set(mode="OBJECT")
    # chain parameter t (0 at the root joint, HOOD_BONES at the tip) by height along the chain
    jz = J_[:, 2]
    hz_ = OA[hood_idx, 2]
    t_ = np.interp(-hz_, -jz, np.arange(HOOD_BONES + 1.0), left=0.0, right=float(HOOD_BONES))
    t_[hz_ > jz[0]] = 0.0
    # feathered: in over HOOD_RAMP bones below the root, and out toward the hood's sides (|theta| from SIDE0 to 1 of
    # the grid's half width), which keep following the shoulders; a hard edge creased in hunched poses (clinch)
    RAMP = float(os.environ.get("XOX_HOOD_RAMP", 1.5))
    SIDE0 = float(os.environ.get("XOX_HOOD_SIDE0", 0.35))
    free = np.clip(t_ / RAMP, 0, 1)
    free = free * free * (3 - 2 * free)
    tv_ = np.abs((np.arange(len(hood_idx)) % NT_) / (NT_ - 1) * 2 - 1)
    side = np.clip((tv_ - SIDE0) / (1 - SIDE0), 0, 1)
    free = free * (1 - side * side * (3 - 2 * side))
    for q, j in enumerate(hood_idx):
        if free[q] <= 0:
            continue
        s = np.clip(t_[q] - 0.5, 0, HOOD_BONES - 1)
        b0 = int(min(np.floor(s), HOOD_BONES - 2)) if HOOD_BONES > 1 else 0
        u = float(np.clip(s - b0, 0, 1)) if HOOD_BONES > 1 else 0.0
        cw = {hnames[b0]: 1 - u}
        if HOOD_BONES > 1 and u > 0:
            cw[hnames[b0 + 1]] = u
        m = {g: (1 - free[q]) * w_ for g, w_ in W[j].items()}
        for g, w_ in cw.items():
            m[g] = m.get(g, 0.0) + free[q] * w_
        m = {g: w_ for g, w_ in m.items() if w_ >= 0.01}
        tt = sum(m.values())
        W[j] = {g: w_ / tt for g, w_ in m.items()}
    rep["hood_bones"] = {"bones": hnames, "parent": hparent, "joints_cm": np.round(J_, 2).tolist(),
                         "free_verts": int((free > 0).sum()), "fully_free": int((free >= 1).sum())}
groups = {}
for j in range(nO):
    for gname, w in W[j].items():
        if gname not in groups:
            groups[gname] = out.vertex_groups.new(name=gname)
        groups[gname].add([j], w, "REPLACE")
out.parent = arm
out.matrix_parent_inverse = arm.matrix_world.inverted()
md = out.modifiers.new("Armature", "ARMATURE")
md.object = arm
rep["weight_groups"] = len(groups)
for p in me.polygons:
    p.use_smooth = True
# lining: a second UV-free hint for UE (back faces show the lining colour; set in the material)

# ---------- 5. renders, export ----------
sc.render.engine = "BLENDER_WORKBENCH"
shd = sc.display.shading
shd.light, shd.color_type, shd.show_cavity = "STUDIO", "TEXTURE", False
for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_render = not (o == out or o == fbody or o.name.endswith(("_Hair", "_Gloves", "_Choker")) or
                             o.name.startswith("helper-"))
bodyT.hide_render = True
sc.render.resolution_x, sc.render.resolution_y = 900, 1000
cam = bpy.data.objects.get("Cam") or bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
if cam.name not in sc.collection.objects:
    sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = "ORTHO"
cam.data.ortho_scale = 180
for view, loc in (("front", (0, -600, 85)), ("34", (420, -420, 95)), ("back", (0, 600, 85)), ("side", (600, 0, 85))):
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector((0, 0, 85)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(WORK, f"{NAME}_A_{view}.png")
    bpy.ops.render.render(write_still=True)
bpy.data.objects.remove(bodyT)
os.makedirs(os.path.dirname(os.path.abspath(FBX)), exist_ok=True)
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
out.select_set(True)
bpy.ops.export_scene.fbx(filepath=FBX, use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False,
                         primary_bone_axis="Y", secondary_bone_axis="X", bake_anim=False, mesh_smooth_type="FACE",
                         use_armature_deform_only=False, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                         axis_forward="-Z", axis_up="Y", use_tspace=True, use_mesh_modifiers=False)
rep["fbx"] = FBX
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, f"{NAME}_A.blend"))
json.dump(rep, open(os.path.join(WORK, f"{NAME}_A.json"), "w"), indent=1)
print("[XOX] outfit to bind:", json.dumps(rep))
