"""Fit a detailed (e.g. Meshy) T-pose body to the approved blockout's proportions (task 6.x likeness pass).

  blender -b --factory-startup --python Tools/blender/fit_to_blockout.py -- <source.blend> <blockout.blend> <arm_span_cm> <out.glb>
Both inputs: cm, feet on Z=0, facing -Y, T-pose (evaluate_model.py / build_blockout.py outputs).
1. vertical: piecewise-linear remap of landmark heights (crotch, shoulder line) to the blockout's
2. per 1 cm slice, per region (left leg / right leg / torso): scale + recentre X (width) and Y (depth) to the blockout,
   factors median-smoothed along Z and cross-faded over 4 cm at the crotch, arm-band and neck seams; head untouched
3. arms: stretch outward from the shoulder joint so the fingertips span arm_span_cm
Keeps the source's UVs/textures. Prints a JSON report.
"""
import json
import sys

import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, BLK, SPAN, OUT = argv[0], argv[1], float(argv[2]), argv[3]


def mesh_verts(blend, prefer=None):
    with bpy.data.libraries.load(blend, link=False) as (src, dst):
        names = [n for n in src.objects]
        dst.objects = [n for n in names if (prefer is None or prefer in n)]
    objs = [o for o in dst.objects if o and o.type == "MESH"]
    return objs[0]


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.scale_length = 0.01
src = mesh_verts(SRC)
blk = mesh_verts(BLK, "_Blockout")
bpy.context.scene.collection.objects.link(src)
S = np.empty(len(src.data.vertices) * 3)
src.data.vertices.foreach_get("co", S)
S = S.reshape(-1, 3)
Bv = np.array([v.co[:] for v in blk.data.vertices])
H = float(S[:, 2].max())


def landmarks(V):
    zs = np.arange(0.5, H * 0.95, 0.5)
    wide = [z for z in zs if (np.abs(V[np.abs(V[:, 2] - z) < 0.5, 0]) > 45).any()]
    arm_lo, arm_hi = min(wide), max(wide)
    crotch = None
    for z in np.arange(H * 0.3, H * 0.65, 0.5):
        sl = V[(np.abs(V[:, 2] - z) < 0.5)]
        if (np.abs(sl[:, 0]) < 1.5).any():
            crotch = z
            break
    return {"crotch": float(crotch), "arm_lo": float(arm_lo), "arm_hi": float(arm_hi), "shoulder": float((arm_lo + arm_hi) / 2)}


Ls, Lb = landmarks(S), landmarks(Bv)
# 1. vertical remap
kz_src = [0, Ls["crotch"], Ls["shoulder"], H]
kz_tgt = [0, Lb["crotch"], Lb["shoulder"], H]
S[:, 2] = np.interp(S[:, 2], kz_src, kz_tgt)
L = dict(Lb)
crotch, arm_lo, arm_hi = L["crotch"], L["arm_lo"], L["arm_hi"]
neck = arm_hi + 6

# shoulder pivot from the blockout chest (below the arm band)
chest = Bv[(Bv[:, 2] > arm_lo - 12) & (Bv[:, 2] < arm_lo - 4)]
pivot = float(np.percentile(np.abs(chest[:, 0]), 95)) * 1.05


def region_masks(V, z, half=0.75):
    sl = np.abs(V[:, 2] - z) < half
    if z < crotch:
        return {"legL": sl & (V[:, 0] > 0), "legR": sl & (V[:, 0] < 0)}
    if z < neck:
        return {"torso": sl & (np.abs(V[:, 0]) < (pivot if z >= arm_lo - 2 else 60))}
    return {}


zs = np.arange(0.5, neck, 1.0)
params = {r: {"z": [], "sx": [], "cxs": [], "cxt": [], "sy": [], "cys": [], "cyt": []} for r in ("legL", "legR", "torso")}
for z in zs:
    ms, mb = region_masks(S, z), region_masks(Bv, z)
    for r in ms:
        a, b = S[ms[r]], Bv[mb[r]]
        if len(a) < 8 or len(b) < 8:
            continue
        p = params[r]
        p["z"].append(z)
        for ax, (k, cs, ct) in ((0, ("sx", "cxs", "cxt")), (1, ("sy", "cys", "cyt"))):
            ws, wt = np.ptp(a[:, ax]), np.ptp(b[:, ax])
            p[k].append(np.clip(wt / max(ws, 1e-3), 0.7, 1.3))
            p[cs].append((a[:, ax].max() + a[:, ax].min()) / 2)
            p[ct].append((b[:, ax].max() + b[:, ax].min()) / 2)
        if r == "torso" and z >= arm_lo - 2:   # arm band: no width change (arms attach here)
            p["sx"][-1] = 1.0
            p["cxt"][-1] = p["cxs"][-1]


def smooth(v, w=7):
    v = np.asarray(v, float)
    out = v.copy()
    for i in range(len(v)):
        out[i] = np.median(v[max(0, i - w // 2): i + w // 2 + 1])
    k = np.ones(5) / 5
    pad = np.pad(out, 2, mode="edge")
    return np.convolve(pad, k, mode="valid")


for r, p in params.items():
    for k in ("sx", "cxs", "cxt", "sy", "cys", "cyt"):
        p[k] = smooth(p[k])


def apply_region(V, r):
    p = params[r]
    z = V[:, 2]
    out = V.copy()
    for ax, (k, cs, ct) in ((0, ("sx", "cxs", "cxt")), (1, ("sy", "cys", "cyt"))):
        s = np.interp(z, p["z"], p[k])
        c0 = np.interp(z, p["z"], p[cs])
        c1 = np.interp(z, p["z"], p[ct])
        out[:, ax] = c1 + (V[:, ax] - c0) * s
    return out


z = S[:, 2]
legs = np.where(S[:, 0] > 0, 0, 1)
leg_fit = np.where((legs == 0)[:, None], apply_region(S, "legL"), apply_region(S, "legR"))
torso_fit = apply_region(S, "torso")
BLEND = 4.0
w_leg = np.clip((crotch + BLEND - z) / (2 * BLEND), 0, 1)           # 1 below crotch-4, 0 above crotch+4
w_head = np.clip((z - (neck - BLEND)) / (2 * BLEND), 0, 1)           # 1 above neck+4 (untouched head)
arm_zone = (z > arm_lo - 8) & (z < arm_hi + 8) & (np.abs(S[:, 0]) > pivot)
fit = w_leg[:, None] * leg_fit + (1 - w_leg[:, None]) * torso_fit
fit = (1 - w_head[:, None]) * fit + w_head[:, None] * S
fit[arm_zone] = S[arm_zone]                                         # arms: only the stretch below
# 3. arm stretch to the target span
stretch = {}
for sign, nm in ((1, "L"), (-1, "R")):
    side = arm_zone & (np.sign(S[:, 0]) == sign)
    tip = (sign * fit[side, 0]).max()
    f = (SPAN / 2 - pivot) / (tip - pivot)
    stretch[nm] = round(float(f), 4)
    ax = sign * fit[side, 0]
    fit[side, 0] = sign * (pivot + (ax - pivot) * f)
src.data.vertices.foreach_set("co", fit.ravel())
src.data.update()

rep = {"landmarks_source": Ls, "landmarks_target": Lb, "pivot_cm": round(pivot, 1), "arm_stretch": stretch,
       "height_cm": round(float(fit[:, 2].max() - fit[:, 2].min()), 2), "arm_span_cm": round(float(np.ptp(fit[:, 0])), 1),
       "width_factor_range": {r: [round(float(np.min(p["sx"])), 3), round(float(np.max(p["sx"])), 3)] for r, p in params.items()},
       "depth_factor_range": {r: [round(float(np.min(p["sy"])), 3), round(float(np.max(p["sy"])), 3)] for r, p in params.items()}}
bpy.ops.object.select_all(action="DESELECT")
src.select_set(True)
bpy.context.view_layer.objects.active = src
bpy.ops.export_scene.gltf(filepath=OUT, use_selection=True, export_format="GLB")
print("[XOX] fit:", json.dumps(rep))
