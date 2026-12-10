# C001 Rin: Blockout (task 6.1)

**Status:** **approved by the director 2026-12-10**, with one correction applied: arm span lengthened to **1.0× height (165 cm)** (reference package v3).
**Method:** procedural, from the approved v2 turnaround (no AI 3D generation; Meshy was blocked by the free plan).

## Files

| File | What |
|---|---|
| `C001_Fight.blend` / `C001_Street.blend` | Blockout mesh, `REF_Front/Side/Back` image planes at true scale, `FighterSkeleton_REF` scaled to 165 cm. Open these in Blender 5.3 |
| `C001_*_front/side/34.png` | Preview renders |
| `C001_*_overlay_front.png` | Silhouette overlay vs the sheet (white = match, pink = sheet only, blue = blockout only) |
| `C001_*_blockout_report.json` | Measurements |
| `C001_*_silhouette.json` | Silhouette agreement (IoU) |
| `meshy_input/C001_*_Tpose_{front,side,back}.png` | Cropped views with figure alpha (blockout input; also ready for Meshy later) |

## Measurements

| | Fight gear | Street clothes |
|---|---|---|
| Height | **165.0 cm** (target 165 ±1) | **165.0 cm** |
| Feet | Z = 0.0 | Z = 0.0 |
| Arm span (T-pose) | **165.0 cm** (sheet: 147.5; stretch ×1.155 L / ×1.136 R) | **165.0 cm** (sheet: 149.0) |
| Crotch height | 82.5 cm | 70.5 cm (baggy cargo crotch) |
| Silhouette IoU, front / side | **0.936 / 0.951** (0.956 before the arm override) | **0.949 / 0.935** (0.966 before) |
| Triangles (blockout) | ~32k | ~42k |

**Arm override:** the sheet draws a 0.89× arm span. The director set 1.0×. Each arm is stretched outward from the shoulder joint (`build_blockout.py`'s 8th argument, `arm_span_cm`), so the front IoU drop is the intended extension past the sheet's arms. Sculpt the arms longer than the sheet.

## How it was made (reproducible)

```bash
python Tools/turnaround_crop.py <turnaround_v2.jpeg> ArtSource/Characters/C001_Rin/01_Blockout/meshy_input C001_<Variant>_Tpose
blender -b --factory-startup --python Tools/blender/build_blockout.py -- <front.png> <side.png> <back.png> 165 \
    ArtSource/Shared/FighterSkeleton/FighterSkeleton_Ref.blend ArtSource/Characters/C001_Rin/01_Blockout C001_<Variant> 165   # last arg: arm span override
python Tools/blockout_silhouette_check.py ArtSource/Characters/C001_Rin/01_Blockout C001_<Variant> \
    ArtSource/Characters/C001_Rin/01_Blockout/meshy_input/C001_<Variant>_Tpose 165
```

1. The figure silhouette is flood-filled from the sheet background, so line-enclosed white areas like the sneakers are kept.
2. Scaled so head-to-sole equals the reference height.
3. Head, torso and legs are lofted from horizontal elliptical slices: width from the front view, depth from the side view. The T-pose arms are lofted along X.
4. Everything is voxel-remeshed into one mesh.
5. The side view draws the arm pointing at the camera, so across the arm band the torso depth is interpolated from just above and below it.

## Known limits (for the character artist)
- **Elliptical cross-sections.** Silhouettes match from front and side, but shapes in between are idealised. The bob haircut reads as a rounded "vase" in 3/4 view; sculpt the real hair mass from the 3/4 head sheet.
- **No hands, face or clothing detail.** Fingers are a paddle and the face is blank. Treat it as a volume guide, not a base mesh to keep.
- **T-pose, like the sheet.** The final mesh must be posed to the Fighter Skeleton's A-pose (~53°) before skinning (`docs/pipeline/skeleton.md`). The `FighterSkeleton_REF` in the file is in that A-pose and scaled to 165 cm for comparison.
- **Hem ledges** at the shorts and the hoodie hem are real silhouette steps from the art, exaggerated by the slice loft.

## Approval
Approved 2026-12-10 with the arm-span correction (`../00_Reference/approval-record.md`, package v3).
