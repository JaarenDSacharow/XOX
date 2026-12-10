"""sRGB-encode UE SceneCapture exports (task tooling).

UE's SceneCapture -> RTF_RGBA8 -> export_render_target writes LINEAR values (dark, over-saturated if viewed as-is);
an RTF_RGBA8_SRGB target double-encodes (washed out). Capture linear, then apply the sRGB OETF exactly once here.
  python Tools/encode_captures.py <png> [<png> ...]      (in place; marks done files with a PNG text chunk)
"""
import sys

import numpy as np
from PIL import Image, PngImagePlugin

for path in sys.argv[1:]:
    im = Image.open(path)
    if im.info.get("xox_srgb") == "1":
        continue
    a = np.asarray(im.convert("RGB")).astype(np.float32) / 255.0
    enc = np.where(a <= 0.0031308, 12.92 * a, 1.055 * np.power(a, 1 / 2.4) - 0.055)
    meta = PngImagePlugin.PngInfo()
    meta.add_text("xox_srgb", "1")
    Image.fromarray((np.clip(enc, 0, 1) * 255 + 0.5).astype(np.uint8)).save(path, pnginfo=meta)
    print("encoded", path)
