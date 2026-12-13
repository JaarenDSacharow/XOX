"""Fight-damage and emotion masks for the face (task 7.4; design D10 "damage states: masks in the cel material").

  blender -b --python Tools/blender/make_damage_masks.py -- <work>/<name>_face.blend <damage.json> <out_dir> [name]

Bakes the zones of <damage.json> (front-view shapes in eye-distance units, see its _doc) into the Face slot's UV1
(the front projection the face shadow map uses: ~46 texels/cm at 1K, enough for 1 mm hatch lines) as GROWTH FIELDS: each texel holds a value in 0..1 and M_XOX_Cel draws a shape wherever field > 1 - amount, as a flat,
anti-aliased cel shape. Raising the amount grows the shapes from their cores (bruise area is proportional to the
amount); nothing is swapped. The fields are evaluated per texel from the front-most surface's 3D position and normal
(per-zone facing gate). The mask is a front-view image: an artist can paint over it directly.

Writes to <out_dir>/textures (linear, sRGB off in UE):
  T_<name>_Face_Damage.png   R bruise, G cut, B redness
  T_<name>_Face_FX.png       R blush, G blush hatch lines, B sweat drops
and <out_dir>/<name>_damage.json (report: frame, coverage per channel, skin reference colour) and
<out_dir>/<name>_damage_front.png (front-view preview: neutral | damage 0.6 | damage 1.0 | blush + sweat 1.0).
"""
import json
import math
import os
import sys
import zlib

import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, ZONES, OUT = argv[0], argv[1], argv[2]
NAME = argv[3] if len(argv) > 3 else "C001_Fight"
TEXD = os.path.join(OUT, "textures")
os.makedirs(TEXD, exist_ok=True)
Z = json.load(open(ZONES))
RES = int(Z.get("texture_res", 1024))
bpy.ops.wm.open_mainfile(filepath=SRC)
rep = {"zones": ZONES, "res": RES}

# ---------- face frame from the eyeballs ----------
def centre(name):
    o = bpy.data.objects[name]
    M = np.array(o.matrix_world)
    v = np.array([tuple(x.co) for x in o.data.vertices])
    return (v @ M[:3, :3].T + M[:3, 3]).mean(axis=0)


eye_l, eye_r = centre("helper-l-eye"), centre("helper-r-eye")
O = (eye_l + eye_r) / 2
IOD = float(np.linalg.norm(eye_l - eye_r))
X = (eye_l - eye_r) / IOD                    # the character's left
Zup = np.array([0.0, 0.0, 1.0])
Zup -= X * Zup.dot(X)
Zup /= np.linalg.norm(Zup)
F = np.cross(Zup, X)                         # forward (out of the face); check its sign against -Y below
if F[1] > 0:
    F = -F
rep["frame"] = {"origin": [round(float(x), 3) for x in O], "iod_cm": round(IOD, 3), "x": [round(float(x), 3) for x in X],
                "forward": [round(float(x), 3) for x in F]}

body = bpy.data.objects[f"{NAME}_Body"]
me = body.data
Mw = np.array(body.matrix_world)
V = np.array([tuple(v.co) for v in me.vertices]) @ Mw[:3, :3].T + Mw[:3, 3]
Nv = np.zeros_like(V)
for p in me.polygons:
    for i in p.vertices:
        Nv[i] += np.array(tuple(p.normal)) * p.area
Nv = Nv @ Mw[:3, :3].T
Nv /= np.maximum(np.linalg.norm(Nv, axis=1, keepdims=True), 1e-9)
face_polys = [p for p in me.polygons if me.materials[p.material_index].name == f"MI_{NAME}_Face"]
rep["face_polys"] = len(face_polys)


# ---------- fields ----------
def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def local(px, pz, z):
    c = np.array(z.get("centre", [0, 0]), float)
    a = math.radians(z.get("rot", 0))
    dx, dz = px - c[0], pz - c[1]
    return dx * math.cos(a) + dz * math.sin(a), -dx * math.sin(a) + dz * math.cos(a)


def field(z, px, pz):
    k, peak = z["kind"], float(z.get("peak", 1.0))
    if k == "slit":
        a, b = np.array(z["from"], float), np.array(z["to"], float)
        mid, ax = (a + b) / 2, (b - a)
        half = np.linalg.norm(ax) / 2
        ax /= 2 * half
        dx, dz = px - mid[0], pz - mid[1]
        s = (dx * ax[0] + dz * ax[1]) / half
        d = (-dx * ax[1] + dz * ax[0]) / (z["width"] / 2)
        return peak * np.clip(1 - np.sqrt(s * s + d * d), 0, 1)       # length and width grow linearly with the amount
    qx, qz = local(px, pz, z)
    rx, rz = z["radii"]
    qx, qz = qx / rx, qz / rz
    wob = float(z.get("wobble", 0.0))
    if wob and k in ("ellipse", "drop"):
        # organic outline: the radius wobbles with the angle (seeded per zone, so it is stable between bakes)
        rng = np.random.default_rng(zlib.crc32(json.dumps(z, sort_keys=True).encode()))
        ph = rng.uniform(0, 2 * math.pi, 3)
        th = np.arctan2(qz, qx)
        sc = 1 + wob * (0.55 * np.sin(2 * th + ph[0]) + 0.30 * np.sin(3 * th + ph[1]) + 0.15 * np.sin(5 * th + ph[2]))
        qx, qz = qx / sc, qz / sc
    if k == "ellipse":
        return peak * np.clip(1 - (qx * qx + qz * qz), 0, 1)        # area of {f > 1 - a} proportional to a
    if k == "drop":
        w = np.clip((1 - qz) / 2, 0.02, 1.0)                        # pointed top, round bottom
        return peak * np.clip(1 - (qx * qx / w + qz * qz), 0, 1)
    if k == "hatch":
        r2 = qx * qx + qz * qz
        n = int(z.get("strokes", 4))
        sa = math.radians(z.get("stroke_angle", 60))
        best = np.full(px.shape, np.inf)
        for i in range(n):
            x0 = (-1 + (2 * i + 1) / n) * 0.85                      # stroke centres along the ellipse's long axis
            # distance (in IOD) from the line through (x0, 0) at the stroke angle, in the ellipse's own frame
            d = np.abs((qx - x0) * rx * math.sin(sa) - qz * rz * math.cos(sa))
            best = np.minimum(best, d / (z["stroke_width"] / 2))
        return peak * np.clip(1 - np.maximum(best, r2), 0, 1)
    raise ValueError(k)


CH = {"Damage": ["bruise", "cut", "redness"], "FX": ["blush", "hatch", "sweat"]}


def fields_at(P, N):
    """P, N: (..., 3) world positions and normals -> dict channel -> field (...)."""
    rel = (P - O) / IOD
    px, pz = rel @ X, rel @ Zup
    facing = N @ F
    out = {}
    for chans in CH.values():
        for ch in chans:
            f = np.zeros(px.shape)
            for z in Z.get(ch, []):
                mf = float(z.get("min_facing", 0.25))
                f = np.maximum(f, field(z, px, pz) * smoothstep(mf, mf + 0.15, facing))
            out[ch] = f
    return out


# ---------- rasteriser (fan-triangulated polys; per-texel barycentric attributes) ----------
def raster(polys, uv_of, attrs_of, res, depth_of=None):
    nat = attrs_of(polys[0].loop_indices[0]).shape[0]
    img = np.zeros((res, res, nat), np.float32)
    cov = np.zeros((res, res), bool)
    zb = np.full((res, res), np.inf, np.float32)
    for p in polys:
        li = list(p.loop_indices)
        pts = [uv_of(l) for l in li]
        ats = [attrs_of(l) for l in li]
        dps = [depth_of(l) if depth_of else 0.0 for l in li]
        for k in range(1, len(li) - 1):
            a, b, c = pts[0], pts[k], pts[k + 1]
            x0, x1 = int(max(min(a[0], b[0], c[0]) - 1, 0)), int(min(max(a[0], b[0], c[0]) + 2, res))
            y0, y1 = int(max(min(a[1], b[1], c[1]) - 1, 0)), int(min(max(a[1], b[1], c[1]) + 2, res))
            if x1 <= x0 or y1 <= y0:
                continue
            d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(d) < 1e-12:
                continue
            xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
            l1 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / d
            l2 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / d
            l3 = 1 - l1 - l2
            ins = (l1 >= -1e-3) & (l2 >= -1e-3) & (l3 >= -1e-3)
            dep = l1 * dps[0] + l2 * dps[k] + l3 * dps[k + 1]
            win = ins & (dep < zb[y0:y1, x0:x1]) if depth_of else ins
            if not win.any():
                continue
            val = l1[..., None] * ats[0] + l2[..., None] * ats[k] + l3[..., None] * ats[k + 1]
            img[y0:y1, x0:x1] = np.where(win[..., None], val, img[y0:y1, x0:x1])
            cov[y0:y1, x0:x1] |= win
            if depth_of:
                zb[y0:y1, x0:x1] = np.where(win, dep, zb[y0:y1, x0:x1])
    return img, cov


def dilate(img, cov, n):
    """Grow covered texels outward n pixels (mip/bilinear padding at UV island edges)."""
    img, cov = img.copy(), cov.copy()
    for _ in range(n):
        acc = np.zeros_like(img)
        cnt = np.zeros(cov.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            sc = np.roll(cov, (dy, dx), (0, 1))
            acc += np.roll(img, (dy, dx), (0, 1)) * sc[..., None]
            cnt += sc
        new = (~cov) & (cnt > 0)
        img[new] = acc[new] / cnt[new][:, None]
        cov |= new
    return img


uv0 = me.uv_layers[0].data
loops = me.loops


def pn(l):
    vi = loops[l].vertex_index
    return np.concatenate([V[vi], Nv[vi]])


uv1 = me.uv_layers[1].data          # front projection (uv_layout.py), the face-shadow map's UVs
# front-most surface wins where the projection overlaps (back of the head, under the chin); M_XOX_Cel also gates the
# masks by the surface facing, so the back of the head never shows them
img, cov = raster(face_polys, lambda l: np.array(uv1[l].uv) * RES, pn, RES,
                  depth_of=lambda l: -float(V[loops[l].vertex_index] @ F))
P, N = img[..., :3], img[..., 3:]
N = N / np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
fl = fields_at(P, N)
rep["coverage_texels"] = int(cov.sum())


def save(arr, name):
    res = arr.shape[0]
    im = bpy.data.images.new(name, res, arr.shape[1], alpha=True)
    im.colorspace_settings.name = "Non-Color"
    im.pixels = np.clip(arr, 0, 1).astype(np.float32).ravel()
    im.filepath_raw = os.path.join(TEXD, name + ".png")
    im.file_format = "PNG"
    im.save()


rep["textures"] = {}
for tex, chans in CH.items():
    arr = np.zeros((RES, RES, 4), np.float32)
    for i, ch in enumerate(chans):
        arr[..., i] = np.where(cov, fl[ch], 0)
    arr[..., :3] = dilate(arr[..., :3], cov, 6)
    arr[..., 3] = 1
    save(arr, f"T_{NAME}_Face_{tex}")
    rep["textures"][f"T_{NAME}_Face_{tex}"] = {ch: {"texels_nonzero": int((arr[..., i] > 0).sum()),
                                                     "max": round(float(arr[..., i].max()), 3)}
                                                for i, ch in enumerate(chans)}

# ---------- front-view preview (mirrors M_XOX_Cel's damage block; ink lines survive the multiply) ----------
bake = json.load(open(os.path.join(OUT, f"{NAME}_bake.json")))
skin = np.array(bake["skin_fill_rgb"], float)            # baked skin fill, as stored in the PNG (sRGB-encoded)
skin = np.where(skin <= 0.04045, skin / 12.92, ((skin + 0.055) / 1.055) ** 2.4)   # linear: the tint reference
rep["skin_ref_linear"] = [round(float(x), 4) for x in skin]
bcp = os.path.join(TEXD, f"T_{NAME}_Face_BC.png")
bci = bpy.data.images.load(bcp)
bw, bh = bci.size
bc = np.array(bci.pixels[:], np.float32).reshape(bh, bw, 4)[..., :3]
bc = np.where(bc <= 0.04045, bc / 12.92, ((bc + 0.055) / 1.055) ** 2.4)          # sRGB -> linear
PR = 640
fv = sorted({i for p in face_polys for i in p.vertices})
rel = (V[fv] - O) / IOD
lo_x, hi_x = -1.6, 1.6
lo_z, hi_z = -1.9, 1.3


def front_uv(l):
    r = (V[loops[l].vertex_index] - O) / IOD
    return np.array([(r @ X - lo_x) / (hi_x - lo_x) * PR, (r @ Zup - lo_z) / (hi_z - lo_z) * PR])


fimg, fcov = raster(face_polys, front_uv, lambda l: np.concatenate([pn(l), np.array(uv0[l].uv)]), PR,
                    depth_of=lambda l: -float(V[loops[l].vertex_index] @ F))
uvs = fimg[..., 6:8]
tx = np.clip((uvs[..., 0] * bw).astype(int), 0, bw - 1)
ty = np.clip((uvs[..., 1] * bh).astype(int), 0, bh - 1)
base = bc[ty, tx]
Nf = fimg[..., 3:6] / np.maximum(np.linalg.norm(fimg[..., 3:6], axis=-1, keepdims=True), 1e-9)
ff = fields_at(fimg[..., :3], Nf)
COL = {  # linear; keep in step with create_cel_materials.py defaults
    "bruise": np.array([0.34, 0.17, 0.30]), "bruise_core": np.array([0.21, 0.09, 0.21]),
    "cut": np.array([0.34, 0.013, 0.02]), "redness": np.array([0.85, 0.30, 0.23]),
    "blush": np.array([0.91, 0.34, 0.34]), "hatch": np.array([0.69, 0.12, 0.15]),
    "sweat": np.array([0.60, 0.83, 1.0]), "sweat_line": np.array([0.10, 0.26, 0.60])}
OPA = {"redness": 0.45, "blush": 0.55}


def shape(f, a):
    return ((f > np.maximum(1 - a, FLOOR)) & (a > 0)).astype(np.float32)


FLOOR = 0.04   # as M_XOX_Cel: field values below this never draw (compression noise in empty texels)


def composite(am):
    c = base.copy()
    for ch, key in (("redness", "redness"), ("blush", "blush"), ("bruise", "bruise"), ("hatch", "hatch"), ("cut", "cut")):
        m = shape(ff[ch], am.get(ch, 0)) * OPA.get(ch, 1.0)
        c = c * (1 - m[..., None]) + c * (COL[key] / skin) * m[..., None]
    a = am.get("bruise", 0)
    m = shape(ff["bruise"], a * 0.35)
    c = c * (1 - m[..., None]) + c * (COL["bruise_core"] / COL["bruise"]) * m[..., None]
    s = am.get("sweat", 0)
    m = shape(ff["sweat"], s)
    inner = shape(ff["sweat"], s * 0.80)
    c = np.where(m[..., None] > 0, np.where(inner[..., None] > 0, COL["sweat"], COL["sweat_line"]), c)
    c = np.where(fcov[..., None], c, 0.05)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.clip(c, 0, None), 1 / 2.4) - 0.055)


panels = [composite({}),
          composite({"bruise": 0.6, "cut": 0.6, "redness": 0.6}),
          composite({"bruise": 1.0, "cut": 1.0, "redness": 1.0}),
          composite({"blush": 1.0, "hatch": 1.0, "sweat": 1.0})]
sheet = np.concatenate(panels, axis=1)
out = np.ones((PR, sheet.shape[1], 4), np.float32)
out[..., :3] = sheet
im = bpy.data.images.new("dmg_front", out.shape[1], PR, alpha=True)
im.pixels = np.clip(out, 0, 1).ravel()
im.filepath_raw = os.path.join(OUT, f"{NAME}_damage_front.png")
im.file_format = "PNG"
im.save()
# proportionality on the front view: bruised pixel share per amount
area = {str(a): int(shape(ff["bruise"], a).sum()) for a in (0.2, 0.4, 0.6, 0.8, 1.0)}
rep["front_bruise_pixels"] = area
json.dump(rep, open(os.path.join(OUT, f"{NAME}_damage.json"), "w"), indent=1)
print("[XOX] damage masks:", json.dumps(rep))
