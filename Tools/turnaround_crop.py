"""Crop the T-pose front/side/back views out of a standard XOX turnaround sheet (blockout input).

  python Tools/turnaround_crop.py <sheet.jpg|png> <out_dir> <prefix>
Writes <out_dir>/<prefix>_front.png, _side.png, _back.png (2048² RGBA; alpha = figure silhouette).
Assumes the contractor sheet layout: T-pose row on top, section label at top-left, captions under
the feet, a vertical divider before the right-hand detail column.
"""
import sys

import numpy as np
from PIL import Image, ImageDraw

sheet, out_dir, prefix = sys.argv[1], sys.argv[2], sys.argv[3]
im = Image.open(sheet).convert("RGB")
W, H = im.size
k = W / 1491.0                                  # layout measured on the 1491-px original
bgc = tuple(int(v) for v in np.median(np.asarray(im)[int(12 * k):int(20 * k), W // 2 - 50:W // 2 + 50].reshape(-1, 3), 0))
d = ImageDraw.Draw(im)
d.rectangle([0, 0, int(200 * k), int(160 * k)], fill=bgc)   # section label ("T-POSE (RIGGING)")
a = np.asarray(im.convert("L")).astype(int)
bg = float(np.mean(bgc))
y0, x_max = int(85 * k), int(1084 * k)
colsum = (np.abs(a[y0:int(560 * k), :x_max] - bg) > 30).sum(1)
rows = np.where(colsum > 3)[0] + y0
gaps = [r for r, nx in zip(rows, rows[1:]) if nx - r > 3 * k]
feet = gaps[0] if gaps else int(524 * k)        # last figure row before the captions
d.rectangle([0, feet + 5, W, H], fill=bgc)
a = np.asarray(im.convert("L")).astype(int)
fg = np.abs(a[y0:feet + 5, :x_max] - bg) > 30
cols = np.where(fg.sum(0) > 15)[0]
segs, s, p = [], cols[0], cols[0]
for c in cols[1:]:
    if c - p > 12 * k:
        segs.append((s, p))
        s = c
    p = c
segs.append((s, p))
segs = [g for g in segs if g[1] - g[0] > 30 * k]
assert len(segs) == 3, f"expected 3 figures in the T-pose row, found {len(segs)}: {segs}"
for name, (c0, c1) in zip(["front", "side", "back"], segs):
    r = np.where(fg[:, c0:c1 + 1].sum(1) > 3)[0]
    pad = int(12 * k)
    crop = im.crop((c0 - pad, r.min() + y0 - pad, c1 + pad, r.max() + y0 + pad))
    side = max(crop.size)
    cv = Image.new("RGB", (side, side), bgc)
    cv.paste(crop, ((side - crop.size[0]) // 2, (side - crop.size[1]) // 2))
    cv = cv.resize((2048, 2048), Image.LANCZOS)
    # Alpha = figure: flood-fill the background from the corners. Outlined regions that are close to
    # the background colour (white sneakers, white accents) are enclosed by line art, so they stay opaque.
    ff = cv.copy()
    for xy in [(0, 0), (2047, 0), (0, 2047), (2047, 2047)]:
        ImageDraw.floodfill(ff, xy, (255, 0, 255), thresh=45)   # absorbs the sheet's white halo
    fa = np.asarray(ff)
    alpha = ~((fa[..., 0] == 255) & (fa[..., 1] == 0) & (fa[..., 2] == 255))
    # keep only the figure's connected component (drops specks from rulers/dividers at the edges)
    lab = Image.fromarray((alpha * 255).astype(np.uint8), "L").copy()  # fromarray images are read-only: floodfill would no-op
    ys, xs = np.nonzero(alpha)
    seed_y = int(np.median(ys))
    row = np.nonzero(alpha[seed_y])[0]
    seed = (int(row[np.argmin(np.abs(row - np.median(xs)))]), seed_y)
    ImageDraw.floodfill(lab, seed, 128)
    alpha = np.asarray(lab) == 128
    rgba = np.dstack([np.asarray(cv), (alpha * 255).astype(np.uint8)])
    Image.fromarray(rgba, "RGBA").save(f"{out_dir}/{prefix}_{name}.png")
    print(f"{name}: cols {c0}-{c1}, rows {r.min() + y0}-{r.max() + y0}")
