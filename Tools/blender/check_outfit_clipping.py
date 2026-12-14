"""6.6 S5: clipping check of the street outfit through the ROM and the combat clips.

  blender -b --python Tools/blender/check_outfit_clipping.py -- <work>/C001_Street_Body.blend \
      <work>/C001_Street_A.blend <out_dir> <clip.fbx> [<clip.fbx> ...]

Clips: SKEL_Fighter FBX (A_Fighter_ROM.fbx; the Mocap clips exported from UE). Their bone rest orientations equal the
C001 armature's, so local bone rotations copy 1:1 (as make_correctives does); bone translations are left at rest
(the clip skeleton has other proportions). Every STEP-th frame, with the street body + gloves + the outfit skinned:
- crossings: pairs of intersecting triangles (BVH overlap) between garment and kept skin / gloves, between garment
  pieces (hoodie x pants, hood x hoodie, pants x shoes, shoes x hoodie) and within one piece (non-adjacent
  triangles: a sleeve pressed into the torso, a fold);
- skin through: kept body vertices that sit under a garment (the 4 cm opening band, the lower leg in the hem) and
  are on the OUTSIDE of that garment (signed distance > POKE cm along the garment's normal at the nearest point);
- folds: adjacent garment faces with normals dot < -0.3, beyond the bind pose's count.
Writes <out_dir>/C001_Street_clipping.json (per clip: per-metric max and the frame, per-frame series) and renders the
worst frames (<out_dir>/clip_<clip>_<frame>_<metric>.png: textured, camera on the crossing).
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
BODYBL, OUTFITBL, OUT = argv[:3]
CLIPS = argv[3:]
STEP = int(os.environ.get("XOX_CLIP_STEP", 2))
POKE = float(os.environ.get("XOX_CLIP_POKE", 0.1))
RENDERS = int(os.environ.get("XOX_CLIP_RENDERS", 3))      # worst frames rendered per clip
PARTS = ["Hoodie", "Hood", "Pants", "Shoes"]
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=BODYBL)
sc = bpy.context.scene
arm = bpy.data.objects["root"]
body = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("_Body"))
gloves = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("_Gloves"))
with bpy.data.libraries.load(OUTFITBL) as (src, dst):
    dst.objects = [n for n in src.objects if n.endswith("_Outfit")]
out = dst.objects[0]
sc.collection.objects.link(out)
out.parent = arm
for m in out.modifiers:
    if m.type == "ARMATURE":
        m.object = arm
# the hood's physics bones (S2 adds them to the outfit's armature; the street body's has none): rebuilt from S2's
# report, at rest here (the clips do not drive them; UE swings them)
_hb = json.load(open(os.path.splitext(OUTFITBL)[0] + ".json")).get("hood_bones")
if _hb:
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    _inv, _prev = arm.matrix_world.inverted(), arm.data.edit_bones[_hb["parent"]]
    _J = np.array(_hb["joints_cm"])
    _d = (_J[-1] - _J[0]) / np.linalg.norm(_J[-1] - _J[0])       # one orientation for the chain, as S2 builds it
    for k, nm in enumerate(_hb["bones"]):
        b = arm.data.edit_bones.new(nm)
        b.head = _inv @ Vector(_J[k])
        b.tail = _inv @ Vector(_J[k] + _d * np.linalg.norm(_J[k + 1] - _J[k]))
        b.align_roll(_inv.to_3x3() @ Vector((0.0, 1.0, 0.0)))
        b.parent, b.use_connect = _prev, False
        _prev = b
    bpy.ops.object.mode_set(mode="OBJECT")
for pb in arm.pose.bones:
    pb.rotation_mode = "QUATERNION"

om = out.data
part_f = np.zeros(len(om.polygons), np.int32)
om.attributes["part"].data.foreach_get("value", part_f)
bidx = np.zeros(len(om.vertices), np.int32)
om.attributes["body_index"].data.foreach_get("value", bidx)
nO = len(om.vertices)
part_v = np.zeros(nO, np.int32)
for p, k in zip(om.polygons, part_f):
    for v in p.vertices:
        part_v[v] = k
OF = [tuple(p.vertices) for p in om.polygons]

# the street body's vertices -> the fight body's indices (garment body_index refers to the full fight body)
bm = body.data
nB = len(bm.vertices)
with bpy.data.libraries.load(BODYBL.replace("C001_Street_Body.blend", "C001_Fight_face.blend")) as (src, dst):
    dst.meshes = [n for n in src.meshes if n == bm.name or n.endswith("_Body")][:1]
full = dst.meshes[0]
FA = np.array([tuple(v.co) for v in full.vertices])
SA = np.array([tuple(v.co) for v in bm.vertices])
fkd = __import__("mathutils").kdtree.KDTree(len(FA))
for i, p in enumerate(FA):
    fkd.insert(p, i)
fkd.balance()
s2f = np.array([fkd.find(p)[1] for p in SA])
f2s = {int(f): i for i, f in enumerate(s2f)}
bpy.data.meshes.remove(full)

# body vertices that sit under a garment: (street body index, garment part)
under = {}
for j in range(nO):
    k = PARTS[part_v[j]]
    if k in ("Hoodie", "Pants") and int(bidx[j]) in f2s:
        under.setdefault(f2s[int(bidx[j])], set()).add(k)
z0 = SA[:, 2]
for i in np.flatnonzero((z0 >= 8) & (z0 < 26)):          # the lower leg inside the pants hem
    under.setdefault(int(i), set()).add("Pants")
UNDER = sorted(under)


def evaluated(o):
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    P = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", P)
    P = P.reshape(-1, 3) @ np.array(o.matrix_world)[:3, :3].T + np.array(o.matrix_world)[:3, 3]
    e.to_mesh_clear()
    return P


def tris(faces):
    T, owner = [], []
    for fi, f in enumerate(faces):
        for k in range(1, len(f) - 1):
            T.append((f[0], f[k], f[k + 1]))
            owner.append(fi)
    return T, np.array(owner)


OT, Oown = tris(OF)
OTpart = part_f[Oown]
BF = [tuple(p.vertices) for p in bm.polygons]
BT, _ = tris(BF)
GF = [tuple(p.vertices) for p in gloves.data.polygons]
GT, _ = tris(GF)
OTset = [set(t) for t in OT]
# outfit face adjacency (for folds)
edge_faces = {}
for fi, f in enumerate(OF):
    for a, b in zip(f, f[1:] + f[:1]):
        edge_faces.setdefault((min(a, b), max(a, b)), []).append(fi)
ADJ = np.array([v for v in edge_faces.values() if len(v) == 2])


def face_normals(P, faces):
    N = np.zeros((len(faces), 3))
    for i, f in enumerate(faces):
        p = P[list(f)]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        if len(f) == 4:
            n += np.cross(p[2] - p[0], p[3] - p[0])
        N[i] = n
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)


def measure(OP, BP, GP):
    r = {}
    obvh = BVHTree.FromPolygons([tuple(p) for p in OP], OT, all_triangles=True)
    bbvh = BVHTree.FromPolygons([tuple(p) for p in BP], BT, all_triangles=True)
    gbvh = BVHTree.FromPolygons([tuple(p) for p in GP], GT, all_triangles=True)
    where = {}

    def add(key, pts):
        r[key] = r.get(key, 0) + 1
        where.setdefault(key, []).append(pts)

    for a, b in obvh.overlap(bbvh):
        add(f"skin x {PARTS[OTpart[a]]}", OP[list(OT[a])].mean(0))
    for a, b in obvh.overlap(gbvh):
        add(f"glove x {PARTS[OTpart[a]]}", OP[list(OT[a])].mean(0))
    for a, b in obvh.overlap(obvh):
        if a >= b or OTset[a] & OTset[b]:
            continue
        pa, pb_ = PARTS[OTpart[a]], PARTS[OTpart[b]]
        key = f"{pa} self" if pa == pb_ else " x ".join(sorted((pa, pb_)))
        add(key, OP[list(OT[a])].mean(0))
    # skin through: body vertex under a garment but outside it
    depth, pts = [], []
    for k in ("Hoodie", "Pants"):
        sel = [t for t, kk in enumerate(OTpart) if PARTS[kk] == k]
        kb = BVHTree.FromPolygons([tuple(p) for p in OP], [OT[t] for t in sel], all_triangles=True)
        for i in UNDER:
            if k not in under[i]:
                continue
            loc, n, _, d = kb.find_nearest(Vector(BP[i]), 3.0)
            if loc is None:
                continue
            s = (Vector(BP[i]) - loc).dot(n)
            if s > POKE:
                depth.append(s)
                pts.append(BP[i])
    r["skin through (verts)"] = len(depth)
    r["skin through max cm"] = round(max(depth), 2) if depth else 0.0
    if pts:
        where["skin through (verts)"] = pts
    FN = face_normals(OP, OF)
    dots = (FN[ADJ[:, 0]] * FN[ADJ[:, 1]]).sum(1)
    fold = dots < -0.3
    r["folded faces"] = int(fold.sum())
    if fold.any():
        where["folded faces"] = [OP[list(OF[ADJ[i, 0]])].mean(0) for i in np.flatnonzero(fold)]
    return r, where


def set_pose(src, frame):
    sc.frame_set(frame)
    for pb in arm.pose.bones:
        sp = src.pose.bones.get(pb.name)
        pb.rotation_quaternion = (1, 0, 0, 0) if sp is None else (
            sp.rotation_quaternion if sp.rotation_mode == "QUATERNION" else sp.rotation_euler.to_quaternion())
        pb.location = (0, 0, 0)
    bpy.context.view_layer.update()


# bind-pose baseline
for pb in arm.pose.bones:
    pb.rotation_quaternion = (1, 0, 0, 0)
    pb.location = (0, 0, 0)
bpy.context.view_layer.update()
base, bwhere = measure(evaluated(out), evaluated(body), evaluated(gloves))
rep = {"step": STEP, "poke_cm": POKE, "under_verts": len(UNDER), "bind": base, "clips": {},
       "bind_where": {k: {"z_p10_50_90": np.percentile(np.array(v)[:, 2], [10, 50, 90]).round(1).tolist(),
                          "x_abs_p50": round(float(np.median(np.abs(np.array(v)[:, 0]))), 1),
                          "y_p50": round(float(np.median(np.array(v)[:, 1])), 1)} for k, v in bwhere.items()}}
print("[XOX] bind where:", json.dumps(rep["bind_where"]))
print("[XOX] bind:", base)

# renders
sc.render.engine = "BLENDER_WORKBENCH"
shd = sc.display.shading
shd.light, shd.color_type, shd.show_cavity = "STUDIO", "TEXTURE", False
sc.render.resolution_x, sc.render.resolution_y = 700, 700
cam = bpy.data.objects.new("ClipCam", bpy.data.cameras.new("ClipCam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = "ORTHO"
cam.data.ortho_scale = 70
for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_render = o.name.startswith("helper-") and False


def shoot(path, target, OP, BP):
    """Close-up looking at the crossing along the garment's outward normal there, plus the whole body from that side
    and from the opposite side (one picture, three panels)."""
    FN = face_normals(OP, OF)
    cen = np.array([OP[list(f)].mean(0) for f in OF])
    near = np.argsort(((cen - target) ** 2).sum(1))[:12]
    n = Vector(FN[near].mean(0))
    n = n.normalized() if n.length > 1e-3 else Vector((0, -1, 0))
    paths = []
    c = Vector(BP.mean(0))
    for tag, aim, dirn, scale in (("close", Vector(target), n, 45), ("full", c, Vector((n.x, n.y, 0)).normalized(), 190),
                                  ("fullback", c, -Vector((n.x, n.y, 0)).normalized(), 190)):
        loc = aim + dirn * 400
        cam.location = loc
        cam.data.ortho_scale = scale
        cam.rotation_euler = (aim - loc).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = path.replace(".png", f"_{tag}.png")
        bpy.ops.render.render(write_still=True)
        paths.append(sc.render.filepath)
    return paths


SERIOUS = ("skin x", "glove x", "skin through (verts)", "Hoodie x Pants", "Hood x Hoodie", "Pants x Shoes",
           "Hoodie self", "Pants self", "Hood self", "Shoes self", "Hoodie x Shoes", "Hood x Pants")

for clip in CLIPS:
    name = os.path.splitext(os.path.basename(clip))[0]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=clip, automatic_bone_orientation=False, ignore_leaf_bones=False)
    new = [o for o in bpy.data.objects if o not in before]
    srca = next(o for o in new if o.type == "ARMATURE")
    for o in new:
        o.hide_render = True
    f0, f1 = (int(x) for x in srca.animation_data.action.frame_range)
    series, worst = [], {}
    for f in range(f0, f1 + 1, STEP):
        set_pose(srca, f)
        OP, BP, GP = evaluated(out), evaluated(body), evaluated(gloves)
        r, where = measure(OP, BP, GP)
        series.append({"frame": f - f0, **r})
        for k, v in r.items():
            if isinstance(v, (int, float)) and v > worst.get(k, (0, 0, None))[0]:
                worst[k] = (v, f, np.array(where.get(k, [[0, 0, 0]])).mean(0).tolist())
    # renders of the worst frames (by the total of serious crossings)
    tot = [(sum(v for k, v in s.items() if k.startswith(SERIOUS) and k != "skin through max cm"), s["frame"])
           for s in series]
    shots = []
    for key, (val, fr, at) in sorted(worst.items()):
        if not key.startswith(SERIOUS) or key == "skin through max cm" or val <= base.get(key, 0) * 1.5 + 10:
            continue
        set_pose(srca, fr)
        OP, BP, GP = evaluated(out), evaluated(body), evaluated(gloves)
        r, where = measure(OP, BP, GP)
        if key not in where:
            continue
        tgt = np.array(where[key]).mean(0)
        safe = key.replace(' ', '_').replace('(', '').replace(')', '')
        path = os.path.join(OUT, f"clip_{name}_{fr - f0:04d}_{safe}.png")
        shoot(path, tgt, OP, BP)
        shots.append({"frame": fr - f0, "metric": key, "count": r.get(key), "bind": base.get(key, 0),
                      "png": os.path.basename(path)})
    rep["clips"][name] = {"frames": f1 - f0 + 1, "sampled": len(series),
                          "worst": {k: {"value": v[0], "frame": v[1] - f0, "at": [round(x, 1) for x in v[2]]}
                                    for k, v in sorted(worst.items())},
                          "frames_with_serious": sum(1 for t, _ in tot if t > 0), "renders": shots, "series": series}
    print("[XOX] clip", name, json.dumps(rep["clips"][name]["worst"]))
    for o in new:
        bpy.data.objects.remove(o)
json.dump(rep, open(os.path.join(OUT, "C001_Street_clipping.json"), "w"), indent=1)
print("[XOX] clipping report:", os.path.join(OUT, "C001_Street_clipping.json"))
