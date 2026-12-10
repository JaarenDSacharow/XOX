# Fighter Skeleton Standard

Spec: `character-pipeline/fighter-skeleton`. Owner: Technical Artist.
UE asset: `/Game/Characters/_Shared/SKEL_Fighter`. Reference mesh: `/Game/Characters/_Shared/SK_FighterRef_F`.
Source: `ArtSource/Shared/FighterSkeleton/FighterSkeleton_Ref.blend`, built by `Tools/blender/build_fighter_skeleton.py`.

## What it is
The UE5 Mannequin hierarchy (exact bone names and parents, the "Simple" bone set: core, twist and IK bones) plus three facial bones. **92 bones** in total.

| Group | Bones |
|---|---|
| Root / spine | `root`, `pelvis`, `spine_01`–`spine_05`, `neck_01`, `neck_02`, `head` |
| Arms (per side) | `clavicle`, `upperarm`, `upperarm_twist_01/02`, `lowerarm`, `lowerarm_twist_01/02`, `hand` |
| Fingers (per side) | `thumb_01–03`, and `index`/`middle`/`ring`/`pinky` `_metacarpal` + `_01–03` |
| Legs (per side) | `thigh`, `thigh_twist_01/02`, `calf`, `calf_twist_01/02`, `foot`, `ball` |
| IK (virtual) | `ik_foot_root`, `ik_foot_l/r`, `ik_hand_root`, `ik_hand_gun`, `ik_hand_l/r` |
| Utility | `interaction`, `center_of_mass` |
| **Facial (XOX)** | `FACIAL_jaw`, `FACIAL_eye_l`, `FACIAL_eye_r` (children of `head`) |

**Deliberately excluded:** the full Mannequin's 69 corrective helper bones (`*_correctiveRoot`, `*_bicep`, `*_fwd`, `thigh_bck_lwr`, …). They cost skinning time on the min-spec target (design D9). Mannequin animations that key them still play; those tracks are ignored. Deformation quality comes from twist bones, good topology and, where needed, corrective blendshapes.

## Bind pose
A-pose, arms ~53° below horizontal (the Quinn bind; the spec allows 45–55°). Palms down, feet forward. Characters whose sheets are drawn in T-pose are modeled from the sheet, then **posed to this A-pose before skinning**.

## Units and orientation (hard rules)
- Centimetres. In Blender: scene unit scale **0.01**, 1 BU = 1 cm, every object scale = 1.
- **No scale on any bone.** `Tools/ue/import_fighter_skeleton.py` fails its unit check if a bone has scale ≠ 1 or `calf_l` isn't 30–70 cm long. (An earlier build had ×100 on the root, which collapsed every animation.)
- Character faces **+Y** in the UE asset (like the Mannequin), feet at Z = 0.
- FBX export: `add_leaf_bones=False`, `apply_unit_scale=True`, `apply_scale_options=FBX_SCALE_NONE`, armature object named `root`.

## Combat sockets (on the skeleton, so every fighter has them)

| Socket | Bone | Placed at (reference mesh) |
|---|---|---|
| `hit_fist_l/r` | `hand_l/r` | middle knuckle (`middle_01`) |
| `hit_foot_l/r` | `foot_l/r` | ball of foot |
| `hit_knee_l/r` | `calf_l/r` | 5 cm in front of the knee joint |
| `hit_elbow_l/r` | `lowerarm_l/r` | 4 cm behind the elbow joint |
| `hit_head` | `head` | 9 cm above the head joint (head centre) |
| `grab_collar` | `spine_05` | 8 cm up, 8 cm forward (top of chest) |
| `grab_waist` | `pelvis` | 8 cm above the pelvis |
| `grab_wrist_l/r` | `lowerarm_l/r` | wrist |
| `grab_neck` | `neck_01` | 5 cm behind (collar-tie grip) |
| `fx_face` | `head` | 3 cm in front of the eyes |
| `cam_focus_head` | `head` | between the eyes |

Sockets are bone-relative, so they follow each character's proportions automatically. Per-character tweaks go in **mesh** sockets that override the skeleton socket of the same name.

## Proportions
All fighters share `SKEL_Fighter`. Height and build differ only through each mesh's own reference pose (bone translations), within **150–215 cm**. Outside that range (giant or non-human designs), create a compatible skeleton plus a retargeter and flag it at intake.

## Animation sources
- `SKEL_Fighter` is marked **compatible** with `SK_Mannequin`: Mannequin clips can preview and play on fighters directly.
- For baked, proportion-correct clips, use `/Game/Characters/_Shared/Rigs/RTG_Mannequin_To_Fighter`. Ops: Pelvis Motion → FK Chains → **Blend to Source (legs = 1.0, arms = 0)** → Run IK Rig → Root Motion → Remap Curves. Legs are blended to the source so feet stay planted; arms stay FK so each fighter keeps their own reach.
- Measured foot slide on the reference mesh (`Tools/ue/out/retarget_report_SK_FighterRef_F.json`): **≤ 1.8 cm** on idle, jog, walk L/R and a root-motion attack (spec limit 2 cm).

## Rebuild
```bash
blender -b --factory-startup --python Tools/blender/build_fighter_skeleton.py -- Tools/ue/out/SKM_Quinn_Simple.fbx ArtSource/Shared/FighterSkeleton
UnrealEditor-Cmd Game/XOX.uproject -run=pythonscript -script=Tools/ue/import_fighter_skeleton.py
UnrealEditor-Cmd Game/XOX.uproject -run=pythonscript -script=Tools/ue/build_retargeter.py
```
Changing this standard after the pilot requires a new OpenSpec change (it affects every animation).
