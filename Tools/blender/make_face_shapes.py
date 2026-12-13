"""The 52 ARKit face shapes (morph targets) for a wrapped MakeHuman-base character, then the game FBX (task 7.2).

  blender -b --python Tools/blender/make_face_shapes.py -- <name>_corrected.blend <base.obj> <faceunits dir> <out.fbx> [name]
  env XOX_FACE_EXPRESSIONS=<expressions.json>   the character's VN presets (task 7.3); XOX_VISEMES_DIR (default: the
  visemes02 folder next to the faceunits folder) adds the 15 Meta visemes

Source: MakeHuman's CC0 `faceunits01` targets (makehumancommunity/extra-targets, ARKit names, authored on base.obj:
`<vertex index> dx dy dz` in base.obj's raw space: decimetres, Y up, +Z forward). Rin's body and her eye / teeth / tongue
meshes are the base mesh's body and helpers, same vertices in the same order (as the skin weights in skin_export.py), so
each target lands on its own vertices. Only the offsets' directions and sizes change: Rin's face is not the base face
(anime eyes, small mouth), so each offset is carried by the local rotation and scale between the base and Rin at that
vertex (a least-squares fit of the one-ring edges plus the normal; eyes, teeth and tongue as rigid wholes):
    delta_rin = s_v * R_v * delta_base
Writes <out.fbx>, <work>/<name>_face.blend, <name>_face.json and a contact sheet of all 52 shapes at full weight
(<name>_face_sheet.png). Env: XOX_FACE_SHEET=0 skips the sheet.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils.kdtree import KDTree

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, BASE_OBJ, UNITS, FBX = argv[0], argv[1], argv[2], argv[3]
NAME = argv[4] if len(argv) > 4 else "C001_Fight"
WORK = os.path.dirname(os.path.abspath(SRC))
ARKIT = ["eyeBlinkLeft", "eyeLookDownLeft", "eyeLookInLeft", "eyeLookOutLeft", "eyeLookUpLeft", "eyeSquintLeft",
         "eyeWideLeft", "eyeBlinkRight", "eyeLookDownRight", "eyeLookInRight", "eyeLookOutRight", "eyeLookUpRight",
         "eyeSquintRight", "eyeWideRight", "jawForward", "jawLeft", "jawRight", "jawOpen", "mouthClose", "mouthFunnel",
         "mouthPucker", "mouthLeft", "mouthRight", "mouthSmileLeft", "mouthSmileRight", "mouthFrownLeft",
         "mouthFrownRight", "mouthDimpleLeft", "mouthDimpleRight", "mouthStretchLeft", "mouthStretchRight",
         "mouthRollLower", "mouthRollUpper", "mouthShrugLower", "mouthShrugUpper", "mouthPressLeft", "mouthPressRight",
         "mouthLowerDownLeft", "mouthLowerDownRight", "mouthUpperUpLeft", "mouthUpperUpRight", "browDownLeft",
         "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight", "cheekPuff", "cheekSquintLeft",
         "cheekSquintRight", "noseSneerLeft", "noseSneerRight", "tongueOut"]
PARTS = {"body": f"{NAME}_Body", "helper-l-eye": "helper-l-eye", "helper-r-eye": "helper-r-eye",
         "helper-upper-teeth": "helper-upper-teeth", "helper-lower-teeth": "helper-lower-teeth",
         "helper-tongue": "helper-tongue"}
RIGID = {"helper-l-eye", "helper-r-eye", "helper-upper-teeth", "helper-lower-teeth", "helper-tongue"}

bpy.ops.wm.open_mainfile(filepath=SRC)
rep = {"source": "makehumancommunity/extra-targets faceunits01 (CC0)", "shapes": {}}


def raw_to_blender(a):
    """base.obj raw (Y up, +Z forward, dm) -> Blender axes (Z up), cm. Same axis change as the OBJ importer."""
    a = np.asarray(a, float)
    return np.stack([a[..., 0], -a[..., 2], a[..., 1]], axis=-1) * 10.0


# ---------- base.obj: each part's vertices as full-file indices (the importer splits by group, keeping the order) ----
full_raw = np.array([tuple(map(float, ln.split()[1:4])) for ln in open(BASE_OBJ) if ln.startswith("v ")])
kd = KDTree(len(full_raw))
for j, p in enumerate(full_raw):
    kd.insert(p, j)
kd.balance()
before = set(bpy.data.objects)
bpy.ops.wm.obj_import(filepath=os.path.abspath(BASE_OBJ), use_split_groups=True)
imported = {o.name.split(".")[0]: o for o in bpy.data.objects if o not in before}
to_full = {}
for part in PARTS:
    o = imported[part]
    idx = []
    for v in o.data.vertices:
        co = o.matrix_world @ v.co
        _c, j, d = kd.find((co.x, co.z, -co.y))
        assert d < 1e-4, f"{part}: vertex not found in base.obj"
        idx.append(j)
    to_full[part] = np.array(idx)
for o in [o for o in bpy.data.objects if o not in before]:   # every imported object: the obj's helper groups repeat
    bpy.data.objects.remove(o)                                 # names (".001"...), so `imported` misses some of them

# ---------- per-vertex carry (rotation and scale) from the base to Rin ----------
def kabsch(P, Q, w=None):
    """Rotation R and scale s with s R P ~ Q (rows are vectors)."""
    w = np.ones(len(P)) if w is None else w
    H = (P * w[:, None]).T @ Q
    U, _S, Vt = np.linalg.svd(H)
    dd = np.sign(np.linalg.det(Vt.T @ U.T)) or 1.0
    R = Vt.T @ np.diag([1, 1, dd]) @ U.T
    s = np.sqrt((w * (Q ** 2).sum(1)).sum() / max((w * (P ** 2).sum(1)).sum(), 1e-12))
    return R, s


carry = {}
for part, oname in PARTS.items():
    o = bpy.data.objects[oname]
    me = o.data
    rin = np.array([tuple(v.co) for v in (me.shape_keys.key_blocks[0].data if me.shape_keys else me.vertices)])
    assert len(rin) == len(to_full[part]), f"{oname}: {len(rin)} vertices, base {part} has {len(to_full[part])}"
    base = raw_to_blender(full_raw[to_full[part]])
    n = len(rin)
    if part in RIGID:
        R, s = kabsch(base - base.mean(0), rin - rin.mean(0))
        carry[part] = (np.repeat(R[None], n, 0), np.full(n, s))
        continue
    nb = [[] for _ in range(n)]
    for e in me.edges:
        a, b = e.vertices
        nb[a].append(b)
        nb[b].append(a)

    def normals(X):
        N = np.zeros_like(X)
        for p in me.polygons:
            vs = list(p.vertices)
            c = np.cross(X[vs[1]] - X[vs[0]], X[vs[2]] - X[vs[0]])
            N[vs] += c
        return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)

    nB, nR = normals(base), normals(rin)
    Rs, ss = np.zeros((n, 3, 3)), np.zeros(n)
    for i in range(n):
        if not nb[i]:
            Rs[i], ss[i] = np.eye(3), 1.0
            continue
        eB = base[nb[i]] - base[i]
        eR = rin[nb[i]] - rin[i]
        L = np.linalg.norm(eB, axis=1).mean()
        P = np.vstack([eB, nB[i] * L])
        Q = np.vstack([eR, nR[i] * np.linalg.norm(eR, axis=1).mean()])
        Rs[i], ss[i] = kabsch(P, Q)
    if os.environ.get("XOX_FACE_CARRY", "global") == "global":
        # one rotation for the whole face (Rin's head is the base head wrapped, not turned): per-vertex fits are noisy
        # where the wrap reshaped most (lips, lids) and tore the jaw-open and lip shapes; the local scale is kept but
        # smoothed hard and clamped
        face = np.array([i for i in range(n) if base[i, 2] > base[:, 2].max() - 28.0])
        Rg, _sg = kabsch(base[face] - base[face].mean(0), rin[face] - rin[face].mean(0))
        Rs[:] = Rg
        ss = np.clip(ss, 0.6, 1.6)
        for _ in range(int(os.environ.get("XOX_FACE_SCALE_SMOOTH", 15))):
            ss = np.array([(ss[i] + ss[nb[i]].mean()) / 2 if nb[i] else ss[i] for i in range(n)])
    else:
        for _ in range(3):                              # smooth the scale a little (one-ring noise)
            ss = np.array([(ss[i] + ss[nb[i]].mean()) / 2 if nb[i] else ss[i] for i in range(n)])
    carry[part] = (Rs, ss)
    rep[f"scale_{part}"] = [round(float(np.percentile(ss, q)), 3) for q in (5, 50, 95)]

# ---------- the 52 shapes ----------
VISEMES = ["viseme_sil", "viseme_PP", "viseme_FF", "viseme_TH", "viseme_DD", "viseme_kk", "viseme_CH", "viseme_SS",
           "viseme_nn", "viseme_RR", "viseme_aa", "viseme_E", "viseme_I", "viseme_O", "viseme_U"]
VIS_DIR = os.environ.get("XOX_VISEMES_DIR", os.path.join(os.path.dirname(os.path.abspath(UNITS)), "visemes02"))
SOURCES = [(u, os.path.join(UNITS, u + ".target")) for u in ARKIT]
if os.path.isdir(VIS_DIR):              # the 15 Meta (OVR) visemes, same pack family, same transfer (task 7.3)
    SOURCES += [(v, os.path.join(VIS_DIR, v + ".target")) for v in VISEMES]
missing = [u for u, f in SOURCES if not os.path.exists(f)]
assert not missing, f"targets missing: {missing}"
for part, oname in PARTS.items():
    o = bpy.data.objects[oname]
    if o.data.shape_keys is None:
        o.shape_key_add(name="Basis", from_mix=False)
inv = {part: {int(j): i for i, j in enumerate(idx)} for part, idx in to_full.items()}
DELTAS = {}                                          # unit -> {part: delta array}, for the expression presets
for unit, tfile in SOURCES:
    rows = [ln.split() for ln in open(tfile) if ln.strip() and not ln.startswith("#")]
    d_full = {int(r[0]): raw_to_blender([float(x) for x in r[1:4]]) for r in rows}
    info = {}
    for part, oname in PARTS.items():
        o = bpy.data.objects[oname]
        Rs, ss = carry[part]
        D = np.zeros((len(o.data.vertices), 3))
        for j, dv in d_full.items():
            i = inv[part].get(j)
            if i is not None:
                D[i] = ss[i] * (Rs[i] @ dv)
        mx = float(np.linalg.norm(D, axis=1).max())
        DELTAS.setdefault(unit, {})[part] = D
        if mx < 1e-4:
            continue
        old = o.data.shape_keys.key_blocks.get(unit)
        if old:
            o.shape_key_remove(old)
        kb = o.shape_key_add(name=unit, from_mix=False)
        basis = np.array([tuple(v.co) for v in o.data.shape_keys.key_blocks[0].data])
        kb.data.foreach_set("co", (basis + D).ravel())
        kb.value = 0.0
        info[part] = round(mx, 2)
    rep["shapes"][unit] = info
rep["missing_on_mesh"] = [u for u, _f in SOURCES if not rep["shapes"][u]]

# ---------- VN expression presets: Expr_* = sum of weighted ARKit shapes (a per-character recipe file) ----------
EXPR_FILE = os.environ.get("XOX_FACE_EXPRESSIONS", "")
EXPRS = {k: v for k, v in json.load(open(EXPR_FILE)).items() if k.startswith("Expr_")} if EXPR_FILE else {}
for ename, recipe in EXPRS.items():
    bad = [u for u in recipe if u not in ARKIT]
    assert not bad, f"{ename}: not ARKit names: {bad}"
    info = {}
    for part, oname in PARTS.items():
        o = bpy.data.objects[oname]
        D = sum(w * DELTAS[u][part] for u, w in recipe.items() if part in DELTAS.get(u, {}))
        if not isinstance(D, np.ndarray) or float(np.linalg.norm(D, axis=1).max()) < 1e-4:
            continue
        old_ = o.data.shape_keys.key_blocks.get(ename)
        if old_:
            o.shape_key_remove(old_)
        kb = o.shape_key_add(name=ename, from_mix=False)
        basis = np.array([tuple(v.co) for v in o.data.shape_keys.key_blocks[0].data])
        kb.data.foreach_set("co", (basis + D).ravel())
        kb.value = 0.0
        info[part] = round(float(np.linalg.norm(D, axis=1).max()), 2)
    rep["shapes"][ename] = info
rep["expressions"] = list(EXPRS)

# ---------- contact sheet: each shape at full weight, front of the face ----------
def face_sheet(path, tile=320):
    sc = bpy.context.scene
    arm = bpy.data.objects["root"]
    body = bpy.data.objects[PARTS["body"]]
    head = arm.matrix_world @ arm.pose.bones["head"].head
    eyes = [bpy.data.objects[n] for n in ("helper-l-eye", "helper-r-eye")]
    em = sum(((o.matrix_world @ v.co) for o in eyes for v in o.data.vertices), head * 0) / (72 * 2)
    fwd = (em - head)
    fwd.z = 0
    fwd.normalize()
    cam = bpy.data.objects.new("FaceCam", bpy.data.cameras.new("FaceCam"))    # the blend's own Cam is constrained
    sc.collection.objects.link(cam)
    target = em.copy()
    target.z -= float(os.environ.get("XOX_FACE_CAM_DROP", 4.0))
    cam.location = target + fwd * float(os.environ.get("XOX_FACE_CAM_DIST", 34.0))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 85
    cam.data.clip_start = 1
    sc.camera = cam
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "TEXTURE"
    sc.render.resolution_x = sc.render.resolution_y = tile
    sc.render.film_transparent = False
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = o.name not in set(PARTS.values()) | {f"{NAME}_Hair", f"{NAME}_Choker"}
    only = [u for u in os.environ.get("XOX_FACE_SHEET_UNITS", "").split(",") if u]
    names = ["neutral"] + (only or [u for u, _f in SOURCES] + list(EXPRS))
    cols = min(8, len(names))
    rows_ = math.ceil(len(names) / cols)
    sheet = np.ones((rows_ * tile, cols * tile, 4), np.float32)
    tmp = os.path.join(WORK, "_face_tile.png")
    for k, unit in enumerate(names):
        for oname in PARTS.values():
            ks = bpy.data.objects[oname].data.shape_keys
            for kb in ks.key_blocks[1:]:
                kb.value = 1.0 if kb.name == unit else 0.0
        sc.render.filepath = tmp
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(tmp, check_existing=False)
        px = np.array(img.pixels[:], np.float32).reshape(tile, tile, 4)
        bpy.data.images.remove(img)
        r, c = divmod(k, cols)
        sheet[(rows_ - 1 - r) * tile:(rows_ - r) * tile, c * tile:(c + 1) * tile] = px
    for oname in PARTS.values():
        for kb in bpy.data.objects[oname].data.shape_keys.key_blocks[1:]:
            kb.value = 0.0
    out = bpy.data.images.new("sheet", cols * tile, rows_ * tile, alpha=True)
    out.pixels = sheet.ravel()
    out.filepath_raw = path
    out.file_format = "PNG"
    out.save()
    os.remove(tmp)
    rep["sheet_order"] = names


if os.environ.get("XOX_FACE_SHEET", "1") != "0":
    face_sheet(os.path.join(WORK, f"{NAME}_face_sheet{os.environ.get('XOX_FACE_SHEET_TAG', '')}.png"),
               int(os.environ.get("XOX_FACE_TILE", 320)))

# ---------- export (the same settings as make_correctives.py) ----------
arm = bpy.data.objects["root"]
if bpy.data.objects.get("FaceCam"):
    bpy.data.objects.remove(bpy.data.objects["FaceCam"])
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_render = False
        o.select_set(True)
bpy.ops.export_scene.fbx(filepath=FBX, use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False,
                         primary_bone_axis="Y", secondary_bone_axis="X", bake_anim=False, mesh_smooth_type="FACE",
                         use_armature_deform_only=False, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                         axis_forward="-Z", axis_up="Y", use_tspace=True, use_mesh_modifiers=False)
rep["fbx"] = FBX
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, f"{NAME}_face.blend"))
json.dump(rep, open(os.path.join(WORK, f"{NAME}_face.json"), "w"), indent=1)
print("[XOX] face shapes:", json.dumps({k: v for k, v in rep.items() if k != "shapes"}))
