# C001 Rin: game mesh (route: wrap the base topology onto the approved Meshy likeness)

Director decision, 2026-12-11 (design D3 pilot note). Source shape: `01_Blockout/meshy/work/C001_Fight_meshy_v3.glb` (approved likeness, local-only). Base topology: `ArtSource/Shared/BaseMesh/makehuman_base.obj` (CC0).

## Milestones
| # | Step | Status |
|---|---|---|
| M1 | Body wrap (fight gear, T-pose) | ✅ done 2026-12-11 |
| M2 | Head and face fit (anime eyes and mouth on the base face loops), eyes and teeth | ✅ done 2026-12-11 |
| M3 | Separate shells: hair (cards or shell), gloves, choker, ankle wraps | ✅ done 2026-12-11 |
| M4 | A-pose to the Fighter Skeleton bind, UVs, bake the Meshy colour, cel texture set | next |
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

## M3 result (`Tools/blender/build_parts.py`, plus hand fitting in `wrap_base.py`)
```
blender -b --python Tools/blender/build_parts.py -- ArtSource/Characters/C001_Rin/02_GameMesh/work/C001_Fight_head.blend ArtSource/Characters/C001_Rin/02_GameMesh/work C001_Fight
```
**Hands** (`wrap_base.py`):
- The temporary rig gets finger bones from the base mesh's finger joint markers.
- The hand is scaled to the target's width and thickness, and each finger is rotated at its knuckle to best match the target. The search is limited to ±15° for fingers and ±30° for the thumb.
- Fingers are inflated by 0.15 cm. Hands aren't wrapped, because the target's close-set fingers fuse under projection.
- Fixes along the way: the arm weights, hand-exclusion weights and finger rotations now include the finger bones.

**Parts** (each driven by the Meshy surface and its texture):

| Part | How | Triangles |
|---|---|---|
| Choker | The topmost black band that rings the neck. Radius is ray-cast at 32 angles × 3 heights, kept 0.2–0.8 cm outside our neck. A closed band, 0.3 cm thick. | 256 |
| Gloves | Body-hand faces whose Meshy texel is glove (black or pink pad), duplicated so they bend with the fingers. Snapped to the glove surface and solidified to 0.25 cm. The hand underneath is pulled 0.2 cm in. | 4,532 |
| Hair | Meshy head faces with hair texels (1.39M), collapse-decimated to a shell that keeps the strand silhouette and the Meshy UVs. Two-sided in UE. | 6,000 |
| Ankle guards | Thin enough to stay in the body texture (M4). | — |

**LOD0 total: 38,464 triangles** (body 26,756, eyes/teeth/tongue 920, hair 6,000, gloves 4,532, choker 256), against a budget of 60,000.

**Outputs** (local, `work/`): `C001_Fight_parts.blend`, `C001_Fight_parts.json`, renders `C001_Fight_parts_*.png`.
