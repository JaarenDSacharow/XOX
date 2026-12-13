"""Geometry data for the artist's paint-over kit (Tools/paintover.py builds the PSDs and applies the paint).

  blender -b --python Tools/blender/make_paintover_kit.py -- <work>/<name>_face.blend <work> [name]

The artist paints over flat-coloured PICTURES of the character (orthographic views), never on UV layouts (the gear
UVs are thousands of small squares, the hair ~1,200 islands). Tools/paintover.py carries each painted pixel back to
the texels of the surface seen there. Reads the game mesh (the blend that wrote the game FBX) and the baked textures
in <work>/textures; writes <work>/paintover/<name>_kit.npz (generated, local):
  per view V (see VIEWS):   V_rgb   the guide picture (BaseColor of the front-most surface, uint8, rows top-down)
                            V_depth front-most depth (cm, float16), V_facing (0..255) how squarely it faces the camera
                            V_slot  slot index of the front-most surface (255 = background)
                            V_uv    its UV0 (uint16, 0..65535): Tools/paintover.py redraws the picture after painting
                            Face_front_hair: where the hair covers the face (that view leaves the hair out)
  per slot S (SLOTS):       S_cov   UV0 coverage at its BaseColor resolution (rows top-down)
                            S_pos   world position (float32, n x 3), S_nrm normal (int8 x127) of each covered texel
  UV-layout files (Body, Face): S_edges (E, 2, 2) UV0 edges (v top-down), S_bnd True on island borders
and <work>/paintover/<name>_kit.json (view frames, resolutions, UV hashes: Tools/paintover.py warns when they change).
"""
import hashlib
import json
import os
import sys

import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, WORK = argv[0], argv[1]
NAME = argv[2] if len(argv) > 2 else "C001_Fight"
OUT = os.path.join(WORK, "paintover")
os.makedirs(OUT, exist_ok=True)
SLOTS = ("Body", "Face", "Gear", "Hair", "Eyes")
UV_FILES = ("Body", "Face")

bpy.ops.wm.open_mainfile(filepath=SRC)
# all mesh objects of the character, flattened to per-loop arrays (UV0, world position, smooth normal);
# polygons are lists of global loop ids, grouped by material slot
UVL, POS, NRM, POLYS = [], [], [], {}
base = 0
for ob in bpy.data.objects:
    if ob.type != "MESH" or not ob.data.uv_layers:
        continue
    me = ob.data
    Mw = np.array(ob.matrix_world)
    V = np.array([tuple(v.co) for v in me.vertices]) @ Mw[:3, :3].T + Mw[:3, 3]
    Nv = np.zeros_like(V)
    for p in me.polygons:
        for i in p.vertices:
            Nv[i] += np.array(tuple(p.normal)) * p.area
    Nv = Nv @ Mw[:3, :3].T
    Nv /= np.maximum(np.linalg.norm(Nv, axis=1, keepdims=True), 1e-9)
    vi = np.array([l.vertex_index for l in me.loops])
    UVL.append(np.array([tuple(d.uv) for d in me.uv_layers[0].data], np.float64))
    POS.append(V[vi])
    NRM.append(Nv[vi])
    for p in me.polygons:
        POLYS.setdefault(me.materials[p.material_index].name, []).append([base + l for l in p.loop_indices])
    base += len(me.loops)
UVL, POS, NRM = np.concatenate(UVL), np.concatenate(POS), np.concatenate(NRM)
by_slot = {s: POLYS[f"MI_{NAME}_{s}"] for s in SLOTS}


def centre(name):
    o = bpy.data.objects[name]
    M = np.array(o.matrix_world)
    v = np.array([tuple(x.co) for x in o.data.vertices])
    return (v @ M[:3, :3].T + M[:3, 3]).mean(axis=0)


# face frame from the eyeballs (as make_damage_masks / damage.json): X = the character's left, F = out of the face
eye_l, eye_r = centre("helper-l-eye"), centre("helper-r-eye")
O = (eye_l + eye_r) / 2
IOD = float(np.linalg.norm(eye_l - eye_r))
X = (eye_l - eye_r) / IOD
Zup = np.array([0.0, 0.0, 1.0])
Zup -= X * Zup.dot(X)
Zup /= np.linalg.norm(Zup)
F = np.cross(Zup, X)
if F[1] > 0:
    F = -F
lo, hi = POS.min(axis=0), POS.max(axis=0)
mid = (lo + hi) / 2


def body_view(c):
    return {"cam": c, "centre": [float(mid[0]), float(mid[1]), float(mid[2])], "half": float((hi[2] - lo[2]) / 2 * 1.04),
            "res": 4096, "slots": list(SLOTS)}


def head_view(c):
    # head, hair, neck and choker down to the collarbones: 38 cm square around the middle of the head and hair
    # (front-back and left-right), 4 cm below the eyes
    head = POS[[l for s in ("Face", "Hair") for p in by_slot[s] for l in p]]
    hc = (head.min(axis=0) + head.max(axis=0)) / 2
    cz = O - Zup * 4.0
    cz = cz + X * ((hc - cz) @ X) + F * ((hc - cz) @ F)
    return {"cam": c, "centre": [float(x) for x in cz], "half": 19.0, "res": 2048, "slots": list(SLOTS)}


VIEWS = {
    # straight-on face without the hair: lashes, brows, lips, cheeks, skin under the bangs
    "Face_front": {"cam": "front", "centre": [float(x) for x in O - Zup * 0.30 * IOD], "half": 1.75 * IOD, "res": 2048,
                   "slots": ["Face", "Eyes"]},
    "Head_front": head_view("front"), "Head_left": head_view("left"), "Head_right": head_view("right"),
    "Head_back": head_view("back"),
    "Body_front": body_view("front"), "Body_back": body_view("back"), "Body_left": body_view("left"),
    "Body_right": body_view("right"),
}
CAM = {"front": F, "back": -F, "left": X, "right": -X}     # unit vector from the character towards the camera


def frame(v):
    c = CAM[v["cam"]]
    r = np.cross(Zup, c)                                  # image right (front view: the character's left)
    return np.array(v["centre"]), r, Zup, c


def raster(polys, uv_of, attrs_of, res, depth_of=None):
    """Fan-triangulated polys -> per-texel barycentric attributes (+ z-buffer when depth_of is given).
    Rows are bottom-up (y = 0 at the bottom), as Blender images."""
    nat = attrs_of(polys[0][0]).shape[0]
    img = np.zeros((res, res, nat), np.float32)
    cov = np.zeros((res, res), bool)
    zb = np.full((res, res), np.inf, np.float32)
    for li in polys:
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
    return img, cov, zb


BC = {}
for s in SLOTS:
    im = bpy.data.images.load(os.path.join(WORK, "textures", f"T_{NAME}_{s}_BC.png"))
    w, h = im.size
    BC[s] = np.array(im.pixels[:], np.float32).reshape(h, w, 4)[..., :3]          # bottom-up rows, sRGB values

data = {}
rep = {"name": NAME, "src": SRC, "iod_cm": round(IOD, 3), "slots": {}, "views": {}}

# ---------- views ----------
for vn, v in VIEWS.items():
    o, r, u, c = frame(v)
    res, half = v["res"], v["half"]
    sid = {s: i for i, s in enumerate(SLOTS)}
    polys = [p for s in v["slots"] for p in by_slot[s]]
    slot_of = np.zeros(len(UVL), np.float32)
    for s in v["slots"]:
        for p in by_slot[s]:
            slot_of[p] = sid[s]
    px = lambda l: np.array([((POS[l] - o) @ r + half) / (2 * half) * res, ((POS[l] - o) @ u + half) / (2 * half) * res])
    dep = lambda l: -float(POS[l] @ c)
    img, cov, zb = raster(polys, px, lambda l: np.concatenate([UVL[l], [slot_of[l]], NRM[l]]), res, depth_of=dep)
    slot = np.where(cov, np.rint(img[..., 2]), 255).astype(np.uint8)
    rgb = np.full((res, res, 3), 0.42, np.float32)
    for s in v["slots"]:
        m = slot == sid[s]
        t = BC[s]
        th, tw = t.shape[:2]
        uv = img[m, :2]
        rgb[m] = t[np.clip((uv[:, 1] * th).astype(int), 0, th - 1), np.clip((uv[:, 0] * tw).astype(int), 0, tw - 1)]
    n = img[..., 3:6]
    fac = (n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)) @ c
    hair = slot == sid["Hair"]
    fac = np.where(hair, np.abs(fac), fac)                # the hair is two-sided
    data[f"{vn}_rgb"] = (np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)[::-1]
    data[f"{vn}_depth"] = np.where(cov, zb, 1e4).astype(np.float16)[::-1]
    data[f"{vn}_facing"] = np.where(cov, np.clip(fac, 0, 1) * 255, 0).astype(np.uint8)[::-1]
    data[f"{vn}_slot"] = slot[::-1]
    data[f"{vn}_uv"] = (np.clip(img[..., :2], 0, 1) * 65535 + 0.5).astype(np.uint16)[::-1]   # for the after-preview
    if "Hair" not in v["slots"]:
        _, hcov, hzb = raster(by_slot["Hair"], px, lambda l: np.ones(1, np.float32), res, depth_of=dep)
        data[f"{vn}_hair"] = (hcov & (~cov | (hzb < zb)))[::-1]
    rep["views"][vn] = {"cam": v["cam"], "centre": v["centre"], "right": [float(x) for x in r], "up": [float(x) for x in u],
                        "toward_camera": [float(x) for x in c], "half_cm": round(half, 3), "res": res, "slots": v["slots"],
                        "px_per_cm": round(res / (2 * half), 2), "coverage": round(float(cov.mean()), 4)}
    print("[XOX] view", vn, rep["views"][vn]["px_per_cm"], "px/cm")

# ---------- slots: every covered texel's surface point ----------
one = lambda l: np.ones(1, np.float32)
for s in SLOTS:
    polys = by_slot[s]
    res = BC[s].shape[1]
    img, cov, _ = raster(polys, lambda l: UVL[l] * res, lambda l: np.concatenate([POS[l], NRM[l]]), res)
    cov = cov[::-1]
    img = img[::-1]
    data[f"{s}_cov"] = cov
    data[f"{s}_pos"] = img[cov, :3].astype(np.float32)
    n = img[cov, 3:6]
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
    data[f"{s}_nrm"] = np.round(n * 127).astype(np.int8)
    del img
    h = hashlib.sha1(UVL[[l for p in polys for l in p]].astype(np.float32).tobytes()).hexdigest()
    rep["slots"][s] = {"res": res, "polys": len(polys), "coverage": round(float(cov.mean()), 4), "uv_hash": h}
    if s in UV_FILES:
        cnt = {}
        for p in polys:
            for i in range(len(p)):
                a, b = UVL[p[i]], UVL[p[(i + 1) % len(p)]]
                ka, kb = (round(a[0], 5), round(a[1], 5)), (round(b[0], 5), round(b[1], 5))
                k = (ka, kb) if ka <= kb else (kb, ka)
                cnt[k] = cnt.get(k, 0) + 1
        keys = list(cnt)
        e = np.array(keys, np.float32)
        e[..., 1] = 1 - e[..., 1]
        data[f"{s}_edges"] = e
        data[f"{s}_bnd"] = np.array([cnt[k] == 1 for k in keys])
        rep["slots"][s]["edges"] = len(keys)
        rep["slots"][s]["border_edges"] = int(data[f"{s}_bnd"].sum())
    print("[XOX] slot", s, rep["slots"][s])

np.savez_compressed(os.path.join(OUT, f"{NAME}_kit.npz"), **data)
json.dump(rep, open(os.path.join(OUT, f"{NAME}_kit.json"), "w"), indent=1)
print("[XOX] paintover kit:", json.dumps(rep))
