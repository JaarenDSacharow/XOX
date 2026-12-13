"""The artist's paint-over kit: layered PSDs to paint texture fixes on, and the step that puts the paint on the textures.

  python Tools/paintover.py kit   [--char C001_Rin --name C001_Fight]   build / refresh the PSDs (keeps the paint)
  python Tools/paintover.py apply [--char C001_Rin --name C001_Fight]   paint -> <work>/textures_painted/*_BC.png

Needs: pip install psd-tools numpy pillow; the geometry data from Blender first:
  blender -b --python Tools/blender/make_paintover_kit.py -- <work>/<name>_face.blend <work> <name>

The PSDs live in ArtSource/Characters/<char>/04_PaintOver/ (tracked, LFS, lockable; README.md there is for the artist):
  <name>_<View>.psd  a flat-coloured picture of the character (Face_front leaves the hair out). Everything the artist
                     paints on layers NOT named "GUIDE..." is carried onto the texels of the surface seen at that pixel
                     (front-most surface, facing the camera; side-on surfaces fade out: paint those in another view).
  <name>_<Slot>_UV.psd  the texture itself (Body, Face): painted pixels land 1:1 (exact touch-ups, seams).
apply: per slot, raw bake (<work>/textures/T_<name>_<Slot>_BC.png) -> UV-file paint -> view paint (views blended
by how squarely each sees the texel) -> paint grown 8 px into the UV gutter (no seams under mipmaps) ->
<work>/textures_painted/T_<name>_<Slot>_BC.png, only for slots that received paint. Writes
<work>/paintover/<name>_applied.json (hashes of the bakes and PSDs used: setup_c001.py refuses stale painted textures)
and <work>/paintover/<name>_after_<View>.png (each painted view redrawn from the new textures, side by side with the
artist's PSD) for review.
kit: builds missing PSDs; an existing PSD keeps all its non-GUIDE layers merged into one PAINT layer, with fresh GUIDE
layers (the old file is copied to <work>/paintover/backup/ first). Run it after a re-bake or mesh change.
"""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import sys

import numpy as np
from PIL import Image
from psd_tools import PSDImage
from psd_tools.constants import ProtectedFlags, Tag
from psd_tools.psd.tagged_blocks import ProtectedSetting

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SLOTS = ("Body", "Face", "Gear", "Hair", "Eyes")
UV_FILES = ("Body", "Face")
DEPTH_TOL_CM = 0.3
GUTTER_PX = 8


def paths(a):
    char = os.path.join(ROOT, "ArtSource", "Characters", a.char)
    work = os.path.join(char, "02_GameMesh", "work")
    P = {"po": os.path.join(char, "04_PaintOver"), "work": work, "tex": os.path.join(work, "textures"),
         "painted": os.path.join(work, "textures_painted"), "kit": os.path.join(work, "paintover")}
    if a.test_dir:       # trial runs: PSDs from <test_dir>, painted textures and previews into <test_dir>/out
        P.update(po=a.test_dir, painted=os.path.join(a.test_dir, "out", "textures_painted"),
                 out=os.path.join(a.test_dir, "out"))
    os.makedirs(P.get("out", P["kit"]), exist_ok=True)
    return P


def sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load_kit(P, name):
    npz = os.path.join(P["kit"], f"{name}_kit.npz")
    if not os.path.exists(npz):
        sys.exit(f"missing {npz}: run Tools/blender/make_paintover_kit.py first (see this file's docstring)")
    return np.load(npz), json.load(open(os.path.join(P["kit"], f"{name}_kit.json")))


def is_guide(layer):
    return layer.name.strip().upper().startswith("GUIDE")


def is_picture(layer):
    return layer.name.startswith(("GUIDE - picture", "GUIDE - texture"))


def paint_rgba(psd):
    """The paint as the artist sees it: every visible non-GUIDE layer composited over the GUIDE picture (so Multiply,
    Overlay, masks and opacity behave as in the paint program), returned as straight RGBA float 0..1 'normal' paint:
    colour C and coverage a such that picture * (1 - a) + C * a reproduces what the artist saw."""
    def paint_layer(l):
        if not l.is_visible() or is_guide(l):
            return False
        par = l.parent
        while par is not None and par is not psd:
            if is_guide(par):
                return False
            par = par.parent
        return True
    if not any(paint_layer(l) for l in psd.descendants()):
        return None
    cov = np.asarray(psd.composite(layer_filter=paint_layer, color=0.0, alpha=0.0).convert("RGBA"), np.float32) / 255
    a = cov[..., 3:]
    if a.max() <= 0:
        return None
    pic = [l for l in psd if is_picture(l)]
    if not pic:
        return cov
    # the picture layer is locked and hidden from the filter otherwise; composite it under the paint
    seen = np.asarray(psd.composite(layer_filter=lambda l: is_picture(l) or paint_layer(l), color=0.0,
                                    alpha=0.0).convert("RGB"), np.float32) / 255
    base = np.asarray(pic[0].topil().convert("RGB"), np.float32) / 255
    col = np.where(a > 1e-3, (seen - base * (1 - a)) / np.maximum(a, 1e-3), 0)
    return np.concatenate([np.clip(col, 0, 1), a], axis=-1)


def guide_hash(psd):
    """Hash of the GUIDE picture layer's pixels: tells us when someone painted on the guide by mistake."""
    for l in psd:
        if l.name.startswith("GUIDE - picture") or l.name.startswith("GUIDE - texture"):
            return hashlib.sha1(np.asarray(l.topil().convert("RGB")).tobytes()).hexdigest()
    return None


# ---------- drawing helpers for the guide layers ----------
def rgba_layer(psd, arr, name, visible=True, lock=False):
    """Append a layer with real transparency. (PixelLayer.frompil in psd-tools 1.28 writes an opaque layer plus a
    user mask made from the alpha: Photoshop paint on such a layer stays hidden behind the mask.)"""
    if arr.shape[-1] == 3:
        arr = np.concatenate([arr, np.full(arr.shape[:2] + (1,), 255, np.uint8)], axis=-1)
    layer = psd.create_pixel_layer_from_array(np.ascontiguousarray(arr), name=name)
    layer.visible = visible
    if lock:   # (PixelLayer.lock() does not persist in psd-tools 1.28: set the block itself)
        layer.tagged_blocks.set_data(Tag.PROTECTED_SETTING, ProtectedSetting(int(ProtectedFlags.COMPLETE)))
    return layer


def lines_mask(edges, res, step=0.5):
    """(E, 2, 2) segments in 0..1 (rows top-down) -> bool mask of 1-px lines."""
    m = np.zeros((res, res), bool)
    p = edges * res
    ln = np.linalg.norm(p[:, 1] - p[:, 0], axis=1)
    n = np.maximum(np.ceil(ln / step).astype(int), 1) + 1
    idx = np.repeat(np.arange(len(p)), n)
    t = np.concatenate([np.linspace(0, 1, k) for k in n])
    q = p[idx, 0] + (p[idx, 1] - p[idx, 0]) * t[:, None]
    x = np.clip(q[:, 0].astype(int), 0, res - 1)
    y = np.clip(q[:, 1].astype(int), 0, res - 1)
    m[y, x] = True
    return m


def outline(mask):
    e = np.zeros(mask.shape, bool)
    e[1:] |= mask[1:] != mask[:-1]
    e[:, 1:] |= mask[:, 1:] != mask[:, :-1]
    return e


def thicken(m, r=1):
    out = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out |= np.roll(m, (dy, dx), (0, 1))
    return out


def view_guides(kit, vn):
    rgb, dep, fac, slot = kit[f"{vn}_rgb"], kit[f"{vn}_depth"].astype(np.float32), kit[f"{vn}_facing"], kit[f"{vn}_slot"]
    res = rgb.shape[0]
    cov = slot != 255
    # lines: silhouette, slot borders and depth steps (the outline an artist would draw)
    d = np.where(cov, dep, 1e4)
    step = np.zeros((res, res), bool)
    step[1:] |= np.abs(d[1:] - d[:-1]) > 1.0
    step[:, 1:] |= np.abs(d[:, 1:] - d[:, :-1]) > 1.0
    edge = outline(slot) | step
    lines = np.zeros((res, res, 4), np.uint8)
    lines[edge] = (25, 25, 35, 200)
    # side-on: paint there barely reaches the texture (stripes)
    yy, xx = np.mgrid[0:res, 0:res]
    side = cov & (fac < 0.30 * 255) & (((xx + yy) // max(res // 256, 4)) % 2 == 0)
    stripes = np.zeros((res, res, 4), np.uint8)
    stripes[side] = (90, 90, 110, 110)
    out = [("GUIDE - outlines", lines, True), ("GUIDE - striped = too side-on, paint it in another view", stripes, True)]
    if f"{vn}_hair" in kit.files:
        hl = np.zeros((res, res, 4), np.uint8)
        hl[thicken(outline(kit[f"{vn}_hair"]), 1)] = (40, 90, 255, 230)
        out.append(("GUIDE - blue line = edge of the hair in game (skin inside is hidden)", hl, True))
    return rgb, out


def uv_guides(kit, P, name, s):
    bc = np.asarray(Image.open(os.path.join(P["tex"], f"T_{name}_{s}_BC.png")).convert("RGB"))
    res = bc.shape[0]
    cov = kit[f"{s}_cov"]
    unused = np.zeros((res, res, 4), np.uint8)
    unused[~cov] = (40, 40, 48, 170)
    e, b = kit[f"{s}_edges"], kit[f"{s}_bnd"]
    seams = np.zeros((res, res, 4), np.uint8)
    seams[thicken(lines_mask(e[b], res), 1)] = (0, 220, 255, 255)
    wire = np.zeros((res, res, 4), np.uint8)
    wire[lines_mask(e[~b], res)] = (255, 255, 255, 90)
    return bc, [("GUIDE - dark = not used by the model", unused, True), ("GUIDE - UV wire", wire, False),
                ("GUIDE - cyan = seam (paint a little past it)", seams, True)]


def build_psd(path, base_rgb, base_name, guides, paint, kp):
    res = base_rgb.shape[0]
    psd = PSDImage.new("RGB", (res, res))
    rgba_layer(psd, base_rgb, base_name, lock=True)
    p = paint if paint is not None else np.zeros((res, res, 4), np.uint8)
    rgba_layer(psd, p, "PAINT")
    for n, arr, vis in guides:
        rgba_layer(psd, arr, n, visible=vis, lock=True)
    psd.save(path)
    compress_merged(path)
    kp["guides"][os.path.basename(path)] = guide_hash(PSDImage.open(path))


def compress_merged(path):
    """psd-tools stores the flattened preview image raw (3/4 of the file): store it RLE like the layers."""
    from psd_tools.constants import Compression
    rec = PSDImage.open(path)._record
    data = rec.image_data.get_data(rec.header, split=True)
    rec.image_data.compression = Compression.RLE
    rec.image_data.set_data(data, rec.header)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        rec.write(f)
    os.replace(tmp, path)


def cmd_kit(a):
    P = paths(a)
    kit, info = load_kit(P, a.name)
    os.makedirs(P["po"], exist_ok=True)
    side = os.path.join(P["po"], "paintover_kit.json")
    kp = {"built": datetime.datetime.now().isoformat(timespec="seconds"), "name": a.name, "views": info["views"],
          "uv_hash": {s: info["slots"][s]["uv_hash"] for s in SLOTS}, "guides": {}}
    files = [(f"{a.name}_{vn}.psd", "view", vn) for vn in info["views"]] + \
            [(f"{a.name}_{s}_UV.psd", "uv", s) for s in UV_FILES]
    for fn, kind, key in files:
        path = os.path.join(P["po"], fn)
        paint = None
        if os.path.exists(path):
            old = PSDImage.open(path)
            pr = paint_rgba(old)
            if pr is not None:
                paint = (pr * 255 + 0.5).astype(np.uint8)
            bdir = os.path.join(P["kit"], "backup", datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
            os.makedirs(bdir, exist_ok=True)
            shutil.copy2(path, bdir)
        if kind == "view":
            base, g = view_guides(kit, key)
            build_psd(path, base, "GUIDE - picture of Rin (locked, do not paint here)", g, paint, kp)
        else:
            base, g = uv_guides(kit, P, a.name, key)
            build_psd(path, base, "GUIDE - texture as baked (locked, do not paint here)", g, paint, kp)
        print(f"{fn}: {os.path.getsize(path) / 1e6:.1f} MB" + (" (paint kept)" if paint is not None else ""))
    json.dump(kp, open(side, "w"), indent=1)


# ---------- apply ----------
def box_blur(img, k):
    """Premultiplied RGBA box filter of width k (k odd): pre-filters paint before a coarse texture samples it."""
    if k <= 1:
        return img
    r = k // 2
    out = img
    for ax in (0, 1):
        c = np.cumsum(np.pad(out, [(r + 1, r) if i == ax else (0, 0) for i in range(3)], mode="edge"), axis=ax)
        hi = np.take(c, np.arange(k, k + out.shape[ax]), axis=ax)
        lo = np.take(c, np.arange(0, out.shape[ax]), axis=ax)
        out = (hi - lo) / k
    return out


LEVELS = (1, 3, 5, 9, 17, 33)


def texel_cm(cov, pos):
    """Size of each covered texel on the surface (cm): geometric mean of the steps to its right and lower neighbours."""
    g = np.full(cov.shape + (3,), np.nan, np.float32)
    g[cov] = pos
    dx = np.full(cov.shape, np.nan, np.float32)
    dy = np.full(cov.shape, np.nan, np.float32)
    dx[:, :-1] = np.linalg.norm(g[:, 1:] - g[:, :-1], axis=-1)
    dy[:-1] = np.linalg.norm(g[1:] - g[:-1], axis=-1)
    dx = np.where(np.isnan(dx), dy, dx)
    dy = np.where(np.isnan(dy), dx, dy)
    t = np.sqrt(dx * dy)[cov]
    med = np.nanmedian(t[t < 1.0])
    return np.where(np.isfinite(t) & (t < 1.0), t, med).astype(np.float32)   # seams / islands: the slot's median


def bilinear(img, x, y):
    h, w = img.shape[:2]
    x = np.clip(x - 0.5, 0, w - 1.001)
    y = np.clip(y - 0.5, 0, h - 1.001)
    x0, y0 = x.astype(int), y.astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    return (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy) +
            img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy)


def grow_into_gutter(pm, cov, n):
    """Premultiplied RGBA paint: extend it n texels into texels no triangle uses (bilinear/mip padding)."""
    have = cov & (pm[..., 3] > 0)
    filled = cov.copy()
    for _ in range(n):
        acc = np.zeros_like(pm)
        cnt = np.zeros(cov.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            sc = np.roll(filled, (dy, dx), (0, 1))
            acc += np.roll(pm, (dy, dx), (0, 1)) * sc[..., None]
            cnt += sc
        new = (~filled) & (cnt > 0)
        pm[new] = acc[new] / cnt[new][:, None]
        filled |= new
    return pm, have


def smooth01(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def cmd_apply(a):
    P = paths(a)
    kit, info = load_kit(P, a.name)
    side = os.path.join(P["po"], "paintover_kit.json")
    kp = json.load(open(side)) if os.path.exists(side) else {"views": {}, "uv_hash": {}, "guides": {}}
    rep = {"applied": datetime.datetime.now().isoformat(timespec="seconds"), "psd": {}, "bake": {}, "painted": {},
           "warnings": []}
    for s in SLOTS:
        if kp.get("uv_hash", {}).get(s) not in (None, info["slots"][s]["uv_hash"]):
            rep["warnings"].append(f"{s}: UVs changed since the PSDs were built: run 'kit', then check the paint")
    # read all paint
    views, uvp = {}, {}
    for vn, vi in info["views"].items():
        fn = os.path.join(P["po"], f"{a.name}_{vn}.psd")
        if not os.path.exists(fn):
            continue
        psd = PSDImage.open(fn)
        rep["psd"][os.path.basename(fn)] = sha1(fn)
        if guide_hash(psd) != kp["guides"].get(os.path.basename(fn)):
            rep["warnings"].append(f"{os.path.basename(fn)}: the GUIDE picture layer was changed (painted on?): "
                                   "that paint is ignored")
        pr = paint_rgba(psd)
        if pr is not None:
            if kp.get("views", {}).get(vn, {}).get("centre") not in (None, vi["centre"]):
                rep["warnings"].append(f"{vn}: the character moved since this PSD was built: check the paint lines up")
            views[vn] = pr
    for s in UV_FILES:
        fn = os.path.join(P["po"], f"{a.name}_{s}_UV.psd")
        if os.path.exists(fn):
            psd = PSDImage.open(fn)
            rep["psd"][os.path.basename(fn)] = sha1(fn)
            pr = paint_rgba(psd)
            if pr is not None:
                uvp[s] = pr
    os.makedirs(P["painted"], exist_ok=True)
    for s in SLOTS:
        src = os.path.join(P["tex"], f"T_{a.name}_{s}_BC.png")
        rep["bake"][os.path.basename(src)] = sha1(src)
        dst = os.path.join(P["painted"], os.path.basename(src))
        bc = np.asarray(Image.open(src).convert("RGBA"), np.float32) / 255
        res = bc.shape[0]
        cov = kit[f"{s}_cov"]
        pm = np.zeros((res, res, 4), np.float32)              # premultiplied paint
        if s in uvp:
            p = uvp[s]
            pm[..., :3] = p[..., :3] * p[..., 3:]
            pm[..., 3] = p[..., 3]
        pos = kit[f"{s}_pos"]
        nrm = kit[f"{s}_nrm"].astype(np.float32) / 127
        tsize = texel_cm(cov, pos)
        acc_c = np.zeros((len(pos), 3), np.float32)
        acc_w = np.zeros(len(pos), np.float32)
        keep = np.ones(len(pos), np.float32)
        hits = {}
        for vn, paint in views.items():
            vi = info["views"][vn]
            if s not in vi["slots"]:
                continue
            o, r, u, c = (np.array(vi[k], np.float32) for k in ("centre", "right", "up", "toward_camera"))
            vres, half = vi["res"], vi["half_cm"]
            ys, xs = np.nonzero(paint[..., 3] > 0)
            x0, x1, y0, y1 = xs.min() - 2, xs.max() + 3, ys.min() - 2, ys.max() + 3
            rel = pos - o
            px = (rel @ r + half) / (2 * half) * vres
            py = vres - (rel @ u + half) / (2 * half) * vres
            sel = np.nonzero((px >= x0) & (px < x1) & (py >= y0) & (py < y1))[0]
            if not len(sel):
                continue
            dep = kit[f"{vn}_depth"].astype(np.float32)
            ix = np.clip(px[sel].astype(int), 0, vres - 1)
            iy = np.clip(py[sel].astype(int), 0, vres - 1)
            vis = (-(pos[sel] @ c)) <= dep[iy, ix] + DEPTH_TOL_CM
            f = nrm[sel] @ c
            if s == "Hair":
                f = np.abs(f)
            w = smooth01(0.25, 0.45, f) * vis
            # pre-filter per texel: a texel covering k canvas pixels takes the average of a k x k box (no sparkle);
            # strokes thinner than a texel are boosted (alpha / 0.4) so a 2-4 px line still makes a solid texel line
            kpx = tsize[sel] * vres / (2 * half)
            m = 40
            cx0, cy0 = max(x0 - m, 0), max(y0 - m, 0)
            crop = paint[cy0:min(y1 + m, vres), cx0:min(x1 + m, vres)].copy()
            crop[..., :3] *= crop[..., 3:]
            lvl = np.argmin(np.abs(np.array(LEVELS)[None, :] - kpx[:, None]), axis=1)
            smp = np.zeros((len(sel), 4), np.float32)
            for li, kk in enumerate(LEVELS):
                pick = lvl == li
                if not pick.any():
                    continue
                f = box_blur(crop, kk)
                if kk > 1:
                    boost = np.minimum(f[..., 3:] / 0.4, 1) / np.maximum(f[..., 3:], 1e-6)
                    f = np.where(f[..., 3:] > 0, f * boost, 0)
                smp[pick] = bilinear(f, px[sel][pick] - cx0, py[sel][pick] - cy0)
            aw = smp[:, 3] * w
            acc_c[sel] += smp[:, :3] * w[:, None]              # premultiplied colour x view weight
            acc_w[sel] += aw
            keep[sel] *= 1 - aw
            got = aw > 0.01
            hits[vn] = {"texels": int(got.sum()),
                        "canvas_px_per_texel_p50_p90": [round(float(np.percentile(kpx[got], q)), 1) for q in (50, 90)]
                        if got.any() else None}
        if acc_w.max() > 0:
            A = 1 - keep                                         # coverage of all views together
            col = np.where(acc_w[:, None] > 0, acc_c / np.maximum(acc_w, 1e-6)[:, None], 0)   # straight colour
            vpm = np.zeros((res, res, 4), np.float32)
            vpm[cov, :3] = col * A[:, None]
            vpm[cov, 3] = A
            pm = vpm + pm * (1 - vpm[..., 3:])                  # view paint over UV-file paint
        if pm[..., 3].max() <= 0:
            if os.path.exists(dst):
                os.remove(dst)
            continue
        pm, have = grow_into_gutter(pm, cov, GUTTER_PX)
        out = bc.copy()
        out[..., :3] = pm[..., :3] + bc[..., :3] * (1 - pm[..., 3:])
        Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(dst)
        rep["painted"][os.path.basename(dst)] = {"texels": int((cov & (pm[..., 3] > 0.01)).sum()),
                                                 "from_views": hits, "from_uv_file": s in uvp}
        print(f"{os.path.basename(dst)}: {rep['painted'][os.path.basename(dst)]}")
    # after-previews: each painted view redrawn from the painted textures, next to the PSD's own composite
    tex = {}
    for s in SLOTS:
        f = os.path.join(P["painted"], f"T_{a.name}_{s}_BC.png")
        f = f if os.path.exists(f) else os.path.join(P["tex"], f"T_{a.name}_{s}_BC.png")
        tex[s] = np.asarray(Image.open(f).convert("RGB"))
    for vn, paint in views.items():
        uv = kit[f"{vn}_uv"].astype(np.float32) / 65535
        slot = kit[f"{vn}_slot"]
        img = np.full(slot.shape + (3,), 107, np.uint8)
        for i, s in enumerate(SLOTS):
            m = slot == i
            t = tex[s]
            n = t.shape[0]
            img[m] = t[np.clip(((1 - uv[m, 1]) * n).astype(int), 0, n - 1), np.clip((uv[m, 0] * n).astype(int), 0, n - 1)]
        want = kit[f"{vn}_rgb"].astype(np.float32) * (1 - paint[..., 3:]) + paint[..., :3] * 255 * paint[..., 3:]
        sheet = np.concatenate([want.astype(np.uint8), img], axis=1)
        Image.fromarray(sheet).save(os.path.join(P.get("out", P["kit"]), f"{a.name}_after_{vn}.png"))
    for f in os.listdir(P["painted"]):                        # no stale painted textures for slots without paint
        if f.endswith(".png") and f not in rep["painted"]:
            os.remove(os.path.join(P["painted"], f))
    json.dump(rep, open(os.path.join(P.get("out", P["kit"]), f"{a.name}_applied.json"), "w"), indent=1)
    for w in rep["warnings"]:
        print("WARNING:", w)
    print(f"painted textures: {len(rep['painted'])} -> {P['painted']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("kit", "apply"))
    ap.add_argument("--char", default="C001_Rin")
    ap.add_argument("--name", default="C001_Fight")
    ap.add_argument("--test-dir", help="trial run: read PSDs from here, write everything under <dir>/out")
    a = ap.parse_args()
    {"kit": cmd_kit, "apply": cmd_apply}[a.cmd](a)
