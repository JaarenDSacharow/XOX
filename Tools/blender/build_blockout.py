"""C001 blockout scene from orthographic turnaround crops (task 6.1).

Builds, at real scale (cm, scene unit 0.01; character faces -Y, feet on Z=0):
  * reference image empties for front / side / back, scaled so the figure is exactly HEIGHT_CM tall
  * a silhouette-lofted blockout: torso/head/legs lofted from horizontal elliptical slices
    (width from the front view, depth from the side view), arms lofted along X (T-pose), then all
    parts voxel-remeshed into one watertight mesh
  * the Fighter Skeleton appended and uniformly scaled to the character height (reference only)

  blender -b --factory-startup --python Tools/blender/build_blockout.py -- <front.png> <side.png> <back.png> <height_cm> <skeleton.blend> <out_dir> <name> [arm_span_cm]
Writes <out_dir>/<name>.blend, <name>_blockout_report.json, preview renders <name>_front/side/34.png
"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
FRONT, SIDE, BACK, HEIGHT, SKEL_BLEND, OUT, NAME = argv[0], argv[1], argv[2], float(argv[3]), argv[4], argv[5], argv[6]
ARM_SPAN = float(argv[7]) if len(argv) > 7 else None   # optional director override (fingertip to fingertip, cm)
os.makedirs(OUT, exist_ok=True)
RING = 20          # verts per cross-section ring
STEP_CM = 1.0      # slice spacing
VOXEL_CM = 0.6     # remesh voxel size

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.system = "METRIC"
sc.unit_settings.scale_length = 0.01
sc.unit_settings.length_unit = "CENTIMETERS"


# ---------------------------------------------------------------- silhouettes
def load_mask(path):
    img = bpy.data.images.load(path, check_existing=True)
    w, h = img.size
    rgba = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1]  # row 0 = top
    if rgba[..., 3].min() < 0.5:          # crop tool's flood-fill alpha = silhouette (preferred)
        mask = rgba[..., 3] > 0.5
    else:                                 # fallback: colour distance from the sheet background
        px = rgba[..., :3]
        lum = px.mean(axis=2)
        bg = np.median(lum[:20, :20])
        sat = px.max(axis=2) - px.min(axis=2)
        mask = (np.abs(lum - bg) > 0.10) | (sat > 0.10)
    rows = np.where(mask.sum(1) > 2)[0]
    return img, mask, rows.min(), rows.max()


def intervals(row, merge=14, min_len=3):
    xs = np.where(row)[0]
    if len(xs) == 0:
        return []
    out, s, p = [], xs[0], xs[0]
    for x in xs[1:]:
        if x - p > merge:
            out.append((s, p))
            s = x
        p = x
    out.append((s, p))
    return [iv for iv in out if iv[1] - iv[0] >= min_len]


f_img, f_mask, f_top, f_bot = load_mask(FRONT)
s_img, s_mask, s_top, s_bot = load_mask(SIDE)
b_img, b_mask, b_top, b_bot = load_mask(BACK)
f_scale = HEIGHT / (f_bot - f_top)     # cm per px
s_scale = HEIGHT / (s_bot - s_top)


def f_row(z):  # world z (cm) -> front image row
    return int(round(f_bot - z / f_scale))


def s_row(z):
    return int(round(s_bot - z / s_scale))


# midline from the front view: centre of the central interval at waist height (~60% height)
waist_iv = intervals(f_mask[f_row(HEIGHT * 0.6)])
f_mid = 0.5 * (max(waist_iv, key=lambda iv: iv[1] - iv[0])[0] + max(waist_iv, key=lambda iv: iv[1] - iv[0])[1])
side_waist = intervals(s_mask[s_row(HEIGHT * 0.6)])
s_mid = 0.5 * sum(max(side_waist, key=lambda iv: iv[1] - iv[0]))


def fx(px):  # front px column -> world x (cm). Viewer sees her front; her left is viewer's right = +X
    return (px - f_mid) * f_scale


def sy(px):  # side px column -> world y. She faces image-left in the side view; forward = -Y
    return (px - s_mid) * s_scale


# shoulder half-width: widest torso interval in the band 70-78% height (below armpits, above arms)
torso_w = []
for z in np.arange(HEIGHT * 0.62, HEIGHT * 0.74, STEP_CM):
    ivs = intervals(f_mask[f_row(z)])
    c = [iv for iv in ivs if fx(iv[0]) < 0 < fx(iv[1])]
    if c:
        torso_w.append(max(-fx(c[0][0]), fx(c[0][1])))
chest_half = float(np.percentile(torso_w, 90))
# arm band: rows where the central interval extends far beyond the chest (T-pose arms)
arm_z = [z for z in np.arange(HEIGHT * 0.6, HEIGHT * 0.95, 0.5)
         if any(fx(iv[0]) < -chest_half * 1.8 or fx(iv[1]) > chest_half * 1.8 for iv in intervals(f_mask[f_row(z)]))]
arm_lo, arm_hi = min(arm_z), max(arm_z)
shoulder_x = chest_half * 1.05
# crotch: lowest z where the front view is a single central interval below the waist
crotch = next(z for z in np.arange(HEIGHT * 0.3, HEIGHT * 0.6, 0.5)
              if len([iv for iv in intervals(f_mask[f_row(z)]) if abs(fx(iv[0])) < 30 or abs(fx(iv[1])) < 30]) == 1)


# ---------------------------------------------------------------- loft helpers
def ring(cx, cy, cz, rx, ry, axis="z"):
    pts = []
    for i in range(RING):
        a = 2 * math.pi * i / RING
        u, v = math.cos(a), math.sin(a)
        if axis == "z":
            pts.append((cx + rx * u, cy + ry * v, cz))
        else:  # ring in the YZ plane at x=cz (arms)
            pts.append((cz, cx + rx * u, cy + ry * v))
    return pts


def smooth_params(params, win=7):
    """Running median over (cx, cy, z, rx, ry) along the loft: removes hem/outline spikes."""
    if len(params) < win:
        return params
    a = np.array(params, dtype=float)
    out = a.copy()
    h = win // 2
    for i in range(len(a)):
        lo, hi = max(0, i - h), min(len(a), i + h + 1)
        for c in (0, 1, 3, 4):
            out[i, c] = np.median(a[lo:hi, c])
    return [tuple(r) for r in out]


def loft_params(name, params, axis="z"):
    return loft(name, [ring(cx, cy, z, rx, ry, axis) for cx, cy, z, rx, ry in smooth_params(params)])


def loft(name, rings):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    prev = None
    first = last = None
    for r in rings:
        vs = [bm.verts.new(p) for p in r]
        if prev:
            for i in range(RING):
                bm.faces.new((prev[i], prev[(i + 1) % RING], vs[(i + 1) % RING], vs[i]))
        else:
            first = vs
        prev = vs
    last = prev
    bm.faces.new(first[::-1])
    bm.faces.new(last)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob


def side_extent(z, pick="largest"):
    # In the side T-pose view the arm is drawn pointing at the camera, so the fist overlaps the
    # shoulder across the arm band: interpolate depth there from just below / just above the band.
    lo_z, hi_z = arm_lo - 3, arm_hi + 5
    if lo_z < z < hi_z:
        a, b = _side_raw(lo_z), _side_raw(hi_z)
        if a and b:
            t = (z - lo_z) / (hi_z - lo_z)
            return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
    return _side_raw(z)


def _side_raw(z):
    ivs = intervals(s_mask[s_row(z)])
    if not ivs:
        return None
    iv = max(ivs, key=lambda i: i[1] - i[0])
    return sy(iv[0]), sy(iv[1])


# ---------------------------------------------------------------- body (torso + neck + head)
body_rings = []
for z in np.arange(crotch - 4, HEIGHT + 0.01, STEP_CM):
    ivs = [iv for iv in intervals(f_mask[f_row(z)]) if fx(iv[0]) < 2 and fx(iv[1]) > -2]
    sd = side_extent(z)
    if not ivs or not sd:
        continue
    x0, x1 = fx(ivs[0][0]), fx(ivs[0][1])
    if arm_lo - 2 <= z <= arm_hi + 2:  # clamp through the arm band
        x0, x1 = max(x0, -shoulder_x), min(x1, shoulder_x)
    body_rings.append(((x0 + x1) / 2, (sd[0] + sd[1]) / 2, z, (x1 - x0) / 2, (sd[1] - sd[0]) / 2))
parts = [loft_params("BO_Body", body_rings)]

# ---------------------------------------------------------------- legs (two intervals below the crotch)
for side_name, sign in (("L", 1), ("R", -1)):
    rings = []
    for z in np.arange(0.0, crotch + 2, STEP_CM):
        ivs = [iv for iv in intervals(f_mask[f_row(z)]) if (fx(iv[0]) + fx(iv[1])) / 2 * sign > 0]
        sd = side_extent(z)
        if not ivs or not sd:
            continue
        iv = min(ivs, key=lambda i: abs((fx(i[0]) + fx(i[1])) / 2))
        x0, x1 = fx(iv[0]), fx(iv[1])
        rings.append(((x0 + x1) / 2, (sd[0] + sd[1]) / 2, z, (x1 - x0) / 2, (sd[1] - sd[0]) / 2))
    parts.append(loft_params(f"BO_Leg_{side_name}", rings))

# ---------------------------------------------------------------- arms (lofted along X in the T-pose)
arm_mid_y = sum(_side_raw(arm_hi + 5)) / 2  # top-of-shoulder centre (chest rows include the breasts; the arm band includes the fist)
f_cols = f_mask.shape[1]
for side_name, sign in (("L", 1), ("R", -1)):
    rings = []
    x = shoulder_x * 0.75
    while True:
        col = int(round(f_mid + sign * x / f_scale))
        if col < 0 or col >= f_cols:
            break
        r0, r1 = f_row(arm_hi + 4), f_row(arm_lo - 4)
        zs = np.where(f_mask[r0:r1, col])[0]
        if len(zs) < 2:
            break
        z_top, z_bot = f_bot - (r0 + zs.min()), f_bot - (r0 + zs.max())
        z_top, z_bot = z_top * f_scale, z_bot * f_scale
        rz = (z_top - z_bot) / 2
        rings.append((arm_mid_y, (z_top + z_bot) / 2, sign * x, rz * 0.95, rz))
        x += STEP_CM
    parts.append(loft_params(f"BO_Arm_{side_name}", rings, axis="x"))

# ---------------------------------------------------------------- unify
bpy.ops.object.select_all(action="DESELECT")
for p in parts:
    p.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
blk = bpy.context.view_layer.objects.active
blk.name = f"{NAME}_Blockout"
rm = blk.modifiers.new("Remesh", "REMESH")
rm.mode = "VOXEL"
rm.voxel_size = VOXEL_CM
rm.use_smooth_shade = True
bpy.ops.object.modifier_apply(modifier="Remesh")
sm = blk.modifiers.new("Smooth", "CORRECTIVE_SMOOTH")
sm.iterations = 6
bpy.ops.object.modifier_apply(modifier="Smooth")
dec = blk.modifiers.new("Decimate", "DECIMATE")
dec.ratio = 0.25
bpy.ops.object.modifier_apply(modifier="Decimate")
# normalise to the exact reference height, feet on Z=0 (voxel remesh + smoothing shrink slightly)
zs = [v.co.z for v in blk.data.vertices]
k = HEIGHT / (max(zs) - min(zs))
zmin = min(zs)
for v in blk.data.vertices:
    v.co.z = (v.co.z - zmin) * k
    v.co.x *= k
    v.co.y *= k
# optional arm-span override: stretch each arm outward from the shoulder joint (torso untouched)
arm_stretch = None
if ARM_SPAN:
    piv = shoulder_x * k
    arm_band = (arm_lo * k - 12, arm_hi * k + 12)
    arm_stretch = {}
    for sign in (1, -1):
        tip = max(sign * v.co.x for v in blk.data.vertices)
        f = (ARM_SPAN / 2 - piv) / (tip - piv)
        arm_stretch["L" if sign > 0 else "R"] = round(f, 4)
        for v in blk.data.vertices:
            ax = sign * v.co.x
            if ax > piv and arm_band[0] <= v.co.z <= arm_band[1]:
                v.co.x = sign * (piv + (ax - piv) * f)
mat = bpy.data.materials.new("M_Blockout")
mat.diffuse_color = (0.75, 0.72, 0.70, 1)
blk.data.materials.append(mat)

# ---------------------------------------------------------------- reference image empties
def ref_empty(img, label, top, bot, mid_px, loc, rot):
    e = bpy.data.objects.new(f"REF_{label}", None)
    e.empty_display_type = "IMAGE"
    e.data = img
    w, h = img.size
    scale = HEIGHT / (bot - top)
    e.empty_display_size = max(w, h) * scale            # image's longest side in cm
    # empty_image_offset is in units of display size; place so feet at z=0 and midline at 0
    e.empty_image_offset = (-(mid_px / max(w, h)), -((h - bot) / max(w, h)))
    e.location = loc
    e.rotation_euler = rot
    e.show_empty_image_only_axis_aligned = True
    e.empty_image_side = "FRONT"
    e.color[3] = 0.6
    e.use_empty_image_alpha = True
    sc.collection.objects.link(e)
    return e


back_iv = intervals(b_mask[int(b_bot - HEIGHT * 0.6 / (HEIGHT / (b_bot - b_top)))])
b_mid = 0.5 * sum(max(back_iv, key=lambda iv: iv[1] - iv[0]))
ref_empty(f_img, "Front", f_top, f_bot, f_mid, (0, 60, 0), (math.radians(90), 0, 0))
ref_empty(s_img, "Side", s_top, s_bot, s_mid, (-60, 0, 0), (math.radians(90), 0, math.radians(-90)))
ref_empty(b_img, "Back", b_top, b_bot, b_mid, (0, -60, 0), (math.radians(90), 0, math.radians(180)))

# ---------------------------------------------------------------- fighter skeleton (reference)
with bpy.data.libraries.load(SKEL_BLEND, link=False) as (src, dst):
    dst.objects = [n for n in src.objects if n == "root"]
for o in dst.objects:
    if o:
        sc.collection.objects.link(o)
        o.name = "FighterSkeleton_REF"
        k = HEIGHT / 180.17  # Quinn reference height
        o.scale = (k, k, k)
        o.show_in_front = True
        o.data.display_type = "STICK"

# ---------------------------------------------------------------- report
bpy.context.view_layer.update()
co = np.array([blk.matrix_world @ v.co for v in blk.data.vertices])
blk.data.calc_loop_triangles()


def width_at(z, axis):
    band = co[np.abs(co[:, 2] - z) < 1.0]
    return float(band[:, axis].max() - band[:, axis].min()) if len(band) else None


rep = {
    "height_cm_target": HEIGHT,
    "blockout_height_cm": round(float(co[:, 2].max() - co[:, 2].min()), 2),
    "feet_z_cm": round(float(co[:, 2].min()), 2),
    "arm_span_cm": round(float(co[:, 0].max() - co[:, 0].min()), 1),
    "crotch_height_cm": round(float(crotch), 1),
    "shoulder_band_z_cm": [round(float(arm_lo), 1), round(float(arm_hi), 1)],
    "chest_width_cm": round(2 * chest_half, 1),
    "hip_width_cm@crotch+8": round(width_at(crotch + 8, 0) or 0, 1),
    "waist_depth_cm@60%": round(width_at(HEIGHT * 0.6, 1) or 0, 1),
    "triangles": len(blk.data.loop_triangles),
    "px_scale_cm": {"front": round(f_scale, 4), "side": round(s_scale, 4)},
    "arm_span_override_cm": ARM_SPAN,
    "arm_stretch_factor": arm_stretch,
}
blk.location = (0, 0, 0)

# ---------------------------------------------------------------- previews (workbench)
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "MATERIAL"
sc.render.resolution_x, sc.render.resolution_y = 900, 1200
sc.render.film_transparent = False
cam = bpy.data.objects.new("PreviewCam", bpy.data.cameras.new("PreviewCam"))
cam.data.type = "ORTHO"
cam.data.ortho_scale = HEIGHT * 1.25
sc.collection.objects.link(cam)
sc.camera = cam
for o in bpy.data.objects:
    if o.type == "EMPTY" or o.name.startswith("FighterSkeleton"):
        o.hide_render = True
for label, loc, rot in [("front", (0, -400, HEIGHT / 2), (math.radians(90), 0, 0)),
                        ("side", (400, 0, HEIGHT / 2), (math.radians(90), 0, math.radians(90))),
                        ("34", (280, -280, HEIGHT / 2), (math.radians(90), 0, math.radians(45)))]:
    cam.location, cam.rotation_euler = loc, rot
    if label == "front":   # square frame so the full T-pose span fits
        sc.render.resolution_x, sc.render.resolution_y = 1200, 1200
        cam.data.ortho_scale = max(HEIGHT, rep["arm_span_cm"]) * 1.1
    else:
        sc.render.resolution_x, sc.render.resolution_y = 900, 1200
        cam.data.ortho_scale = HEIGHT * 1.15
    sc.render.filepath = os.path.join(OUT, f"{NAME}_{label}.png")
    bpy.ops.render.render(write_still=True)
for o in bpy.data.objects:
    if o.type == "EMPTY" or o.name.startswith("FighterSkeleton"):
        o.hide_render = False

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{NAME}.blend"), relative_remap=True)
bpy.ops.file.make_paths_relative()  # reference images resolve from any clone
bpy.ops.wm.save_mainfile()
with open(os.path.join(OUT, f"{NAME}_blockout_report.json"), "w") as f:
    json.dump(rep, f, indent=1)
print("[XOX] blockout:", json.dumps(rep))
