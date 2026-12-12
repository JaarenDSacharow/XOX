# Validation: `SK_C001_Body_Fight`

- Asset: `/Game/Characters/C001/SK_C001_Body_Fight`
- Validated: 2026-12-12T13:10:21 (UE 5.9.0-61469031+++UE5+Release-5.9)
- **Status: In Progress**  (automated FAIL, manual sign-offs incomplete)

| Check | Result | Measured | Limit |
|---|---|---|---|
| Height vs reference package; feet on Z=0 | ✅ | `{"height_cm": 165.0, "feet_z_cm": 0.0}` | `{"height_cm": "165.0 \u00b11.0", "feet_z_cm": "\u00b11"}` |
| LOD0 triangle budget | ✅ | `38464` | `60000` |
| LOD chain length | ✅ | `4` | `">= 4"` |
| Material slots at LOD0 (and consistent order across LODs) | ✅ | `{"count": 5, "slots": ["MI_C001_Fight_Body", "MI_C001_Fight_Face", "MI_C001_Fight_Gear", "MI_C001_Fight_Hair", "MI_C001_Fight_Eyes"], "consistent_order": true}` | `"<= 6, same order on every LOD"` |
| UV channel 0 non-overlapping (per material) | ✅ | `{"overlapping_pixels_by_material_index": {}}` | `"0 px at 1024\u00b2 raster"` |
| Max bone influences per vertex | ✅ | `{"max": 4, "vertices_over": 0}` | `"<= 8"` |
| Asset name pattern SK_<C###>_<Part>_<Variant> | ✅ | `"SK_C001_Body_Fight"` | `"^SK_C\\d{3}_[A-Za-z0-9]+_[A-Za-z0-9]+$"` |
| 52 ARKit morph targets present | ❌ | `{"present": 0, "missing": ["eyeBlinkLeft", "eyeLookDownLeft", "eyeLookInLeft", "eyeLookOutLeft", "eyeLookUpLeft", "eyeSquintLeft", "eyeWideLeft", "eyeBlinkRight", "eyeLookDownRight", "eyeLookInRight", "\u2026"]}` | `"52/52"` |
| Required combat sockets present | ✅ | `{"present": 16, "missing": []}` | `"16/16"` |
| Resident texture memory (estimate) at High / Low | ✅ | `{"high_mb": 78.7, "low_mb": 4.9, "textures": 11}` | `{"high_mb": 128.0, "low_mb": 48.0}` |
| Hair is cards (no groom assets with the character) | ✅ | `{"groom_assets": []}` | `"none"` |

## Manual sign-offs

| Sign-off | By | Date | Notes |
|---|---|---|---|
| rom | — | — |  |
| closeup_fidelity | — | — |  |
| director_likeness | — | — |  |
