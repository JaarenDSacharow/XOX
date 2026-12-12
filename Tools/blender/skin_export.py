"""M5a: fit the Fighter Skeleton to C001's proportions, skin every part, export the game FBX (task 7.1).

  blender -b --python Tools/blender/skin_export.py -- <name>_A.blend <FighterSkeleton_Ref.blend> <out.fbx> [name]

Skeleton fit (per-mesh bone translations, design: shared SKEL_Fighter): bones are MOVED, never rotated, so every
Mannequin/Fighter animation keeps working; only joint positions follow Rin.
  * joints measured on the mesh = centroid of the vertex ring where the wrap rig's parent/child weights hand over:
    clavicle, upper arm, forearm, hand, finger knuckles (MCP / PIP / DIP), thigh, calf, foot
  * pelvis = Fighter pelvis moved with the hip-joint midpoint; spine and neck scaled between pelvis and head
  * other bones (twists, metacarpals, ball, IK, jaw) keep their offset from their parent, scaled by the parent
    segment's length ratio; IK bones copy their target bones; FACIAL_eye_* go to the eyeball centres
Skinning: automatic (heat) weights on the body for the deform bones (IK, root and eyes excluded), max 4 influences,
normalised. Hair -> head; upper teeth -> head; lower teeth + tongue -> FACIAL_jaw; eyeballs -> FACIAL_eye_l/r;
gloves + choker -> the body's weights (nearest face, interpolated).
Export: the reference skeleton's FBX settings (armature object `root`, no leaf bones, cm, -Z forward / Y up).
Writes <out>_skin.json and the skinned .blend next to the FBX's work folder.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, FREF, FBX = argv[0], argv[1], argv[2]
NAME = argv[3] if len(argv) > 3 else "C001_Fight"
rep = {}
bpy.ops.wm.open_mainfile(filepath=SRC)
sc = bpy.context.scene
body = bpy.data.objects[f"{NAME}_Body"]
hair = bpy.data.objects[f"{NAME}_Hair"]
gloves = bpy.data.objects[f"{NAME}_Gloves"]
choker = bpy.data.objects[f"{NAME}_Choker"]
helpers = {o.name: o for o in bpy.data.objects if o.name.startswith("helper-")}
for o in [o for o in bpy.data.objects if o.type == "ARMATURE"]:
    bpy.data.objects.remove(o)

# ---------- bind-mesh untangle (ROM review round 7) ----------
# pose_to_bind's T -> A conversion (linear-blend arm drop, shoulder narrowing, deltoid-cap pull) folds the front of the
# deltoid and the neck base into overlapping triangles. They are already there in the bind pose and every arm raise /
# reach / punch turns them into fins; weights and correctives can't remove them. Vertices of folded faces (and of
# near-folds), grown by a ring, are relaxed (Taubin smoothing, which keeps the volume) until no fold is left; the rest
# of the mesh stays.
def _face_data(me_, P_):
    polys = [list(p.vertices) for p in me_.polygons]
    FN = np.zeros((len(polys), 3))
    FC = np.zeros((len(polys), 3))
    for k, vs in enumerate(polys):
        q = P_[vs]
        n = np.zeros(3)
        for a in range(len(vs)):                       # Newell normal (robust for non-planar quads)
            n += np.cross(q[a], q[(a + 1) % len(vs)])
        FN[k] = n / (np.linalg.norm(n) or 1.0)
        FC[k] = q.mean(axis=0)
    return polys, FN, FC


def folded_faces(me_, P_, region, thresh=-0.3):
    """Faces in `region` (a bool mask over face centres -> callable) that meet a neighbour at a fold."""
    polys, FN, FC = _face_data(me_, P_)
    ef = {}
    for k, p in enumerate(me_.polygons):
        for ek in p.edge_keys:
            ef.setdefault(ek, []).append(k)
    bad = np.zeros(len(polys), bool)
    for fs in ef.values():
        if len(fs) == 2 and FN[fs[0]] @ FN[fs[1]] < thresh:
            bad[fs[0]] = bad[fs[1]] = True
    return bad & region(FC), polys


def untangle(obj, region, near=0.2, rounds=20, iters=10, grow=1):
    me_ = obj.data
    P_ = np.array([tuple(v.co) for v in me_.vertices])
    P0_ = P_.copy()
    nb = [[] for _ in range(len(P_))]
    for e in me_.edges:
        a_, b_ = e.vertices
        nb[a_].append(b_)
        nb[b_].append(a_)
    first = None
    for r in range(rounds):
        bad, polys = folded_faces(me_, P_, region, thresh=near)
        n_bad = int(bad.sum())
        if first is None:
            first = n_bad
        if not n_bad:
            break
        sel = set(v for k in np.nonzero(bad)[0] for v in polys[k])
        for _ in range(grow + r // 3):                  # widen the patch if folds persist
            sel |= {n_ for v in list(sel) for n_ in nb[v]}
        idx = np.array(sorted(sel))
        for _ in range(iters):                          # Taubin (lambda / mu): relaxes without shrinking the patch
            for f_ in (0.5, -0.53):
                avg = np.array([P_[nb[i]].mean(axis=0) for i in idx])
                P_[idx] += f_ * (avg - P_[idx])
    for i, v in enumerate(me_.vertices):
        v.co = tuple(P_[i])
    me_.update()
    final, _ = folded_faces(me_, P_, region, thresh=-0.3)
    near_left, _ = folded_faces(me_, P_, region, thresh=near)
    moved = np.linalg.norm(P_ - P0_, axis=1)
    return {"near_folds_before": first, "near_folds_after": int(near_left.sum()), "folds_after": int(final.sum()),
            "verts_moved": int((moved > 0.01).sum()), "max_move_cm": round(float(moved.max()), 2)}



# ---------- append the Fighter armature ----------
with bpy.data.libraries.load(FREF, link=False) as (src, dst):
    dst.objects = [n for n in src.objects if n == "root"]
arm = dst.objects[0]
sc.collection.objects.link(arm)
arm.matrix_world = Matrix.Identity(4)
ORIG = {b.name: (b.head_local.copy(), b.tail_local.copy(), b.matrix_local.copy()) for b in arm.data.bones}
PARENT = {b.name: (b.parent.name if b.parent else None) for b in arm.data.bones}
ORDER = [b.name for b in arm.data.bones]                           # parents before children

# ---------- joints on Rin (weight hand-over rings of the wrap rig's groups) ----------
me = body.data
P = np.array([tuple(v.co) for v in me.vertices])
gname = {g.index: g.name for g in body.vertex_groups}
W = {}
for v in me.vertices:
    for ge in v.groups:
        W.setdefault(gname[ge.group], np.zeros(len(P)))[v.index] = ge.weight


def ring(a, b):
    wa, wb = W.get(a), W.get(b)
    if wa is None or wb is None:
        return None
    m = (wa > 0.2) & (wb > 0.2)
    if m.sum() < 3:
        m = (wa + wb > 0.5) & (np.abs(wa - wb) < 0.5)
    return Vector(tuple(P[m].mean(axis=0))) if m.any() else None


spine = sorted([g for g in W if g.startswith("sp_")], key=lambda g: float((P * W[g][:, None]).sum(0)[2] / max(W[g].sum(), 1e-6)))
chest = next((g for g in reversed(spine) if "neck" not in g and "head" not in g), spine[-1])
neck_g = next((g for g in spine if "neck" in g), None)
head_g = next((g for g in spine if g.endswith("head")), spine[-1])
T = {}
for s in "lr":
    T[f"clavicle_{s}"] = ring(chest, f"clav_{s}")
    T[f"upperarm_{s}"] = ring(f"clav_{s}", f"uarm_{s}")
    T[f"lowerarm_{s}"] = ring(f"uarm_{s}", f"farm_{s}")
    T[f"hand_{s}"] = ring(f"farm_{s}", f"hand_{s}")
    T[f"thigh_{s}"] = ring(spine[0], f"thigh_{s}")
    T[f"calf_{s}"] = ring(f"thigh_{s}", f"calf_{s}")
    T[f"foot_{s}"] = ring(f"calf_{s}", f"foot_{s}")
    for n_, f in (("thumb", 1), ("index", 2), ("middle", 3), ("ring", 4), ("pinky", 5)):
        if n_ == "thumb":
            T[f"thumb_01_{s}"] = ring(f"hand_{s}", f"fing_{s}_1_1") or ring(f"fing_{s}_1_1", f"fing_{s}_1_2")
            T[f"thumb_02_{s}"] = ring(f"fing_{s}_1_1", f"fing_{s}_1_2")
            T[f"thumb_03_{s}"] = ring(f"fing_{s}_1_2", f"fing_{s}_1_3")
        else:
            T[f"{n_}_metacarpal_{s}"] = ring(f"hand_{s}", f"fing_{s}_{f}_1")
            T[f"{n_}_01_{s}"] = ring(f"fing_{s}_{f}_1", f"fing_{s}_{f}_2")
            T[f"{n_}_02_{s}"] = ring(f"fing_{s}_{f}_2", f"fing_{s}_{f}_3")
            T[f"{n_}_03_{s}"] = ring(f"fing_{s}_{f}_3", f"fing_{s}_{f}_4")
# Anatomical pivots: the MakeHuman base's joint markers carried through the wrap (each joint moves with the mean
# displacement of its nearest base vertices; same topology). The weight-ring centroids above sit on the shoulder blade
# (7 cm behind the real shoulder joint), which humped the shoulders and sheared the neck in the ROM.
BASE_OBJ = os.environ.get("XOX_BASE_OBJ", os.path.join(os.path.dirname(__file__), "..", "..", "ArtSource", "Shared",
                                                      "BaseMesh", "makehuman_base.obj"))
wrap = json.load(open(os.path.join(os.path.dirname(SRC), f"{NAME}_wrap.json")))
before_ = set(bpy.data.objects)
bpy.ops.wm.obj_import(filepath=os.path.abspath(BASE_OBJ), use_split_groups=True)
new_objs = [o for o in bpy.data.objects if o not in before_]
bj = {}
for o in new_objs:
    if o.name.startswith("joint-"):
        vs = [o.matrix_world @ v.co for v in o.data.vertices]
        bj[o.name[6:].split(".")[0]] = sum(vs, Vector()) / len(vs)
bbody = next(o for o in new_objs if o.name.split(".")[0] == "body")
BR = np.array([tuple(bbody.matrix_world @ v.co) for v in bbody.data.vertices])
for o in new_objs:
    bpy.data.objects.remove(o)
g0 = bj["ground"]
sc_ = wrap["base_scale_to_cm"]
BR = (BR - np.array(tuple(g0))) * sc_
bj = {k: (v - g0) * sc_ for k, v in bj.items()}
src_, dst_ = wrap["height_map"]["src"], wrap["height_map"]["dst"]
if len(BR) == len(P):
    def carry(jn, k=10):
        j = np.array(tuple(bj[jn]))
        d = np.linalg.norm(BR - j, axis=1)
        idx = np.argsort(d)[:k]
        w = 1.0 / np.maximum(d[idx], 0.5)
        w /= w.sum()
        return Vector(tuple(j + ((P[idx] - BR[idx]) * w[:, None]).sum(axis=0)))
    JM = {"neck_01": "neck", "head": "head"}
    for s in "lr":
        JM.update({f"clavicle_{s}": f"{s}-clavicle", f"upperarm_{s}": f"{s}-shoulder", f"lowerarm_{s}": f"{s}-elbow",
                   f"hand_{s}": f"{s}-hand", f"thigh_{s}": f"{s}-upper-leg", f"calf_{s}": f"{s}-knee",
                   f"foot_{s}": f"{s}-ankle", f"thumb_01_{s}": f"{s}-finger-1-1", f"thumb_02_{s}": f"{s}-finger-1-2",
                   f"thumb_03_{s}": f"{s}-finger-1-3"})
        for n_, f in (("index", 2), ("middle", 3), ("ring", 4), ("pinky", 5)):
            JM.update({f"{n_}_metacarpal_{s}": f"{s}-finger-{f}-1", f"{n_}_01_{s}": f"{s}-finger-{f}-2",
                       f"{n_}_02_{s}": f"{s}-finger-{f}-3", f"{n_}_03_{s}": f"{s}-finger-{f}-4"})
    rep["joints_from_base_markers"] = {}
    for fb, mj in JM.items():
        if mj in bj and fb in ORIG:
            new = carry(mj)
            if fb in T and T[fb] is not None:
                rep["joints_from_base_markers"][fb] = round((new - T[fb]).length, 1)
            T[fb] = new
T = {k: v for k, v in T.items() if v is not None and k in ORIG}
# Knee height from the sculpt (ROM review round 11, director-approved): the MakeHuman knee marker lands where a
# standard-proportioned knee would be (41.6 cm), ~6 cm below Rin's sculpted and painted knee (high knee: short thighs,
# long shins). The pivot goes just under the painted kneecap (lower edge ~46.5 cm, centre ~51.5 cm), moved up along the
# thigh line so its depth follows the leg.
KNEE_Z = float(os.environ.get("XOX_KNEE_Z", "0"))   # round 12: the knee is pinned in wrap_base instead
if KNEE_Z > 0:
    rep["knee_z_cm"] = {}
    for s in "lr":
        hip_, kn_ = T[f"thigh_{s}"], T[f"calf_{s}"]
        f_ = (KNEE_Z - kn_.z) / (hip_.z - kn_.z)
        T[f"calf_{s}"] = kn_ + (hip_ - kn_) * f_
        rep["knee_z_cm"][s] = [round(kn_.z, 1), round(T[f"calf_{s}"].z, 1)]
head_t = T.get("head") or (ring(neck_g, head_g) if neck_g else None)
hips_rin = (T["thigh_l"] + T["thigh_r"]) / 2
hips_f = (ORIG["thigh_l"][0] + ORIG["thigh_r"][0]) / 2
T["pelvis"] = ORIG["pelvis"][0] + (hips_rin - hips_f)
if head_t is not None:
    T["head"] = head_t
# spine + neck: scale the Fighter chain between pelvis and head
pf, hf = ORIG["pelvis"][0], ORIG["head"][0]
pr, hr = T["pelvis"], T.get("head", hf + (T["pelvis"] - pf))
for b in ("spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "neck_02"):
    if b in ORIG and b not in T:                    # the anatomical neck marker wins
        t = (ORIG[b][0] - pf).dot(hf - pf) / max((hf - pf).length_squared, 1e-6)
        perp = (ORIG[b][0] - pf) - (hf - pf) * t
        k = (hr - pr).length / max((hf - pf).length, 1e-6)
        T[b] = pr + (hr - pr) * t + perp * k
for side, o in (("l", helpers.get("helper-l-eye")), ("r", helpers.get("helper-r-eye"))):
    if o and f"FACIAL_eye_{side}" in ORIG:
        vs = [o.matrix_world @ v.co for v in o.data.vertices]
        T[f"FACIAL_eye_{side}"] = sum(vs, Vector()) / len(vs)
rep["measured_joints"] = len(T)

# ---------- move (never rotate) the bones ----------
NEW, SCALE = {}, {}
CHILD_OF = {}
for b, p in PARENT.items():
    CHILD_OF.setdefault(p, []).append(b)


def seg_scale(b):
    """Length ratio of b's segment (head -> first measured child)."""
    for c in CHILD_OF.get(b, []):
        if c in T and b in NEW:
            o_ = (ORIG[c][0] - ORIG[b][0]).length
            if o_ > 1e-3:
                return (T[c] - NEW[b]).length / o_
    return SCALE.get(PARENT.get(b), 1.0)


for b in ORDER:
    p = PARENT[b]
    if b in T:
        NEW[b] = T[b]
    elif b.startswith("ik_"):
        tgt = {"ik_foot_l": "foot_l", "ik_foot_r": "foot_r", "ik_hand_l": "hand_l", "ik_hand_r": "hand_r",
               "ik_hand_gun": "hand_r"}.get(b)
        NEW[b] = NEW.get(tgt, ORIG[b][0]) if tgt else ORIG[b][0]
    elif p is None:
        NEW[b] = ORIG[b][0]
    else:
        NEW[b] = NEW[p] + (ORIG[b][0] - ORIG[p][0]) * SCALE.get(p, 1.0)
    SCALE[b] = seg_scale(b)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="EDIT")
for b in ORDER:
    eb = arm.data.edit_bones[b]
    h0, t0, m0 = ORIG[b]
    ln = (t0 - h0).length * SCALE[b]
    rot = m0.to_3x3().to_4x4()
    eb.matrix = Matrix.Translation(NEW[b]) @ rot
    eb.length = max(ln, 0.5)
bpy.ops.object.mode_set(mode="OBJECT")
rep["moved_cm"] = {b: round((NEW[b] - ORIG[b][0]).length, 1) for b in ("pelvis", "head", "hand_l", "foot_l", "upperarm_l")}
rot_err = max((arm.data.bones[b].matrix_local.to_3x3() - ORIG[b][2].to_3x3()).median_scale if False else
              float(np.abs(np.array(arm.data.bones[b].matrix_local.to_3x3()) - np.array(ORIG[b][2].to_3x3())).max())
              for b in ORDER)
rep["max_bone_rotation_change"] = round(rot_err, 6)

# ---------- shoulder re-solve (ROM review round 7) ----------
# pose_to_bind drops the arms ~80 deg from the Meshy T-pose with linear-blend skinning, then narrows the shoulders. That
# stretched sheets of triangles over the top / back of each shoulder (edges up to 9.8 cm where the median is 1.7 cm),
# and they fold: fins that are already there in the bind pose and grow with every raise, reach and punch. Local
# smoothing only pulls such sheets inward. Each shoulder is re-solved as-rigid-as-possible (Sorkine & Alexa 2007):
# torso and arm stay exactly where they are (the handles); the shoulder between them is solved so every vertex's
# neighbourhood keeps its clean T-pose shape (same topology, scaled to Rin's bind size).


def arap_solve(P_cur, P_rest, nb, free, iters=30):
    """P_cur: current positions (handles = every vertex not in `free`). Returns new positions."""
    n = len(P_cur)
    free = np.asarray(free)
    fi = -np.ones(n, int)
    fi[free] = np.arange(len(free))
    act = sorted(set(free.tolist()) | {j for i in free for j in nb[i]})     # vertices whose rotation is needed
    # uniform-weight Laplacian over the free vertices; handle neighbours go to the right-hand side
    Lff = np.zeros((len(free), len(free)))
    for a, i in enumerate(free):
        Lff[a, a] = len(nb[i])
        for j in nb[i]:
            if fi[j] >= 0:
                Lff[a, fi[j]] -= 1.0
    Linv = np.linalg.inv(Lff)
    P = P_cur.copy()
    # start from the membrane (harmonic) fill: no folds, then ARAP restores the shape
    b = np.zeros((len(free), 3))
    for a, i in enumerate(free):
        for j in nb[i]:
            if fi[j] < 0:
                b[a] += P[j]
    P[free] = Linv @ b
    R = {i: np.eye(3) for i in act}
    for _ in range(iters):
        for i in act:                                    # local step: best rotation per vertex
            e0 = P_rest[i] - P_rest[nb[i]]
            e1 = P[i] - P[nb[i]]
            U, _s, Vt = np.linalg.svd(e0.T @ e1)
            Ri = Vt.T @ U.T
            if np.linalg.det(Ri) < 0:
                Vt[-1] *= -1
                Ri = Vt.T @ U.T
            R[i] = Ri
        b = np.zeros((len(free), 3))                     # global step
        for a, i in enumerate(free):
            for j in nb[i]:
                Rj = R.get(j, R[i])
                b[a] += 0.5 * (R[i] + Rj) @ (P_rest[i] - P_rest[j])
                if fi[j] < 0:
                    b[a] += P[j]
        P[free] = Linv @ b
    return P


def arap_shoulders(obj, NEW, rest_world, r_out=17.0, along_fix=11.0):
    me_ = obj.data
    P_ = np.array([tuple(v.co) for v in me_.vertices])
    nb = [[] for _ in range(len(P_))]
    for e in me_.edges:
        a_, b_ = e.vertices
        nb[a_].append(b_)
        nb[b_].append(a_)
    nb = [np.array(x) for x in nb]
    E = np.array([tuple(e.vertices) for e in me_.edges])
    la = np.linalg.norm(P_[E[:, 0]] - P_[E[:, 1]], axis=1)
    lr = np.linalg.norm(rest_world[E[:, 0]] - rest_world[E[:, 1]], axis=1)
    mid = (P_[E[:, 0]] + P_[E[:, 1]]) / 2
    torso = (mid[:, 2] > 95) & (mid[:, 2] < 120) & (np.abs(mid[:, 0]) < 8)          # unstretched reference patch
    k = float(np.median(la[torso] / np.maximum(lr[torso], 1e-9)))
    rest = rest_world * k
    out = {"rest_scale": round(k, 3), "rest_scale_spread": round(float(np.std(la[torso] / np.maximum(lr[torso], 1e-9)) / k), 3)}
    sh = (np.abs(mid[:, 0]) > 9) & (mid[:, 2] > 125) & (mid[:, 2] < 145)
    out["edge_max_before"] = round(float(la[sh].max()), 2)
    for s, sx in (("l", 1.0), ("r", -1.0)):
        J = np.array(tuple(NEW[f"upperarm_{s}"]))
        A = np.array(tuple(NEW[f"lowerarm_{s}"])) - J
        A = A / np.linalg.norm(A)
        rel = P_ - J
        free = np.nonzero((np.linalg.norm(rel, axis=1) < r_out) & (rel @ A < along_fix) & (P_[:, 0] * sx > 4.0) &
                          (P_[:, 2] > J[2] - 16.0))[0]
        P_ = arap_solve(P_, rest, nb, free)
        out[f"free_{s}"] = int(len(free))
    moved = np.linalg.norm(P_ - np.array([tuple(v.co) for v in me_.vertices]), axis=1)
    la2 = np.linalg.norm(P_[E[:, 0]] - P_[E[:, 1]], axis=1)
    out.update({"edge_max_after": round(float(la2[sh].max()), 2), "max_move_cm": round(float(moved.max()), 2),
                "verts_moved_1cm": int((moved > 1).sum())})
    for i, v in enumerate(me_.vertices):
        v.co = tuple(P_[i])
    me_.update()
    return out


if os.environ.get("XOX_SHOULDER_ARAP", "1") == "1":
    _baked = os.path.join(os.path.dirname(SRC), f"{NAME}_baked.blend")      # the clean T-pose (same topology)
    with bpy.data.libraries.load(_baked, link=False) as (src_b, dst_b):
        dst_b.objects = ["body"]
    _rb = dst_b.objects[0]
    if len(_rb.data.vertices) != len(body.data.vertices):
        raise RuntimeError("T-pose rest mesh topology differs from the bind mesh")
    _rest = np.array([tuple(_rb.matrix_world @ v.co) for v in _rb.data.vertices])
    bpy.data.objects.remove(_rb)
    rep["shoulder_arap"] = arap_shoulders(body, NEW, _rest)
if os.environ.get("XOX_UNTANGLE", "1") == "1":
    # what folds are left (shoulders from the armpit up, the neck base under the chin): relaxed in place
    rep["untangle"] = untangle(body, lambda C: (C[:, 2] > 118.0) & (((np.abs(C[:, 0]) >= 9.0) & (C[:, 2] < 150.0)) |
                                                                    ((np.abs(C[:, 0]) < 9.0) & (C[:, 2] < 142.0))))

# ---------- knee outline fill (ROM review round 9) ----------
# The Meshy sculpt pinches the leg just above the knee: the thigh tapers into a narrow knee and the calf widens again,
# so the outline has a waist that a bent knee turns into a sharp dent (director: wants "a smooth line along her leg").
# Around each knee the outline is filled up to its upper convex hull, per direction around the leg: for each of
# SECT angular sectors the radius profile r(t) along the leg is replaced by max(r, hull(r)) - dips fill, bulges stay -
# and every vertex is pushed out from the leg axis by its sector / height's ratio (capped), smoothly faded at the ends.


def _upper_hull(t, r):
    """Upper concave envelope of points (t, r), evaluated at t (t sorted)."""
    hull = []
    for p in zip(t, r):
        while len(hull) >= 2:
            (x1, y1), (x2, y2) = hull[-2], hull[-1]
            if (x2 - x1) * (p[1] - y1) - (y2 - y1) * (p[0] - x1) >= 0:
                hull.pop()
            else:
                break
        hull.append(p)
    hx, hy = zip(*hull)
    return np.interp(t, hx, hy)


def knee_outline_fill(obj, NEW, win=12.0, sect=16, cap=1.5, bins=1.0):
    me_ = obj.data
    P_ = np.array([tuple(v.co) for v in me_.vertices])
    out = {}
    for s, sx in (("l", 1.0), ("r", -1.0)):
        H = np.array(tuple(NEW[f"thigh_{s}"]))
        K = np.array(tuple(NEW[f"calf_{s}"]))
        F = np.array(tuple(NEW[f"foot_{s}"]))
        # leg axis: the thigh above the knee, the shin below
        rel = P_ - K
        up = (H - K) / np.linalg.norm(H - K)
        dn = (F - K) / np.linalg.norm(F - K)
        t = np.where(rel @ up > 0, rel @ up, -(rel @ dn))          # + above the knee, - below
        ax = np.where((rel @ up > 0)[:, None], up, -dn)
        radial = rel - (rel * ax).sum(axis=1, keepdims=True) * ax
        r = np.linalg.norm(radial, axis=1)
        # this leg's vertices in the window: nearer this leg's axis than the other's, within a leg's radius
        o = "r" if s == "l" else "l"
        Ko = np.array(tuple(NEW[f"calf_{o}"]))
        other_closer = np.linalg.norm(P_ - Ko, axis=1) < np.linalg.norm(rel, axis=1)
        sel = (np.abs(t) < win + 3) & (r < 12.0) & ~other_closer
        # sector angle around the axis, in a frame fixed by world forward (-Y) and the leg's outward side
        fwd = np.array([0.0, -1.0, 0.0])
        side_ = np.cross(up, fwd)
        ang = np.arctan2(radial @ side_, radial @ fwd)
        sec = ((ang + np.pi) / (2 * np.pi) * sect).astype(int) % sect
        scale = np.ones(len(P_))
        back = np.abs(ang) > 2.0 * np.pi / 3.0          # the back of the knee is a hollow that should fold: left alone
        for k in range(sect):
            m = sel & (sec == k) & ~back
            if m.sum() < 6:
                continue
            tb = np.arange(-win - 3, win + 3 + bins, bins)
            prof_t, prof_r = [], []
            for a in tb:
                mm = m & (np.abs(t - a) < bins)
                if mm.any():
                    prof_t.append(a)
                    prof_r.append(r[mm].max())
            if len(prof_t) < 4:
                continue
            prof_t, prof_r = np.array(prof_t), np.array(prof_r)
            hull = _upper_hull(prof_t, prof_r)
            gain = np.minimum(hull - prof_r, cap)
            g_v = np.interp(t[m], prof_t, gain)
            fade = np.clip((win + 3 - np.abs(t[m])) / 3.0, 0, 1)
            scale[m] = 1.0 + (g_v * fade) / np.maximum(r[m], 1e-3)
        D = radial * (scale - 1.0)[:, None]
        D[~sel] = 0.0
        # spread the push over the neighbours (the sectors / bins otherwise leave small lumps)
        nbr = [[] for _ in range(len(P_))]
        for e in me_.edges:
            a_, b_ = e.vertices
            nbr[a_].append(b_)
            nbr[b_].append(a_)
        idx = np.nonzero(np.linalg.norm(rel, axis=1) < win + 8)[0]
        for _ in range(12):
            D[idx] = 0.5 * D[idx] + 0.5 * np.array([D[nbr[i]].mean(axis=0) for i in idx])
        moved = np.linalg.norm(D, axis=1)
        P_ += D
        out[s] = {"verts": int(sel.sum()), "max_cm": round(float(moved.max()), 2),
                  "moved_over_3mm": int((moved > 0.3).sum())}
    for i, v in enumerate(me_.vertices):
        v.co = tuple(P_[i])
    me_.update()
    return out


if os.environ.get("XOX_KNEE_FILL", "0") == "1":
    rep["knee_outline_fill"] = knee_outline_fill(body, NEW)

# ---------- skinning ----------
for g in list(body.vertex_groups):
    body.vertex_groups.remove(g)
nondeform = [b.name for b in arm.data.bones if b.name.startswith("ik_") or b.name.startswith("FACIAL_eye")]
for b in arm.data.bones:
    b.use_deform = b.name not in nondeform
WEIGHTS = os.environ.get("XOX_WEIGHTS", "makehuman")   # round 12: MakeHuman CC0 weights by vertex index


def robust_weight_copy(src, dst, dist_frac=0.05, max_deg=30.0):
    """Robust skin weight transfer (Abdrashitov et al., SIGGRAPH Asia 2023): copy a source weight only where the closest
    source surface point is near (< dist_frac of the target's bounding-box diagonal) and faces the same way (< max_deg);
    every other vertex is inpainted by minimising the squared Laplacian energy with the matched weights fixed.
    Needs scipy and robust_laplacian (pip install --target %LOCALAPPDATA%/xox_pydeps scipy robust-laplacian)."""
    sys.path.append(os.environ.get("XOX_PYDEPS", os.path.join(os.environ.get("LOCALAPPDATA", ""), "xox_pydeps")))
    import scipy.sparse as sps
    import scipy.sparse.linalg as spla
    import robust_laplacian
    from mathutils.bvhtree import BVHTree
    names = [g.name for g in src.vertex_groups if arm.data.bones.get(g.name) and arm.data.bones[g.name].use_deform]
    col = {n_: k for k, n_ in enumerate(names)}
    sg = {g.index: g.name for g in src.vertex_groups}
    WS = np.zeros((len(src.data.vertices), len(names)))
    for v in src.data.vertices:
        for ge in v.groups:
            if sg[ge.group] in col:
                WS[v.index, col[sg[ge.group]]] = ge.weight
    SV = np.array([tuple(v.co) for v in src.data.vertices])
    SN = np.array([tuple(v.normal) for v in src.data.vertices])
    tris = [tuple(lt.vertices) for lt in (src.data.loop_triangles if src.data.loop_triangles else [])]
    if not tris:
        src.data.calc_loop_triangles()
        tris = [tuple(lt.vertices) for lt in src.data.loop_triangles]
    ST = np.array(tris)
    bvh = BVHTree.FromPolygons([tuple(p) for p in SV], [tuple(t) for t in ST])
    dme = dst.data
    dme.calc_loop_triangles()
    DV = np.array([tuple(v.co) for v in dme.vertices])
    DN = np.array([tuple(v.normal) for v in dme.vertices])
    DT = np.array([tuple(lt.vertices) for lt in dme.loop_triangles])
    thr = dist_frac * float(np.linalg.norm(DV.max(axis=0) - DV.min(axis=0)))
    W2 = np.zeros((len(DV), len(names)))
    matched = np.zeros(len(DV), bool)
    cosmax = math.cos(math.radians(max_deg))
    for i, p in enumerate(DV):
        loc, _n, fi, d = bvh.find_nearest(Vector(tuple(p)))
        if loc is None:
            continue
        a, b, c = SV[ST[fi]]
        v0, v1, v2 = b - a, c - a, np.array(tuple(loc)) - a
        d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1
        den = d00 * d11 - d01 * d01
        bv = (d11 * d20 - d01 * d21) / den if abs(den) > 1e-12 else 1.0
        bw = (d00 * d21 - d01 * d20) / den if abs(den) > 1e-12 else 0.0
        bary = np.clip(np.array([1.0 - bv - bw, bv, bw]), 0, 1)
        bary /= bary.sum()
        W2[i] = bary @ WS[ST[fi]]
        n_ = bary @ SN[ST[fi]]
        n_ /= max(np.linalg.norm(n_), 1e-9)
        matched[i] = d <= thr and float(n_ @ DN[i]) >= cosmax
    L, M = robust_laplacian.mesh_laplacian(DV, DT)          # L positive semi-definite (cotan), M lumped mass
    Minv = sps.diags(1.0 / np.maximum(M.diagonal(), 1e-12))
    Q = (L + L @ Minv @ L).tocsr()
    u, k = np.nonzero(~matched)[0], np.nonzero(matched)[0]
    if len(u):
        Quu = Q[u][:, u].tocsc()
        rhs = -(Q[u][:, k] @ W2[k])
        lu = spla.splu(Quu)
        W2[u] = lu.solve(rhs)
    W2 = np.clip(W2, 0.0, 1.0)
    W2 /= np.maximum(W2.sum(axis=1, keepdims=True), 1e-9)
    for n_ in names:
        if dst.vertex_groups.get(n_) is None:
            dst.vertex_groups.new(name=n_)
    for j, n_ in enumerate(names):
        g = dst.vertex_groups[n_]
        nz = np.nonzero(W2[:, j] > 1e-4)[0]
        for i in nz:
            g.add([int(i)], float(W2[i, j]), "REPLACE")
    return {"method": "robust (match + inpaint)", "matched": int(matched.sum()), "inpainted": int((~matched).sum()),
            "dist_threshold_cm": round(thr, 2)}


if WEIGHTS == "quinn":
    # Quinn's hand-painted weights (same skeleton): reshape Quinn to Rin's bone positions, then copy by nearest surface.
    with bpy.data.libraries.load(FREF, link=False) as (src_, dst_):
        dst_.objects = [n_ for n_ in src_.objects if n_.startswith("SK_FighterRef")]
    q = dst_.objects[0]
    sc.collection.objects.link(q)
    for m_ in list(q.modifiers):
        q.modifiers.remove(m_)
    q.parent = None
    q.matrix_world = Matrix.Identity(4)
    QP = np.array([tuple(v.co) for v in q.data.vertices])
    qg = {g.index: g.name for g in q.vertex_groups}
    # per-bone displacement, interpolated along the bone toward its (measured) child
    D = {b: np.array(tuple(NEW[b] - ORIG[b][0])) for b in NEW}
    prim = {}
    for b in NEW:
        kids = [c for c in CHILD_OF.get(b, []) if c in NEW and not c.startswith("ik_")]
        kids_m = [c for c in kids if c in T]
        prim[b] = (kids_m or kids or [None])[0]
    disp = np.zeros_like(QP)
    wsum = np.zeros(len(QP))
    for v in q.data.vertices:
        for ge in v.groups:
            b = qg.get(ge.group)
            if b not in D or ge.weight <= 0:
                continue
            c = prim.get(b)
            d_ = D[b]
            if c is not None:
                h0, h1 = np.array(tuple(ORIG[b][0])), np.array(tuple(ORIG[c][0]))
                seg = h1 - h0
                t_ = float(np.clip(np.dot(QP[v.index] - h0, seg) / max(np.dot(seg, seg), 1e-6), 0, 1))
                d_ = (1 - t_) * D[b] + t_ * D[c]
            disp[v.index] += ge.weight * d_
            wsum[v.index] += ge.weight
    QP2 = QP + disp / np.maximum(wsum, 1e-6)[:, None] * (wsum > 0)[:, None]
    for i, v in enumerate(q.data.vertices):
        v.co = Vector(tuple(QP2[i]))
    q.data.update()
    # nearest-surface weight copy
    for g in q.vertex_groups:
        if arm.data.bones.get(g.name) and arm.data.bones[g.name].use_deform:
            body.vertex_groups.new(name=g.name)
    if os.environ.get("XOX_WEIGHT_COPY", "nearest") == "robust":
        rep["weight_copy"] = robust_weight_copy(q, body)
    else:
        dt = body.modifiers.new("qw", "DATA_TRANSFER")
        dt.object = q
        dt.use_vert_data = True
        dt.data_types_verts = {"VGROUP_WEIGHTS"}
        dt.vert_mapping = "POLYINTERP_NEAREST"
        dt.layers_vgroup_select_src = "ALL"
        dt.layers_vgroup_select_dst = "NAME"
        bpy.context.view_layer.objects.active = body
        bpy.ops.object.modifier_apply(modifier="qw")
    # side rule: nearest-surface copy lets inner thighs / armpits pick up the other side's bones; a vertex left of the
    # centre line (x > +2 cm) keeps only *_l / centre bones, right of it only *_r / centre bones; renormalise
    # Below the crotch the side comes from which leg the vertex belongs to (mesh connectivity), not from its x: Rin's
    # inner thighs and knees touch and cross the centre line, and an x rule gave a strip of each inner leg to the
    # other leg (the skin "caught" between the legs in a kick).
    gid = {g.index: g.name for g in body.vertex_groups}
    Pv = np.array([tuple(v.co) for v in body.data.vertices])
    leg_side = {}
    zc = 0.8 * NEW["thigh_l"].z
    for _ in range(30):
        sel = Pv[:, 2] < zc
        par = {}
        def find(i):
            while par.setdefault(i, i) != i:
                par[i] = par[par[i]]
                i = par[i]
            return i
        for e in body.data.edges:
            a_, b_ = e.vertices
            if sel[a_] and sel[b_]:
                ra, rb = find(a_), find(b_)
                if ra != rb:
                    par[ra] = rb
        comps = {}
        for i in np.nonzero(sel)[0]:
            comps.setdefault(find(int(i)), []).append(int(i))
        big = sorted(comps.values(), key=len, reverse=True)
        if len(big) >= 2 and len(big[1]) > 0.3 * len(big[0]):
            for c in big[:2]:
                sd = "l" if Pv[c, 0].mean() > 0 else "r"
                for i in c:
                    leg_side[i] = sd
            break
        zc -= 1.0
    rep["leg_split_z_cm"] = round(float(zc), 1) if leg_side else None
    rep["leg_side_verts"] = len(leg_side)
    dropped = 0
    for v in body.data.vertices:
        x = v.co.x
        if v.index in leg_side:
            bad_suffix = "_r" if leg_side[v.index] == "l" else "_l"
        else:
            if abs(x) < 2.0:
                continue
            bad_suffix = "_r" if x > 0 else "_l"
        for ge in list(v.groups):
            if gid[ge.group].endswith(bad_suffix) and ge.weight > 0:
                body.vertex_groups[gid[ge.group]].remove([v.index])
                dropped += 1
    rep["side_rule_dropped_weights"] = dropped
    # pelvis fade on the legs: Quinn's thighs have a gap where Rin's touch, so Rin's inner thigh copied Quinn's crotch
    # (pelvis) weights; a raised leg then left that skin with the pelvis (a flap between the legs in the kick / squat).
    # Inside each leg the pelvis / spine share fades to zero within 8 cm below the leg split.
    faded = 0
    if leg_side:
        for i in leg_side:
            v = body.data.vertices[i]
            f_ = float(np.clip((v.co.z - (zc - 8.0)) / 8.0, 0.0, 1.0))
            for ge in list(v.groups):
                nm = gid[ge.group]
                if nm == "pelvis" or nm.startswith("spine_"):
                    if f_ <= 0.0:
                        body.vertex_groups[nm].remove([i])
                    else:
                        body.vertex_groups[nm].add([i], ge.weight * f_, "REPLACE")
                    faded += 1
    rep["leg_pelvis_faded_weights"] = faded
    # outlier repair: a vertex whose weights differ strongly from its neighbours' average (an isolated wrong-limb pick
    # from the nearest-surface copy) or that has none takes the neighbours' average
    names_ = [g.name for g in body.vertex_groups]
    Wq = np.zeros((len(body.data.vertices), len(names_)))
    for v in body.data.vertices:
        for ge in v.groups:
            Wq[v.index, ge.group] = ge.weight
    nbq = [[] for _ in range(len(Wq))]
    for e in body.data.edges:
        a_, b_ = e.vertices
        nbq[a_].append(b_)
        nbq[b_].append(a_)
    fixed = set()
    for _ in range(4):
        rs = Wq.sum(axis=1, keepdims=True)
        Wn = Wq / np.maximum(rs, 1e-9)
        avg = np.array([Wn[nb].mean(axis=0) if nb else Wn[i] for i, nb in enumerate(nbq)])
        diff = np.abs(Wn - avg).sum(axis=1)
        bad = np.nonzero((diff > 0.9) | (rs[:, 0] < 1e-6))[0]
        if not len(bad):
            break
        Wq[bad] = avg[bad]
        fixed.update(int(i) for i in bad)
    for gi_, nm in enumerate(names_):
        vg = body.vertex_groups[nm]
        for i in fixed:
            if Wq[i, gi_] > 1e-4:
                vg.add([i], float(Wq[i, gi_]), "REPLACE")
            else:
                vg.remove([i])
    rep["outlier_weights_repaired"] = len(fixed)
    # the repair averages neighbours, which can carry the other leg's / the pelvis's weights back onto the inner
    # thigh: enforce the leg rules last (own-side bones only; pelvis / spine faded below the split)
    gid = {g.index: g.name for g in body.vertex_groups}
    leg_fix = 0
    for i, sd in leg_side.items():
        v = body.data.vertices[i]
        bad_suffix = "_r" if sd == "l" else "_l"
        f_ = float(np.clip((v.co.z - (zc - 8.0)) / 8.0, 0.0, 1.0))
        for ge in list(v.groups):
            nm = gid[ge.group]
            if nm.endswith(bad_suffix):
                body.vertex_groups[nm].remove([i])
                leg_fix += 1
            elif (nm == "pelvis" or nm.startswith("spine_")) and f_ < 1.0:
                if f_ <= 0.0:
                    body.vertex_groups[nm].remove([i])
                else:
                    body.vertex_groups[nm].add([i], ge.weight * f_, "REPLACE")
                leg_fix += 1
        if not any(ge.weight > 1e-4 for ge in v.groups):
            body.vertex_groups[f"thigh_twist_01_{sd}"].add([i], 1.0, "REPLACE")
    rep["leg_rule_final_fixes"] = leg_fix
    # how well Quinn fits Rin after the reshape (distance from Rin's vertices to Quinn's surface)
    from mathutils.bvhtree import BVHTree as _BVH
    qb = _BVH.FromObject(q, bpy.context.evaluated_depsgraph_get())
    dd = np.array([qb.find_nearest(v.co)[3] for v in body.data.vertices])
    rep["quinn_fit_cm"] = {"mean": round(float(dd.mean()), 2), "p95": round(float(np.percentile(dd, 95)), 2)}
    bpy.data.objects.remove(q)
    body.parent = arm
    body.matrix_parent_inverse = arm.matrix_world.inverted()
    am = body.modifiers.new("Armature", "ARMATURE")
    am.object = arm
    rep["weights_source"] = "Quinn (SK_FighterRef_F), reshaped to C001 bone positions, nearest-surface copy"
elif WEIGHTS == "makehuman":
    # MakeHuman's CC0 "game_engine" weights (MPFB2 weights.game_engine.json), copied BY VERTEX INDEX: Rin's body is the
    # MakeHuman base body wrapped onto the sculpt, same vertices in the same order, so nothing is guessed. Their index
    # space is the full base.obj (19158 vertices, body + helpers); the split "body" object is matched back to it by
    # position. Bone names are UE-mannequin style; the three MakeHuman spine bones go to spine_01 / _03 / _05.
    MHW = os.environ.get("XOX_MH_WEIGHTS", os.path.join(os.path.dirname(BASE_OBJ), "weights.game_engine.json"))
    mhw = json.load(open(MHW))["weights"]
    full_v = [tuple(map(float, ln.split()[1:4])) for ln in open(os.path.abspath(BASE_OBJ)) if ln.startswith("v ")]
    from mathutils.kdtree import KDTree
    kdf = KDTree(len(full_v))
    for j, p in enumerate(full_v):
        kdf.insert(p, j)
    kdf.balance()
    before_ = set(bpy.data.objects)
    bpy.ops.wm.obj_import(filepath=os.path.abspath(BASE_OBJ), use_split_groups=True)
    new_objs = [o for o in bpy.data.objects if o not in before_]
    bb_ = next(o for o in new_objs if o.name.split(".")[0] == "body")
    to_full, worst = [], 0.0
    for v in bb_.data.vertices:          # raw obj coordinates (the importer's axis conversion undone)
        co = bb_.matrix_world @ v.co
        raw = (co.x, co.z, -co.y)
        _c, j, d = kdf.find(raw)
        to_full.append(j)
        worst = max(worst, d)
    for o in new_objs:
        bpy.data.objects.remove(o)
    assert len(to_full) == len(body.data.vertices), "body is not the MakeHuman base topology"
    inv = {j: i for i, j in enumerate(to_full)}
    SPINE = {"spine_01": "spine_01", "spine_02": "spine_03", "spine_03": "spine_05", "Root": None}
    for mb, pairs in mhw.items():
        ub = SPINE.get(mb, mb)
        if not ub or not pairs or arm.data.bones.get(ub) is None:
            continue
        g = body.vertex_groups.get(ub) or body.vertex_groups.new(name=ub)
        for j, w in pairs:
            i = inv.get(int(j))
            if i is not None and w > 1e-4:
                g.add([i], float(w), "ADD")
    body.parent = arm
    body.matrix_parent_inverse = arm.matrix_world.inverted()
    am = body.modifiers.new("Armature", "ARMATURE")
    am.object = arm
    leg_side = {}
    rep["weights_source"] = "MakeHuman game_engine (CC0), by vertex index"
    rep["makehuman_index_match_worst"] = round(worst, 5)
else:
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    rep["weights_source"] = "automatic (heat)"
rep["body_groups_after_auto"] = len(body.vertex_groups)
for n in ("FACIAL_eye_l", "FACIAL_eye_r"):
    arm.data.bones[n].use_deform = True
for b in arm.data.bones:
    if b.name.startswith("ik_"):
        b.use_deform = False


def rigid(o, bone):
    for g in list(o.vertex_groups):
        o.vertex_groups.remove(g)
    vg = o.vertex_groups.new(name=bone)
    vg.add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
    o.parent = arm
    o.matrix_parent_inverse = arm.matrix_world.inverted()
    m = o.modifiers.get("Armature") or o.modifiers.new("Armature", "ARMATURE")
    m.object = arm


rigid(hair, "head")
rigid(helpers["helper-upper-teeth"], "head")
rigid(helpers["helper-lower-teeth"], "FACIAL_jaw")
rigid(helpers["helper-tongue"], "FACIAL_jaw")
rigid(helpers["helper-l-eye"], "FACIAL_eye_l")
rigid(helpers["helper-r-eye"], "FACIAL_eye_r")
# choker: a rigid band (director, ROM round 3). Every vertex gets the same neck_01 / neck_02 blend, so it moves as one
# piece and slides on the neck instead of stretching with the skin
for g in list(choker.vertex_groups):
    choker.vertex_groups.remove(g)
for bn_, w_ in (("neck_01", 0.6), ("neck_02", 0.4)):
    choker.vertex_groups.new(name=bn_).add(list(range(len(choker.data.vertices))), w_, "REPLACE")
choker.parent = arm
choker.matrix_parent_inverse = arm.matrix_world.inverted()
(choker.modifiers.get("Armature") or choker.modifiers.new("Armature", "ARMATURE")).object = arm
for o in (gloves,):                                   # copy the skin weights under them
    for g in list(o.vertex_groups):
        o.vertex_groups.remove(g)
    for g in body.vertex_groups:
        o.vertex_groups.new(name=g.name)
    dt = o.modifiers.new("wt", "DATA_TRANSFER")
    dt.object = body
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src = "ALL"
    dt.layers_vgroup_select_dst = "NAME"
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier="wt")
    o.parent = arm
    o.matrix_parent_inverse = arm.matrix_world.inverted()
    m = o.modifiers.new("Armature", "ARMATURE")
    m.object = arm
# weight smoothing: auto weights leave hard hand-overs at the neck (the head 'dislocates' on a turn) and the shoulders
def smooth_weights(obj, centre_fn, groups, iters=25):
    me_ = obj.data
    Pm = np.array([tuple(v.co) for v in me_.vertices])
    region = np.array([centre_fn(p) for p in Pm])
    idx = np.nonzero(region > 0)[0]
    if not len(idx):
        return 0
    nb = [[] for _ in range(len(Pm))]
    for e in me_.edges:
        a_, b_ = e.vertices
        nb[a_].append(b_)
        nb[b_].append(a_)
    gidx = {g.name: g.index for g in obj.vertex_groups}
    names = [g for g in groups if g in gidx]
    Wm = np.zeros((len(Pm), len(names)))
    for v in me_.vertices:
        for ge in v.groups:
            for k, n_ in enumerate(names):
                if ge.group == gidx[n_]:
                    Wm[v.index, k] = ge.weight
    tot0 = Wm.sum(axis=1)
    for _ in range(iters):
        avg = np.array([Wm[nb[i]].mean(axis=0) if nb[i] else Wm[i] for i in range(len(Pm))])
        Wm[idx] = Wm[idx] + 0.5 * region[idx, None] * (avg[idx] - Wm[idx])
    s_ = Wm.sum(axis=1)
    Wm = Wm * (tot0 / np.maximum(s_, 1e-9))[:, None]                    # keep these groups' share per vertex
    for k, n_ in enumerate(names):
        vg = obj.vertex_groups[n_]
        for i in idx:
            if Wm[i, k] > 1e-4:
                vg.add([int(i)], float(Wm[i, k]), "REPLACE")
            else:
                vg.remove([int(i)])
    return len(idx)


DO_SMOOTH = os.environ.get("XOX_WEIGHT_SMOOTH", "0" if WEIGHTS in ("quinn", "makehuman") else "1") == "1"
SMOOTH_SHOULDERS = DO_SMOOTH or os.environ.get("XOX_SHOULDER_SMOOTH", "1" if WEIGHTS == "quinn" else "0") == "1"   # armpit folds from Quinn's spine
neck_z, head_z = NEW["neck_01"].z, NEW["head"].z
chin_y = NEW["head"].y
rep["weight_smooth_verts"] = {} if not (DO_SMOOTH or SMOOTH_SHOULDERS) else {
    "neck": 0 if not DO_SMOOTH else smooth_weights(body, lambda p: float(np.clip(1 - abs(p[2] - (neck_z + head_z) / 2) / ((head_z - neck_z) / 2 + 3), 0, 1))
                           * float(abs(p[0]) < 11) * float(p[1] > chin_y - 2 or p[2] < neck_z + 3),
                           ["spine_05", "neck_01", "neck_02", "head", "clavicle_l", "clavicle_r"]),
    "shoulders": sum(smooth_weights(body, lambda p, s=s: float(np.clip(1 - (Vector(tuple(p)) - NEW[f"upperarm_{s}"]).length / 9.0, 0, 1)),
                                    ["spine_05", "spine_04", f"clavicle_{s}", f"upperarm_{s}", f"upperarm_twist_01_{s}",
                                     f"upperarm_twist_02_{s}"]) for s in "lr"),
}
# ---------- shoulder re-weight (ROM review round 6) ----------
# With the arms forward Quinn's weights left a hard arm/spine edge behind the shoulder (a shelf), swapped sides across
# Rin's narrower armpit (chest wall on the arm, inner arm on the spine: shards down the side) and arm weight on the
# neck base (pulls the neck with the arm; the rigid choker parts from the skin). Four steps, both sides:
#   1. back of the shoulder: a harmonic fill (mesh Laplace, Dirichlet = the surrounding weights) so the arm hands over
#      to the back smoothly across the scapula; part of the scapula's torso share moves from the spine to the clavicle
#      (mocap shrugs / reaches move the clavicle and carry it)
#   2. armpit side rule (by vertex normal against the upper-arm axis)
#   3. weight smoothing over the back of the armpit (the posterior fold)
#   4. no arm weight on the neck base
def _smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def reweight_back_shoulders(obj, NEW, r_out=17.0, along_fix=9.0, front_y=-1.0, below=22.0, clav_bias=0.5, iters=1500):
    me_ = obj.data
    P_ = np.array([tuple(v.co) for v in me_.vertices])
    n_ = len(P_)
    nb = [[] for _ in range(n_)]
    for e in me_.edges:
        a_, b_ = e.vertices
        nb[a_].append(b_)
        nb[b_].append(a_)
    out = {}
    for s, sx in (("l", 1.0), ("r", -1.0)):
        J = np.array(tuple(NEW[f"upperarm_{s}"]))
        A = np.array(tuple(NEW[f"lowerarm_{s}"])) - J
        A = A / np.linalg.norm(A)
        rel = P_ - J
        d = np.linalg.norm(rel, axis=1)
        along = rel @ A
        side = P_[:, 0] * sx
        # the neck base stays out (its own rule below): distance from the neck axis (neck_01 -> head)
        na, nh = np.array(tuple(NEW["neck_01"])), np.array(tuple(NEW["head"]))
        nax = (nh - na) / np.linalg.norm(nh - na)
        nt = (P_ - na) @ nax
        nrad = np.linalg.norm(P_ - (na + nt[:, None] * nax), axis=1)
        # free region: behind the joint's front plane (front is -Y), on this side, around / under the joint, not out on
        # the arm. m = how much of the harmonic result replaces the original (1 in the core, soft at the edges)
        free = (side > 1.5) & (d < r_out) & (along < along_fix) & (P_[:, 1] > J[1] + front_y - 4.0) & \
            (P_[:, 2] > J[2] - below) & (nrad > 8.0)
        m = _smoothstep((r_out - d) / 4.0) * _smoothstep((along_fix - along) / 3.0) * \
            _smoothstep((P_[:, 1] - (J[1] + front_y - 4.0)) / 4.0) * _smoothstep((side - 1.5) / 2.0) * \
            _smoothstep((P_[:, 2] - (J[2] - below)) / 4.0) * _smoothstep((nrad - 8.0) / 3.0) * free
        idx = np.nonzero(free)[0]
        if not len(idx):
            continue
        # every group present in or around the region takes part
        ring = set(idx.tolist())
        for i in idx:
            ring.update(nb[i])
        ring = np.array(sorted(ring))
        names = sorted({obj.vertex_groups[ge.group].name for i in ring for ge in me_.vertices[int(i)].groups})
        col = {nm: k for k, nm in enumerate(names)}
        W0 = np.zeros((n_, len(names)))
        for i in ring:
            for ge in me_.vertices[int(i)].groups:
                W0[i, col[obj.vertex_groups[ge.group].name]] = ge.weight
        W0[ring] /= np.maximum(W0[ring].sum(axis=1, keepdims=True), 1e-9)
        H = W0.copy()
        # start the free vertices from the region average so the old hard edge leaves no trace
        H[idx] = W0[idx].mean(axis=0)
        nb_idx = [np.array(nb[i]) for i in idx]
        deg = np.array([len(x) for x in nb_idx])
        flat = np.concatenate(nb_idx)
        rows = np.repeat(np.arange(len(idx)), deg)
        for _ in range(iters):           # Jacobi on the uniform Laplacian
            acc = np.zeros((len(idx), len(names)))
            np.add.at(acc, rows, H[flat])
            H[idx] = acc / deg[:, None]
        # scapula: move part of the torso share from the spine to this side's clavicle (fades out toward the spine
        # and the arm)
        cl = f"clavicle_{s}"
        if cl in col:
            sp_cols = [col[nm] for nm in names if nm.startswith("spine_")]
            behind = _smoothstep((P_[idx, 1] - J[1]) / 4.0) * _smoothstep((r_out - d[idx]) / r_out * 2.0)
            for c in sp_cols:
                mv = H[idx, c] * clav_bias * behind
                H[idx, c] -= mv
                H[idx, col[cl]] += mv
        Wn = W0[idx] + m[idx, None] * (H[idx] - W0[idx])
        Wn /= np.maximum(Wn.sum(axis=1, keepdims=True), 1e-9)
        for k, nm in enumerate(names):
            vg = obj.vertex_groups[nm]
            for j, i in enumerate(idx):
                w = float(Wn[j, k])
                if w > 1e-4:
                    vg.add([int(i)], w, "REPLACE")
                else:
                    vg.remove([int(i)])
        arm_c = [col[nm] for nm in names if nm.startswith("upperarm")]
        out[s] = {"verts": int(len(idx)), "groups": len(names),
                  "arm_share_mean_before": round(float(W0[idx][:, arm_c].sum(axis=1).mean()), 3),
                  "arm_share_mean_after": round(float(Wn[:, arm_c].sum(axis=1).mean()), 3)}
    return out


def armpit_side_rule(obj, NEW, arm_min=0.9, torso_max=0.05, rad_max=10.0):
    """Armpit: Quinn's nearest-surface copy crosses Rin's narrower armpit gap (chest wall on the arm, inner arm on the
    spine). A vertex whose normal faces away from the upper-arm axis is arm skin; one facing the axis is chest wall.
    Arm skin gets at least arm_min of arm weight, chest wall at most torso_max (both fade out toward the vault)."""
    me_ = obj.data
    P_ = np.array([tuple(v.co) for v in me_.vertices])
    N_ = np.array([tuple(v.normal) for v in me_.vertices])
    gname_ = {g.index: g.name for g in obj.vertex_groups}
    out = {}
    for s, sx in (("l", 1.0), ("r", -1.0)):
        J = np.array(tuple(NEW[f"upperarm_{s}"]))
        A = np.array(tuple(NEW[f"lowerarm_{s}"])) - J
        L = np.linalg.norm(A)
        A = A / L
        rel = P_ - J
        al = rel @ A
        radial = rel - al[:, None] * A
        rad = np.linalg.norm(radial, axis=1)
        facing = np.einsum("ij,ij->i", N_, radial / np.maximum(rad, 1e-6)[:, None])
        # zone: under the joint (the vault is ~4 cm below it), along the first half of the upper arm, near the axis
        zone = (P_[:, 0] * sx > 3.0) & (P_[:, 2] < J[2] - 3.0) & (al > 0.0) & (al < 0.6 * L) & (rad < rad_max)
        fade = _smoothstep((J[2] - 3.0 - P_[:, 2]) / 4.0) * _smoothstep((rad_max - rad) / 3.0)
        n_arm = n_torso = 0
        for i in np.nonzero(zone)[0]:
            v = me_.vertices[int(i)]
            ws = {gname_[ge.group]: ge.weight for ge in v.groups}
            tot = sum(ws.values()) or 1.0
            arm_g = {k: w for k, w in ws.items() if k.startswith(("upperarm", "lowerarm"))}
            tor_g = {k: w for k, w in ws.items() if k not in arm_g}
            a = sum(arm_g.values()) / tot
            # only the gap's two walls: inner arm faces the body (-x on the left), chest wall faces out (+x)
            if facing[i] > 0.3 and N_[i, 0] * sx < -0.5:
                tgt = a + fade[i] * max(0.0, arm_min - a)
            elif facing[i] < -0.1 and N_[i, 0] * sx > 0.5:
                tgt = a - fade[i] * max(0.0, a - torso_max)
            else:
                continue
            if abs(tgt - a) < 1e-3:
                continue
            if not arm_g:
                arm_g = {f"upperarm_twist_01_{s}": 0.0}
            if not tor_g:
                tor_g = {"spine_04": 0.0}
            sa, st = sum(arm_g.values()), sum(tor_g.values())
            new = {k: (tgt * (w / sa if sa > 1e-6 else 1.0 / len(arm_g))) for k, w in arm_g.items()}
            new.update({k: ((1 - tgt) * (w / st if st > 1e-6 else 1.0 / len(tor_g))) for k, w in tor_g.items()})
            for k, w in new.items():
                if k not in obj.vertex_groups:
                    continue
                if w > 1e-4:
                    obj.vertex_groups[k].add([int(i)], float(w), "REPLACE")
                else:
                    obj.vertex_groups[k].remove([int(i)])
            if tgt > a:
                n_arm += 1
            else:
                n_torso += 1
        out[s] = {"to_arm": n_arm, "to_torso": n_torso}
    return out


def neck_no_arm(obj, NEW, r_in=6.0, r_out=10.0):
    """Neck base / trapezius: no upper-arm weight within r_in of the neck axis, fading back in by r_out (arm weight there
    pulls the base of the neck with the arm and the rigid choker parts from the skin). The arm share goes to the
    vertex's own torso / neck groups."""
    me_ = obj.data
    P_ = np.array([tuple(v.co) for v in me_.vertices])
    gname_ = {g.index: g.name for g in obj.vertex_groups}
    na, nh = np.array(tuple(NEW["neck_01"])), np.array(tuple(NEW["head"]))
    nax = (nh - na) / np.linalg.norm(nh - na)
    nt = (P_ - na) @ nax
    nrad = np.linalg.norm(P_ - (na + nt[:, None] * nax), axis=1)
    keep = _smoothstep((nrad - r_in) / (r_out - r_in))
    zone = (keep < 1.0) & (P_[:, 2] > NEW["spine_05"].z + 4.0)
    n = 0
    for i in np.nonzero(zone)[0]:
        v = me_.vertices[int(i)]
        ws = {gname_[ge.group]: ge.weight for ge in v.groups}
        arm_g = {k: w for k, w in ws.items() if k.startswith(("upperarm", "lowerarm"))}
        tor_g = {k: w for k, w in ws.items() if k not in arm_g}
        a = sum(arm_g.values())
        if a < 1e-4 or not tor_g:
            continue
        cut = a * (1.0 - keep[i])
        st = sum(tor_g.values())
        for k, w in arm_g.items():
            nw = w * keep[i]
            if nw > 1e-4:
                obj.vertex_groups[k].add([int(i)], float(nw), "REPLACE")
            else:
                obj.vertex_groups[k].remove([int(i)])
        for k, w in tor_g.items():
            obj.vertex_groups[k].add([int(i)], float(w + cut * w / st), "REPLACE")
        n += 1
    return n


SHOULDER_REWEIGHT = os.environ.get("XOX_SHOULDER_REWEIGHT", "1" if WEIGHTS == "quinn" else "0") == "1"
if SHOULDER_REWEIGHT:
    bpy.context.view_layer.objects.active = body                   # start from limited, normalised weights
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_clean(group_select_mode="ALL", limit=0.01)
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    rep["shoulder_reweight"] = {"back": reweight_back_shoulders(body, NEW), "armpit": armpit_side_rule(body, NEW)}
    rep["shoulder_reweight"]["axilla_smooth_verts"] = sum(smooth_weights(
        body, lambda p, s=s, sx=sx: float(np.clip(1 - (Vector(tuple(p)) - (NEW[f"upperarm_{s}"] + Vector((-2 * sx, 3, -8)))).length
                                           / 13.0, 0, 1)) * float(p[0] * sx > 2),
        ["spine_03", "spine_04", "spine_05", f"clavicle_{s}", f"upperarm_{s}", f"upperarm_twist_01_{s}",
         f"upperarm_twist_02_{s}"], iters=30) for s, sx in (("l", 1), ("r", -1)))
    rep["shoulder_reweight"]["neck_base_verts"] = neck_no_arm(body, NEW)
# ---------- crotch handover (ROM review round 8) ----------
# The crotch bridge around the leg split mixed pelvis and thigh weights abruptly from one vertex to the next (pelvis 0 ->
# 0.8 across one edge); with a leg raised (kick) those vertices lagged and stuck out between the legs as a small skin
# flap, which the cel shading lit as a white patch. The band is rebuilt as a harmonic fill from the surrounding weights,
# then the leg rules are enforced again (own-side bones only below the split, pelvis / spine faded out).


def harmonic_fill(obj, free, iters=1500):
    me_ = obj.data
    n_ = len(me_.vertices)
    nb_ = [[] for _ in range(n_)]
    for e in me_.edges:
        a_, b_ = e.vertices
        nb_[a_].append(b_)
        nb_[b_].append(a_)
    idx = np.asarray(free)
    ring = set(idx.tolist())
    for i in idx:
        ring.update(nb_[i])
    ring = np.array(sorted(ring))
    names = sorted({obj.vertex_groups[ge.group].name for i in ring for ge in me_.vertices[int(i)].groups})
    col = {nm: k for k, nm in enumerate(names)}
    W_ = np.zeros((n_, len(names)))
    for i in ring:
        for ge in me_.vertices[int(i)].groups:
            W_[i, col[obj.vertex_groups[ge.group].name]] = ge.weight
    W_[ring] /= np.maximum(W_[ring].sum(axis=1, keepdims=True), 1e-9)
    W_[idx] = W_[idx].mean(axis=0)
    nb_idx = [np.array(nb_[i]) for i in idx]
    deg = np.array([len(x) for x in nb_idx])
    flat = np.concatenate(nb_idx)
    rows = np.repeat(np.arange(len(idx)), deg)
    for _ in range(iters):
        acc = np.zeros((len(idx), len(names)))
        np.add.at(acc, rows, W_[flat])
        W_[idx] = acc / deg[:, None]
    for k, nm in enumerate(names):
        vg = obj.vertex_groups[nm]
        for i in idx:
            w = float(W_[i, k])
            if w > 1e-4:
                vg.add([int(i)], w, "REPLACE")
            else:
                vg.remove([int(i)])
    return int(len(idx))


if os.environ.get("XOX_CROTCH_FILL", "1") == "1" and WEIGHTS == "quinn" and leg_side:
    Pc = np.array([tuple(v.co) for v in body.data.vertices])
    band = np.nonzero((np.abs(Pc[:, 0]) < 7.0) & (Pc[:, 2] > zc - 8.0) & (Pc[:, 2] < zc + 10.0))[0]
    rep["crotch_fill_verts"] = harmonic_fill(body, band)
    gid = {g.index: g.name for g in body.vertex_groups}
    for i in band:
        sd = leg_side.get(int(i))
        if sd is None:
            continue
        v = body.data.vertices[int(i)]
        bad_suffix = "_r" if sd == "l" else "_l"
        f_ = float(np.clip((v.co.z - (zc - 8.0)) / 8.0, 0.0, 1.0))
        for ge in list(v.groups):
            nm = gid[ge.group]
            if nm.endswith(bad_suffix):
                body.vertex_groups[nm].remove([int(i)])
            elif (nm == "pelvis" or nm.startswith("spine_")) and f_ < 1.0:
                if f_ <= 0.0:
                    body.vertex_groups[nm].remove([int(i)])
                else:
                    body.vertex_groups[nm].add([int(i)], ge.weight * f_, "REPLACE")
        if not any(ge.weight > 1e-4 for ge in v.groups):
            body.vertex_groups[f"thigh_twist_01_{sd}"].add([int(i)], 1.0, "REPLACE")
# ---------- knee handover centred on the joint (ROM review round 10) ----------
# Quinn's thigh-to-calf handover sits wholly above the knee pivot (calf 1.0 at the pivot, 0 about 10 cm up), so a bent
# knee bent the lower thigh: an angular kink above the kneecap, a crease across it and a notch in the outer outline
# (director: "a smooth line along her leg"). The calf share is rewritten as a smoothstep along the leg centred on the
# pivot: half-width HF at the front (the skin wraps round the kneecap), HB at the back (the hollow folds), blended by
# the direction around the leg; faded into the old weights at the zone ends. Each family keeps its own split
# (thigh / thigh twists, calf / calf twists), at most two bones each.


def knee_reweight(obj, NEW, hf=8.0, hb=6.0, zone=16.0, fade=3.0):
    me_ = obj.data
    P_ = np.array([tuple(v.co) for v in me_.vertices])
    gname = {g.index: g.name for g in obj.vertex_groups}
    out = {}
    for s in ("l", "r"):
        H, K, F = (np.array(tuple(NEW[f"{b}_{s}"])) for b in ("thigh", "calf", "foot"))
        up = (H - K) / np.linalg.norm(H - K)
        dn = (F - K) / np.linalg.norm(F - K)
        rel = P_ - K
        t = np.where(rel @ up > 0, rel @ up, -(rel @ dn))
        ax = np.where((rel @ up > 0)[:, None], up, -dn)
        rad = rel - (rel * ax).sum(axis=1, keepdims=True) * ax
        r = np.linalg.norm(rad, axis=1)
        wf = ((rad @ np.array([0.0, -1.0, 0.0])) / np.maximum(r, 1e-6) + 1.0) / 2.0     # 1 front, 0 back
        h = hb + (hf - hb) * wf
        x = np.clip(t / (2.0 * h) + 0.5, 0.0, 1.0)
        calf_new = 1.0 - x * x * (3.0 - 2.0 * x)
        n = 0
        for i in np.nonzero((np.abs(t) < zone) & (r < 13.0))[0]:
            v = me_.vertices[int(i)]
            ws = {gname[ge.group]: ge.weight for ge in v.groups if ge.weight > 1e-5}
            th = {k: w for k, w in ws.items() if k.startswith("thigh") and k.endswith("_" + s)}
            ca = {k: w for k, w in ws.items() if k.startswith("calf") and k.endswith("_" + s)}
            tot = sum(ws.values())
            if tot < 1e-6 or (sum(th.values()) + sum(ca.values())) / tot < 0.999:
                continue                                   # not a pure leg vertex (the other leg, the crotch)
            k_ = float(np.clip((zone - abs(t[i])) / fade, 0.0, 1.0))
            c = k_ * calf_new[i] + (1.0 - k_) * sum(ca.values()) / tot
            th_ = dict(sorted(th.items(), key=lambda kv: -kv[1])[:2]) or {f"thigh_twist_02_{s}": 1.0}
            ca_ = dict(sorted(ca.items(), key=lambda kv: -kv[1])[:2]) or {f"calf_{s}": 1.0}
            for k in ws:
                obj.vertex_groups[k].remove([int(i)])
            for fam, share in ((th_, 1.0 - c), (ca_, c)):
                ft = sum(fam.values())
                for k, w in fam.items():
                    if share * w / ft > 1e-4:
                        obj.vertex_groups[k].add([int(i)], share * w / ft, "ADD")
            n += 1
        out[s] = n
    return out


if os.environ.get("XOX_KNEE_REWEIGHT", "0") == "1" and WEIGHTS == "quinn":
    rep["knee_reweight_verts"] = knee_reweight(body, NEW)
# influence limit + normalise
for o in (body, gloves, choker):
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_clean(group_select_mode="ALL", limit=0.01)
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")
unweighted = sum(1 for v in body.data.vertices if not v.groups)
rep["body_unweighted_vertices"] = unweighted
rep["max_influences"] = max(len(v.groups) for o in (body, gloves, choker) for v in o.data.vertices)

# ---------- ROM spot check: pose a few extremes and measure the worst edge stretch ----------
def edge_stretch(pose):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0, 0, 0)
    for b, e in pose.items():
        arm.pose.bones[b].rotation_euler = e
    bpy.ops.object.mode_set(mode="OBJECT")
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg).to_mesh()
    Q = np.array([tuple(v.co) for v in ev.vertices])
    body.evaluated_get(dg).to_mesh_clear()
    E = np.array([tuple(e.vertices) for e in me.edges])
    l0 = np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1)
    l1 = np.linalg.norm(Q[E[:, 0]] - Q[E[:, 1]], axis=1)
    r = l1 / np.maximum(l0, 1e-6)
    return {"max_stretch": round(float(r.max()), 2), "min_squash": round(float(r.min()), 2),
            "p99_stretch": round(float(np.percentile(r, 99)), 2)}


R = np.radians
rep["rom"] = {
    "arms_up": edge_stretch({"upperarm_l": (0, 0, R(-80)), "upperarm_r": (0, 0, R(80))}),
    "elbows_bent": edge_stretch({"lowerarm_l": (0, 0, R(-120)), "lowerarm_r": (0, 0, R(120))}),
    "high_kick": edge_stretch({"thigh_l": (R(-100), 0, 0)}),
    "knee_bent": edge_stretch({"calf_l": (R(130), 0, 0)}),
    "head_turn": edge_stretch({"neck_01": (0, R(40), 0), "head": (0, R(30), 0)}),
}
edge_stretch({})                                            # back to the bind pose

# ---------- export ----------
# meshes UNPARENTED (skinned through their Armature modifier only): parented under the `root` armature node they sit
# below a bone node in the FBX and their bind matrices don't match the hierarchy ("relative matrices do not match"),
# so UE rebinds the skin and fighters with moved bones distort (C001: humped shoulders, neck)
for o in (body, hair, gloves, choker, *helpers.values()):
    mw = o.matrix_world.copy()
    o.parent = None
    o.matrix_world = mw
    if not any(m.type == "ARMATURE" for m in o.modifiers):
        m = o.modifiers.new("Armature", "ARMATURE")
        m.object = arm
    for m in o.modifiers:
        if m.type == "ARMATURE":
            m.object = arm
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
for o in (body, hair, gloves, choker, *helpers.values()):
    o.select_set(True)
os.makedirs(os.path.dirname(FBX), exist_ok=True)
bpy.ops.export_scene.fbx(filepath=FBX, use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False,
                         primary_bone_axis="Y", secondary_bone_axis="X", bake_anim=False, mesh_smooth_type="FACE",
                         use_armature_deform_only=False, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                         axis_forward="-Z", axis_up="Y", use_tspace=True)
rep["fbx"] = FBX
rep["triangles"] = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in (body, hair, gloves, choker, *helpers.values()))
work = os.path.join(os.path.dirname(SRC))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(work, f"{NAME}_skinned.blend"))
json.dump(rep, open(os.path.join(work, f"{NAME}_skin.json"), "w"), indent=1)
print("[XOX] skin:", json.dumps(rep))
