"""M4b: bake the cel texture set for the C001 game mesh from the approved Meshy likeness (task 6.5 inputs).

  blender -b --python Tools/blender/bake_textures.py -- <name>_uv.blend <name>_parts.blend <out_dir> [name]

Per slot (Body 4K, Face/Hair/Gear 2K, Eyes 1K):
* BaseColor: Cycles selected-to-active DIFFUSE colour bake from the Meshy surfaces (cage 1 cm, max ray 1.5 cm).
  Body/Face/Gear/Eyes read a hair-free copy of the Meshy head (hair texels removed), so the forehead under the bangs
  finds no surface; those texels (and the hidden mouth/neck texel) are filled with the median baked skin colour.
  Eyes: texels that baked skin-coloured (behind the lids) become sclera white; the painted iris stays.
* ShadeColor: the BaseColor texture (the material's ShadeTint does the shift, design D10).
* ILM (RGBA): R specular mask, G shadow bias = 0.5 lowered by baked AO in creases, B specular size, A inner lines (1).
* FaceShadow (UV1, 1K): for a key light sweeping from the front (0) to the character's left side (+x, pi), the
  largest sweep angle / pi at which each face point is still lit, from spherised normals (clean anime shapes).
  The material mirrors it for light from the right.
Writes PNGs T_<name>_<Slot>_{BC,ILM}.png and T_<name>_Face_Shadow.png to <out_dir>/textures, plus <name>_bake.json.
"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, PARTS, OUT = argv[0], argv[1], argv[2]
NAME = argv[3] if len(argv) > 3 else "C001_Fight"
TEXD = os.path.join(OUT, "textures")
os.makedirs(TEXD, exist_ok=True)
RES = {"Body": 4096, "Face": 2048, "Hair": 2048, "Gear": 2048, "Eyes": 1024}
SPEC = {"Body": (0.0, 0.3), "Face": (0.0, 0.3), "Hair": (0.55, 0.55), "Gear": (0.45, 0.35), "Eyes": (0.8, 0.15)}
bpy.ops.wm.open_mainfile(filepath=SRC)
sc = bpy.context.scene
rep = {"slots": {}}

# ---------- bring the Meshy targets back (removed for the UV step) ----------
with bpy.data.libraries.load(PARTS, link=False) as (src, dst):
    dst.objects = [n for n in src.objects if n.startswith("TGT_") and n != "TGT_proxy"]
targets = []
for o in dst.objects:
    sc.collection.objects.link(o)
    targets.append(o)
head_t = next(o for o in targets if o.name.lower().startswith("tgt_head"))
body_t = next(o for o in targets if o is not head_t)


def img_of(o):
    return next(n.image for s in o.material_slots for n in s.material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image)


def hsv(c):
    mx, mn = float(c.max()), float(c.min())
    s = (mx - mn) / mx if mx > 1e-6 else 0.0
    h = math.degrees(math.atan2(math.sqrt(3) * (c[1] - c[2]), 2 * c[0] - c[1] - c[2])) % 360
    return h, s, mx


is_hair = lambda c: (lambda h, s, v: 8 < h < 40 and s > 0.35 and 0.12 < v < 0.62)(*hsv(c))
# hair-free copy of the Meshy head
im = img_of(head_t)
W_, H_ = im.size
pix = np.array(im.pixels[:]).reshape(H_, W_, 4)
skin_head = head_t.copy()
skin_head.data = head_t.data.copy()
skin_head.name = "SRC_HeadSkin"
sc.collection.objects.link(skin_head)
bm = bmesh.new()
bm.from_mesh(skin_head.data)
uvl = bm.loops.layers.uv.active
kill = []
for f in bm.faces:
    u = sum(l[uvl].uv[0] for l in f.loops) / len(f.loops)
    v = sum(l[uvl].uv[1] for l in f.loops) / len(f.loops)
    if is_hair(pix[int(min(max(v, 0), 0.9999) * H_), int(min(max(u, 0), 0.9999) * W_), :3]):
        kill.append(f)
bmesh.ops.delete(bm, geom=kill, context="FACES")
bm.to_mesh(skin_head.data)
bm.free()
rep["hair_faces_removed_from_face_source"] = len(kill)

# ---------- Cycles ----------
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
rep.setdefault("device", "CPU")
sc.cycles.samples = 4
bk = sc.render.bake
bk.use_selected_to_active = True
bk.use_cage = False
bk.cage_extrusion = 1.0
bk.max_ray_distance = 1.5
bk.margin = 8
KEY = (1.0, 0.0, 1.0, 1.0)

body = next(o for o in bpy.data.objects if o.name.endswith("_Base_T"))
hair = bpy.data.objects[f"{NAME}_Hair"]
gloves = bpy.data.objects[f"{NAME}_Gloves"]
choker = bpy.data.objects[f"{NAME}_Choker"]
eyes = [o for o in bpy.data.objects if o.name.startswith("helper-")]
slot_objs = {"Body": [body], "Face": [body], "Hair": [hair], "Gear": [gloves, choker], "Eyes": eyes}
# face/body/gear read the full Meshy head with short rays: our skin lies within ~1 mm of the Meshy face, the bangs and
# the hair shell lie > 0.8 cm outside it, so short rays never reach them (a colour filter would also delete the brows
# and lashes, which are hair-coloured)
slot_src = {"Body": [body_t, head_t], "Face": [head_t, body_t], "Hair": [head_t], "Gear": [body_t, head_t],
            "Eyes": [head_t]}
HAIR_DETAIL = float(os.environ.get("XOX_HAIR_DETAIL", 0.5))   # share of the baked hair variation kept
LONG_RAYS = tuple(float(x) for x in os.environ.get("XOX_BAKE_LONG_RAYS", "2.5,5.0").split(","))
RAYS = {"Face": (0.5, 1.0), "Body": (0.6, 1.2), "Gear": (0.6, 1.2), "Hair": (1.0, 1.5), "Eyes": (1.0, 1.5)}


def target_image(slot, kind, res, fill=KEY):
    name = f"T_{NAME}_{slot}_{kind}"
    img = bpy.data.images.get(name) or bpy.data.images.new(name, res, res, alpha=True)
    img.generated_color = fill
    img.pixels = list(fill) * (res * res)
    return img


def set_active_image(slot, img):
    """Every material of this slot gets an active image node holding img; other materials get none."""
    m = bpy.data.materials[f"MI_{NAME}_{slot}"]
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type == "TEX_IMAGE" and n.name.startswith("BAKE_"):
            nt.nodes.remove(n)
    n = nt.nodes.new("ShaderNodeTexImage")
    n.name = "BAKE_" + slot
    n.image = img
    nt.nodes.active = n
    for other in bpy.data.materials:
        if other is not m and other.name.startswith(f"MI_{NAME}_") and other.use_nodes:
            for x in list(other.node_tree.nodes):
                if x.type == "TEX_IMAGE" and x.name.startswith("BAKE_"):
                    other.node_tree.nodes.remove(x)


def bake(slot, kind, bake_type, res, sources=True, rays=None):
    img = target_image(slot, kind, res, KEY if kind == "BC" else (1, 1, 1, 1))
    set_active_image(slot, img)
    objs = slot_objs[slot]
    bpy.ops.object.select_all(action="DESELECT")
    for o in (slot_src[slot] if sources else []):
        o.select_set(True)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bk.use_selected_to_active = sources
    bk.cage_extrusion, bk.max_ray_distance = rays or RAYS.get(slot, (1.0, 1.5))
    if bake_type == "DIFFUSE":
        bk.use_pass_direct = bk.use_pass_indirect = False
        bk.use_pass_color = True
    bpy.ops.object.bake(type=bake_type, margin=8)
    return np.array(img.pixels[:]).reshape(res, res, 4)


def save(arr, name):
    res = arr.shape[0]
    img = bpy.data.images.new(name, res, res, alpha=True)
    img.pixels = np.clip(arr, 0, 1).astype(np.float32).ravel()
    img.filepath_raw = os.path.join(TEXD, name + ".png")
    img.file_format = "PNG"
    img.save()
    return img


def raster_mask(objs, slot, res, layer=0):
    """Texels covered by this slot's UV islands (to tell 'no bake hit' from empty texture space)."""
    cnt = np.zeros((res, res), bool)
    for o in objs:
        m = o.data
        uvd = m.uv_layers[layer].data
        for p in m.polygons:
            if m.materials[p.material_index].name != f"MI_{NAME}_{slot}":
                continue
            pts = [np.array(uvd[li].uv) * res for li in p.loop_indices]
            for k in range(1, len(pts) - 1):
                a, b, c = pts[0], pts[k], pts[k + 1]
                x0, x1 = int(max(min(a[0], b[0], c[0]), 0)), int(min(max(a[0], b[0], c[0]) + 1, res))
                y0, y1 = int(max(min(a[1], b[1], c[1]), 0)), int(min(max(a[1], b[1], c[1]) + 1, res))
                if x1 <= x0 or y1 <= y0:
                    continue
                xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
                d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
                if abs(d) < 1e-12:
                    continue
                l1 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / d
                l2 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / d
                cnt[y0:y1, x0:x1] |= (l1 >= -1e-3) & (l2 >= -1e-3) & (1 - l1 - l2 >= -1e-3)
    return cnt


def eye_texture(res):
    """Sclera white + the painted iris (from the M2 front render) as a disc around each eyeball's front pole."""
    out = np.zeros((res, res, 4), np.float32)
    out[..., :3] = 0.97
    out[..., 3] = 1
    hj = json.load(open(os.path.join(OUT, f"{NAME}_head.json")))
    rimg = bpy.data.images.load(os.path.join(OUT, f"{NAME}_head_target_front.png"))
    RR = rimg.size[0]
    front = np.array(rimg.pixels[:]).reshape(RR, RR, 4)[::-1, :, :3]       # row 0 = top
    pxcm = RR / 22.0                                                          # ORTHO 22 cm in fit_head.py
    epx = hj["eye_px"]["l"]
    ic, top, bot = np.array(epx["iris"], float), epx["top"][1], epx["bottom"][1]
    r_px = 0.5 * (bot - top) * 0.98
    rep["iris_radius_cm"] = round(r_px / pxcm, 3)
    for o in eyes:
        if "eye" not in o.name:
            continue
        m = o.data
        uvd = m.uv_layers[0].data
        Vt = np.array([tuple(o.matrix_world @ v.co) for v in m.vertices])
        vuv = np.zeros((len(Vt), 2))
        cnt = np.zeros(len(Vt))
        for li, lp in enumerate(m.loops):
            vuv[lp.vertex_index] += np.array(uvd[li].uv)
            cnt[lp.vertex_index] += 1
        vuv /= np.maximum(cnt[:, None], 1)
        pole = int(np.argmin(Vt[:, 1]))
        near = np.linalg.norm(Vt - Vt[pole], axis=1) < 0.7
        A = np.hstack([Vt[near][:, [0, 2]] - Vt[pole][[0, 2]], np.ones((near.sum(), 1))])
        coef, *_ = np.linalg.lstsq(A, vuv[near], rcond=None)                # uv = [dx dz 1] @ coef
        J = coef[:2].T                                                       # d(uv)/d(x,z)
        Jinv = np.linalg.inv(J)
        mirror = Vt[pole][0] < 0
        uv0 = vuv[pole]
        r_cm = r_px / pxcm
        # texels within the iris disc
        span = np.abs(J @ np.array([r_cm, r_cm])).max() * 1.3
        u0, u1 = int(max((uv0[0] - span) * res, 0)), int(min((uv0[0] + span) * res + 1, res))
        v0, v1 = int(max((uv0[1] - span) * res, 0)), int(min((uv0[1] + span) * res + 1, res))
        for yy in range(v0, v1):
            for xx in range(u0, u1):
                d = Jinv @ (np.array([(xx + 0.5) / res, (yy + 0.5) / res]) - uv0)   # (dx, dz) cm on the eye
                if np.hypot(*d) > r_cm:
                    continue
                dx = -d[0] if mirror else d[0]
                px_ = ic + np.array([dx * pxcm, -d[1] * pxcm])
                c_, r_ = int(np.clip(px_[0], 0, RR - 1)), int(np.clip(px_[1], 0, RR - 1))
                out[yy, xx, :3] = front[r_, c_]
    return out


def raster_attr(o, slot, res):
    """Per-texel world z, normal-y and |x| of this slot's surface (rasterised from the UV islands)."""
    zz = np.full((res, res), -1e9, np.float32)
    ax = np.full((res, res), 1e9, np.float32)
    ny = np.zeros((res, res), np.float32)
    m = o.data
    uvd = m.uv_layers[0].data
    for p in m.polygons:
        if m.materials[p.material_index].name != f"MI_{NAME}_{slot}":
            continue
        pts = [np.array(uvd[li].uv) * res for li in p.loop_indices]
        vz = [m.vertices[m.loops[li].vertex_index].co.z for li in p.loop_indices]
        vx = [abs(m.vertices[m.loops[li].vertex_index].co.x) for li in p.loop_indices]
        for k in range(1, len(pts) - 1):
            a, b, c = pts[0], pts[k], pts[k + 1]
            x0, x1 = int(max(min(a[0], b[0], c[0]), 0)), int(min(max(a[0], b[0], c[0]) + 1, res))
            y0, y1 = int(max(min(a[1], b[1], c[1]), 0)), int(min(max(a[1], b[1], c[1]) + 1, res))
            if x1 <= x0 or y1 <= y0:
                continue
            xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
            d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(d) < 1e-12:
                continue
            l1 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / d
            l2 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / d
            ins = (l1 >= -1e-3) & (l2 >= -1e-3) & (1 - l1 - l2 >= -1e-3)
            zz[y0:y1, x0:x1] = np.where(ins, l1 * vz[0] + l2 * vz[k] + (1 - l1 - l2) * vz[k + 1], zz[y0:y1, x0:x1])
            ny[y0:y1, x0:x1] = np.where(ins, p.normal.y, ny[y0:y1, x0:x1])
            ax[y0:y1, x0:x1] = np.where(ins, l1 * vx[0] + l2 * vx[k] + (1 - l1 - l2) * vx[k + 1], ax[y0:y1, x0:x1])
    return zz, ny, ax


hair_ref = np.array([0.345, 0.22, 0.173])
skin_ref = None
for slot in ("Hair", "Face", "Body", "Gear", "Eyes"):
    res = RES[slot]
    bc = bake(slot, "BC", "DIFFUSE", res)
    isl = raster_mask(slot_objs[slot], slot, res)
    key = (np.abs(bc[..., 0] - 1) < 1e-3) & (bc[..., 1] < 1e-3) & (np.abs(bc[..., 2] - 1) < 1e-3)
    miss = isl & (key | (bc[..., :3].sum(axis=2) < 0.003))      # Cycles writes exact black where no surface is hit
    hit = isl & ~miss
    if slot == "Hair":
        # rays that pass the smoothed shell land on the Meshy face / ears (skin) or the dark gaps: not hair-coloured
        # texels are misses too (2026-12-13: skin-coloured triangles were part of the facet look). The rest keeps
        # half its variation around the median: strand streaks stay, Meshy's painted shading does not fight the cel.
        rgb = bc[..., :3]
        mx_, mn_ = rgb.max(axis=2), rgb.min(axis=2)
        sat_ = (mx_ - mn_) / np.maximum(mx_, 1e-6)
        hue_ = np.degrees(np.arctan2(np.sqrt(3) * (rgb[..., 1] - rgb[..., 2]), 2 * rgb[..., 0] - rgb[..., 1] - rgb[..., 2])) % 360
        hairlike = (hue_ > 5) & (hue_ < 45) & (sat_ > 0.3) & (mx_ > 0.08) & (mx_ < 0.7)
        rep["hair_not_hair_texels"] = int((hit & ~hairlike).sum())
        miss = miss | (isl & ~hairlike)
        hit = isl & ~miss
        hair_ref = np.median(bc[hit][:, :3], axis=0)
        bc[hit, :3] = hair_ref + HAIR_DETAIL * (bc[hit][:, :3] - hair_ref)
    if slot == "Face":
        rgb = bc[hit][:, :3]
        sat = (rgb.max(axis=1) - rgb.min(axis=1)) / np.maximum(rgb.max(axis=1), 1e-6)
        skinlike = (rgb.max(axis=1) > 0.6) & (sat < 0.35)
        skin_ref = np.median(rgb[skinlike], axis=0) if skinlike.any() else np.array([0.95, 0.82, 0.76])
    if slot == "Body" and miss.any():
        # Second, longer-reach pass for the misses (ROM review round 12): around the neck the wrap only relaxes (choker,
        # head seam), so the body sits 1.5-4 cm off the sculpt there and the short rays missed the top-strap straps
        # that run up beside the neck; those texels became skin and the straps "vanished into the shoulders".
        bc2 = bake(slot, "BC", "DIFFUSE", res, rays=LONG_RAYS)
        key2 = (np.abs(bc2[..., 0] - 1) < 1e-3) & (bc2[..., 1] < 1e-3) & (np.abs(bc2[..., 2] - 1) < 1e-3)
        bz, bny, bax = raster_attr(body, "Body", res)
        neck = (((bax < 4.5) & (bz > 131.0)) | ((bax < 6.5) & (bz > 136.5))) & (bny < 0.0)   # front of the neck: long rays reach the choker there (dark smudges)
        got = miss & ~neck & ~(key2 | (bc2[..., :3].sum(axis=2) < 0.003))
        bc[got, :3] = bc2[got, :3]
        rep["body_long_ray_refilled_texels"] = int(got.sum())
        miss = miss & ~got
        hit = isl & ~miss
    fill = skin_ref if slot in ("Face", "Body") and skin_ref is not None else np.median(bc[hit][:, :3], axis=0)
    bc[miss, :3] = fill
    if slot == "Face":
        # scalp misses (under the hair) take the hair colour so no skin shows through gaps in the hair shell
        posz, posny, _ax = raster_attr(body, "Face", res)
        brow_z = float(json.load(open(os.path.join(OUT, f"{NAME}_head.json")))["landmarks"]["eye_l_top"]["target"][2]) + 1.5
        scalp = miss & ((posz > brow_z + 1.0) | (posny > 0.15))
        bc[scalp, :3] = hair_ref
        rep["face_scalp_texels_hair_filled"] = int(scalp.sum())
    bc[~isl, :3] = fill                                   # empty space + margins outside islands
    if slot == "Eyes":
        bc = eye_texture(res)
    bc[..., 3] = 1.0
    save(bc, f"T_{NAME}_{slot}_BC")
    # ILM: AO-biased shadow threshold + per-slot specular
    ao = bake(slot, "AO", "AO", min(res, 2048), sources=False)[..., 0]
    if ao.shape[0] != res:
        ao = np.kron(ao, np.ones((res // ao.shape[0], res // ao.shape[0])))
    ilm = np.zeros((res, res, 4), np.float32)
    ilm[..., 0] = SPEC[slot][0]
    ilm[..., 1] = np.clip(0.5 - 0.35 * (1.0 - ao), 0.15, 0.5)
    ilm[..., 2] = SPEC[slot][1]
    ilm[..., 3] = 1.0
    save(ilm, f"T_{NAME}_{slot}_ILM")
    rep["slots"][slot] = {"res": res, "bake_miss_pct": round(100 * float(miss.sum()) / max(float(isl.sum()), 1), 2),
                          "filled_with": [round(float(x), 3) for x in fill]}
rep["skin_fill_rgb"] = [round(float(x), 3) for x in skin_ref]

# ---------- face shadow threshold map (UV1) ----------
me = body.data
V = np.array([tuple(v.co) for v in me.vertices])
Nv = np.zeros_like(V)
for p in me.polygons:
    for i in p.vertices:
        Nv[i] += np.array(tuple(p.normal)) * p.area
Nv /= np.maximum(np.linalg.norm(Nv, axis=1, keepdims=True), 1e-9)
face_polys = [p for p in me.polygons if me.materials[p.material_index].name == f"MI_{NAME}_Face"]
fv = sorted({i for p in face_polys for i in p.vertices})
c = V[fv].mean(axis=0)
c[2] = np.percentile(V[fv, 2], 60)
sph = V - c
sph /= np.maximum(np.linalg.norm(sph, axis=1, keepdims=True), 1e-9)
n2 = Nv * 0.35 + sph * 0.65                                   # spherised normals: clean anime shadow shapes
n2 /= np.maximum(np.linalg.norm(n2, axis=1, keepdims=True), 1e-9)
alphas = np.linspace(0, math.pi, 181)
L = np.stack([np.sin(alphas), -np.cos(alphas), np.zeros_like(alphas)], axis=1)     # front (-y) -> left side (+x)
lit = (n2 @ L.T) > 0.0
sdf_v = np.where(lit.any(axis=1), np.array([alphas[np.nonzero(r)[0].max()] if r.any() else 0 for r in lit]) / math.pi, 0)
FR = 1024
sdf = np.full((FR, FR), 0.5, np.float32)
zbuf = np.full((FR, FR), np.inf, np.float32)                 # depth = y (front is -y): keep the front-most surface
uv1 = me.uv_layers[1].data
for p in face_polys:
    pts = [np.array(uv1[li].uv) * FR for li in p.loop_indices]
    vals = [sdf_v[me.loops[li].vertex_index] for li in p.loop_indices]
    deps = [V[me.loops[li].vertex_index][1] for li in p.loop_indices]
    for k in range(1, len(pts) - 1):
        a, b, cc = pts[0], pts[k], pts[k + 1]
        va, vb, vc = vals[0], vals[k], vals[k + 1]
        da, db, dc = deps[0], deps[k], deps[k + 1]
        x0, x1 = int(max(min(a[0], b[0], cc[0]), 0)), int(min(max(a[0], b[0], cc[0]) + 1, FR))
        y0, y1 = int(max(min(a[1], b[1], cc[1]), 0)), int(min(max(a[1], b[1], cc[1]) + 1, FR))
        if x1 <= x0 or y1 <= y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        d = (b[1] - cc[1]) * (a[0] - cc[0]) + (cc[0] - b[0]) * (a[1] - cc[1])
        if abs(d) < 1e-12:
            continue
        l1 = ((b[1] - cc[1]) * (xs - cc[0]) + (cc[0] - b[0]) * (ys - cc[1])) / d
        l2 = ((cc[1] - a[1]) * (xs - cc[0]) + (a[0] - cc[0]) * (ys - cc[1])) / d
        l3 = 1 - l1 - l2
        ins = (l1 >= -1e-3) & (l2 >= -1e-3) & (l3 >= -1e-3)
        # front-most surface wins where the front projection overlaps (ears / under-chin)
        dep = l1 * da + l2 * db + l3 * dc
        win = ins & (dep < zbuf[y0:y1, x0:x1])
        sdf[y0:y1, x0:x1] = np.where(win, l1 * va + l2 * vb + l3 * vc, sdf[y0:y1, x0:x1])
        zbuf[y0:y1, x0:x1] = np.where(win, dep, zbuf[y0:y1, x0:x1])
sh = np.zeros((FR, FR, 4), np.float32)
sh[..., 0] = sh[..., 1] = sh[..., 2] = sdf
sh[..., 3] = 1
save(sh, f"T_{NAME}_Face_Shadow")
rep["face_shadow"] = {"res": FR, "sdf_range": [round(float(sdf_v[fv].min()), 3), round(float(sdf_v[fv].max()), 3)]}
json.dump(rep, open(os.path.join(OUT, f"{NAME}_bake.json"), "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{NAME}_baked.blend"))
print("[XOX] bake:", json.dumps(rep))
