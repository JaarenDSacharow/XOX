"""Compare blockout preview renders with the reference crops (silhouette IoU) — task 6.1 evidence.

  python Tools/blockout_silhouette_check.py <blockout_dir> <name> <crop_prefix_path> <height_cm>
e.g. python Tools/blockout_silhouette_check.py ArtSource/Characters/C001_Rin/01_Blockout C001_Fight \
        ArtSource/Characters/C001_Rin/01_Blockout/meshy_input/C001_Fight_Tpose 165
Prints IoU per view and band; writes <name>_silhouette.json and <name>_overlay_front.png
(white = both, pink = reference only, blue = blockout only).
"""
import json
import sys

import numpy as np
from PIL import Image

bdir, name, crop_prefix, H = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
rep = json.load(open(f"{bdir}/{name}_blockout_report.json"))
BANDS = {"head": (H * 0.85, H + 1), "torso": (H * 0.5, H * 0.85), "legs": (0, H * 0.5)}


def ref_mask(path):
    im = Image.open(path)
    if im.mode == "RGBA" and np.asarray(im)[..., 3].min() < 128:
        m = np.asarray(im)[..., 3] > 127
    else:
        a = np.asarray(im.convert("RGB")).astype(float)
        lum = a.mean(2) / 255
        bg = np.median(lum[:20, :20])
        sat = (a.max(2) - a.min(2)) / 255
        m = (np.abs(lum - bg) > 0.10) | (sat > 0.10)
    rows = np.where(m.sum(1) > 2)[0]
    return m, rows.min(), rows.max()


def midline(m, bot, sc):
    xs = np.where(m[int(round(bot - 0.6 * H / sc))])[0]
    iv, s, p = [], xs[0], xs[0]
    for x in xs[1:]:
        if x - p > 14:
            iv.append((s, p))
            s = x
        p = x
    iv.append((s, p))
    c = max(iv, key=lambda t: t[1] - t[0])
    return (c[0] + c[1]) / 2


out = {}
for view, ortho in (("front", max(H, rep["arm_span_cm"]) * 1.1), ("side", H * 1.15)):
    ren = np.asarray(Image.open(f"{bdir}/{name}_{view}.png").convert("L")) > 20
    Hh, W = ren.shape
    ppc = max(W, Hh) / ortho
    m, top, bot = ref_mask(f"{crop_prefix}_{view}.png")
    sc = H / (bot - top)
    mid = midline(m, bot, sc)
    yy, xx = np.mgrid[0:Hh, 0:W]
    hcm, zcm = (xx - W / 2) / ppc, (Hh / 2 - yy) / ppc + H / 2
    rx, ry = np.round(mid + hcm / sc).astype(int), np.round(bot - zcm / sc).astype(int)
    ok = (rx >= 0) & (rx < m.shape[1]) & (ry >= 0) & (ry < m.shape[0])
    ref = np.zeros_like(ren)
    ref[ok] = m[ry[ok], rx[ok]]
    res = {"iou": round(float((ref & ren).sum() / (ref | ren).sum()), 3)}
    for bn, (a, b) in BANDS.items():
        band = (zcm >= a) & (zcm < b)
        res[bn] = round(float(((ref & ren) & band).sum() / max(1, ((ref | ren) & band).sum())), 3)
    out[view] = res
    if view == "front":
        vis = np.zeros((Hh, W, 3), np.uint8)
        vis[ref & ~ren] = [230, 120, 160]
        vis[ren & ~ref] = [90, 170, 255]
        vis[ren & ref] = [235, 235, 235]
        Image.fromarray(vis).save(f"{bdir}/{name}_overlay_front.png")
json.dump(out, open(f"{bdir}/{name}_silhouette.json", "w"), indent=1)
print(json.dumps(out))
