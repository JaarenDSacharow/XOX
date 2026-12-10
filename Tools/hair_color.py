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
from PIL import Image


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


if __name__ == "__main__":
    if sys.argv[1] == "measure":
        print(json.dumps(measure(sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 1.0)))
    else:
        path, gains = sys.argv[2], np.array([float(x) for x in sys.argv[3:6]], np.float32)
        lift = float(sys.argv[6]) if len(sys.argv) > 6 else 0.0
        sat = float(sys.argv[7]) if len(sys.argv) > 7 else 1.0   # <1 desaturates hair towards its luminance
        orig = os.path.splitext(path)[0] + "_orig.png"
        if not os.path.exists(orig):
            shutil.copy(path, orig)
        im = Image.open(orig)
        mode = im.mode
        a = np.asarray(im.convert("RGBA")).copy()
        m = hair_mask(a[..., :3])
        rgb = a[..., :3].astype(np.float32)
        h = rgb[m]
        lum = (h @ np.array([0.2126, 0.7152, 0.0722], np.float32))[:, None]
        h = lum + (h - lum) * sat
        rgb[m] = np.clip(h * gains + lift, 0, 255)
        a[..., :3] = rgb.astype(np.uint8)
        Image.fromarray(a, "RGBA").convert(mode if mode in ("RGB", "RGBA") else "RGBA").save(path)
        print(json.dumps({"texture": path, "hair_texels": int(m.sum()), "gains": gains.tolist(), "lift": lift, "saturation": sat}))
