# C001 Rin: game mesh (route: wrap the base topology onto the approved Meshy likeness)

Director decision, 2026-12-11 (design D3 pilot note). Source shape: `01_Blockout/meshy/work/C001_Fight_meshy_v3.glb` (approved likeness, local-only). Base topology: `ArtSource/Shared/BaseMesh/makehuman_base.obj` (CC0).

## Milestones
| # | Step | Status |
|---|---|---|
| M1 | Body wrap (fight gear, T-pose) | ✅ done 2026-12-11 |
| M2 | Head and face fit (anime eyes and mouth on the base face loops), eyes and teeth | ✅ done 2026-12-11 |
| M3 | Separate shells: hair (cards or shell), gloves, choker, ankle wraps | ✅ done 2026-12-11 |
| M4 | A-pose to the Fighter Skeleton bind, UVs, bake the Meshy colour, cel texture set | ✅ done 2026-12-11 (paint-over items below) |
| M5 | Skin to the Fighter Skeleton, LODs, export, UE import (tasks 7.1, 8.1) | ✅ done 2026-12-11 (7.1 awaits the ROM review) |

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
| Hair | Meshy head faces with hair texels (1.39M); specks dropped, Laplacian-smoothed (4), collapse-decimated to a shell that keeps the strand silhouette and the Meshy UVs, then smooth normals carried from a smoothed copy (30 iterations, mix 0.85) for clean cel bands. Two-sided in UE. Rebuilt 2026-12-13 (was 6,000: facets in the VN close-up). | 10,000 |
| Ankle guards | Thin enough to stay in the body texture (M4). | — |

**LOD0 total: 42,463 triangles** (body 26,756, eyes/teeth/tongue 920, hair 9,999, gloves 4,532, choker 256), against a budget of 60,000. Head + hair: 8,562 + 920 + 9,999 = 19,481 (budget 20,000).

**Outputs** (local, `work/`): `C001_Fight_parts.blend`, `C001_Fight_parts.json`, renders `C001_Fight_parts_*.png`.

## M4 result
```
blender -b --python Tools/blender/uv_layout.py    -- work/C001_Fight_parts.blend work C001_Fight
blender -b --python Tools/blender/bake_textures.py -- work/C001_Fight_uv.blend work/C001_Fight_parts.blend work C001_Fight
blender -b --python Tools/blender/pose_to_bind.py -- work/C001_Fight_baked.blend ArtSource/Shared/FighterSkeleton/FighterSkeleton_Ref.blend work C001_Fight
```
(The bake needs plenty of free RAM: it loads the 2.2M-face Meshy model. Close the UE editor and browsers first.)

**UVs** (`uv_layout.py`), 5 material slots:

| Slot | Texture | UV overlap | Notes |
|---|---|---|---|
| Body | 4K | 0% | MakeHuman islands re-packed; 23.9 px/cm (spec ≥ 10.24) |
| Face | 2K | 0.05% | Angle-based unwrap with a back seam; the mouth bag and eye sockets are separate islands. UV1 is a front projection (u = x, v = z), symmetric about u = 0.5, for the face shadow map. |
| Hair | 2K | 0% | Smart projection (~1,200 islands; the strand tips fold sharply), folded faces cut out as their own islands. Was one island per triangle (lightmap pack), which baked each triangle its own shade. |
| Gear (gloves, choker) | 2K | 0.06% | Glove rims |
| Eyes (eyes, teeth, tongue) | 1K | 0% | |

**Textures** (`bake_textures.py`, local in `work/textures/`):
- BaseColor is a Cycles bake from the Meshy surfaces, using short rays: the skin within ~1 mm is hit, while the bangs and hair shell (more than 0.8 cm out) are not. Misses are filled by position: scalp texels get the hair colour, the rest get the median skin colour.
- Hair: texels that baked a non-hair colour (rays reaching the face or ears past the shell) are treated as misses and get the hair colour; the rest keep half their variation around the median (`XOX_HAIR_DETAIL`), so strand streaks stay but Meshy's painted shading doesn't fight the cel bands.
- Irises are built from the painted iris (0.49 cm radius) on a white sclera.
- ILM: specular per slot, and the shadow bias is lowered by baked AO in creases.
- Face shadow threshold map (UV1): built from spherised normals for a key light sweeping from the front to the left, depth-tested.
- ShadeColor reuses BaseColor; the material's ShadeTint shifts it (design D10).

**Bind pose** (`pose_to_bind.py`):
- The fit rig's joints come from the weight hand-over rings.
- Each segment is aimed along the Fighter Skeleton's bind direction: the upper arm is 52.9° below horizontal, and the upper arm needed a 78.5° turn from the Meshy T-pose.
- The gloves follow the body weights. The neck between the choker and the collarbones is smoothed.
- Preview renders: `work/C001_Fight_A_{front,34,face,face34}.png`; model: `work/C001_Fight_A.blend`.

**Paint-over items for the artist** (he paints them in `../04_PaintOver/`, see its README):
1. The choker band still shows a few light streaks.
2. There are dark smudges on the sides of the neck under the hair, where the choker's black baked onto the skin.
3. A few hair strands near the ears picked up skin colour.
4. The shoulder area after the A-pose is slightly lumpy. Correct it in the M5 skinning or with a corrective shape.

## M5 (in progress)
```
blender -b --python Tools/blender/skin_export.py -- work/C001_Fight_A.blend ArtSource/Shared/FighterSkeleton/FighterSkeleton_Ref.blend ArtSource/Characters/C001_Rin/03_Export/SK_C001_Body_Fight.fbx C001_Fight
blender -b --factory-startup --python Tools/blender/fbx_checks.py -- 03_Export/SK_C001_Body_Fight.fbx Tools/ue/out/SK_C001_Body_Fight_fbxchecks.json
UE: import_character.py (XOX_IMPORT_*), setup_c001.py (-AllowCommandletRendering), validate_character.py (XOX_VALIDATE_MESH, XOX_EXPECTED_HEIGHT_CM=165, XOX_FBX_CHECKS), place_c001.py
```
**Skeleton fit:**
- The Fighter Skeleton bones are moved, never rotated (largest rotation change 2.7e-5), using 55 joints measured on the mesh.
- The A-pose step keeps the soles flat, and the bind-pose mesh is scaled to exactly 165 cm: the Meshy stance was wide, so it stood 1.4% too tall once the legs were straightened.

**Skinning:**
- Automatic weights, at most 4 influences, normalised; no unweighted vertices.
- Hair goes to the head bone; upper teeth to the head; lower teeth and tongue to the jaw; eyeballs to FACIAL_eye_l/r. Gloves and choker take the body's weights.

**In UE** (`/Game/Characters/C001/`):
- 5 cel material instances, outline overlay, LODs 38,464 / 9,615 / 4,807 / 2,403 triangles.
- The face shadow map reads UV1 (the Custom-node input is named `FaceUV`: an input named `UV1` broke the SM5 compile).
- Validator: 10 of 11 checks pass. The ARKit morph targets fail, as expected: they are task 7.2.

**Blocking: bone translation retargeting on SKEL_Fighter.**
- The mocap clips carry the 180 cm reference's bone translations. In the default (Animation) mode they override Rin's own bone lengths: her eyeballs float above her eyes, and her limbs stretch to the reference's lengths.
- Fix (standard UE setup): root and ik_* bones = Animation, pelvis = AnimationScaled, everything else = Skeleton.
- UE Python cannot set this (`Skeleton.bone_tree` is read-only, and there's no API setter), so it's a one-time editor step. `Tools/ue/set_retarget_modes.py` documents it, and its report verifies the result.

**Resolved:**
- SKEL_Fighter retargeting modes were set in the editor by the director. `set_retarget_modes.py` verifies them (`Tools/ue/out/retarget_modes.json`: pass). Rin's eyes and limbs now use her own bone lengths.
- All 11 test clips play on her. Grapple station vs the reference (160 / 205 cm, attacking and defending): max hand error 0.22 cm.
- Previews (local): `Tools/ue/out/anim_previews/C001_*.mp4`.
