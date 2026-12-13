"""Round-trip test of the paint-over kit (Tools/paintover.py): paint test strokes, apply, check where they land.

  python Tools/check_paintover.py [--char C001_Rin --name C001_Fight] <scratch_dir>

Copies the PSDs to <scratch_dir>, adds a "test strokes" layer to four of them (face front: cheek disc + 4 px brow
line; head left: neck patch; body front: thigh patch; Body UV: a square), runs `paintover.py apply --test-dir`, then
redraws every painted view from the painted textures and compares it with what was painted:
  inside each stroke (eroded 6 px): mean colour error, as a fraction of the stroke's contrast with the picture
  outside the strokes (dilated 12 px): pixels that changed (paint leaking onto other surfaces)
Writes <scratch_dir>/out/check_paintover.json; PASS when inside error <= 0.15 and outside leak <= 0.2% of the view.
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw
from psd_tools import PSDImage

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ap = argparse.ArgumentParser()
ap.add_argument("scratch")
ap.add_argument("--char", default="C001_Rin")
ap.add_argument("--name", default="C001_Fight")
a = ap.parse_args()
PO = os.path.join(ROOT, "ArtSource", "Characters", a.char, "04_PaintOver")
KIT = os.path.join(ROOT, "ArtSource", "Characters", a.char, "02_GameMesh", "work", "paintover")
os.makedirs(a.scratch, exist_ok=True)
for f in glob.glob(os.path.join(PO, "*.psd")) + [os.path.join(PO, "paintover_kit.json")]:
    shutil.copy2(f, a.scratch)
kit = np.load(os.path.join(KIT, f"{a.name}_kit.npz"))
SLOTS = ("Body", "Face", "Gear", "Hair", "Eyes")


def pick(vn, slot, region, min_facing=0.7):
    """Centre of the largest run of straight-on pixels of <slot> inside region (x0, y0, x1, y1 as fractions)."""
    s, f = kit[f"{vn}_slot"], kit[f"{vn}_facing"]
    res = s.shape[0]
    x0, y0, x1, y1 = (int(v * res) for v in region)
    m = np.zeros_like(s, bool)
    m[y0:y1, x0:x1] = (s[y0:y1, x0:x1] == SLOTS.index(slot)) & (f[y0:y1, x0:x1] > min_facing * 255)
    ys, xs = np.nonzero(m)
    i = np.argmin((ys - ys.mean()) ** 2 + (xs - xs.mean()) ** 2)
    return int(xs[i]), int(ys[i]), res


strokes = {}


def add(fn, res, draw):
    path = os.path.join(a.scratch, f"{a.name}_{fn}.psd")
    psd = PSDImage.open(path)
    im = Image.new("RGBA", (res, res), (0, 0, 0, 0))
    draw(ImageDraw.Draw(im))
    psd.create_pixel_layer_from_array(np.asarray(im), name="test strokes")
    psd.save(path)
    strokes[fn] = np.asarray(im)


x, y, r = pick("Face_front", "Face", (0.55, 0.45, 0.80, 0.70))
add("Face_front", r, lambda d: (d.ellipse((x - 40, y - 40, x + 40, y + 40), fill=(230, 20, 40, 255)),
                                d.line((x - 260, y - 120, x - 60, y - 150), fill=(0, 0, 0, 255), width=4)))
x2, y2, r2 = pick("Head_left", "Body", (0.3, 0.6, 0.7, 0.9), 0.6)
add("Head_left", r2, lambda d: d.rectangle((x2 - 25, y2 - 25, x2 + 25, y2 + 25), fill=(20, 200, 60, 255)))
x3, y3, r3 = pick("Body_front", "Body", (0.40, 0.60, 0.50, 0.75))
add("Body_front", r3, lambda d: d.rectangle((x3 - 30, y3 - 30, x3 + 30, y3 + 30), fill=(30, 60, 230, 255)))
cov = kit["Body_cov"]
ys, xs = np.nonzero(cov[1000:3000, 1000:3000])
x4, y4 = int(xs[len(xs) // 2]) + 1000, int(ys[len(ys) // 2]) + 1000
add("Body_UV", cov.shape[0], lambda d: d.rectangle((x4 - 20, y4 - 20, x4 + 20, y4 + 20), fill=(250, 230, 0, 255)))

subprocess.check_call([sys.executable, os.path.join(ROOT, "Tools", "paintover.py"), "apply", "--char", a.char,
                       "--name", a.name, "--test-dir", a.scratch])
out = os.path.join(a.scratch, "out")


def erode(m, n):
    for _ in range(n):
        m = m & np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1)
    return m


def dilate(m, n):
    for _ in range(n):
        m = m | np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1)
    return m


TEXD = os.path.join(ROOT, "ArtSource", "Characters", a.char, "02_GameMesh", "work", "textures")
RAW = {s: np.asarray(Image.open(os.path.join(TEXD, f"T_{a.name}_{s}_BC.png")).convert("RGB")) for s in SLOTS}


def redraw(vn):
    """The view drawn from the raw bakes, sampled exactly as paintover.py's after-preview."""
    uv = kit[f"{vn}_uv"].astype(np.float32) / 65535
    slot = kit[f"{vn}_slot"]
    img = np.full(slot.shape + (3,), 107, np.uint8)
    for i, s in enumerate(SLOTS):
        m = slot == i
        t = RAW[s]
        n = t.shape[0]
        img[m] = t[np.clip(((1 - uv[m, 1]) * n).astype(int), 0, n - 1), np.clip((uv[m, 0] * n).astype(int), 0, n - 1)]
    return img.astype(np.float32)


rep = {"views": {}}
ok = True
for vn in ("Face_front", "Head_left", "Body_front"):
    sheet = np.asarray(Image.open(os.path.join(out, f"{a.name}_after_{vn}.png")).convert("RGB")).astype(np.float32)
    res = sheet.shape[0]
    want, got = sheet[:, :res], sheet[:, res:]
    before = redraw(vn)
    st = strokes[vn][..., 3] > 0
    inside = erode(st, 6) & (kit[f"{vn}_slot"] != 255)
    err = np.abs(got[inside] - want[inside]).mean(axis=1)
    contrast = np.abs(want[inside] - before[inside]).mean(axis=1)
    rel = float(err.mean() / max(contrast.mean(), 1))
    outside = ~dilate(st, 12)
    leak = (np.abs(got - before).max(axis=-1) > 24) & outside
    leak_frac = float(leak.mean())
    v_ok = rel <= 0.15 and leak_frac <= 0.002
    ok &= v_ok
    rep["views"][vn] = {"inside_px": int(inside.sum()), "inside_rel_error": round(rel, 3),
                        "outside_changed_frac": round(leak_frac, 5), "pass": v_ok}
# UV file: exact
bc = np.asarray(Image.open(os.path.join(out, "textures_painted", f"T_{a.name}_Body_BC.png")).convert("RGB"))
sq = bc[y4 - 15:y4 + 15, x4 - 15:x4 + 15].reshape(-1, 3)
uv_ok = bool((np.abs(sq.astype(int) - [250, 230, 0]) <= 2).all(axis=1)[kit["Body_cov"][y4 - 15:y4 + 15, x4 - 15:x4 + 15].ravel()].all())
rep["uv_file"] = {"square_exact": uv_ok}
ok &= uv_ok
rep["applied"] = json.load(open(os.path.join(out, f"{a.name}_applied.json")))
rep["pass"] = bool(ok)
json.dump(rep, open(os.path.join(out, "check_paintover.json"), "w"), indent=1)
print(json.dumps({k: v for k, v in rep.items() if k != "applied"}, indent=1))
print("warnings:", rep["applied"]["warnings"])
