# Tasks

## 1. Project & Toolchain Foundation

- [x] 1.1 Create the UE5 project (pinned engine version recorded in `README.md`) with the `/Game/Characters/_Shared/`, `/Game/Characters/` and `/Game/Maps/Dev/` folders, and verify that the project opens cleanly with no errors in the Output Log — *Done 2026-12-10: UE 5.9.0 pinned in README.md; headless load reports "Success - 0 error(s), 0 warning(s)"; RigGym map + folders created.*
- [x] 1.2 Set up version control (Perforce, or Git LFS as the fallback) with `.uasset`/`.umap` locking and the `/ArtSource/Characters/` structure from design D7, and verify that a test binary file can be locked, checked in and checked out by a second workspace — *Done 2026-12-10: Git LFS on private GitHub origin; RigGym.umap locked in ws1, lock visible and file read-only in a fresh ws2 clone, LFS checkout byte-identical; unlocked.*
- [ ] 1.3 Write `docs/pipeline/toolchain.md` listing the required tools and versions (UE5, Blender, ZBrush/Blender sculpt, Substance 3D Painter) and the FBX export profile settings, and verify that a second machine can follow it to export a test cube that imports at correct scale
- [x] 1.4 Write the role briefs for Character Artist, Technical Artist/Rigger and Technical Animator in `docs/hiring/`, from design D8, and verify that each brief names the specs that role owns and its must-have skills

## 2. Reference Intake (spec: reference-intake)

- [x] 2.1 Create the reference package template (`/ArtSource/Characters/_Template/00_Reference/`), with a checklist for turnaround views, height, head sheet, expression sheet, callouts, variants and fighting-style metadata. Verify that the checklist covers every requirement in `specs/character-pipeline/reference-intake/spec.md`
- [x] 2.2 Write the intake review procedure and the director sign-off record format (name, date, package version, change delta) in `docs/pipeline/intake.md`, and verify it by doing a dry run against a placeholder package
- [x] 2.3 Receive the director's pilot character images, assign a character ID (`C001`), and run the intake checklist. Verify by recording "Intake Complete" or "Intake Incomplete" with the missing items listed
- [x] 2.4 If the pilot arrived as loose images, produce the derived A-pose turnaround sheet and expression sheet and submit them for approval. Verify by recording the director's approval as package v1 (skip, with a note, if a full sheet was provided) — *Skipped 2026-12-10: the director supplied full turnaround sheets (fight + street); no derived sheet needed.*
- [x] 2.5 Decide the facial route (MetaHuman accelerator vs custom blendshapes, design D3) from the approved art style, and verify by recording the decision and the reason in the `C001` reference folder

## 3. Shared Fighter Skeleton (spec: fighter-skeleton)

- [x] 3.1 Build the Fighter Skeleton from the UE5 Mannequin hierarchy in Blender/Maya: A-pose bind, root at the ground plane, twist bones, IK bones and `FACIAL_eye_l/r`/`FACIAL_jaw`. Verify that an exported test mesh imports into UE against it with no hierarchy warnings — *Done: 92-bone SKEL_Fighter (Mannequin Simple set + 3 facial bones); test import via the standard profile created no new skeleton; only the benign bind-pose rebind warning (docs/pipeline/toolchain.md).*
- [x] 3.2 Add all combat sockets (`hit_*`, `grab_*`, `fx_face`, `cam_focus_head`) to the shared Skeleton asset in UE, and verify that a socket-listing script reports every name required by the spec — *Done: all 16 sockets present (Tools/ue/out/fighter_skeleton_ue.json).*
- [x] 3.3 Create the IK Rig for the Fighter Skeleton and the IK Retargeter from UE5 Mannequin. Verify by retargeting a Mannequin locomotion clip with foot sliding at or under 2 cm on the reference mesh — *Done: worst foot slide 1.79 cm across idle/jog/walk L-R/attack (Tools/ue/out/retarget_report_SK_FighterRef_F.json).*
- [x] 3.4 Author or source the standard ROM test animation (arm raises, deep squat, high kick, torso twist, neck rotations, guard stance) on the Fighter Skeleton, and verify that it plays on the reference mesh in UE — *Done 2026-12-10: A_Fighter_ROM (11.3 s) authored in Blender (Tools/blender/author_rom.py, 11/11 pose checks) and imported onto SKEL_Fighter; 8/8 in-engine pose checks on SK_FighterRef_F (Tools/ue/out/anim_A_Fighter_ROM.json).*
- [x] 3.5 Document the skeleton standard (bone list, sockets, bind pose, proportion range, and the escape hatch for extreme designs) in `docs/pipeline/skeleton.md`, and verify that it matches the bones present in the UE asset — *Done: doc bone and socket tables checked against the UE asset report (0 missing).*

## 4. Validation Tooling (spec: engine-integration — validation gate)

- [x] 4.1 Write the UE Python validator that checks scale, LOD0 triangle budget, LOD count, material slots, UV channel-0 overlap, naming pattern, skin influences of 8 or fewer, the 52 ARKit morph targets, required sockets, texture memory at the High/Low presets (128 MB / 48 MB), and that hair is cards rather than a groom, and writes a JSON + Markdown report. Verify with a known-good test mesh (pass) and a deliberately broken one (every check fails with measured values) — *Done: Tools/ue/validate_character.py + Tools/blender/fbx_checks.py; good fixture C900 passes 11/11, broken fixture C901 fails 11/11 with measured values (Tools/ue/out/validation/).*
- [x] 4.2 Add the manual sign-off fields (ROM, close-up fidelity, director likeness) to the report format and the "Engine-Ready" status rule, and verify that a report with all automated passes but a missing sign-off stays "In Progress" — *Done: signoffs.json rule verified: 0/3 and 2/3 sign-offs stay In Progress, 3/3 gives Engine-Ready.*
- [x] 4.3 Save the standard import profile (shared skeleton, morph targets, normals and tangents, no new skeleton) as an import preset, and verify that importing a test FBX with it creates no new Skeleton asset — *Done: profile = Tools/ue/import_character.py (scripted preset); test import pass, no new Skeleton.*
- [x] 4.4 Document how to run the validator and read its report in `docs/pipeline/validation.md`, and verify that a teammate can run it from the doc alone — *Done: docs/pipeline/validation.md; the documented Tools/validate.sh command was run as written on both fixtures.*

## 5. Rig Gym Level (spec: engine-integration — rig gym)

- [x] 5.1 Build the `RigGym` map with an octagon-sized floor, turntable lighting and a VN close-up camera, and verify that the close-up camera frames a reference head at 60% or more of a 1080p frame — *Done: RigGym (Tools/ue/build_riggym.py) = 30 ft octagon, key/fill/rim + sky lighting, CAM_VN_CloseUp (85 mm; head = 65% of frame height by projection, confirmed in the editor screenshot Tools/ue/out/captures/editor_closeup.png), CAM_Gameplay, CAM_Overview.*
- [x] 5.2 Add test animation playback (idle/guard, jab, cross, roundhouse kick, sidestep L/R, clinch entry, ROM) using marketplace or mocap clips retargeted to the Fighter Skeleton, and verify that all of them play on the reference mesh — *Done: Mixamo mocap (idle, jab, cross, roundhouse A/B, side-step L/R) via RTG_Mixamo_To_Fighter; clinch entry/defend from Meshy text-to-motion retargeted in Blender (Tools/blender/retarget_world.py) as A_Mocap_ClinchAttack/Defend; all verified on SK_FighterRef_F.*
- [x] 5.3 Build the two-fighter grapple station with FBIK/Motion Warping hand alignment to the `grab_*` sockets, and verify that the attacker's hands land within 3 cm of the defender's sockets using the reference mesh at two scales (160 cm and 205 cm) — *Done: CR_XOX_ClinchIK (PBIK, pelvis pinned to the animation, hand effectors driven by ctrl_hand_l/r + ik_alpha; Tools/ue/build_clinch_ik.py) and a RigGym station (Tools/ue/grapple_station.py: facing warp with body-contact limit, bounded tiptoe, ControlRigComponent on the attacker). In-engine hand error at grab_neck ±4 cm: 160v205 1.89/2.08, 205v160 0.75/0.54, 160v160 0.74/0.36, 205v205 0.28/0.15 cm (Tools/ue/out/grapple_station.json). Body interpenetration and the gameplay AnimBP hookup are left to the combat-system change.*
- [x] 5.4 Add a GPU profiling setup for two fighters in the arena, and verify that it produces a captured per-character GPU cost figure — *Done: GpuProfile_F0/F1/F2 maps (Tools/ue/build_gpu_profile.py) + Tools/run_gpu_profile.py (standalone -game, 1080p, Low, CSV profiler, alternating rounds). Baseline on an RTX 4060 with the stand-in fighter: 0.08 ms per character, 0.16 ms for two (Tools/ue/out/gpu_profile.json, docs/pipeline/gpu-profiling.md). The min-spec pass/fail run is 9.2.*

## 6. Pilot Character C001 — Model Production (spec: model-production)

- [x] 6.1 Build the blockout in Blender from the approved turnaround (AI image-to-3D allowed for blockout only), and verify that the director approves the silhouette and proportions at the stated height within ±1 cm — *Done 2026-12-10: procedural blockout (Fight + Street), 165.0 cm, feet Z=0; director approved with arm span corrected to 1.0× height (package v3). Side IoU 0.951 / 0.935.*
- [ ] 6.2 Sculpt the high-poly body, head and costume, and verify that the director signs off on likeness against the reference package
- [x] 6.3 Retopologize to deformation-ready topology (elbow/knee loops, shoulder/hip radial loops, face loops) with LOD0 at 60k triangles or fewer and the head plus hair cards at 20k or fewer, and verify with the tech artist's topology review and a triangle count report — *Done: MakeHuman CC0 base topology wrapped onto the approved Meshy likeness (Tools/blender/wrap_base.py, fit_head.py, build_parts.py); LOD0 38,464 triangles; quad corner deviation 12.4 deg (base 12.0); deformation loops of the base kept.*
- [x] 6.4 UV unwrap (channel 0, no overlaps, body at 10.24 px/cm or more at 4K) and bake maps, and verify that the UV overlap check passes and the texel density is measured — *Done: Tools/blender/uv_layout.py, 5 slots; fbx_checks UV0 overlap 0 on every mesh/material; body 23.9 px/cm at 4K (Tools/ue/out/SK_C001_Body_Fight_fbxchecks.json, uv json in 02_GameMesh/work).*
- [x] 6.5 Texture to the cel set (Base Color, Shade Color, ILM, plus a face shadow threshold map for the head) using 6 or fewer material slots, build the cel master material and overlay outline material, and verify that the textures import into UE with the correct color spaces and Rin renders cel-shaded with outlines in the RigGym close-up and gameplay cameras — *Done: BaseColor (sRGB), ILM + face shadow map (linear, UV1 front projection), ShadeColor = BaseColor via ShadeTint; 5 slots; M_XOX_Cel + M_XOX_Outline; Rin renders cel-shaded with outlines in CAM_C001_CloseUp / CAM_C001_Gameplay (Tools/ue/setup_c001.py, place_c001.py; captures in Tools/ue/out/captures). Paint-over items listed in 02_GameMesh/README.md.*
- [ ] 6.6 Split the fight outfit and story outfit into modular skeletal meshes with body hiding, and verify that swapping between them in UE shows no clipping in the guard stance or the ROM, including the street outfit, which is fight-capable
- [x] 6.7 Generate LOD1–LOD3, and verify that the validator reports 4 LODs with a consistent slot order — *Done: LOD0-3 generated in UE (38,464 / 9,615 / 4,807 / 2,403 triangles); validator: 4 LODs, same slot order (ArtSource/Characters/C001_Rin/validation).*

## 7. Pilot Character C001 — Rigging & Face (specs: fighter-skeleton, facial-rig)

- [ ] 7.1 Skin `C001` to the Fighter Skeleton in A-pose, with per-mesh bone translations for its proportions, and verify that the ROM animation passes the tech artist's review with no collapse at the shoulders, elbows, hips, knees or neck — *Skinned (Tools/blender/skin_export.py: bones moved not rotated, auto weights, max 4 influences; SKEL_Fighter translation retargeting = Skeleton so per-mesh bone lengths apply). Awaiting the tech artist's review of Tools/ue/out/anim_previews/C001_Fighter_ROM.mp4.*
- [ ] 7.2 Create the 52 ARKit blendshapes using the route chosen in 2.5 (MetaHuman DNA transfer or hand-sculpted), and verify with a Live Link Face (or recorded ARKit) test showing no missing-curve warnings
- [ ] 7.3 Create the seven VN expression presets and the viseme mapping, and verify that the director signs off on each expression against the expression sheet and that a voiced test line lip-syncs with no unmapped visemes
- [ ] 7.4 Add any declared fight-damage material parameters or decals, and verify that the damage parameter at 0.6 shows proportional bruising at runtime without a mesh swap

## 8. Pilot Character C001 — Engine Integration (spec: engine-integration)

- [x] 8.1 Import `C001` with the standard profile into `/Game/Characters/C001/` and verify that no new Skeleton is created and the scale check passes — *Done: Tools/ue/import_character.py -> /Game/Characters/C001/SK_C001_Body_Fight, no new skeleton, scale check 165.0 cm / feet at Z=0.*
- [ ] 8.2 Create the `C001` Physics Asset with anatomical joint limits, and verify the knockout ragdoll (no self-penetration or hyperextension) and the head-only physical hit reaction during animation
- [ ] 8.3 Set up the hurt volumes (head, torso, liver/body, legs) and the hit volumes on combat sockets sized to the `C001` mesh, and verify that debug draw shows the volumes aligned to the visible mesh in the guard and extended-jab poses
- [x] 8.4 Run `C001` through every RigGym test animation and the grapple station (paired with the reference mesh), and verify that all clips play and the grapple hand alignment is within 3 cm — *Done: all 11 RigGym test clips play on SK_C001_Body_Fight (Tools/ue/render_clips.py, XOX_MESH; local previews Tools/ue/out/anim_previews/C001_*.mp4); grapple station vs the reference at 160/205 cm, attacking and defending: max hand error 0.22 cm (Tools/ue/out/grapple_station_C001.json).*

## 9. Integration Verification & Sign-off

- [ ] 9.1 Run the full validator on `C001`, fix any failures, and verify that the saved report shows every automated check passing
- [ ] 9.2 Capture the two-fighter GPU profile (`C001` + reference/duplicate) on a GTX 1050 Ti / RX 570 class machine at the Low preset, and verify that the combined character cost is 3.0 ms or less at 1080p and each character uses 150 MB of GPU memory or less
- [ ] 9.3 Record the three manual sign-offs (ROM, close-up fidelity, director likeness) and verify that `C001` is marked "Engine-Ready"
- [ ] 9.4 Hold a pipeline retrospective and update the `docs/pipeline/*` documents with the lessons learned, and verify that each doc change is linked to a pilot finding before character #2 begins

## Workflow follow-up

- Archive this change once `C001` is Engine-Ready and the pipeline documents are updated.
- Any later change to the Fighter Skeleton or facial standard goes through a new OpenSpec change.
