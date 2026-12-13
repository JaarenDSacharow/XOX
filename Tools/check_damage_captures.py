"""Task 7.4: measure the fight-damage close-ups (bruising proportional to the damage amount).

Run after render_closeup.py with the damage shots and encode_captures.py:
  python Tools/check_damage_captures.py
Counts bruise-coloured (purple) pixels in the face crop of closeup_dmg_bruise{03,06,10}.png against
closeup_neutral.png, and writes Tools/ue/out/damage_captures.json plus closeup_damage_sheet.png (local review sheet).
Pass: bruising is visible at 0.6, grows monotonically, and its area at 0.3 / 0.6 relative to 1.0 is within 0.12 of
0.3 / 0.6 (shapes grow from their cores, area proportional to the amount).
"""
import json
import os

import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CAP = os.path.join(ROOT, "Tools", "ue", "out", "captures")
CROP = (680, 250, 1240, 700)          # the face in CAM_C001_CloseUp at 1920x1080
SHEET = ["neutral", "dmg_bruise03", "dmg_bruise06", "dmg_bruise10", "dmg_all06", "dmg_all10", "emo_happy_blush",
         "emo_pain_sweat", "side_all10", "back_neutral", "back_all10"]


def purple(name):
    a = np.asarray(Image.open(os.path.join(CAP, f"closeup_{name}.png")).convert("HSV").crop(CROP)).astype(int)
    h, s, v = a[..., 0], a[..., 1], a[..., 2]
    return int(((h > 190) & (h < 240) & (s > 60) & (v > 40)).sum())


base = purple("neutral")
amt = {0.3: "dmg_bruise03", 0.6: "dmg_bruise06", 1.0: "dmg_bruise10"}
px = {a: purple(n) - base for a, n in amt.items()}
rel = {a: px[a] / max(px[1.0], 1) for a in amt}
rep = {"bruise_px_above_neutral": {str(a): px[a] for a in amt}, "relative_to_full": {str(a): round(rel[a], 3) for a in amt}}
rep["pass"] = bool(px[0.6] > 1000 and px[0.3] < px[0.6] < px[1.0] and abs(rel[0.3] - 0.3) <= 0.12
                   and abs(rel[0.6] - 0.6) <= 0.12)
names = [n for n in SHEET if os.path.exists(os.path.join(CAP, f"closeup_{n}.png"))]
w, h = CROP[2] - CROP[0], CROP[3] - CROP[1]
sheet = Image.new("RGB", (w * 4, h * ((len(names) + 3) // 4)), "white")
for i, n in enumerate(names):
    sheet.paste(Image.open(os.path.join(CAP, f"closeup_{n}.png")).convert("RGB").crop(CROP), ((i % 4) * w, (i // 4) * h))
sheet.save(os.path.join(CAP, "closeup_damage_sheet.png"))
json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", "damage_captures.json"), "w"), indent=1)
print(json.dumps(rep))
