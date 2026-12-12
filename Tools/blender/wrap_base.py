"""Wrap the MakeHuman base mesh (CC0) onto an approved Meshy likeness (C001 game-mesh route, design D3 pilot note).

  blender -b --factory-startup --python Tools/blender/wrap_base.py -- <base.obj> <meshy.glb> <out_dir> [name]

Milestone 1 (body): the base body is scaled to the target height, rigged from its own joint markers (automatic
weights), posed to the target's T-pose (arm and leg directions), re-proportioned (piecewise height map through
crotch / shoulder line / neck, arm stretch to the fingertip span), then wrapped: repeated nearest-surface projection
with the displacement field Laplacian-smoothed over the base topology, so quads stay even and the base's loops survive.
Hands (under the gloves) and the head (hair + anime face, milestone 2) are fitted by scale only and feathered out of
the wrap mask.

Writes <out_dir>/<name>_T.blend (wrapped base, its rig, joint markers, the target) + <name>_wrap.json (fit errors)
and front / side / 3-4 renders (wrapped mesh over the target silhouette).
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:]
BASE, TARGET, OUT = argv[0], argv[1], argv[2]
NAME = argv[3] if len(argv) > 3 else "C001_Fight"
os.makedirs(OUT, exist_ok=True)
rep = {"base": os.path.basename(BASE), "target": os.path.basename(TARGET)}

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
# (scene unit scale is set to 0.01 = 1 BU per cm only before saving: importers rescale geometry if it's set first;
#  the Meshy GLBs already carry centimetre values)

# ---------------- target ----------------
bpy.ops.import_scene.gltf(filepath=TARGET)
tparts = [o for o in bpy.data.objects if o.type == "MESH"]
for o in tparts:
    o.name = "TGT_" + o.name
deps = bpy.context.evaluated_depsgraph_get()
tgt_verts, tgt_polys, off = [], [], 0
for o in tparts:
    me = o.evaluated_get(deps).to_mesh()
    mw = o.matrix_world
    tgt_verts += [mw @ v.co for v in me.vertices]
    tgt_polys += [[i + off for i in p.vertices] for p in me.polygons]
    off += len(me.vertices)
    o.evaluated_get(deps).to_mesh_clear()
TV = np.array([tuple(v) for v in tgt_verts])
# wrap surface: a lightly smoothed proxy of the target. Garment micro-edges (straps, hems, the
# choker and the head-swap double layer) would otherwise crumple the quads; colour detail comes from the bake.
VOXEL = float(os.environ.get("XOX_WRAP_VOXEL", 0))      # 0 = no remesh (voxelising open Meshy surfaces makes a
                                                         # two-sided shell the projection snaps into)
pm = bpy.data.meshes.new("TGT_proxy")
pm.from_pydata([tuple(v) for v in tgt_verts], [], tgt_polys)
proxy = bpy.data.objects.new("TGT_proxy", pm)
sc.collection.objects.link(proxy)
if VOXEL > 0:
    rm = proxy.modifiers.new("remesh", "REMESH")
    rm.mode, rm.voxel_size, rm.adaptivity = "VOXEL", VOXEL, 0.0
sm = proxy.modifiers.new("smooth", "SMOOTH")
sm.factor, sm.iterations = 0.5, int(os.environ.get("XOX_WRAP_SMOOTH", 10))
dgp = bpy.context.evaluated_depsgraph_get()
tbvh = BVHTree.FromObject(proxy, dgp)
tbvh_raw = BVHTree.FromPolygons(tgt_verts, tgt_polys, all_triangles=False)
proxy.hide_render = True
rep["wrap_proxy"] = {"voxel_cm": VOXEL, "smooth_iters": sm.iterations}
t_top = TV[:, 2].max()
rep["target_height_cm"] = round(float(t_top), 1)

# ---------------- base ----------------
bpy.ops.wm.obj_import(filepath=BASE, use_split_groups=True)
objs = {o.name: o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("TGT_")}
body = objs["body"]
joints = {}
for n, o in objs.items():
    if n.startswith("joint-"):
        vs = [o.matrix_world @ v.co for v in o.data.vertices]
        joints[n[6:]] = sum(vs, Vector()) / len(vs)
keep = {"body", "helper-l-eye", "helper-r-eye", "helper-upper-teeth", "helper-lower-teeth", "helper-tongue"}
for n, o in list(objs.items()):
    if n not in keep:
        bpy.data.objects.remove(o)
parts = [bpy.data.objects[n] for n in keep if n in bpy.data.objects]
# base is in decimetres, Z up, facing -Y; ground at the joint-ground marker
g = joints["ground"]
base_h = max((body.matrix_world @ v.co).z for v in body.data.vertices) - g.z
s = t_top / base_h
xf = Matrix.Diagonal((s, s, s, 1.0)) @ Matrix.Translation(-g)
for o in parts:
    o.data.transform(o.matrix_world)
    o.matrix_world = Matrix.Identity(4)
    o.data.transform(xf)
for k in joints:
    joints[k] = xf @ joints[k]
rep["base_scale_to_cm"] = round(s, 3)
J = lambda n: joints[n].copy()

# ---------------- rig from joint markers ----------------
arm_data = bpy.data.armatures.new("BaseRig")
rig = bpy.data.objects.new("BaseRig", arm_data)
sc.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
eb = arm_data.edit_bones


def bone(name, h, t, parent=None):
    b = eb.new(name)
    b.head, b.tail = h, t
    if (t - h).length < 1e-3:
        b.tail = h + Vector((0, 0, 1))
    if parent:
        b.parent = eb[parent]
        b.use_connect = False
    return name


spine = sorted(["pelvis", "spine-1", "spine-2", "spine-3", "spine-4", "neck", "head", "head-2"], key=lambda n: joints[n].z)
prev = None
for a, b_ in zip(spine, spine[1:]):
    prev = bone(f"sp_{a}", J(a), J(b_), prev)
chest = f"sp_{spine[spine.index('neck') - 1]}"
hips = f"sp_{spine[0]}"
for s_ in "lr":
    p = bone(f"clav_{s_}", J(f"{s_}-clavicle"), J(f"{s_}-shoulder"), chest)
    p = bone(f"uarm_{s_}", J(f"{s_}-shoulder"), J(f"{s_}-elbow"), p)
    p = bone(f"farm_{s_}", J(f"{s_}-elbow"), J(f"{s_}-hand"), p)
    hb = bone(f"hand_{s_}", J(f"{s_}-hand"), J(f"{s_}-finger-3-1"), p)
    for f_ in range(1, 6):                       # finger N: joints N-1 (metacarpal) .. N-4; tip extrapolated
        prevb = hb
        js = [J(f"{s_}-finger-{f_}-{k}") for k in range(1, 5)]
        js.append(js[-1] + (js[-1] - js[-2]) * 0.8)
        for k in range(4):
            prevb = bone(f"fing_{s_}_{f_}_{k + 1}", js[k], js[k + 1], prevb)
    p = bone(f"thigh_{s_}", J(f"{s_}-upper-leg"), J(f"{s_}-knee"), hips)
    p = bone(f"calf_{s_}", J(f"{s_}-knee"), J(f"{s_}-ankle"), p)
    bone(f"foot_{s_}", J(f"{s_}-ankle"), J(f"{s_}-toe-3-1"), p)
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.select_all(action="DESELECT")
body.select_set(True)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
vg = {g_.index: g_.name for g_ in body.vertex_groups}
rep["auto_weight_groups"] = len(vg)


def group_weight(prefixes):
    w = np.zeros(len(body.data.vertices))
    for v in body.data.vertices:
        for ge in v.groups:
            if any(vg[ge.group].startswith(p) for p in prefixes):
                w[v.index] += ge.weight
    return np.clip(w, 0, 1)


# ---------------- target landmarks ----------------
def slice_pts(zlo, zhi):
    m = (TV[:, 2] >= zlo) & (TV[:, 2] < zhi)
    return TV[m]


far = TV[np.abs(TV[:, 0]) > 0.75 * np.abs(TV[:, 0]).max()]
t_arm_z = float(np.median(far[:, 2]))
t_tip_x = float(np.abs(TV[:, 0]).max())
feet = {s_: TV[(TV[:, 2] < 10) & ((TV[:, 0] > 0) if s_ == "l" else (TV[:, 0] < 0))] for s_ in "lr"}
t_ankle = {s_: Vector((float(np.median(f[:, 0])), float(np.median(f[:, 1])), 8.0)) for s_, f in feet.items()}


def crotch_z(pts_fn, lo=40, hi=110):
    for z in np.arange(lo, hi, 0.5):
        sl = pts_fn(z, z + 0.5)
        if len(sl) and np.any((np.abs(sl[:, 0]) < 1.5)):
            return float(z)
    return None


t_crotch = crotch_z(slice_pts)
rep["target_landmarks"] = {"arm_z": round(t_arm_z, 1), "tip_x": round(t_tip_x, 1), "crotch_z": t_crotch,
                           "ankles": {k: [round(c, 1) for c in v] for k, v in t_ankle.items()}}

P_REST = np.array([tuple(v.co) for v in body.data.vertices])

# ---------------- pose base to the target T-pose ----------------
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="POSE")


def aim(pb_name, target_dir):
    pb = rig.pose.bones[pb_name]
    bpy.context.view_layer.update()
    m = pb.matrix.copy()
    cur = (m.to_3x3() @ Vector((0, 1, 0))).normalized()
    q = cur.rotation_difference(target_dir.normalized())
    head = m.to_translation()
    pb.matrix = Matrix.Translation(head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-head) @ m
    bpy.context.view_layer.update()


for s_, sign in (("l", 1), ("r", -1)):
    sh = rig.pose.bones[f"uarm_{s_}"].head
    d = Vector((sign * (t_tip_x - abs(sh.x)), 0, t_arm_z - sh.z))
    for b_ in (f"uarm_{s_}", f"farm_{s_}", f"hand_{s_}"):
        aim(b_, d)
    hip = rig.pose.bones[f"thigh_{s_}"].head
    leg = t_ankle[s_] - hip
    for b_ in (f"thigh_{s_}", f"calf_{s_}"):
        aim(b_, leg)
bpy.ops.object.mode_set(mode="OBJECT")
# bake the pose into the mesh (and carry the helpers rigidly with the head)
dg = bpy.context.evaluated_depsgraph_get()
posed = body.evaluated_get(dg).to_mesh()
P = np.array([tuple(v.co) for v in posed.vertices])
body.evaluated_get(dg).to_mesh_clear()
# per-vertex linear-blend matrices of this A->T pose: pose_to_bind inverts them to bring the wrapped mesh back to the
# base's own A-pose (its modelled shoulders) instead of re-posing T->A with a rough rig (crushed deltoids)
_dm = {pb.name: np.array(pb.matrix @ pb.bone.matrix_local.inverted()) for pb in rig.pose.bones}
_gn = {g_.index: g_.name for g_ in body.vertex_groups}
LBS = np.zeros((len(body.data.vertices), 4, 4))
for v in body.data.vertices:
    tot = 0.0
    for ge in v.groups:
        m_ = _dm.get(_gn[ge.group])
        if m_ is not None and ge.weight > 0:
            LBS[v.index] += ge.weight * m_
            tot += ge.weight
    LBS[v.index] = LBS[v.index] / tot if tot > 1e-6 else np.eye(4)
np.save(os.path.join(OUT, f"{NAME}_lbs_A_to_T.npy"), LBS)
pose_joint = {}
for pb in rig.pose.bones:
    pose_joint[pb.name] = (pb.head.copy(), pb.tail.copy())

# ---------------- re-proportion: height map + arm stretch ----------------
def base_crotch(Pa):
    for z in np.arange(40, 110, 0.5):
        m = (Pa[:, 2] >= z) & (Pa[:, 2] < z + 0.5)
        if np.any(np.abs(Pa[m, 0]) < 1.5):
            return float(z)
    return None


b_crotch = base_crotch(P)
farb = P[np.abs(P[:, 0]) > 0.75 * np.abs(P[:, 0]).max()]
b_arm_z = float(np.median(farb[:, 2]))
b_top = float(P[:, 2].max())
t_neck = 141.2                                   # seam height of the approved head swap (meshy README)
b_neck = float(joints["neck"].z) + (pose_joint[f"sp_neck"][0].z - joints["neck"].z)
src = [0.0, b_crotch, b_arm_z, b_neck, b_top]
dst = [0.0, t_crotch, t_arm_z, t_neck, t_top]
# Knee pin (ROM review round 12, director-approved): without it the base knee lands proportionally between floor and
# crotch, ~6 cm below the sculpt's knee (C001 has short thighs and long shins), and the base's knee loops, its joint
# marker and the MakeHuman weights all bend below the painted kneecap. XOX_WRAP_KNEE_Z = the sculpt's knee pivot
# height in cm (C001: 48, just under the painted kneecap); 0 = off.
T_KNEE = float(os.environ.get("XOX_WRAP_KNEE_Z", "48" if NAME.startswith("C001") else "0"))
if T_KNEE > 0:
    b_knee = float((pose_joint["calf_l"][0].z + pose_joint["calf_r"][0].z) / 2)
    src.insert(1, b_knee)
    dst.insert(1, T_KNEE)
order = np.argsort(src)
P[:, 2] = np.interp(P[:, 2], np.array(src)[order], np.array(dst)[order])
rep["height_map"] = {"src": [round(x, 1) for x in src], "dst": [round(x, 1) for x in dst]}
for o_ in parts:                                  # eyes, teeth, tongue ride with the head through the same height map
    if o_ is body:
        continue
    for v in o_.data.vertices:
        v.co.z = float(np.interp(v.co.z, np.array(src)[order], np.array(dst)[order]))
w_arm = {s_: group_weight([f"uarm_{s_}", f"farm_{s_}", f"hand_{s_}", f"fing_{s_}_"]) for s_ in "lr"}
for s_, sign in (("l", 1), ("r", -1)):
    shx = abs(pose_joint[f"uarm_{s_}"][0].x)
    side = (P[:, 0] * sign) > shx
    cur_tip = float(np.abs(P[side, 0]).max())
    k = (t_tip_x - shx) / (cur_tip - shx)
    x = np.abs(P[:, 0])
    stretched = shx + (x - shx) * k
    wa = np.clip(w_arm[s_] * 1.2, 0, 1) * side
    P[:, 0] = np.where(side, sign * (x + (stretched - x) * wa), P[:, 0])
    rep[f"arm_stretch_{s_}"] = round(k, 3)

# ---------------- slice-centroid alignment (legs, torso, arms) ----------------
# Nearest-point projection collapses thin limbs (both sides of a calf snap to the near side) when the base limb is
# offset from the target's. Shift each 2 cm slab of each limb so its centroid matches the target slab's first.
def slab_align(sel_b, sel_t, axis, perp, step=2.0, weight=None):
    vals_b, vals_t = P[sel_b, axis], TV[sel_t, axis]
    if not len(vals_b) or not len(vals_t):
        return 0
    lo, hi = max(vals_b.min(), vals_t.min()), min(vals_b.max(), vals_t.max())
    cs, offs = [], []
    for c in np.arange(lo, hi, step):
        mb = sel_b & (np.abs(P[:, axis] - c) < step / 2)
        mt = sel_t & (np.abs(TV[:, axis] - c) < step / 2)
        if mb.sum() > 3 and mt.sum() > 10:
            # target centroid from the slab's extent (vertex density on Meshy meshes is uneven)
            tc = (TV[mt][:, perp].min(axis=0) + TV[mt][:, perp].max(axis=0)) / 2
            bc = (P[mb][:, perp].min(axis=0) + P[mb][:, perp].max(axis=0)) / 2
            cs.append(c)
            offs.append(tc - bc)
    if len(cs) < 3:
        return 0
    cs, offs = np.array(cs), np.array(offs)
    for k in range(offs.shape[1]):                       # smooth along the limb
        offs[:, k] = np.convolve(np.pad(offs[:, k], 2, mode="edge"), np.ones(5) / 5, mode="valid")
    w = np.ones(len(P)) if weight is None else weight
    for k, ax in enumerate(perp):
        P[sel_b, ax] += np.interp(P[sel_b, axis], cs, offs[:, k]) * w[sel_b]
    return len(cs)


tc_ = t_crotch
leg_w = {s_: group_weight([f"thigh_{s_}", f"calf_{s_}", f"foot_{s_}"]) for s_ in "lr"}
al = {}
for s_, sign in (("l", 1), ("r", -1)):
    sel_b = (P[:, 0] * sign > 0) & (P[:, 2] < tc_ + 4) & (leg_w[s_] > 0.3)
    sel_t = (TV[:, 0] * sign > 0) & (TV[:, 2] < tc_ - 1)
    al[f"leg_{s_}"] = slab_align(sel_b, sel_t, 2, [0, 1], weight=np.clip(leg_w[s_] * 1.5, 0, 1))
    shx = abs(pose_joint[f"uarm_{s_}"][0].x)
    sel_b = (P[:, 0] * sign > shx + 4) & (np.clip(w_arm[s_], 0, 1) > 0.3)
    sel_t = (TV[:, 0] * sign > shx + 4) & (np.abs(TV[:, 2] - t_arm_z) < 20)
    al[f"arm_{s_}"] = slab_align(sel_b, sel_t, 0, [1, 2], weight=np.clip(w_arm[s_] * 1.5, 0, 1))
torso_b = (P[:, 2] > tc_ + 2) & (P[:, 2] < t_neck - 3) & (np.abs(P[:, 0]) < 22)
torso_t = (TV[:, 2] > tc_ + 2) & (TV[:, 2] < t_neck - 3) & (np.abs(TV[:, 0]) < 22)
al["torso_y"] = slab_align(torso_b, torso_t, 2, [1])
rep["slab_align_slices"] = al

# ---------------- fingers: rotate each finger at its knuckle to best match the target finger ----------------
def rot_mat(axis, deg):
    a = math.radians(deg)
    c, s_ = math.cos(a), math.sin(a)
    x, y, z = axis
    return np.array([[c + x * x * (1 - c), x * y * (1 - c) - z * s_, x * z * (1 - c) + y * s_],
                     [y * x * (1 - c) + z * s_, c + y * y * (1 - c), y * z * (1 - c) - x * s_],
                     [z * x * (1 - c) - y * s_, z * y * (1 - c) + x * s_, c + z * z * (1 - c)]])


hand_fit = {}
for s_, sign in (("l", 1), ("r", -1)):
    wh_ = group_weight([f"hand_{s_}", f"fing_{s_}_"])
    hv = wh_ > 0.5
    if hv.sum() < 20:
        continue
    x0 = float(np.abs(P[hv, 0]).min())                         # wrist end of the hand
    x1 = float(np.abs(P[hv, 0]).max())
    xs = x0 + 0.35 * (x1 - x0)                                 # across the knuckles / glove
    bm_ = hv & (np.abs(np.abs(P[:, 0]) - xs) < 0.6)
    tm_ = (np.abs(TV[:, 0] * sign - xs) < 0.6) & (np.abs(TV[:, 2] - t_arm_z) < 10)
    if bm_.sum() < 5 or tm_.sum() < 5:
        continue
    ky = float(np.ptp(TV[tm_, 1]) / max(np.ptp(P[bm_, 1]), 1e-3))
    kz = float(np.ptp(TV[tm_, 2]) / max(np.ptp(P[bm_, 2]), 1e-3))
    ky, kz = float(np.clip(ky, 0.8, 1.4)), float(np.clip(kz, 0.8, 1.6))
    cy = (P[bm_, 1].min() + P[bm_, 1].max()) / 2
    cz = (P[bm_, 2].min() + P[bm_, 2].max()) / 2
    tcy = (TV[tm_, 1].min() + TV[tm_, 1].max()) / 2
    tcz = (TV[tm_, 2].min() + TV[tm_, 2].max()) / 2
    w_ = np.clip(wh_, 0, 1)
    P[:, 1] = P[:, 1] + ((cy + (P[:, 1] - cy) * ky + (tcy - cy)) - P[:, 1]) * w_
    P[:, 2] = P[:, 2] + ((cz + (P[:, 2] - cz) * kz + (tcz - cz)) - P[:, 2]) * w_
    hand_fit[s_] = {"width_scale": round(ky, 3), "thickness_scale": round(kz, 3)}
rep["hand_fit"] = hand_fit

finger_fit = {}
for s_ in "lr":
    for f_ in range(1, 6):
        wf_raw = group_weight([f"fing_{s_}_{f_}_{k}" for k in (2, 3, 4)])
        ring = (wf_raw > 0.35) & (wf_raw < 0.65)
        wf = np.clip((wf_raw - 0.3) / 0.6, 0, 1) ** 2          # palm verts with small finger weights stay put
        sel = np.nonzero(wf > 0.02)[0]
        core = np.nonzero(wf > 0.5)[0]
        if ring.sum() < 3 or len(core) < 10:
            continue
        piv = P[ring].mean(axis=0)
        Q = P[sel] - piv

        def score(R):
            pts = (Q @ R.T) * wf[sel][:, None] + Q * (1 - wf[sel][:, None]) + piv
            cpts = pts[np.isin(sel, core)]
            return float(np.mean([min(tbvh_raw.find_nearest(Vector(tuple(q)))[3], 5.0) for q in cpts[::2]]))

        best = (score(np.eye(3)), 0, 0)
        base_score = best[0]
        lim = 30 if f_ == 1 else 15                         # gentle corrections; the thumb gets a wider search
        twists = range(-30, 31, 10) if f_ == 1 else (0,)
        best = (best[0], 0, 0, 0)
        for tw in twists:                                   # thumb: rotation about the arm axis (X)
            for bend in range(-lim, lim + 1, 5):            # flexion: about Y (arm along X, palm down)
                for spread in range(-lim, lim + 1, 5):      # abduction: about Z
                    R = rot_mat((1, 0, 0), tw) @ rot_mat((0, 0, 1), spread) @ rot_mat((0, 1, 0), bend)
                    sc_ = score(R)
                    if sc_ < best[0] - 0.02:                # prefer the smaller rotation on ties
                        best = (sc_, bend, spread, tw)
        R = rot_mat((1, 0, 0), best[3]) @ rot_mat((0, 0, 1), best[2]) @ rot_mat((0, 1, 0), best[1])
        P[sel] = (Q @ R.T) * wf[sel][:, None] + Q * (1 - wf[sel][:, None]) + piv
        finger_fit[f"{s_}{f_}"] = {"bend": best[1], "spread": best[2], "twist": best[3],
                                   "score_cm": [round(base_score, 2), round(best[0], 2)]}
rep["finger_fit"] = finger_fit
# the target's fingers are fuller than the base's: inflate the fingers slightly along their normals
_wf = group_weight(["fing_"])
_N = None


def _vn(Pa):
    Nn = np.zeros_like(Pa)
    for poly in body.data.polygons:
        idx = list(poly.vertices)
        pts = Pa[idx]
        nrm = np.zeros(3)
        for k in range(len(idx)):
            a, b_ = pts[k], pts[(k + 1) % len(idx)]
            nrm += np.array([(a[1] - b_[1]) * (a[2] + b_[2]), (a[2] - b_[2]) * (a[0] + b_[0]), (a[0] - b_[0]) * (a[1] + b_[1])])
        Nn[idx] += nrm
    return Nn / np.maximum(np.linalg.norm(Nn, axis=1, keepdims=True), 1e-9)


FINGER_INFLATE = float(os.environ.get("XOX_FINGER_INFLATE", 0.15))
P = P + _vn(P) * (FINGER_INFLATE * np.clip(_wf * 1.5, 0, 1))[:, None]
rep["finger_inflate_cm"] = FINGER_INFLATE

# ---------------- wrap ----------------
me = body.data
P0 = P_REST
nbr = [[] for _ in range(len(me.vertices))]
for e in me.edges:
    a, b_ = e.vertices
    nbr[a].append(b_)
    nbr[b_].append(a)
w_hand = group_weight(["hand_", "fing_"])
w_head = group_weight(["sp_head", "sp_neck"])
mask = np.clip(1.0 - 3.0 * w_hand - 1.2 * w_head, 0, 1)     # hands: fitted by scale + finger angles, not wrapped
                                                            # (the target's close-set fingers fuse under projection)


def vertex_normals(Pa):
    Nn = np.zeros_like(Pa)
    for poly in me.polygons:
        idx = list(poly.vertices)
        pts = Pa[idx]
        nrm = np.zeros(3)
        for k in range(len(idx)):                  # Newell's method
            a, b_ = pts[k], pts[(k + 1) % len(idx)]
            nrm += np.array([(a[1] - b_[1]) * (a[2] + b_[2]), (a[2] - b_[2]) * (a[0] + b_[0]), (a[0] - b_[0]) * (a[1] + b_[1])])
        Nn[idx] += nrm
    ln = np.linalg.norm(Nn, axis=1, keepdims=True)
    return Nn / np.maximum(ln, 1e-9)


def smooth_field(F, iters, lam=0.5):
    for _ in range(iters):
        avg = np.array([F[n].mean(axis=0) if n else F[i] for i, n in enumerate(nbr)])
        F = F + lam * (avg - F)
    return F


for _ in range(3):
    mask = smooth_field(mask[:, None], 2)[:, 0]
# neck band: the target has the choker + the head-swap seam there (two layers). Don't project; relax only (the choker
# is a separate shell that covers it).
neck = np.clip(1.0 - np.abs(P[:, 2] - (t_neck - 3)) / 6.0, 0, 1) * (np.abs(P[:, 0]) < 9)
neck = smooth_field(neck[:, None].astype(float), 3)[:, 0]
proj_w = mask * (1.0 - neck)
# head + hands: fit by scale (target head width / depth at mid-face height)
head_c = Vector(tuple(P[w_head > 0.5].mean(axis=0)))
hz = (t_neck + t_top) / 2
tw = slice_pts(hz - 1, hz + 1)
bw = P[(np.abs(P[:, 2] - hz) < 1) & (w_head > 0.5)]
if len(tw) and len(bw):
    sx = (np.ptp(tw[:, 0]) / max(np.ptp(bw[:, 0]), 1e-3))
    sy = (np.ptp(tw[:, 1]) / max(np.ptp(bw[:, 1]), 1e-3))
    rep["head_scale_xy"] = [round(float(sx), 3), round(float(sy), 3)]
hist = []
for it in range(8):
    D = np.zeros_like(P)
    dist = np.zeros(len(P))
    N = vertex_normals(P)
    for i, p in enumerate(P):
        if mask[i] <= 0.01:
            continue
        pv, nv = Vector(tuple(p)), Vector(tuple(N[i]))
        hit = tbvh.find_nearest(pv)
        if hit[0] is not None and hit[1].dot(nv) < 0.2:
            # nearest surface faces the other way (the far side of a thin limb): search along the normal instead
            best = None
            for d_ in (nv, -nv):
                h = tbvh.ray_cast(pv, d_, 15.0)
                if h[0] is not None and h[1].dot(nv) > 0.2 and (best is None or h[3] < best[3]):
                    best = h
            hit = best if best is not None else (None, None, None, None)
        if hit[0] is not None:
            D[i] = np.array(tuple(hit[0])) - p
            dist[i] = (hit[0] - pv).length
    D = smooth_field(D, max(2, 12 - it * 2))
    P = P + D * proj_w[:, None] * (0.6 if it < 6 else 1.0)
    m = mask > 0.5
    hist.append(round(float(np.mean(dist[m])), 3))
rep["wrap_mean_dist_cm_by_iter"] = hist

# ---------------- relax + reproject: even out crumpled quads (shoulders, neck, hem) while staying on the surface ----
def project(Pa, Nn, i):
    pv, nv = Vector(tuple(Pa[i])), Vector(tuple(Nn[i]))
    hit = tbvh.find_nearest(pv)
    if hit[0] is not None and hit[1].dot(nv) < 0.2:
        best = None
        for d_ in (nv, -nv):
            h = tbvh.ray_cast(pv, d_, 6.0)
            if h[0] is not None and h[1].dot(nv) > 0.2 and (best is None or h[3] < best[3]):
                best = h
        hit = best if best is not None else (None,) * 4
    return None if hit[0] is None else np.array(tuple(hit[0]))


RELAX = 12
for it in range(RELAX):
    N = vertex_normals(P)
    avg = np.array([P[nb].mean(axis=0) if nb else P[i] for i, nb in enumerate(nbr)])
    L = avg - P
    L -= (L * N).sum(axis=1, keepdims=True) * N            # tangential only: no shrinking
    P = P + 0.6 * L * mask[:, None]
    N = vertex_normals(P)
    for i in range(len(P)):
        if proj_w[i] > 0.01:
            q = project(P, N, i)
            if q is not None:
                P[i] = P[i] + (q - P[i]) * proj_w[i]
rep["relax_iterations"] = RELAX

# quad quality: corner-angle deviation from 90 deg over the wrapped quads (base mesh before vs after)
def quad_dev(Pa):
    dev = []
    for poly in me.polygons:
        if len(poly.vertices) != 4 or mask[list(poly.vertices)].min() < 0.5:
            continue
        idx = list(poly.vertices)
        for k in range(4):
            a, b_, c = Pa[idx[k - 1]], Pa[idx[k]], Pa[idx[(k + 1) % 4]]
            u, v = a - b_, c - b_
            cs = np.dot(u, v) / max(np.linalg.norm(u) * np.linalg.norm(v), 1e-9)
            dev.append(abs(math.degrees(math.acos(max(-1, min(1, cs)))) - 90))
    dev = np.array(dev)
    return {"mean": round(float(dev.mean()), 1), "p95": round(float(np.percentile(dev, 95)), 1)}


rep["quad_angle_dev_deg"] = {"base_before": quad_dev(P0), "after": quad_dev(P)}

# final error, both ways (body region only)
fin = []
for i, p in enumerate(P):
    if proj_w[i] > 0.5:
        fin.append(tbvh.find_nearest(Vector(tuple(p)))[3])
fin = np.array(fin)
rep["base_to_target_cm"] = {"mean": round(float(fin.mean()), 2), "p95": round(float(np.percentile(fin, 95)), 2),
                            "max": round(float(fin.max()), 2)}
for i, v in enumerate(me.vertices):
    v.co = Vector(tuple(P[i]))
body.modifiers.clear()
me.update()
wb = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
body_zone = (TV[:, 2] > 10) & (TV[:, 2] < t_neck - 2) & (np.abs(TV[:, 0]) < 0.6 * t_tip_x)
samp = TV[body_zone][:: max(1, int(body_zone.sum() // 20000))]
back = np.array([wb.find_nearest(Vector(tuple(p)))[3] for p in samp])
rep["target_to_base_cm"] = {"mean": round(float(back.mean()), 2), "p95": round(float(np.percentile(back, 95)), 2),
                            "samples": int(len(samp))}
rep["triangles"] = sum(len(p.vertices) - 2 for p in me.polygons)

# ---------------- renders: wrapped wire-ish mesh over the target ----------------
body.name = f"{NAME}_Base_T"
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "OBJECT"
sc.display.shading.show_cavity = True
for o in tparts:
    o.color = (0.95, 0.55, 0.45, 1)
body.color = (0.6, 0.75, 0.95, 1)
sc.render.resolution_x, sc.render.resolution_y = 900, 1000
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
cam.data.type = "ORTHO"
cam.data.ortho_scale = 190
sc.collection.objects.link(cam)
sc.camera = cam
for view, loc in (("front", (0, -600, 85)), ("side", (600, 0, 85)), ("34", (420, -420, 95))):
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector((0, 0, 85)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    for show_tgt, tag in ((False, "wrap"), (True, "both")):
        for o in tparts:
            o.hide_render = not show_tgt
        sc.render.filepath = os.path.join(OUT, f"{NAME}_wrap_{view}_{tag}.png")
        bpy.ops.render.render(write_still=True)
rig.hide_render = True
sc.unit_settings.scale_length = 0.01            # pipeline convention: 1 BU = 1 cm
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{NAME}_T.blend"))
json.dump(rep, open(os.path.join(OUT, f"{NAME}_wrap.json"), "w"), indent=1)
print("[XOX] wrap:", json.dumps(rep))
