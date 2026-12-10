# C001 Rin: Meshy test v1 (fight gear)

**Task:** `01a26166-e4f7-70ad-aa3b-b388264e55a6`, Meshy multi-image-to-3D (front/side/back T-pose crops from turnaround v2), textured 4K, texture prompt from `00_Reference/character.md`. **Cost: 30 credits.**
**Files:** `C001_Fight_meshy_v1.glb` (Meshy output), `C001_Fight_meshy_v1.blend` (normalised to 165 cm, feet Z=0, facing −Y), `*_front/side/34/face.png` renders, `*_overlay_front.png` silhouette overlay.
Evaluated with `Tools/blender/evaluate_model.py` and `Tools/blockout_silhouette_check.py`.

## Result

| | Meshy v1 | Target |
|---|---|---|
| Outfit, colours, hair, choker, gloves, wraps | ✅ all present and correctly placed | sheet |
| Silhouette IoU (front / side) | 0.78 / 0.79 (head 0.83 / 0.80) | procedural blockout: 0.94 / 0.95 |
| Arm span at 165 cm | 155.8 cm | 165 cm (director override) |
| Build | heavier: wider hips and thighs, more muscle than the sheet | lean striker |
| Face | semi-realistic, smaller eyes, softer features | anime: large eyes, heavy lash line |
| Triangles | 663,406 | ≤ 60,000 in game |
| Mesh health | 74,714 non-manifold edges, single texture atlas | clean, deformation-ready topology |

## Read-out
- **Appearance:** a strong costume and colour match, and a usable 3D reference. The body proportions and face don't match the sheet's anime look yet.
- **Not game-ready:** as expected, it needs retopology (6.3), UVs (6.4) and cel textures (6.5). Use it as the sculpt base / likeness reference, not as the shipping mesh (design D3).

---

# v2: proportion fit + dedicated head (2026-12-10)

**Steps:**
1. `Tools/blender/fit_to_blockout.py`: the v1 body is reshaped to the approved blockout (landmark heights, per-slice width/depth for legs and torso) and the arms are stretched to the **165 cm span** (director override). Result: `C001_Fight_meshy_v1_fit.glb`. Front leg IoU 0.79 → 0.89.
2. Meshy head task `01a2616e-11f9-722f-887d-4d427ecfaef2` (multi-image: sheet front head close-up + 3/4 view, anime-face texture prompt; **30 credits**). Result: `C001_Head_meshy_v1.glb`.
3. `Tools/blender/swap_head.py`: the head is scaled to the body's crown-to-neck length and seamed at the narrowest point of the neck (141.2 cm, under the choker). Result: **`C001_Fight_meshy_v2.glb`**.

| | v1 | **v2** |
|---|---|---|
| Height / arm span | 165 / 155.8 cm | **165 / 165 cm** |
| Silhouette IoU front / side | 0.78 / 0.79 | 0.80 / 0.79 (side head 0.70: the new head's bob profile differs) |
| Face vs sheet | small eyes, semi-real | **large lash-lined eyes, defined lips, soft smile, warmer hair**: much closer |
| Triangles | 663k | ~2.2M (head alone 1.63M; sculpt-reference density) |

**Known issues:** a faint double edge under the choker at the seam (hidden once retopologised). The head's side-profile hair mass is slightly smaller than the sheet's. Eyes are still less stylised than the drawing, and the ink-style outline will come from the cel material.

---

# Finals (director choice, 2026-12-10): eye-pass head on both outfits

| Final | File | Built from |
|---|---|---|
| **Fight gear** | `C001_Fight_meshy_v3.glb` | v1 body → `fit_to_blockout.py` (165 cm span) → `swap_head.py` with head v2 |
| **Street clothes** | `C001_Street_meshy_v2.glb` | Meshy street task `01a2618a-5790-7160-986b-870812b072a2` (30 credits) → fit to the street blockout (165 cm span) → head v2 (`XOX_HEAD_CUT_RADIUS=13` keeps the hood) |
| Head v2 ("eye pass") | Meshy task `01a26189-f281-73b5-b214-88ecc8e39fa4` (30 credits) | sheet front close-up + expression-sheet neutral + 3/4 view |

- **In Unreal:** `/Game/Characters/C001/Reference/SM_C001_{Fight,Street}_LikenessRef` (150k-triangle previews, 2K textures) with cel material instances and a thin outline, staged in RigGym with `CAM_…_Full` / `CAM_…_Face`. Screenshot: `C001_ue_cel_final.png`.
- **Street raw silhouette IoU:** 0.89 / 0.89 (front / side) before fitting.
- **Notes:** the cel shade tint darkens the chestnut hair (tune `ShadeTint` / `BaseTint` on the hair material instance). The faint seam under the choker and the cel blotching on noisy normals go away with retopology.
- **Superseded / intermediate files** live in `work/` (git-ignored).

**Storage policy (2026-12-10):** Meshy GLBs, finals included, and all generated images are **local-only** (`work/`, git-ignored), because GitHub's free LFS quota counts every uploaded version. The finals are at `work/C001_Fight_meshy_v3.glb` and `work/C001_Street_meshy_v2.glb` on the director's machine. They are reproducible from the Meshy task IDs above plus `fit_to_blockout.py` / `swap_head.py`. Back them up outside git (for example a cloud drive).

## Hair colour tuning (2026-12-10)
- **Root causes:**
  - (1) UE's filmic tone curve darkened and over-saturated the hair. Fixed in RigGym with `PPV_CelColour` (tone curve 0, expand gamut 0).
  - (2) My SceneCapture screenshots were saved as **linear** values, which made every earlier UE screenshot look darker and more saturated than the real viewport. Fixed: captures are now sRGB-encoded by `Tools/encode_captures.py`.
  - (3) The Meshy head texture's hair is darker than the sheet.
- **Fix:** `Tools/hair_color.py correct` on the head texture (hair-only mask: gains 1.42/1.41/1.43, saturation 0.60; originals kept as `work/*_orig.png`), plus head material `ShadeTint` 0.86/0.80/0.82 (`Tools/ue/tune_likeness_head.py`).
- **Result:** rendered hair H 17.1° / S 0.46 / V 0.46 vs sheet H 18.5° / S 0.45 / V 0.44 (mid `#764F3D` vs `#6F4B3C`). Screenshot: `work/C001_ue_cel_hair_tuned.png`.

## Eye definition (2026-12-10)
- **Causes (in order of impact):**
  - (1) **texture streaming**: the face shots sampled blurry low mips, so the irises smeared. Fixed with `never_stream` on the head textures (`tune_likeness_head.py`).
  - (2) the hair recolour also lightened lashes/liner/brows. Fixed: eye zone detected in the atlas (white texels next to near-black), excluded from the recolour with a feathered edge, lash texels inked (`hair_color.py`).
  - (3) decimation could collapse eye UVs. Eye faces are now protected (`XOX_PROTECT_MASK` in `prep_ue_preview.py`).
- **Added:** `InkCrush` in `M_XOX_Cel` (on for the head instances), plus a 4096 px head texture on the likeness references.
- **Result:** lash luminance (darkest 3%) 0.011 vs sheet 0.020; eye contrast 0.90 vs 0.81. Screenshot: `work/C001_ue_eyes_defined.png`.
