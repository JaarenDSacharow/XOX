"""Hair colour measurement and texture correction (likeness-reference tuning).

  python Tools/hair_color.py measure <image> [top_frac]          -> JSON quartiles of hair-coloured pixels
  python Tools/hair_color.py correct <texture.png> <gain_r> <gain_g> <gain_b> [lift] [saturation]
        multiplies hair-coloured texels by the gains (keeps a <texture>_orig.png backup on first run)

Hair-coloured = brown hues (5-40 deg), saturation > 0.30, value 0.04-0.60. That excludes skin (bright, low
saturation), the black choker/clothes (low saturation) and pink fabric (hue > 300 deg). Brows/irises are
brown too and shift with the hair, which matches the sheet.
"""
import colorsys
import json
import os
import shutil
import sys

import numpy as np
from PIL import Image, ImageFilter

EYE_DILATE = 221  # px (4K atlas): eye zone grown from the eye-white seeds
INK = 0.45        # lash/liner darkening factor inside the eye zone
INK_BELOW = 0.28  # only texels darker than this (lashes, liner, pupil) are inked


def hair_mask(rgb):
    a = rgb.astype(np.float32) / 255.0
    mx, mn = a.max(2), a.min(2)
    v = mx
    s = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    d = np.maximum(mx - mn, 1e-6)
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return (h >= 5) & (h <= 40) & (s > 0.30) & (v > 0.04) & (v < 0.60)


def measure(path, top_frac=1.0):
    im = np.asarray(Image.open(path).convert("RGB"))
    im = im[: int(im.shape[0] * top_frac)]
    m = hair_mask(im)
    px = im[m].astype(np.float32)
    lum = px @ np.array([0.2126, 0.7152, 0.0722])
    q = np.quantile(lum, [0.25, 0.5, 0.75])
    out = {"pixels": int(m.sum())}
    for name, (lo, hi) in {"shadow": (0, q[0]), "mid": (q[0], q[2]), "lit": (q[2], 1e9)}.items():
        sel = px[(lum >= lo) & (lum < hi)]
        c = np.median(sel, 0)
        out[name] = {"rgb": [int(x) for x in c], "hex": "#%02X%02X%02X" % tuple(int(x) for x in c)}
    return out


def eye_zone(rgb01, dilate_px=221):
    """Eye zone of a head atlas: white texels next to near-black ones (eye whites vs lashes), grown by dilate_px."""
    mx, mn = rgb01.max(2), rgb01.min(2)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    white = (mx > 0.80) & (sat < 0.12)
    near_dark = np.asarray(Image.fromarray(((mx < 0.18) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))) > 0
    seed = Image.fromarray(((white & near_dark) * 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(20))
    core = np.asarray(seed).astype(np.float32) > 40
    f = 8
    small = Image.fromarray((core * 255).astype(np.uint8)).resize((core.shape[1] // f, core.shape[0] // f), Image.BOX)
    small = small.point(lambda v: 255 if v > 0 else 0).filter(ImageFilter.MaxFilter((dilate_px // f) | 1))
    return np.asarray(small.resize((core.shape[1], core.shape[0]), Image.NEAREST)) > 0


if __name__ == "__main__":
    if sys.argv[1] == "eyemask":   # python Tools/hair_color.py eyemask <texture.png> <out_mask.png>
        z = eye_zone(np.asarray(Image.open(sys.argv[2]).convert("RGB")).astype(np.float32) / 255.0)
        Image.fromarray((z * 255).astype(np.uint8)).save(sys.argv[3])
        print(json.dumps({"mask": sys.argv[3], "zone_px": int(z.sum())}))
        sys.exit(0)
    if sys.argv[1] == "measure":
        print(json.dumps(measure(sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 1.0)))
    else:
        path, gains = sys.argv[2], np.array([float(x) for x in sys.argv[3:6]], np.float32)
        lift = float(sys.argv[6]) if len(sys.argv) > 6 else 0.0
        sat_k = float(sys.argv[7]) if len(sys.argv) > 7 else 1.0   # <1 desaturates hair towards its luminance
        orig = os.path.splitext(path)[0] + "_orig.png"
        if not os.path.exists(orig):
            shutil.copy(path, orig)
        im = Image.open(orig)
        mode = im.mode
        a = np.asarray(im.convert("RGBA")).copy()
        m = hair_mask(a[..., :3])
        rgb = a[..., :3].astype(np.float32)
        # protect the eyes: seeds = white texels right next to near-black ones (eye whites against lashes/iris rim;
        # pale skin highlights never touch black), grown into an eye zone. Excluded from the hair recolour; lash and
        # liner texels inside it are inked (darkened) for anime line definition.
        a01 = a[..., :3].astype(np.float32) / 255.0
        mx, mn = a01.max(2), a01.min(2)
        sat = (mx - mn) / np.maximum(mx, 1e-6)
        white = (mx > 0.80) & (sat < 0.12)
        near_dark = np.asarray(Image.fromarray(((mx < 0.18) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))) > 0
        seed = Image.fromarray(((white & near_dark) * 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(20))
        core = np.asarray(seed).astype(np.float32) > 40
        f = 8                                           # grow on an 8x-downsampled grid (a 221 px max filter at 4K is slow)
        small = Image.fromarray((core * 255).astype(np.uint8)).resize((core.shape[1] // f, core.shape[0] // f), Image.BOX)
        small = small.point(lambda v: 255 if v > 0 else 0).filter(ImageFilter.MaxFilter((EYE_DILATE // f) | 1))
        zone = np.asarray(small.resize((core.shape[1], core.shape[0]), Image.NEAREST)) > 0
        # feathered weight: 1 away from the eyes, fading to 0 across the zone edge (no hard seam in the recolour)
        soft = small.filter(ImageFilter.GaussianBlur(6)).resize((core.shape[1], core.shape[0]), Image.BILINEAR)
        keep = 1.0 - np.asarray(soft).astype(np.float32) / 255.0
        m &= (mx > 0.20)                               # never brighten near-black texels
        ink = (mx < INK_BELOW) & (keep < 0.999)        # dark texels in/near the eye zone, feathered
        rgb[ink] *= (1.0 - (1.0 - INK) * (1.0 - keep[ink]))[:, None]
        h = rgb[m]
        lum = (h @ np.array([0.2126, 0.7152, 0.0722], np.float32))[:, None]
        h = lum + (h - lum) * sat_k
        corr = np.clip(h * gains + lift, 0, 255)
        w = keep[m][:, None]
        rgb[m] = rgb[m] + (corr - rgb[m]) * w
        a[..., :3] = rgb.astype(np.uint8)
        Image.fromarray(a, "RGBA").convert(mode if mode in ("RGB", "RGBA") else "RGBA").save(path)
        print(json.dumps({"texture": path, "hair_texels": int(m.sum()), "eye_zone_texels": int(zone.sum()), "inked_texels": int(ink.sum()), "gains": gains.tolist(), "lift": lift, "saturation": sat_k}))
