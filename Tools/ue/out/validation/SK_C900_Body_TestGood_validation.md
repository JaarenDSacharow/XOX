# Validation: `SK_C900_Body_TestGood`

- Asset: `/Game/Characters/C900/SK_C900_Body_TestGood`
- Validated: 2026-12-10T12:03:59 (UE 5.9.0-61469031+++UE5+Release-5.9)
- **Status: In Progress**  (automated PASS, manual sign-offs incomplete)

| Check | Result | Measured | Limit |
|---|---|---|---|
| Height vs reference package; feet on Z=0 | ✅ | `{"height_cm": 180.17, "feet_z_cm": -0.03}` | `{"height_cm": "180.17 \u00b11.0", "feet_z_cm": "\u00b11"}` |
| LOD0 triangle budget | ✅ | `39276` | `60000` |
| LOD chain length | ✅ | `4` | `">= 4"` |
| Material slots at LOD0 (and consistent order across LODs) | ✅ | `{"count": 2, "slots": ["Quinn_01", "Quinn_02"], "consistent_order": true}` | `"<= 6, same order on every LOD"` |
| UV channel 0 non-overlapping (per material) | ✅ | `{"overlapping_pixels_by_material_index": {}}` | `"0 px at 1024\u00b2 raster"` |
| Max bone influences per vertex | ✅ | `{"max": 7, "vertices_over": 0}` | `"<= 8"` |
| Asset name pattern SK_<C###>_<Part>_<Variant> | ✅ | `"SK_C900_Body_TestGood"` | `"^SK_C\\d{3}_[A-Za-z0-9]+_[A-Za-z0-9]+$"` |
| 52 ARKit morph targets present | ✅ | `{"present": 52, "missing": []}` | `"52/52"` |
| Required combat sockets present | ✅ | `{"present": 16, "missing": []}` | `"16/16"` |
| Resident texture memory (estimate) at High / Low | ✅ | `{"high_mb": 0.0, "low_mb": 0.0, "textures": 0}` | `{"high_mb": 128.0, "low_mb": 48.0}` |
| Hair is cards (no groom assets with the character) | ✅ | `{"groom_assets": []}` | `"none"` |

## Manual sign-offs

| Sign-off | By | Date | Notes |
|---|---|---|---|
| rom | — | — |  |
| closeup_fidelity | — | — |  |
| director_likeness | — | — |  |
