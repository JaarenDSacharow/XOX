"""Turn Tools/ue/render_clips.py frame folders into labelled MP4s (sRGB-encodes the linear captures once).

  python Tools/encode_clips.py            -> Tools/ue/out/anim_previews/<clip>.mp4 (+ frames deleted unless --keep)
  --manifest <name>.json   another manifest in that folder (render_pie.py writes <prefix>manifest.json)
"""
import json
import os
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(__file__), "ue", "out", "anim_previews")
FPS = 30
MAN = sys.argv[sys.argv.index("--manifest") + 1] if "--manifest" in sys.argv else "manifest.json"
man = json.load(open(os.path.join(OUT, MAN)))
try:
    font = ImageFont.truetype("arial.ttf", 22)
except OSError:
    font = ImageFont.load_default()
for name, info in man.items():
    d = os.path.join(OUT, name)
    frames = sorted(f for f in os.listdir(d) if f.endswith(".png"))
    tmp = os.path.join(d, "enc")
    os.makedirs(tmp, exist_ok=True)
    for i, f in enumerate(frames):
        a = np.asarray(Image.open(os.path.join(d, f)).convert("RGB")).astype(np.float32) / 255.0
        a = np.where(a <= 0.0031308, 12.92 * a, 1.055 * np.power(a, 1 / 2.4) - 0.055)
        im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
        dr = ImageDraw.Draw(im)
        label = f"{' + '.join(info['clips'])}   {i / FPS:5.2f} / {info['seconds']:.2f} s"
        dr.rectangle([0, 0, im.width, 36], fill=(0, 0, 0))
        dr.text((12, 7), label, fill=(235, 235, 235), font=font)
        im.save(os.path.join(tmp, f"{i:04d}.png"))
    mp4 = os.path.join(OUT, f"{name}.mp4")
    try:                                                     # a player holding the old file open locks it on Windows
        if os.path.exists(mp4):
            os.replace(mp4, mp4)
            open(mp4, "ab").close()
    except PermissionError:
        mp4 = os.path.join(OUT, f"{name}_new.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(tmp, "%04d.png"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-movflags", "+faststart", mp4], check=True)
    if "--keep" not in sys.argv:
        shutil.rmtree(d)
    else:
        shutil.rmtree(tmp)
    print("wrote", mp4, len(frames), "frames")
