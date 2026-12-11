# C001 Rin: game mesh (route: wrap the base topology onto the approved Meshy likeness)

Director decision, 2026-12-11 (design D3 pilot note). Source shape: `01_Blockout/meshy/work/C001_Fight_meshy_v3.glb` (approved likeness, local-only). Base topology: `ArtSource/Shared/BaseMesh/makehuman_base.obj` (CC0).

## Milestones
| # | Step | Status |
|---|---|---|
| M1 | Body wrap (fight gear, T-pose) | ✅ done 2026-12-11 |
| M2 | Head and face fit (anime eyes and mouth on the base face loops), eyes and teeth | ✅ done 2026-12-11 |
| M3 | Separate shells: hair (cards or shell), gloves, choker, ankle wraps | next |
| M4 | A-pose to the Fighter Skeleton bind, UVs, bake the Meshy colour, cel texture set | |
| M5 | Skin to the Fighter Skeleton, LODs, export, UE import (tasks 7.1, 8.1) | |

## M1 result (`Tools/blender/wrap_base.py`)
```
blender -b --factory-startup --python Tools/blender/wrap_base.py -- ArtSource/Shared/BaseMesh/makehuman_base.obj <C001_Fight_meshy_v3.glb> ArtSource/Characters/C001_Rin/02_GameMesh/work C001_Fight
```
- **Steps:**
  1. Scale the base to 165 cm, rig it from its joint markers, and pose it to the Meshy T-pose.
  2. Map heights through the crotch, shoulder line and neck, and stretch the arms to the 165 cm span.
  3. Align each 2 cm slab of the legs, torso and arms to the target.
  4. Wrap with normal-aware nearest-surface projection and a smoothed displacement field.
  5. Relax and reproject 12 times onto a lightly smoothed copy of the target, so garment micro-edges don't crumple the quads.
  6. The neck band (choker) is relaxed only. Hands and head are fitted by scale for now.
- **Fit:** 95% of the target body lies within 0.36 cm of the wrapped mesh (mean 0.11 cm).
- **Quads:** corner deviation from 90° averages 12.4° (the unwrapped base is 12.0°), so the base's deformation loops survive.
- **Budget:** 26,756 triangles.
- **Outputs** (local, `work/`): `C001_Fight_T.blend`, `C001_Fight_wrap.json`, renders.

## M2 result (`Tools/blender/fit_head.py`)
```
blender -b --python Tools/blender/fit_head.py -- ArtSource/Characters/C001_Rin/02_GameMesh/work/C001_Fight_T.blend ArtSource/Shared/BaseMesh/makehuman_base.obj ArtSource/Characters/C001_Rin/02_GameMesh/work C001_Fight
```
1. **Target landmarks** come from a flat, textured front render of the Meshy head:
   - eye corners, top and bottom from the sclera and iris pixels;
   - mouth corners and lip line from the lip pixels (hue about 10°, saturation above 0.36);
   - each back-projected onto the surface;
   - nose tip and chin from the centre-line profile.
   Hair strands cross her right eye, so the left eye's landmarks are mirrored to the right.
2. **Base landmarks** come from geometry:
   - the eye-opening rim: front-facing lid margin touching the eyeball helper;
   - the lip line, guided by the teeth helpers (between the upper and lower teeth, corners near the ends of the tooth arch);
   - nose tip and chin from the profile.
3. **Fit:**
   - Similarity pre-alignment (Umeyama): scale 0.955, 6.6 cm back, 2.4 cm down, 3.4° rotation, with the neck blending.
   - Thin-plate-spline warp of the residual, with the neck ring pinned.
   - Skin-only face wrap: a projection hit counts only if the Meshy texel there is skin, not hair. Eyelids and lips are feathered out, then relaxed and reprojected.
   - The jaw and neck are smoothed, and the scalp is kept inside the hair shell.
4. **Checks:**
   - Landmarks are within 0.2–1.1 cm after the rigid step, then exact after the warp.
   - Eyeballs sit behind the lids; teeth and tongue are inside the closed lips (close-up renders).
   - A vertex-colour transfer preview shows the painted lash lines on the lid edges, and the brows, nostrils and lips on their geometry.
5. **Outputs** (local, `work/`): `C001_Fight_head.blend`, `C001_Fight_head.json`, renders.
