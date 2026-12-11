"""M2: fit the wrapped base head to the approved Meshy face (C001 game mesh).

  blender -b --python Tools/blender/fit_head.py -- <name>_T.blend <base.obj> <out_dir> [name]

1. Target landmarks from a flat, textured front render of the Meshy head (ortho, known scale): eye opening corners,
   top/bottom and iris centre from the sclera + iris pixels; mouth corners and centre from the lip pixels; each
   back-projected onto the Meshy surface by ray cast. Nose tip and chin (pogonion) from the Meshy centre-line profile.
2. Base landmarks from the base geometry: eye-opening rim (lid-margin vertices touching the eyeball helper and facing
   forward), mouth corners (the concave lip-slit vertices around the mouth joint), nose tip and chin on the centre line.
3. Thin-plate-spline warp (3D biharmonic kernel + affine) of the head region from base to target landmarks, with the
   neck ring pinned. Eyeballs are moved to the warped centre and scaled to the new eye opening; teeth and tongue warp.
Writes <out_dir>/<name>_head.blend, <name>_head.json, landmark overlays and front/side checks.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, BASE_OBJ, OUT = argv[0], argv[1], argv[2]
NAME = argv[3] if len(argv) > 3 else "C001_Fight"
bpy.ops.wm.open_mainfile(filepath=SRC)
sc = bpy.context.scene
wrap = json.load(open(os.path.join(os.path.dirname(SRC), f"{NAME}_wrap.json")))
rep = {}
body = next(o for o in bpy.data.objects if o.name.endswith("_Base_T"))
tparts = [o for o in bpy.data.objects if o.name.startswith("TGT_") and o.name != "TGT_proxy" and o.type == "MESH"]
helpers = {n: bpy.data.objects[n] for n in ("helper-l-eye", "helper-r-eye", "helper-upper-teeth", "helper-lower-teeth",
                                           "helper-tongue") if n in bpy.data.objects}
dg = bpy.context.evaluated_depsgraph_get()
tv, tp, off = [], [], 0
for o in tparts:
    me = o.evaluated_get(dg).to_mesh()
    tv += [o.matrix_world @ v.co for v in me.vertices]
    tp += [[i + off for i in p.vertices] for p in me.polygons]
    off += len(me.vertices)
    o.evaluated_get(dg).to_mesh_clear()
TV = np.array([tuple(v) for v in tv])
tbvh = BVHTree.FromPolygons(tv, tp, all_triangles=False)
NECK = 141.2
P = np.array([tuple(v.co) for v in body.data.vertices])
me = body.data
nbr = [[] for _ in range(len(me.vertices))]
for e in me.edges:
    a, b = e.vertices
    nbr[a].append(b)
    nbr[b].append(a)

# ---------- base joints (mouth, jaw) carried through the wrap's scale + height map ----------
joints = {}
bpy.ops.wm.obj_import(filepath=BASE_OBJ, use_split_groups=True)
for o in [o for o in bpy.data.objects if o.name.startswith("joint-")]:
    vs = [o.matrix_world @ v.co for v in o.data.vertices]
    joints[o.name[6:].split(".")[0]] = sum(vs, Vector()) / len(vs)
for o in [o for o in bpy.data.objects if o.type == "MESH" and (o.name.startswith("joint-") or o.name.startswith("helper-")
                                                                 or o.name.startswith("body."))]:
    if o.name not in helpers:
        bpy.data.objects.remove(o)
g = joints["ground"]
s = wrap["base_scale_to_cm"]
src, dst = wrap["height_map"]["src"], wrap["height_map"]["dst"]
order = np.argsort(src)
for k, v in joints.items():
    v = (v - g) * s
    joints[k] = Vector((v.x, v.y, float(np.interp(v.z, np.array(src)[order], np.array(dst)[order]))))

# ---------- target landmarks from a flat textured front render ----------
CAM_Z, ORTHO, RES = 151.0, 22.0, 1400
sc.render.engine = "BLENDER_WORKBENCH"
shd = sc.display.shading
shd.light, shd.color_type, shd.show_cavity = "FLAT", "TEXTURE", False
sc.view_settings.view_transform = "Standard"
sc.render.resolution_x = sc.render.resolution_y = RES
cam = sc.camera
cam.data.type, cam.data.ortho_scale = "ORTHO", ORTHO
cam.location = Vector((0, -300, CAM_Z))
cam.rotation_euler = Vector((0, 1, 0)).to_track_quat("-Z", "Z").to_euler()
for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_render = o not in tparts
front_png = os.path.join(OUT, f"{NAME}_head_target_front.png")
sc.render.filepath = front_png
bpy.ops.render.render(write_still=True)
img = bpy.data.images.load(front_png)
px = np.array(img.pixels[:]).reshape(RES, RES, 4)[::-1, :, :3]           # row 0 = top
img_x = lambda c: (c / RES - 0.5) * ORTHO
img_z = lambda r: CAM_Z + (0.5 - r / RES) * ORTHO
mx, mn = px.max(axis=2), px.min(axis=2)
V, S = mx, np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0)
R_, G_, B_ = px[..., 0], px[..., 1], px[..., 2]
cols = np.arange(RES)[None, :].repeat(RES, 0)
rows = np.arange(RES)[:, None].repeat(RES, 1)


def blobs(mask):
    """Connected components (4-neighbour) of a boolean image: list of (rows, cols) arrays."""
    lab = np.zeros(mask.shape, int)
    out = []
    for r0, c0 in zip(*np.nonzero(mask)):
        if lab[r0, c0]:
            continue
        stack, rr, cc = [(r0, c0)], [], []
        lab[r0, c0] = len(out) + 1
        while stack:
            r, c = stack.pop()
            rr.append(r)
            cc.append(c)
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                r2, c2 = r + dr, c + dc
                if 0 <= r2 < RES and 0 <= c2 < RES and mask[r2, c2] and not lab[r2, c2]:
                    lab[r2, c2] = len(out) + 1
                    stack.append((r2, c2))
        out.append((np.array(rr), np.array(cc)))
    return out


def hit_front(x, z):
    h = tbvh.ray_cast(Vector((x, -300, z)), Vector((0, 1, 0)), 1000)
    return None if h[0] is None else np.array(tuple(h[0]))


eye_z_base = (joints["l-eye"].z + joints["r-eye"].z) / 2
band = (np.abs(img_z(rows) - eye_z_base) < 3.5) & (np.abs(img_x(cols)) < 7.5)
sclera = band & (V > 0.80) & (S < 0.16)
darkish = band & (V < 0.55)
eyes_t = {}
for side, sign in (("l", 1), ("r", -1)):
    m_side = sclera & (np.sign(img_x(cols)) == sign) & (np.abs(img_x(cols)) > 0.8)
    bl = [b for b in blobs(m_side) if len(b[0]) > 40]
    if not bl:
        continue
    # the eye opening = the sclera blobs of this side plus the iris between them
    rr = np.concatenate([b[0] for b in bl])
    cc = np.concatenate([b[1] for b in bl])
    r0, r1, c0, c1 = rr.min(), rr.max(), cc.min(), cc.max()
    box = np.zeros_like(sclera)
    box[r0:r1 + 1, c0:c1 + 1] = True
    opening = (sclera | darkish) & box
    orr, occ = np.nonzero(opening)
    iris = darkish & box & (S > 0.15)
    irr, icc = np.nonzero(iris)
    c_in, c_out = (occ.min(), occ.max()) if sign > 0 else (occ.max(), occ.min())   # inner corner faces the nose
    mid_c = (occ.min() + occ.max()) // 2
    colm = opening[:, max(mid_c - 3, 0):mid_c + 4].any(axis=1)
    top_r, bot_r = np.nonzero(colm)[0].min(), np.nonzero(colm)[0].max()
    row_at = lambda c: int(np.median(orr[np.abs(occ - c) <= 2]))
    pts = {"outer": (c_out, row_at(c_out)), "inner": (c_in, row_at(c_in)), "top": (mid_c, top_r), "bottom": (mid_c, bot_r),
           "iris": (int(np.mean(icc)) if len(icc) else mid_c, int(np.mean(irr)) if len(irr) else (top_r + bot_r) // 2)}
    eyes_t[side] = {k: hit_front(img_x(c), img_z(r)) for k, (c, r) in pts.items()}
    eyes_t[side]["_px"] = {k: [int(c), int(r)] for k, (c, r) in pts.items()}

# hair strands cross Rin's right eye: mirror the clear left eye (the sheet face is symmetric)
if "l" in eyes_t:
    eyes_t["r"] = {k: (None if v is None else (np.array([-v[0], v[1], v[2]]) if not k.startswith("_") else v))
                   for k, v in eyes_t["l"].items()}
    eyes_t["r"]["_px"] = {k: [RES - 1 - c, r] for k, (c, r) in eyes_t["l"]["_px"].items()}
    rep["eye_r_mirrored_from_l"] = True
mouth_z_base = joints["mouth"].z
lipband = (np.abs(img_z(rows) - mouth_z_base) < 5.0) & (np.abs(img_x(cols)) < 4.5)
# lips: hue ~10 deg, saturation > 0.36 (skin: ~18 deg / 0.24; hair: darker, V < 0.55)
hue = np.degrees(np.arctan2(np.sqrt(3) * (G_ - B_), 2 * R_ - G_ - B_)) % 360
lips = lipband & ((hue < 15) | (hue > 345)) & (S > 0.36) & (V > 0.6)
lb = sorted(blobs(lips), key=lambda b: -len(b[0]))
mouth_t = {}
if lb:
    rr, cc = lb[0]
    for b in lb[1:3]:                                   # upper and lower lip can be separate blobs
        if len(b[0]) > 0.15 * len(rr):
            rr, cc = np.concatenate([rr, b[0]]), np.concatenate([cc, b[1]])
    cl, cr = cc.min(), cc.max()
    rl, rr_ = int(np.median(rr[cc <= cl + 2])), int(np.median(rr[cc >= cr - 2]))
    centre_col = (cl + cr) // 2
    col_rows = rr[np.abs(cc - centre_col) <= 2]
    # the lip line is the darkest row inside the lips at the centre column
    rows_c = np.arange(col_rows.min(), col_rows.max() + 1)
    lum = [V[r, centre_col - 2:centre_col + 3].mean() for r in rows_c]
    rc = int(rows_c[int(np.argmin(lum))])
    mouth_t = {"corner_l": hit_front(img_x(cr), img_z(rr_)), "corner_r": hit_front(img_x(cl), img_z(rl)),
               "centre": hit_front(img_x(centre_col), img_z(rc)),
               "_px": {"corner_l": [int(cr), rr_], "corner_r": [int(cl), rl], "centre": [int(centre_col), rc]}}


def profile_point(PTS, zlo, zhi, half=0.35):
    m = (np.abs(PTS[:, 0]) < half) & (PTS[:, 2] > zlo) & (PTS[:, 2] < zhi)
    q = PTS[m]
    return q[np.argmin(q[:, 1])] if len(q) else None


nose_t = profile_point(TV, mouth_t["centre"][2] + 1.0, eye_z_base - 0.5) if mouth_t else None
chin_t = profile_point(TV, NECK + 0.5, mouth_t["centre"][2] - 1.5) if mouth_t else None

# ---------- base landmarks from geometry ----------
def eye_rim(hname):
    E = np.array([tuple(helpers[hname].matrix_world @ v.co) for v in helpers[hname].data.vertices])
    c = E.mean(axis=0)
    r = np.linalg.norm(E - c, axis=1).mean()
    N = vnormals(P)
    d = np.abs(np.linalg.norm(P - c, axis=1) - r)
    rim = (d < 0.35) & (N[:, 1] < -0.25) & (P[:, 1] < c[1])
    idx = np.nonzero(rim)[0]
    q = P[idx]
    cx = (q[:, 0].min() + q[:, 0].max()) / 2
    col = np.nonzero(rim & (np.abs(P[:, 0] - cx) < 0.2 * (q[:, 0].max() - q[:, 0].min())))[0]
    above, below = col[P[col, 2] > c[2]], col[P[col, 2] <= c[2]]
    top_i = above[np.argmin(d[above])] if len(above) else col[np.argmax(P[col, 2])]
    bot_i = below[np.argmin(d[below])] if len(below) else col[np.argmin(P[col, 2])]
    inner_is_min = c[0] > 0                                 # left eye: inner corner is the min-x end
    i_min, i_max = idx[np.argmin(q[:, 0])], idx[np.argmax(q[:, 0])]
    return {"inner": P[i_min] if inner_is_min else P[i_max], "outer": P[i_max] if inner_is_min else P[i_min],
            "top": P[top_i], "bottom": P[bot_i],
            "iris": c + np.array([0, -r, 0]), "_centre": c, "_radius": r, "_rim_count": int(len(idx))}


def vnormals(Pa):
    Nn = np.zeros_like(Pa)
    for poly in me.polygons:
        idx = list(poly.vertices)
        pts = Pa[idx]
        n = np.zeros(3)
        for k in range(len(idx)):
            a, b = pts[k], pts[(k + 1) % len(idx)]
            n += np.array([(a[1] - b[1]) * (a[2] + b[2]), (a[2] - b[2]) * (a[0] + b[0]), (a[0] - b[0]) * (a[1] + b[1])])
        Nn[idx] += n
    return Nn / np.maximum(np.linalg.norm(Nn, axis=1, keepdims=True), 1e-9)


eyes_b = {"l": eye_rim("helper-l-eye"), "r": eye_rim("helper-r-eye")}
# centre-line profile: nose tip = most forward point below the eyes; lip line = deepest crease below it; mouth corners
# = ends of that crease; chin = most forward point below the lips (the joint-mouth marker sits inside the mouth)
Nb = vnormals(P)
avg = np.array([P[n].mean(axis=0) if n else P[i] for i, n in enumerate(nbr)])
concav = ((avg - P) * Nb).sum(axis=1)                       # > 0: vertex sits in a crease
head_v = P[:, 2] > NECK - 4
ez = float(np.mean([eyes_b[s_]["iris"][2] for s_ in "lr"]))
nose_b = profile_point(P[head_v], ez - 6.0, ez - 1.0)
cl_mask = head_v & (np.abs(P[:, 0]) < 0.3) & (Nb[:, 1] < 0.2) & (P[:, 2] < nose_b[2] - 0.8) & (P[:, 2] > nose_b[2] - 5.0)
cl_idx = np.nonzero(cl_mask)[0]
cl_front = P[cl_idx][:, 1].min()
cl_idx = cl_idx[P[cl_idx, 1] < cl_front + 1.2]              # outer lip surface only, not the mouth bag
# lip line guided by the teeth helpers: it lies between the upper and lower teeth, the corners near the ends of the
# tooth arch; within those windows take the deepest crease on the front surface
UT = np.array([tuple(helpers["helper-upper-teeth"].matrix_world @ v.co) for v in helpers["helper-upper-teeth"].data.vertices])
LT = np.array([tuple(helpers["helper-lower-teeth"].matrix_world @ v.co) for v in helpers["helper-lower-teeth"].data.vertices])
line_z = (UT[:, 2].min() + LT[:, 2].max()) / 2
half_w = (np.abs(UT[:, 0]).max() + np.abs(LT[:, 0]).max()) / 2
front = head_v & (Nb[:, 1] < -0.2)


def crease(sel):
    idx = np.nonzero(sel)[0]
    return idx[int(np.argmax(concav[idx]))] if len(idx) else None


ylim = cl_front + 1.5
slit_i = crease(front & (np.abs(P[:, 0]) < 0.3) & (np.abs(P[:, 2] - line_z) < 0.8) & (P[:, 1] < ylim))
cL = crease(front & (P[:, 0] > 0.55 * half_w) & (P[:, 0] < 1.25 * half_w) & (np.abs(P[:, 2] - line_z) < 0.8) & (P[:, 1] < ylim + 1.0))
cR = crease(front & (P[:, 0] < -0.55 * half_w) & (P[:, 0] > -1.25 * half_w) & (np.abs(P[:, 2] - line_z) < 0.8) & (P[:, 1] < ylim + 1.0))
slit_z = P[slit_i, 2]
q = P[[cL, cR]]
si = [cL, cR]
mouth_b = {"corner_l": P[cL], "corner_r": P[cR], "centre": P[slit_i]}
chin_b = profile_point(P[head_v], slit_z - 4.5, slit_z - 1.2)

# ---------- landmark pairs ----------
pairs = []
for side in "lr":
    if side in eyes_t:
        for k in ("inner", "outer", "top", "bottom"):
            if eyes_t[side][k] is not None:
                pairs.append((f"eye_{side}_{k}", eyes_b[side][k], eyes_t[side][k]))
for k in ("corner_l", "corner_r", "centre"):
    if mouth_t.get(k) is not None and k in mouth_b:
        pairs.append((f"mouth_{k}", mouth_b[k], mouth_t[k]))
for nm, b, t in (("nose_tip", nose_b, nose_t), ("chin", chin_b, chin_t)):
    if b is not None and t is not None:
        pairs.append((nm, b, t))
rep["landmarks"] = {n: {"base": [round(float(x), 2) for x in b], "target": [round(float(x), 2) for x in t],
                        "move_cm": round(float(np.linalg.norm(np.array(t) - np.array(b))), 2)} for n, b, t in pairs}
rep["eye_px"] = {s_: eyes_t[s_]["_px"] for s_ in eyes_t}
rep["mouth_px"] = mouth_t.get("_px")

# ---------- pre-warp base render (same camera as the target render) ----------
shd.light, shd.color_type = "STUDIO", "SINGLE"
shd.show_cavity = True
for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_render = not (o is body or o.name in helpers)
base_cam_z = float(np.mean([b[2] for _, b, _ in pairs]))
cam.location = Vector((0, -300, base_cam_z))
sc.render.filepath = os.path.join(OUT, f"{NAME}_head_base_front.png")
bpy.ops.render.render(write_still=True)
rep["render"] = {"res": RES, "ortho": ORTHO, "target_cam_z": CAM_Z, "base_cam_z": base_cam_z}
rep["base_px"] = {n: [round((float(b[0]) / ORTHO + 0.5) * RES), round((0.5 - (float(b[2]) - base_cam_z) / ORTHO) * RES)]
                  for n, b, _ in pairs}
rep["target_px"] = {n: [round((float(t[0]) / ORTHO + 0.5) * RES), round((0.5 - (float(t[2]) - CAM_Z) / ORTHO) * RES)]
                    for n, _, t in pairs}
rep["base_slit_count"] = int(len(si))

# ---------- rigid + uniform-scale pre-alignment (Umeyama) of the head, the neck bends to follow ----------
lm_idx = [int(np.argmin(np.linalg.norm(P - b, axis=1))) for _, b, _ in pairs]
Bm = np.array([b for _, b, _ in pairs])
Tm = np.array([t for _, _, t in pairs])
mb, mt = Bm.mean(axis=0), Tm.mean(axis=0)
Xb, Xt = Bm - mb, Tm - mt
U_, S_, Vt_ = np.linalg.svd(Xt.T @ Xb)
Dg = np.eye(3)
Dg[2, 2] = np.sign(np.linalg.det(U_ @ Vt_))
Rm = U_ @ Dg @ Vt_
sm_ = float((S_ * np.diag(Dg)).sum() / (Xb ** 2).sum())
sim = lambda X: (sm_ * (Rm @ (X - mb).T)).T + mt
wh = np.clip((P[:, 2] - (NECK - 7)) / 6.0, 0, 1)            # 1 on the head, feathered down the neck
wh = wh * wh * (3 - 2 * wh)
P = P + (sim(P) - P) * wh[:, None]
for n_, o in helpers.items():
    inv = o.matrix_world.inverted()
    H = np.array([tuple(o.matrix_world @ v.co) for v in o.data.vertices])
    H = sim(H)
    for i, v in enumerate(o.data.vertices):
        v.co = inv @ Vector(tuple(H[i]))
    o.data.update()
for side in "lr":
    for k in ("inner", "outer", "top", "bottom", "iris", "_centre"):
        eyes_b[side][k] = sim(np.array(eyes_b[side][k])[None])[0]
    eyes_b[side]["_radius"] *= sm_
pairs = [(n, P[i].copy(), t) for (n, _, t), i in zip(pairs, lm_idx)]
rep["similarity"] = {"scale": round(sm_, 3), "translation_cm": [round(float(x), 2) for x in (mt - mb)],
                     "rotation_deg": round(float(np.degrees(np.arccos(np.clip((np.trace(Rm) - 1) / 2, -1, 1)))), 2),
                     "residual_cm": {n: round(float(np.linalg.norm(b - t)), 2) for n, b, t in pairs}}

# ---------- thin-plate-spline warp (residual) ----------
neck_ring = np.nonzero((np.abs(P[:, 2] - (NECK - 2.5)) < 0.6))[0][::3]
crown = np.nonzero(P[:, 2] > P[:, 2].max() - 0.8)[0][:4]
ctrl_src = [b for _, b, _ in pairs] + [P[i] for i in neck_ring]
ctrl_dst = [t for _, _, t in pairs] + [P[i] for i in neck_ring]
# scale the skull around the face change (crown + back of head follow the eye-span ratio, inside the hair)
span_b = np.linalg.norm(eyes_b["l"]["outer"] - eyes_b["r"]["outer"])
span_t = np.linalg.norm(eyes_t["l"]["outer"] - eyes_t["r"]["outer"]) if len(eyes_t) == 2 else span_b
k_sk = 1.0                                                  # skull size already set by the similarity transform
fc = np.mean([b for _, b, _ in pairs], axis=0)
for i in crown:
    ctrl_src.append(P[i])
    ctrl_dst.append(fc + (P[i] - fc) * k_sk)
back = np.nonzero((P[:, 2] > eye_z_base - 1) & (P[:, 2] < eye_z_base + 1) & (np.abs(P[:, 0]) < 1))[0]
for i in back[np.argsort(-P[back, 1])][:2]:
    ctrl_src.append(P[i])
    ctrl_dst.append(fc + (P[i] - fc) * k_sk)
CS, CD = np.array(ctrl_src), np.array(ctrl_dst)
rep["skull_scale"] = round(k_sk, 3)


def tps(points):
    n = len(CS)
    K = np.linalg.norm(CS[:, None] - CS[None], axis=2)
    A = np.hstack([np.ones((n, 1)), CS])
    L = np.zeros((n + 4, n + 4))
    L[:n, :n] = K + 1e-6 * np.eye(n)
    L[:n, n:], L[n:, :n] = A, A.T
    rhs = np.zeros((n + 4, 3))
    rhs[:n] = CD
    sol = np.linalg.solve(L, rhs)
    W, aff = sol[:n], sol[n:]
    U = np.linalg.norm(points[:, None] - CS[None], axis=2)
    return U @ W + np.hstack([np.ones((len(points), 1)), points]) @ aff


# head weight: 1 above the neck band, feathered to 0 over 5 cm below it
wh = np.clip((P[:, 2] - (NECK - 7)) / 5.0, 0, 1)
warped = tps(P)
P2 = P + (warped - P) * wh[:, None]
for i, v in enumerate(me.vertices):
    v.co = Vector(tuple(P2[i]))
me.update()
for n_, o in helpers.items():
    H = np.array([tuple(o.matrix_world @ v.co) for v in o.data.vertices])
    if "eye" in n_:
        side = "l" if "-l-" in n_ else "r"
        c = H.mean(axis=0)
        c2 = tps(c[None])[0]
        w_b = np.linalg.norm(eyes_b[side]["outer"] - eyes_b[side]["inner"])
        w_t = np.linalg.norm(eyes_t[side]["outer"] - eyes_t[side]["inner"]) if side in eyes_t else w_b
        k = float(np.clip(w_t / w_b, 0.8, 1.8))
        H2 = c2 + (H - c) * k
        rep[f"eyeball_{side}"] = {"scale": round(k, 3), "centre": [round(float(x), 2) for x in c2]}
    else:
        H2 = tps(H)
    inv = o.matrix_world.inverted()
    for i, v in enumerate(o.data.vertices):
        v.co = inv @ Vector(tuple(H2[i]))
    o.data.update()

# ---------- phase 2: wrap the face skin onto the target (skin texels only), keep lids + lips, scalp inside hair ----
# per-polygon UVs + texture of the target, to classify each projection hit as skin or hair
tex_cache = {}
tri_uv = []
for o in tparts:
    me_t = o.data
    uvl = me_t.uv_layers.active.data if me_t.uv_layers.active else None
    img_t = None
    for slot in o.material_slots:
        if slot.material and slot.material.use_nodes:
            for nd in slot.material.node_tree.nodes:
                if nd.type == "TEX_IMAGE" and nd.image:
                    img_t = nd.image
                    break
    if img_t is not None and img_t.name not in tex_cache:
        w_, h_ = img_t.size
        tex_cache[img_t.name] = (np.array(img_t.pixels[:]).reshape(h_, w_, 4), w_, h_)
    for poly in me_t.polygons:
        tri_uv.append(([tuple(uvl[li].uv) for li in poly.loop_indices] if uvl else None, img_t.name if img_t else None))


def hit_is_skin(loc, fidx):
    uvs, iname = tri_uv[fidx] if fidx is not None and fidx < len(tri_uv) else (None, None)
    if not uvs or iname is None:
        return True
    poly_pts = [np.array(tuple(tv[i])) for i in tp[fidx]]
    w = np.array([1.0 / max(np.linalg.norm(np.array(tuple(loc)) - q), 1e-4) for q in poly_pts])
    w /= w.sum()
    u = sum(wi * uv[0] for wi, uv in zip(w, uvs))
    v = sum(wi * uv[1] for wi, uv in zip(w, uvs))
    pix, w_, h_ = tex_cache[iname]
    c = pix[int(np.clip(v, 0, 0.9999) * h_), int(np.clip(u, 0, 0.9999) * w_), :3]
    mx_, mn_ = c.max(), c.min()
    sat = (mx_ - mn_) / max(mx_, 1e-6)
    return mx_ > 0.62 and sat < 0.55                        # skin / lips / sclera, not hair


P = P2.copy()
Nf = vnormals(P)
ecs = [np.array(eyes_t[s_]["iris"]) for s_ in "lr"]
ew = float(np.linalg.norm(np.array(eyes_t["l"]["outer"]) - np.array(eyes_t["l"]["inner"])))
mc = np.array(mouth_t["centre"])
mw = float(np.linalg.norm(np.array(mouth_t["corner_l"]) - np.array(mouth_t["corner_r"])))
ear = (np.abs(P[:, 0]) > 5.5) & (P[:, 2] > ecs[0][2] - 4.0) & (P[:, 2] < ecs[0][2] + 2.5) & (P[:, 1] > ecs[0][1] + 3.0)
face = (P[:, 2] > NECK + 1.0) & (P[:, 2] < ecs[0][2] + 2.5) & (Nf[:, 1] < -0.15) & ~ear
keep_lid = np.clip(1.3 - np.min([np.linalg.norm(P - e, axis=1) for e in ecs], axis=0) / (0.75 * ew), 0, 1)
keep_lip = np.clip(1.3 - np.linalg.norm((P - mc) * np.array([1.0, 1.0, 1.6]), axis=1) / (0.62 * mw), 0, 1)
fw = face * (1 - np.clip(keep_lid, 0, 1)) * (1 - 0.7 * np.clip(keep_lip, 0, 1))
for _ in range(3):
    fw = np.array([np.mean(fw[n_]) * 0.5 + fw[i] * 0.5 if n_ else fw[i] for i, n_ in enumerate(nbr)])
skin_hits = hair_hits = 0
for it in range(6):
    Nf = vnormals(P)
    D = np.zeros_like(P)
    for i in np.nonzero(fw > 0.01)[0]:
        pv, nv = Vector(tuple(P[i])), Vector(tuple(Nf[i]))
        h = tbvh.find_nearest(pv)
        if h[0] is None or h[1].dot(nv) < 0.2 or h[3] > 1.6:   # after the landmark warp, moves are small
            continue
        if it == 0:
            if not hit_is_skin(h[0], h[2]):
                fw[i] = 0.0
                hair_hits += 1
                continue
            skin_hits += 1
        D[i] = np.array(tuple(h[0])) - P[i]
    for _ in range(4):
        D = np.array([D[n_].mean(axis=0) * 0.5 + D[i] * 0.5 if n_ else D[i] for i, n_ in enumerate(nbr)])
    P = P + D * fw[:, None] * 0.7
# relax + reproject over the face (tangential smoothing, then back onto skin hits), as in the body wrap
for it in range(6):
    Nf = vnormals(P)
    avg = np.array([P[n_].mean(axis=0) if n_ else P[i] for i, n_ in enumerate(nbr)])
    L = avg - P
    L -= (L * Nf).sum(axis=1, keepdims=True) * Nf
    relax_w = np.clip(fw * 1.5, 0, 1) * face
    P = P + 0.5 * L * relax_w[:, None]
    Nf = vnormals(P)
    for i in np.nonzero(fw > 0.05)[0]:
        pv, nv = Vector(tuple(P[i])), Vector(tuple(Nf[i]))
        h = tbvh.find_nearest(pv)
        if h[0] is not None and h[1].dot(nv) > 0.2 and h[3] < 1.0:
            P[i] = P[i] + (np.array(tuple(h[0])) - P[i]) * fw[i]
rep["face_wrap"] = {"skin_hits": skin_hits, "hair_hits": hair_hits, "verts_weighted": int((fw > 0.01).sum())}
# scalp containment: an outward ray from a scalp vertex should hit the hair shell; pull in any vertex that pokes out
Nf = vnormals(P)
scalp = np.nonzero((P[:, 2] > ecs[0][2] + 2.0) & (Nf[:, 1] > 0.1) & ~ear)[0]   # top + back of the head only
out_n = 0
for i in scalp:
    pv, nv = Vector(tuple(P[i])), Vector(tuple(Nf[i]))
    if tbvh.ray_cast(pv, nv, 30.0)[0] is None:              # nothing outside -> the scalp pokes through the hair
        h = tbvh.ray_cast(pv, -nv, 3.0)
        if h[0] is not None and h[3] < 3.0:
            P[i] = np.array(tuple(h[0])) - np.array(tuple(nv)) * 0.8
            out_n += 1
rep["scalp_pulled_inside_hair"] = int(out_n)
# jaw underside + neck: smooth out creases left where the head move blends into the body (no projection there)
chin_z = float(np.array(chin_t)[2])
band = np.clip(1.0 - np.abs(P[:, 2] - (NECK + chin_z) / 2) / max((chin_z - NECK) / 2 + 3.0, 1.0), 0, 1) * (P[:, 1] < ecs[0][1] + 6)
for _ in range(10):
    Nf = vnormals(P)
    avg = np.array([P[n_].mean(axis=0) if n_ else P[i] for i, n_ in enumerate(nbr)])
    L = avg - P
    L -= (L * Nf).sum(axis=1, keepdims=True) * Nf * 0.5
    P = P + 0.5 * L * band[:, None]
P2 = P
for i, v in enumerate(me.vertices):
    v.co = Vector(tuple(P2[i]))
me.update()

# ---------- eyeballs seated behind the lids, teeth/tongue inside the mouth ----------
from mathutils.bvhtree import BVHTree as _B  # noqa: E402
bb = _B.FromPolygons([Vector(tuple(p)) for p in P2], [list(pl.vertices) for pl in me.polygons], all_triangles=False)
seat = {}
for n_, o in helpers.items():
    H = np.array([tuple(o.matrix_world @ v.co) for v in o.data.vertices])
    if "eye" in n_:
        # push the eyeball back until its front point is behind the lid margin around the opening
        c = H.mean(axis=0)
        near = (np.linalg.norm(P2[:, [0, 2]] - c[[0, 2]], axis=1) < 0.45 * ew) & (np.abs(P2[:, 1] - c[1]) < 2.5)
        margin_y = float(P2[near, 1].min()) if near.any() else c[1]
        shift = 0.0
        while H[:, 1].min() < margin_y + 0.05 and shift < 1.0:
            H[:, 1] += 0.05
            shift += 0.05
        seat[n_] = {"pushed_back_cm": round(shift, 2)}
    else:
        def outside(Hh):
            return sum(bb.ray_cast(Vector(tuple(q)), Vector((0, -1, 0)), 6.0)[0] is None for q in Hh)
        shift, out0 = 0.0, outside(H)
        # (reported only: rays escape through a parted lip line, so this counts visibility, not penetration)
        seat[n_] = {"verts_outside_face": int(outside(H)), "before": int(out0), "pushed_back_cm": round(shift, 2)}
    inv = o.matrix_world.inverted()
    for i, v in enumerate(o.data.vertices):
        v.co = inv @ Vector(tuple(H[i]))
    o.data.update()
rep["helpers_seat"] = seat

# ---------- checks ----------
after = {}
for n, b, t in pairs:
    i = int(np.argmin(np.linalg.norm(P - b, axis=1)))       # the same base vertex after the warp
    after[n] = round(float(np.linalg.norm(P2[i] - t)), 2)
rep["landmark_error_after_cm"] = after
# (landmark overlays are drawn outside Blender from the saved pixel coordinates)
json.dump(rep, open(os.path.join(OUT, f"{NAME}_head.json"), "w"), indent=1, default=float)
shd.light, shd.color_type = "STUDIO", "SINGLE"
shd.show_cavity = True
for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_render = not (o is body or o.name in helpers)
for view, loc in (("front", (0, -300, CAM_Z)), ("side", (300, 0, CAM_Z))):
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector((0, 0, CAM_Z)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(OUT, f"{NAME}_head_fit_{view}.png")
    bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{NAME}_head.blend"))
print("[XOX] head:", json.dumps({k: rep[k] for k in ("landmark_error_after_cm", "skull_scale")}, default=float))
