# Validation: `body_final_v3`

- Asset: `/Game/Characters/C901/body_final_v3`
- Validated: 2026-12-10T12:04:12 (UE 5.9.0-61469031+++UE5+Release-5.9)
- **Status: In Progress**  (automated FAIL, manual sign-offs incomplete)

| Check | Result | Measured | Limit |
|---|---|---|---|
| Height vs reference package; feet on Z=0 | ❌ | `{"height_cm": 198.19, "feet_z_cm": -0.03}` | `{"height_cm": "180.17 \u00b11.0", "feet_z_cm": "\u00b11"}` |
| LOD0 triangle budget | ❌ | `87280` | `60000` |
| LOD chain length | ❌ | `1` | `">= 4"` |
| Material slots at LOD0 (and consistent order across LODs) | ❌ | `{"count": 7, "slots": ["Quinn_01", "Quinn_02", "Extra_0", "Extra_1", "Extra_2", "Extra_3", "Extra_4"], "consistent_order": true}` | `"<= 6, same order on every LOD"` |
| UV channel 0 non-overlapping (per material) | ❌ | `{"overlapping_pixels_by_material_index": {"0": 299, "4": 80, "5": 74, "6": 66, "2": 67, "3": 70, "1": 85}}` | `"0 px at 1024\u00b2 raster"` |
| Max bone influences per vertex | ❌ | `{"max": 14, "vertices_over": 200}` | `"<= 8"` |
| Asset name pattern SK_<C###>_<Part>_<Variant> | ❌ | `"body_final_v3"` | `"^SK_C\\d{3}_[A-Za-z0-9]+_[A-Za-z0-9]+$"` |
| 52 ARKit morph targets present | ❌ | `{"present": 0, "missing": ["eyeBlinkLeft", "eyeLookDownLeft", "eyeLookInLeft", "eyeLookOutLeft", "eyeLookUpLeft", "eyeSquintLeft", "eyeWideLeft", "eyeBlinkRight", "eyeLookDownRight", "eyeLookInRight", "\u2026"]}` | `"52/52"` |
| Required combat sockets present | ❌ | `{"present": 0, "missing": ["hit_fist_l", "hit_fist_r", "hit_foot_l", "hit_foot_r", "hit_knee_l", "hit_knee_r", "hit_elbow_l", "hit_elbow_r", "hit_head", "grab_collar", "grab_waist", "grab_wrist_l", "grab_wrist_r", "grab_neck", "fx_face", "cam_focus_head"]}` | `"16/16"` |
| Resident texture memory (estimate) at High / Low | ❌ | `{"high_mb": 341.3, "low_mb": 21.3, "textures": 1}` | `{"high_mb": 128.0, "low_mb": 48.0}` |
| Hair is cards (no groom assets with the character) | ❌ | `{"groom_assets": ["/Game/Characters/C901/GB_C901_Bad"]}` | `"none"` |

## Manual sign-offs

| Sign-off | By | Date | Notes |
|---|---|---|---|
| rom | — | — |  |
| closeup_fidelity | — | — |  |
| director_likeness | — | — |  |
