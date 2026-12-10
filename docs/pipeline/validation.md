# Engine-Ready Validation

Spec: `character-pipeline/engine-integration`, "Engine-ready validation gate". Owner: Technical Artist.

A character is **Engine-Ready** only when every automated check passes **and** the three manual sign-offs are recorded. Anything less is **In Progress**.

## Run it

From the repo root in Git Bash, after importing the mesh with `Tools/ue/import_character.py`:

```bash
Tools/validate.sh <UE mesh path> <height cm from character.md> <export FBX>
```

Example (the known-good test fixture):

```bash
Tools/validate.sh /Game/Characters/C900/SK_C900_Body_TestGood 180.17 Tools/fixtures/SK_C900_Body_TestGood.fbx Tools/ue/out/validation
```

It prints one line, for example `validation SK_C900_Body_TestGood: In Progress (auto PASS) -> …json`.
Takes about 30 s (Blender check, then a headless UE run). UE and Blender paths can be overridden with `XOX_UE` / `XOX_BLENDER`.

## Where the report goes
`ArtSource/Characters/<C###_Name>/validation/<mesh>_validation.md` and `.json`, next to the character's source (or the folder given as the 4th argument). Commit the report with the asset.

## Reading the report

| Check | Source | Limit | Typical fix |
|---|---|---|---|
| Height vs reference package; feet on Z=0 | UE imported bounds | `character.md` height ±1 cm, feet ±1 cm | Rescale in Blender (scene unit 0.01), apply transforms |
| LOD0 triangle budget | UE LOD0 | ≤ 60,000 | Retopo / reduce |
| LOD chain length | UE | ≥ 4 | `SkeletalMeshEditorSubsystem.regenerate_lod(mesh, 4)` or import LODs |
| Material slots | UE | ≤ 6, same order on every LOD | Merge materials |
| UV0 non-overlapping | Blender raster of the export FBX (1024², per material) | 0 px | Re-pack UVs; un-stack mirrored islands |
| Max bone influences | Blender, export FBX | ≤ 8 | Weights → Limit Total (8), Normalize |
| Naming | asset name | `SK_C###_Part_Variant` | Rename before export |
| ARKit morph targets | UE morph names | all 52, exact names | Add or rename shape keys |
| Combat sockets | UE (mesh + skeleton) | all 16 | Import against `SKEL_Fighter` (never a new skeleton) |
| Texture memory | Estimated from each texture's size, format and max size | High ≤ 128 MB, Low ≤ 48 MB (Low assumes 2 dropped mips) | Cap at 2048 (body/head) / 1024 (others), use BC compression |
| Hair is cards | No GroomAsset / GroomBinding in the character folder | none | Use hair cards |

`measured` shows the actual values, so a failure tells you how far off it is.

## Manual sign-offs
Create `<report dir>/<mesh>_signoffs.json`:

```json
{
  "rom":               {"by": "Tech Artist name", "date": "YYYY-MM-DD", "notes": "ROM in RigGym, no collapse"},
  "closeup_fidelity":  {"by": "Director",         "date": "YYYY-MM-DD", "notes": "VN close-up camera, 1080p"},
  "director_likeness": {"by": "Director",         "date": "YYYY-MM-DD", "notes": "vs reference package v2"}
}
```

Re-run the validator. The status flips to **Engine-Ready** only with all automated checks passing and all three entries having `by` and `date`.

## Test fixtures
`Tools/fixtures/`, built by `Tools/blender/make_validation_fixtures.py` and imported by `Tools/ue/setup_validation_fixtures.py`:
- `SK_C900_Body_TestGood`: passes all 11 automated checks.
- `body_final_v3` (C901): fails all 11, each with measured values.

Re-run both after changing the validator.
