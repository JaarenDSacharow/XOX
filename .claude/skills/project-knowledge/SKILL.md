---
name: project-knowledge
description: Project map and current handoff for XOX (UE 5.9 anime/cel MMA fighter + visual novel). Read at the START of every XOX session, before writing code, running tools or proposing architecture, and whenever unsure what is built, what is in progress, or where the plan lives. Points to the OpenSpec plan (the source of truth) and records where work stopped.
---

# XOX: project knowledge

XOX is a 3D MMA-style fighter combined with a visual novel, built in **Unreal Engine 5.9** with an anime / cel-shaded look. The user is the **director**. Claude acts as senior game designer / technical artist and implements the plan.

## Where the plan lives (source of truth)

All planned work is tracked in OpenSpec. Read these before starting:

- `openspec/changes/character-art-to-rig-pipeline/`: the active change.
  - `proposal.md`: why.
  - `design.md`: decisions.
  - `specs/`: requirements.
  - `tasks.md`: the checklist, where `[x]` = done. Task notes in *italics* record how each was done.
- Progress: run `openspec instructions apply --change character-art-to-rig-pipeline --json`, or use the `openspec-apply-change` skill.
- `docs/pipeline/*.md`: the pipeline docs (intake, skeleton, toolchain, validation, gpu-profiling).
- `ArtSource/Characters/C001_Rin/02_GameMesh/README.md`: how Rin's game mesh was built (milestones M1 to M5) and the paint-over list.

If this file and `tasks.md` disagree, `tasks.md` wins. Update the handoff below at the end of a session.

## Director decisions

These are not obvious from the code:

- Pilot character: **C001 Rin Kawamura**, 165 cm.
- Minimum spec: GTX 1050 Ti / 2 GB VRAM. Keep it lean. Lip-sync is automatic.
- Damage states: bruising, cuts, redness. The street outfit is fight-capable.
- Rin's game mesh is built by Claude from the approved Meshy likeness. MakeHuman CC0 base topology is wrapped onto it. An artist only reviews and paints fixes.
- Meshy credits are limited (about 3,350). **Propose any paid Meshy run before spending.**
- Git: LFS on a private GitHub repo. Claude may commit and push to `origin` without asking.

## Working conventions

- **LFS locks:**
  - `.uasset`, `.umap`, `.fbx` and `.blend` are lockable and read-only until locked. Run `git lfs lock <file>` before writing and `git lfs unlock` after committing.
  - **Close the Unreal editor before running UE commandlets.** An open editor holds the asset files, so saves fail with Windows error 32.
  - **UE saves to a read-only asset fail silently.** A commandlet import "succeeds" in memory and the file on disk stays stale. This happened to C001 on 2026-12-11. After any UE write step, check that the `.uasset` modification times changed (`find ... -newer <stamp>`) before rendering or reviewing.
- **Storage:** generated images, MP4s and Meshy GLBs stay local-only in git-ignored `work/` and `Tools/ue/out/anim_previews/` folders. Don't commit them.
- **Blender 5.3.1:** `%LOCALAPPDATA%\Programs\blender-5.3.1-windows-x64\blender.exe`. Scripts live in `Tools/blender/` and run as `blender -b --python <script> -- <args>`.
- **UE headless:** `UnrealEditor-Cmd.exe Game/XOX.uproject -run=pythonscript -script=<Tools/ue/...py> -unattended -nosplash -nopause`.
  - Add `-AllowCommandletRendering` for material and texture work.
  - In Git Bash, set `MSYS_NO_PATHCONV=1` so `/Game/...` paths survive.
- **UE renders and previews:**
  - Use the full `UnrealEditor.exe -ExecCmds="py Tools/ue/render_clips.py"`.
  - Environment: `XOX_CLIPS`, `XOX_MESH`, `XOX_PREFIX`, `XOX_CAM_DIR` (front view: `0,1,0.12`).
  - Then run `python Tools/encode_clips.py --keep` to write MP4s to `Tools/ue/out/anim_previews/`.
- **FBX import:** uses the legacy importer (`XOX_LEGACY_FBX=1`, the default in `import_character.py`).
- **Retargeting:** Unreal's Python can't set SKEL_Fighter's translation retargeting modes. They are set by hand in the editor and only verified by `Tools/ue/set_retarget_modes.py`.
- **C001 game mesh pipeline:**
  - Blender scripts in order: `wrap_base` → `fit_head` → `build_parts` → `uv_layout` → `bake_textures` → `pose_to_bind` → `skin_export` → `make_correctives` → `make_face_shapes` (writes the game FBX last) → `make_damage_masks` (face damage/emotion masks) → `make_paintover_kit` (artist paint-over data); then `python Tools/paintover.py kit` (only after a re-bake or mesh change: refreshes the PSD guides, keeps the paint) and `python Tools/paintover.py apply` (`setup_c001` refuses stale paint).
  - Then UE: `import_character` → `setup_c001` → `bake_corrective_curves` → `validate_character` → `place_c001` → render.

## Handoff (2026-12-20, live story bouts Phase 6)

All Phase 6 engineering tasks done. Play StoryReader. Enter confirms the encounter, travels to
FootworkDrill and starts Red vs Standard. Enter or gamepad Start on the result card saves the
scoped report and returns. Backspace abandons without awarding an outcome. Reopening the
encounter creates a fresh attempt. StoryReader ignores input through the initial travel frames
and requires release. Keep XOX_LastBout for standalone only. See docs/story-reader.md for
save fields, recovery and tests. The Studio rehearsal continues to simulate fights.

Verified in PIE with deterministic trauma through actual stoppage logic, confirmed map travel
for RED KO, WHITE KO and double stoppage, and compared aftermath through the ending against
Studio. Reloaded all four changed assets and repeated abandonment, fresh ID and loss.
verify_handoff.py passed 20 cases including both perspectives and interrupted return saves.
verify_story.py passed eight routes / 104 checkpoints. Standalone verify_match.py passed.
White is a report fixture only. The live pilot uses Red and the training club setup.

Open /Game/Story/StoryReader and Play. See docs/story-reader.md for controls, import, rollback,
test and rebuild. The checked-in sample uses BP_Book_d7623e045972, a data-only child of
BP_StoryHUD. BP_StoryMode picks the book. Editor import uses Tools/ue/import_story.py and
story_stage.mjs with the shared validator. The map uses a Canvas HUD like the combat project.
Save slots XOX_Story_v1_A/B are separate from XOX_LastBout. The reader and driver share
BP_StorySave. Keep bout_entry.dsl and story_bout.dsl in the graph rebuild sequence.

Fixed Studio repeating a conditionally visible beat after skipping a hidden one. Redeployed XOX.
61 tests, emulator and live smoke passed. verify_rejection preserved all Story asset bytes.
verify_story.py passed 104 checkpoints across eight paths in PIE, including incompatible and
partial saves. Injected Enter, gamepad D-pad and south button, held inputs and R at ending.
Standalone 1080p screenshots in Tools/ue/out/StoryReader.png and StoryWrap.png (test dialogue).

Phase 4 deployed. Rehearse or preview a fight result, submit immutable snapshots, request changes,
approve as director and freeze up to eight projects per release. See README for reproduction.
The SHA-256 version covers the validated playable JSON. Recheck on download. Keep reviews and
releases separate from editable heads. New choice bindings persist by chapter and option ID.
Old ambiguous shared flags may need author review. Existing drafts were not rewritten.
The director integrated Hermes via Molly. Keep the always-visible Tutorial button, tutorial.json
targets, Firestore help rules and narration working. The shared molly/tutorial.js comes from
school-info-app. Added story-rehearse and story-review with text fallback pending narration.
58 tests passed and npm run verify exercised demo artist/director Chrome contexts, Molly, all
workflow controls, denied artist approvals and release tampering. Hosted files matched dist.
Anonymous reads were denied and Google redirect passed. No live drafts or memberships changed.

The director paused texture work and requested branching chapters with playable defeat paths and
placeholder art and dialogue. The artist is remote and will write the script. Chapter Studio must be
hosted from the first release. See openspec/changes/visual-novel-framework/ for the validated proposal,
four capability specs, design and tasks. 18/20 done. Only remote acceptance 1.4 and 4.4 remain. XOX staging is live at
https://xox-chapter-studio-8f27.web.app/ on a separate free Firebase project, Standard DB nam5.
Director only by request. The director will add the artist later. Do not provision additional members.
See Tools/ChapterStudio/README.md for invitations, backup, recovery and deploy. Build, emulator
and two headless browser contexts passed. Live smoke checks stop at the Google redirect.
Director confirmed sign-in. 1.4 awaits the two-machine artist check. Keep Fog's project and data untouched.

Phase 2 adds the browser-compatible story modules in Tools/ChapterStudio/story and a noncanonical
two-chapter example under Story. See Story/README.md. In Tools/ChapterStudio run npm run build,
npm test (42 passed) and npm run check:story (0 errors, 18 expected placeholder warnings).
Phase 3 deployed the writer workspace and in-app guide under the live stage. Structured projects
use compact v1 backups in the existing revision body (100,000 characters). Legacy drafts remain
editable with a scene-based copy option. Import makes a separate draft. Keep private data out of dist.
45 tests passed. npm run verify exercised Chrome with demo Firestore including editing, map links,
diagnostics, offline backup and recovery in a fresh context. node test/live.mjs matched all three
hosted files to dist and checked signed-out access and redirect. No live signed-in edits were made.
4.4 still requires a remote artist walkthrough with both development workstations offline.

### Hybrid MMA combat Phase 8

The director chose simulation-led MMA with accessible inputs, occasional committed finisher voice cues
and paired anime reaction portraits on major hits. See `openspec/changes/hybrid-mma-combat/` for the
eight capabilities, initial tuning proposals and standalone task list. 16/17 tasks done.
8.3 still needs a Low 1080p run on the minimum GPU. The character pipeline remains separate at 32/41.

See docs/combat/matches.md for Phase 8 controls, SaveGame fields, build and performance notes.
FootworkDrill starts in training. Enter starts, continues and replays, Tab pauses, Backspace returns to training.
BP_DrillMode selects BP_DrillHUD. Continue saves BP_BoutResult in XOX_LastBout once per bout.
The VN scene now lives in its own map. All nine synchronous combat suites passed after reload, including verify_match.py.
Task 8.3 follow-up: Tools/run_bout_profile.py now captures live ticks 61–600 or until a finish.
The RTX 4060 timed pass measured 1.51 ms median and 2.04 ms p95 with zero missed frames.
The warm-up missed the first frame (23.45 ms). verify_match.py passed again after reload.
Only an RTX 4060 is available locally. No minimum-spec capture found. See docs/combat/matches.md
for --analyze with a transferred CSV and matching log. Local HUD image in Tools/ue/out/anim_previews/Phase8Bout.png.

See docs/combat/opponents.md for Phase 7 controls, replay and rebuild. F cycles the AI levels,
C records and loops, X rewinds, Z returns to neutral. RestartFight calls ForgetPartner to reset plans,
seed and playback. PartnerTick advances only during live combat.
The saved FootworkDrill passed verify_partner.py and the prior seven synchronous suites after reload.
Both 48-tick replay traces matched exactly. Reaction floors were 24/16/10 ticks, with a six-tick
decision interval. Partner shortcuts were tested via PIE console key events. Difficulty tuning awaits play feedback.

See docs/combat/grappling.md for controls, paired inputs and rebuild. ReleasePair is the cleanup hook for the future clock.
Outcome 6/7 means Red/White submission win. Both roles passed hand checks on scaled Rin meshes
with maximum error under 0.1 cm. The hold uses baked IK and the transitions are prototype poses.
The saved map passed verify_grapple.py, verify_grapple_poses.py and the prior synchronous suites.
Local captures in Tools/ue/out/anim_previews are Phase6Clinch.png and Phase6Guard.png.

### Phase 5 fighter simulation

Read docs/combat/striking.md for rebuild order. Stamina now uses doubles. ResolveOutcome checks
both sides after trauma, freezes on KO/TKO/draw and assigns one result. R restores the drill.
Integrate paired actions before ordinary strikes and clear the pair on stun, stoppage or reset.
verify_simulation.py replays 100 ticks. verify_drill_physics.py checks 22 joints during an actual
fall. Both passed after reload along with the previous suites. The editor's 3 fps background throttle
distorts physics. The checker temporarily lifts it. Tighter KO limits apply only to the drill instances.
Keep the shared art physics review pending. Local captures under Tools/ue/out/anim_previews are
Phase5Before.png, Phase5After.png, Phase5KO.png and Phase5Draw.png.

### Phase 4 defense

Read docs/combat/striking.md for defense and rebuild order. Use fresh Contact and Dealt after Resolve
for trauma. Damage remains a raw tally. Guard uses shared stamina. Slip uses a mesh lean with live
hurt components and needs foot planting polish. Space/Ctrl+Space guard, Q+A/D slip, T cycles White
guard and 1–5 request attacks. verify_defense.py and all prior combat suites passed after map reload.
Local shots are Tools/ue/out/anim_previews/Phase4Guard.png and Phase4Slip.png.

### Phase 3 striking

Read `docs/combat/striking.md` before editing BP_Footwork. Both sides share generated strike logic.
Red uses J/I/Shift+J/K/L, Ctrl for low. Voice is temporary offline TTS.
Hook uses an adapted jab. The contact paths depend on Rin's skeleton and the drill atlas.
BeginPlay must bind both sets of hurt components after construction. Static map references were
lost on reload. Tests passed after switching maps and returning. See local Phase3Impact.png in
Tools/ue/out/anim_previews. Guard resolution now runs before scoring and clean chain credit in FightStep.

### Phase 2 camera

FootworkDrill now tracks the pair. P previews a synthetic major hit, M toggles reduced motion,
O toggles portraits and R resets the cooldown. Resolved strikes now call NotifyImpact.
Keep the portrait plane collision disabled or it will obstruct the camera sweep. Tests passed in
PIE after map reload, including 120 framing fixtures and a 120-tick comparison across three modes.
GroundView uses test bounds until grappling exists. Local captures in Tools/ue/out/anim_previews
are ImpactPreview.png and CameraRopes.png. See docs/combat/footwork.md for rebuild order.

### Phase 1 controller

Play `/Game/Maps/Dev/FootworkDrill` with one player. Red starts on screen left, W/S advance or retreat,
A/D circle, R resets. Pad left stick and View also work via Unreal input injection. Physical pad untested.
Read `docs/combat/footwork.md` for tests, rebuild, raw left stick config and locks. See the local
`Tools/ue/out/anim_previews/Footwork.png` for the PIE start shot. Both fighters use the idle loop.
Expect foot sliding. No attack logic yet. Never remove the 1.5 mm floor
clearance without retesting horizontal sweeps. Saved assets passed a cold-load test after reboot.

### Training Club

Tutorial venue in `/Game/Maps/Dev/TrainingClub`. Start_Red and Start_White are facing TargetPoints at
X ±112 cm. Traces from each confirmed Z=0 canvas, fixed ring boundaries at X/Y ±300 cm and clear centre.
The bags and clocks are set dressing. Tutorial logic, interactive ropes and profiling are still open.
Lock TrainingClub.umap, SM_XOX_TrainingClub.fbx, SM_XOX_TrainingClub.uasset and M_XOX_TrainingClub.uasset
before rebuilding. Run Tools/blender/build_training_club.py in Blender (Windows Impact font), then
Tools/ue/build_training_club.py in UE with saved levels. Material code is Tools/ue/training_club.ush.
Run Tools/ue/capture_training_club.py and encode_captures.py on local XOX_{Club,Gym,Training,Drills,Ropes,CornerPad}.png
in Tools/ue/out/anim_previews/arena/. TrainingClub.blend there reopened with 14 objects, 68,586 triangles.
Character checklist unchanged.

### Ashland Night

Street arena preview in `/Game/Maps/Dev/AshlandNight`. Fictional block with a procedural cel material
(`Tools/ue/ashland.ush`, fixed at world origin). UE traces confirmed road Z=0, curbs at Y ±630 cm,
parked car boxes at ±412 cm and clear centre. Street ends remain open. No match logic or GPU profile.
Lock AshlandNight.umap and Arena/Dev SM_XOX_Ashland.fbx, SM_XOX_Ashland.uasset and M_XOX_Ashland.uasset
before rebuilding. Run Tools/blender/build_ashland.py in Blender (Windows Impact font), then
Tools/ue/build_ashland.py in UE with levels saved, then Tools/ue/capture_ashland.py and encode_captures.py
on XOX_Ashland, XOX_Motel, XOX_Block and XOX_Street PNGs in Tools/ue/out/anim_previews/arena/.
Local Ashland.blend there reopened successfully (22 objects, 167,543 triangles). Character tasks unchanged.

### Forum arena layout

Open `/Game/Maps/Dev/ForumPreview` for the venue. RigGym is unchanged. The new surround is visual only
(no collision, spectators or live video). The board uses a still of Rin. Blender verified 32 objects,
129,592 triangles and 2,192 seats. No min-spec benchmark yet. Character checklist unchanged.

Rebuild with Blender background `Tools/blender/build_forum.py`, then UE `Tools/ue/build_forum.py`
with all levels saved. Lock ArtSource/Arena/Dev/SM_XOX_Forum.fbx, the ForumPreview map and Arena/Dev
SM_XOX_Forum, M_XOX_Forum, M_XOX_Board and T_XOX_Board before rebuilding. The existing board texture
is reused. Initial source was the local closeup_Expr_Angry.png. Run capture_octagon.py in ForumPreview
and encode_captures.py on XOX_Forum.png, XOX_Balcony.png and XOX_Floor.png. These and Forum.blend
are local in `Tools/ue/out/anim_previews/arena/`. Blender's thumbnail cache warning did not affect the file.

### RigGym octagon skin

Applied procedural cel materials to the existing floor and fence mesh slots in `/Game/Arena/Dev`.
The graphics assume the original axis alignment and scale. Geometry and collision are unchanged.
Lock both SM_Octagon meshes and M_XOX_Canvas / M_XOX_Cage before running `Tools/ue/skin_octagon.py`.
Run `Tools/ue/capture_octagon.py` in RigGym, then `Tools/encode_captures.py` on the three local
`Tools/ue/out/anim_previews/arena/XOX_*.png` files. Visual review pending. Character checklist unchanged.

### Codex onboarding

Reviewed the handoff against OpenSpec and the saved validation report. No development or sign-offs this session.
The path in AGENTS.md is missing locally. The local Codex copy under `.agents/skills/project-knowledge/`
stops on December 12. Use the December 14 notes below and `tasks.md` for current progress.
The December 13 fight mesh report passed 11/11 automated checks before the hood changes. Task 9.1 remains open.

Codex verified Blender 5.3.1 background Python (`bpy`) at `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`.
Use this path when the sandbox blocks the LocalAppData installation.

### December 14 — street outfit complete, rebuilt hood ready for review

**Progress:** 32 of 41 tasks done. Awaiting the director's review: 8.2 physics asset (knockout and hit reaction pass),
7.2 ARKit shapes and 7.3 expressions + visemes + lip-sync (both technically complete, see below), the rebuilt hair
(below) and the look of the 7.4 damage/emotion masks. Open: 1.3 second-machine toolchain check; 6.2 likeness
sign-off; 9.x sign-offs. No LFS locks are held.
**Next:** the director will revisit the rebuilt street hood (commit `bc96f2e`; review
`Tools/ue/out/anim_previews/C001_StreetHood_{Back,Side}_*.mp4`, `C001_StreetHood_{Back,Side}_review.png`,
`C001_StreetHood_neck_close.png`; known: one tiny skin spot at the rim in the cross punch's hardest head turn, the
ROM arms-overhead poses push the hoodie shoulders into the hood's sides). Otherwise act on notes, the open items
above, or on the line artist's paint-over when it comes back (`python Tools/paintover.py apply`, review
`work/paintover/*_after_*.png`, then `setup_c001`; he works in ibisPaint X: ask for one PSD back first and check it
applies). Remaining close-up problems (2)-(5) below are still open.

### Task 6.6 street outfit (2026-12-14): done (S1-S5 + texture cleanup + S6 hood physics) (director: S1 look acceptable, build a real hood)

Decisions taken (defaults, report to the director): source = the existing street Meshy model
(`01_Blockout/meshy/work/C001_Street_meshy_v2.glb/.blend`, local; no new credits); it already lines up with the game
body's T pose within ~0.3 cm (same head, same blockout fit), so no alignment step. Gloves and choker are the same in
both outfits and stay in the body mesh. The sports top is painted on the body (shared). One street skeletal mesh
(hoodie + pants + shoes) with ONE material slot (body 5 + 1 = 6, the 6.5 limit). Body hiding: planned as a body
variant (covered faces deleted, same skeleton/weights/morphs, swapped with the outfit), not a masked material.
- S1 `Tools/blender/build_street_outfit.py -- <work>/C001_Fight_baked.blend <C001_Street_meshy_v2.blend> <work>
  C001_Street` (~1 min): hoodie and pants are COPIES OF THE BODY FACES they cover, pushed out onto the Meshy garment
  surface (rays along the body normal from 3 cm inside, hoodie 6 cm; first outward-facing hit on that garment's
  colour class; hoodie front torso also tries a straight-forward ray: the open lapels hang past the abdomen), relaxed
  + reprojected, 0.4-0.5 cm clearance, hoodie kept 0.5 cm outside the pants. Each garment vertex keeps `body_index`
  (attribute), so it inherits that body vertex's skin weights (and can drive the body hiding). Pants are filled up to
  the waistline under the hoodie (Meshy has no pants surface there). Shoes: the body feet (< 12 cm) capped,
  voxel-remeshed + smoothed into closed volumes, pushed out onto the Meshy sneaker, decimated to 2,400 tris.
  Colour classes: hoodie pink (the top's stripe is more saturated, sat > 0.47 and hue < 339.5), pants grey with a
  blue cast (sat ~0.06), shoes neutral (sat < 0.04 below 16 cm).
  Output (local): `02_GameMesh/work/C001_Street_T.blend` (objects C001_Street_Hoodie/Pants/Shoes, vertex colour
  `meshy`), `C001_Street_T.json`, renders `C001_Street_T_{front,side,back,34,chest,feet}.png`, review sheet
  `C001_Street_T_sheet.png` (top: Meshy street, bottom: game shells). Triangles: hoodie 3,548, pants 3,204,
  shoes 2,400 = 9,152 (LOD0 with the body 51.6k <= 60k).
- S1 later fixes: hoodie holes filled where the uncovered patch does not reach an opening (shoulder tops); filled
  vertices follow neighbours (no reprojection); despike (offset > 1.2 cm from the neighbours' median); shoulder caps +
  collar become an even 0.8-2.0 cm layer (feathered zone; Meshy unreliable there, and big offsets crumple in the
  bind pose); the open front's edge snapped to Meshy's lapel line (x_edge(z) per side); hoodie offset smoothing 8.
- Hood (director: build a real one; REBUILT 2026-12-14 as the Meshy design's bunched roll): `Tools/blender/xox_hood.py`,
  a 49x22 grid: columns around the neck (theta +-100 from the back, ending in the lapel tops), rows along one profile
  per column relative to the hoodie's collar edge: inner face (stands 3-3.6 cm up from the collar, lining colour),
  a half-roll lip (2.2 cm), outer face down to the bulge (5 cm behind the neck), then a U drape to 121 cm at the back
  (gone by +-66; its rows are cast from the neck centre at falling elevation, solved per column to end at the U's
  height, lifted along the ray: rows never cross; horizontal rays could not follow the shoulder slope), last row a
  1.3 cm hem tuck. Kept outside the hoodie, body (normal push), choker and hair (horizontal rays). S1 builds it in T to
  reserve UV space; S2 rebuilds it on the bind hoodie and UVs it from its own grid (one island: smart-project cut the
  hem into tiny islands and the seam line came out in dashes). Texture: flat hoodie pink, lining colour on the inner
  face + inner half of the lip, seam line (0.62 x pink) on the lower 35% of the last drape row (|theta| <= 62).
  Weights: rim blends toward the nearest neck/head skin's weights (0.55 at the top of the inner face; it tore on hard
  head turns); from the outer lip down the hood copies the hoodie vertex under it (smoothed, its side bands lagged
  the shrugging shoulders and skin came through). 2,016 tris. Bind: hood x hoodie 12, self 12, skin 0.
  Clip check (no physics): skin x hood jab 4, roundhouses 11/54, cross 200, clinch 282/594 (mostly hidden under the
  surface); one tiny skin spot left at the rim side in the cross punch's hardest head turn (UE back view f29).
  Rebuild after any hood change: S1 (`build_street_outfit.py`: the grid's UV space) -> S2 (`outfit_to_bind.py`; lock
  the FBX) -> `Tools/ue/setup_c001_street.py` (in the open editor over MCP, or headless with the editor closed; lock
  the outfit/body/MI/texture/SKEL_Fighter assets) -> re-read the hood's rest Y in spine_05 space and put it in
  `Tools/ue/abp_c001_outfit.dsl` (AngularTarget of hood_03, plus the bone lengths in BoxExtents/LocalJointOffset) ->
  write it over MCP (AnimBlueprintDslToolset.Write), compile, save -> `render_pie.py` side + back sets. Quick Blender
  look: render the A blend's neck from 5 views next to the Meshy model (the sheets above were made that way).
- S2 `Tools/blender/outfit_to_bind.py -- <work>/C001_Street_T.blend <work>/C001_Fight_face.blend
  <C001_Street_meshy_v2.blend> <03_Export>/SK_C001_Outfit_Street.fbx` (~30 s, OPTIX): smart-project UVs per piece,
  join (face attribute `part`), average island scale + pack (23.4 px/cm at 4K, body 23.9); Cycles bake of the
  Meshy BaseColor in T (cage 1.2 / ray 2.5), texels whose colour does not fit their piece -> the piece's median,
  8 px dilation -> `work/textures/T_C001_Street_Outfit_BC.png` (local). T -> bind: body-vertex frames (normal +
  edge tangent), shoes Kabsch per foot (p95 0.24 cm); hoodie relaxed above the chest in bind (6), untangle of faces
  folded against the body (0 left), clearance, hoodie over pants; weights copied from the body vertex (22 groups);
  armature `root`, body FBX settings. Output: `03_Export/SK_C001_Outfit_Street.fbx` (tracked, LFS), local
  `work/C001_Street_A.blend/.json`, renders `work/C001_Street_A_{front,34,back,side}.png`. 10,388 tris (hoodie
  3,632, hood 1,152, pants 3,204, shoes 2,400); LOD0 with the body ~52.9k.
- Still visible: small dark specks of Meshy texture at the collar; the lining is not coloured yet (do it in the UE
  material: back faces, TwoSidedSign); the body foot pokes through the shoe heel (goes with S3's hidden feet).
- S3 `Tools/blender/make_body_variant.py -- <work>/C001_Fight_face.blend <work>/C001_Street_A.blend
  <03_Export>/SK_C001_Body_Street.fbx` (~5 s): the fight body file with body faces deleted where the hoodie/pants hold
  a copy (face key = set of `body_index`) AND every vertex is > 4 cm along the surface from uncovered skin
  (`XOX_BODYCUT_MARGIN`; openings keep a band); lower leg 8-26 cm kept (superseded in S5: none kept now; was: shows through the baggy hem,
  `XOX_BODYCUT_FOOT/LEG`); feet below 8 cm deleted (closed shoes). Same skeleton, weights, 87 shape keys, UVs,
  slots; exports every mesh (gloves, choker, hair, eyes/teeth) like make_face_shapes. Body 26,756 -> 17,530 tris
  (4,613 faces deleted: 2,606 under the garments, 2,007 feet); LOD0 with the outfit 43.6k. 27 kept ankle vertices
  (8-12 cm) sit outside the shoe in bind, under the pants. Local: `work/C001_Street_Body.blend/.json`, renders
  `work/C001_Street_Body_{cut_front,cut_back,cut_side,front,side,low,neck}.png`, sheet `C001_Street_Body_sheet.png`.
  Renders use back faces ON: the cut back view shows the inside of the front.
- S4 (UE, open editor over MCP): `create_cel_materials.py` rerun (M_XOX_Cel gained `UseLining` + `LiningColor`:
  back faces (TwoSidedSign) take the lining colour and the flipped normal; default off), then
  `Tools/ue/setup_c001_street.py` (imports both FBX with the standard profile, T_C001_Street_Outfit_BC,
  MI_C001_Street_Outfit two-sided + UseLining, outline, LOD0-3: outfit 10,388/2,595/1,297/648; street body 33,237 at
  LOD0 incl. hair/gloves, 79 morphs (CS_LegUp_L/R dropped: their skin is gone), the fight physics asset).
  BP_C001_Fighter: component `Outfit` (SkeletalMeshComponent under Mesh, SK_C001_Outfit_Street, hidden), bool
  `StreetOutfit` (instance editable, category Outfit), function `ApplyOutfit` (body asset Street/Fight, outfit leader
  pose = Mesh, visibility = StreetOutfit), called first in the construction script. At runtime: set StreetOutfit then
  call ApplyOutfit. Python can't rerun construction scripts on a spawned actor: `a.call_method("ApplyOutfit")`.
  `render_clips.py`: `XOX_STREET=1` (with XOX_ACTOR_BP) wears the street outfit; the BP's body is read with
  `get_editor_property("mesh")` (get_component_by_class may return the Outfit now).
- S4 review (local): `Tools/ue/out/anim_previews/C001_Street_{,Front_}{Fighter_ROM,LeadJab}/`, sheets
  `anim_previews/C001_Street_keyposes.png` (guard, arms up, arms forward, squat, kick, jab; side over front) and
  `C001_Street_closeup.png`. In UE the pants read charcoal (darker than the Blender renders); BaseTint can lift them.
- S5 `Tools/blender/check_outfit_clipping.py -- <work>/C001_Street_Body.blend <work>/C001_Street_A.blend <work>/clipcheck
  <clip.fbx>...` (~1 min for 10 clips): poses the street body + gloves + outfit with each clip (local bone rotations
  copied 1:1, translations at rest), every 2nd frame: triangle crossings (BVH overlap) garment x skin / glove / other
  garment / itself, skin outside the garment it sits under, folded faces; worst frame per metric rendered
  (`clip_<clip>_<frame>_<metric>_{close,full,fullback}.png`, camera along the garment normal) + JSON. Clips: the ROM
  (`ArtSource/Shared/Animation/ROM/A_Fighter_ROM.fbx`) and the 9 Mocap clips exported from UE (AssetExportTask,
  FbxExportOption export_preview_mesh False) to local `work/clips/`. SKEL_Fighter rest orientations equal C001's.
- S5 found and fixed (in S2/S3): (1) the two baggy pants legs crossed each other 5-7 cm past the midline (S1's
  inner-leg rays went through the other leg and landed on its far side; the clearance then pushed them further):
  S2 now sets inner-facing pants back to 1.5 cm off the skin, relaxes them, and clamps each leg 0.1 cm off the
  midline below the crotch (6 cm under the hip joints; leg side by the body's _l/_r weights: the knees cross the
  midline in bind); (2) the two shoes overlapped ~2.5-3 cm: each moved outward to 0.6 cm off the midline (sorted by
  the foot they came from); pants hems pushed 0.4 cm out of the shoes; (3) kept lower-leg skin poked through the
  pants when the knee bent and showed as specks at the hem: S3 keeps no lower leg now (`XOX_BODYCUT_LEG` 0) and also
  deletes skin lying inside the pants (the inner thighs S1 missed); (4) hunched poses crumpled the hoodie shoulders,
  collar and hood: S2 smooths the hoodie/hood weights (10 rounds, faded to none within 4 cm of an opening).
  Body 16,838 tris now; LOD0 with the outfit 42.9k.
- S5 result after the fixes (Blender metrics, worst frame per clip): no skin through pants or shoes in any clip but
  where her hands rest on the pants (ROM arms-down, RoundhouseKickB hand on hip: fingers sink 1-2 cm into the baggy
  pants); hood self-crossings 3-19 (ClinchDefend 99, was 382); remaining garment self-crossings sit under the
  surface (sleeve/armpit, crotch, knee backs). UE renders after reimport (`anim_previews/C001_Street_{,Front_,Back_}
  {Fighter_ROM,LeadJab,CrossPunch,RoundhouseKickB,ClinchDefend}`, sheets `C001_Street_S5_{Side,Front,Back}_sheet.png`,
  `C001_Street_S5_closeup.png`): no visible clipping in the guard, the ROM or the combat clips. Seen: the hood lies
  flat on the back and barely reads from behind; ragged white rims on the shoe tops (S1 sneaker projection); dark
  Meshy texture streaks on the shoulders/collar.
- Texture/edge cleanup (director, 2026-12-14): S2 removes Meshy's painted creases above the pocket line (hoodie
  texels darker than 0.9 x the local mean of non-dark hoodie texels, 24 px box, T-pose z > 100 -> that local colour;
  `XOX_OUTFIT_STREAK_K/R/Z`), Taubin-smooths every open hoodie/pants edge along itself (30 rounds, `XOX_OUTFIT_EDGE_SMOOTH`;
  the sawtooth hems, cuffs and lapels showed the shoe/skin in their notches) and the shoes' top 3 cm, then redoes the
  clearance AND the pants midline clamp (the clearance pushed the inner legs back across where the thighs touch).
  S3: feet/ankles cut below 14 cm (`XOX_BODYCUT_FOOT`, was 8: the heel showed behind the shoe) and a wider skin band
  near the neck (`XOX_BODYCUT_MARGIN_UP` 9 cm above 115-125 cm: looking past the standing collar showed the cut edge).
  Body 17,082 tris, LOD0 with the outfit 43.2k. The flecks left at the collarbone are the fight body's own texture
  (the paint-over's job).
  **6.6 marked done (director, 2026-12-14).**
- S6 hood physics (director, 2026-12-14; design D9/D11; no hem bones):
  - Bones: S2 adds `hood_01..03` under `spine_05` down the hood's centre line (from the bulge, xox_hood.ROOT_ROW, to the tip: 139 -> 120 cm),
    ALL WITH ONE ORIENTATION (root -> tip): AnimDynamics takes a chained body's joint frame as identity to its parent,
    so a bent rest chain is pulled straight (the tip stood 24 deg off the back). Weights: hood vertices below the root
    blend to the chain, ramped in over 1.5 bones and faded out toward the hood's sides (|theta| 0.35 -> 1,
    `XOX_HOOD_RAMP/SIDE0`): a hard edge creased in the clinch hunch. The clip check rebuilds the bones (at rest) from
    the S2 json.
  - UE: importing a mesh with new bones merges them into SKEL_Fighter IN MEMORY ONLY; `import_character.py` now saves
    the skeleton (lock `SKEL_Fighter.uasset` first; 95 bones). `ABP_C001_Outfit` (`Tools/ue/abp_c001_outfit.dsl`, written
    over MCP, AnimBlueprintDslToolset): CopyPoseFromMesh (attached parent) -> AnimDynamics on hood_02..03 (hood_01
    follows the spine: simulated it stood up at the nape) in spine_05's space -> output. BP_C001_Fighter: Outfit
    component anim class = that ABP, no leader pose, OnlyTickPoseWhenRendered. AnimDynamics pitfalls (engine source):
    each PhysicsBodyDefinition must name its BoundBone (unnamed ones are dropped and rebuilt with defaults); the angular
    spring's AngularTarget defaults to zero (no spring); a chained body's spring target is in SIM space (set to the
    hood's rest Y in spine_05 space, re-read it after a hood rebuild); TwistAxis defaults to X (set Y, the bone axis).
  - Checking: `Tools/ue/render_pie.py` renders in Simulate (fixed 30 fps step, `-UseFixedTimeStep -FPS=30`), camera
    can follow a bone (`XOX_FOLLOW`), logs every hood bone's swing per frame (`<prefix>hood_swing.json`).
    `render_clips.py` cannot show it: Sequencer evaluates only the animated mesh in the editor world, so a component
    with its own AnimBP stays in the bind pose there; with XOX_STREET it now gives the outfit leader pose (hood at
    rest) and binds the body component only (an actor binding drove the outfit too). Result: rest within ~2 deg, roundhouse swings out 35 deg (the limit), punches 7-12,
    clinch no flips. Blender clip check: hood metrics at or below S5 but ClinchDefend hood self 117 (was 99).
    Review: `anim_previews/C001_StreetHood_{Fighter_ROM,RoundhouseKickB,LeadJab,CrossPunch,ClinchDefend,
    LongLeftSideStep}.mp4`, sheet `C001_StreetHood_S6_sheet.png`.

### Paint-over kit for the line artist (2026-12-13, not a tasks.md item)

The director asked how the line artist (no 3D experience) repairs colour problems. Before this, the colour textures
were generated into git-ignored `work/textures/` and a re-bake overwrote any hand edit. Now:
- `ArtSource/Characters/C001_Rin/04_PaintOver/` (tracked, PSD = LFS lockable): 9 view PSDs (Face_front without the
  hair at 98 px/cm; Head front/left/right/back at 54 px/cm; Body front/back/left/right at 24 px/cm) + Body_UV and
  Face_UV. Layers: locked GUIDE picture (flat BaseColor of the front-most surface), PAINT (empty), locked GUIDE
  outlines / striped side-on areas / (face) blue hair edge. README.md there is the artist's plain-language guide.
  Gear and hair UVs are unusable for painting (gear = one island per quad, hair ~1,200 islands), hence the views.
- `Tools/blender/make_paintover_kit.py` → `work/paintover/C001_Fight_kit.npz` (views: picture, depth, facing, slot,
  UV; slots: every texel's position/normal). `Tools/paintover.py kit|apply`: apply composites all visible non-GUIDE
  layers over the picture (blend modes/masks as in Photoshop), projects each painted pixel onto the front-most
  surface's texels (depth test 0.3 cm, facing fade 0.25-0.45, hair two-sided), per-texel box pre-filter by texel
  footprint with a thin-line alpha boost (/0.4), views blended by facing, UV-file paint under view paint, 8 px gutter
  growth; writes `work/textures_painted/` (only painted slots) + `work/paintover/C001_Fight_applied.json` (hashes)
  + `C001_Fight_after_<View>.png` (artist's composite | redrawn from the painted textures).
- `setup_c001.py` imports `textures_painted/*_BC.png` in place of the raw bake and refuses when a PSD or bake changed
  since the last apply (or apply never ran).
- Verified: `python Tools/check_paintover.py <scratch>` (strokes in Face_front / Head_left / Body_front / Body_UV:
  colour error 0, leak <= 0.01% of a view, UV square exact: PASS); Photoshop 2027 opens the PSDs (layers, locks,
  visibility as built) and a PSD painted and saved by Photoshop (PAINT layer + a new Multiply layer) applies correctly.
- psd-tools 1.28 gotchas: `PixelLayer.frompil` writes an opaque layer + a user mask from the alpha (Photoshop paint
  stays hidden) → use `psd.create_pixel_layer_from_array`; `layer.lock()` does not persist → set the
  PROTECTED_SETTING block; the flattened preview is stored raw → `compress_merged` re-stores it RLE.
- Finding for the director: the face texture's front is coarse, about 5 canvas px (~0.05 cm) per texel around the
  eyes and mouth (the angle-based face unwrap gives the front little space); lines under ~8 px step. More face
  detail would need a face UV re-layout + re-bake (the paint is kept by `kit` but must be re-checked if UVs change).
- Real paint applied: none yet (all PSDs empty; `apply` writes no painted textures, so UE is unchanged).

### Task 7.4 done (2026-12-13): fight damage + blush/sweat as cel masks, runtime via Custom Primitive Data

- Zones: `ArtSource/Characters/C001_Rin/02_GameMesh/damage.json` (front-view shapes in eye-distance units: ellipse,
  slit, drop, hatch; peak, wobble, min_facing; see its `_doc`). `Tools/blender/make_damage_masks.py -- <work>/
  C001_Fight_face.blend <damage.json> <work> C001_Fight` (5 s; needs `<work>/C001_Fight_bake.json` and the Face BC)
  bakes growth fields into the face's UV1 front projection: `T_C001_Fight_Face_Damage` (R bruise, G cut, B redness),
  `T_C001_Fight_Face_FX` (R blush, G blush lines, B sweat drops), plus `<work>/C001_Fight_damage_front.png` (front
  preview: neutral | 0.6 | 1.0 | blush+sweat). Re-run it after any change to the face mesh, then UE `setup_c001`.
- `M_XOX_Cel` (create_cel_materials.py): shape where field > max(1 - amount, 0.04), anti-aliased with fwidth; tints
  multiply relative to `SkinRef` (lines survive); bruise has a darker core (35% of the amount); sweat drops have a
  2 px ink outline and add wet highlights on skin slots (`SweatSheen` 1 on Face/Body); gate: local normal vs
  `DamageForward` (0,1,0) keeps the masks off the back of the head. 261 PS instructions.
- **Runtime API (combat/VN code):** `SetCustomPrimitiveDataFloat` on the mesh component: 0 bruise, 1 cut, 2 redness,
  3 blush, 4 sweat. Per fighter, no MID. Python cannot read the runtime values back (CustomPrimitiveDataInternal).
- Checks: `render_closeup.py` shots now take `{"name", "morph", "cpd": {i: v}, "yaw"}`; `python
  Tools/check_damage_captures.py` (bruise area 0.35/0.63/1.0 at 0.3/0.6/1.0, pass; writes the local review sheet
  `Tools/ue/out/captures/closeup_damage_sheet.png`); `Tools/ue/verify_damage.py` `run(call_tool)` (PIE ramp 0->0.6 per
  frame: same mesh/materials, no MID, no hitch; `Tools/ue/out/damage_check.json`).
- For the director: colours, sizes and placements are all in `damage.json` / the material's colour parameters; the eye
  bruise tints the painted lash area; the right-side sweat drop is mostly under the hair; body bruising (ribs) is not
  built (no body masks yet: same method, Body slot).
- MCP note: `execute_python` returning `runpy.run_path(...)` dumps the whole globals dict; end scripts with `None`.

### Hair rebuilt (2026-12-13): facets gone in the 1080p close-up

- Root cause of the facets: NOT mainly the geometry. `uv_layout.py` lightmap-packed the hair (one UV island per
  triangle), so the bake gave every triangle its own shade, often skin-coloured (rays past the shell hit the face).
- `build_parts.py` hair: numpy hair classification, specks dropped (< 0.2% of faces per island), Laplacian smooth (4,
  `XOX_HAIR_SMOOTH`), collapse-decimate to 10k (`XOX_HAIR_TRIS`; head 8,562 + eyes 920 + hair 9,999 = 19,481 <= 20k),
  relax, outward winding, smooth normals carried from a smoothed copy (`XOX_HAIR_PROXY_ITERS` 30,
  `XOX_HAIR_NORMAL_MIX` 0.85). Custom normals survive to the FBX.
- `uv_layout.py`: hair = smart projection (~1,200 islands) + `fix_folds` (6 rounds, 0 overlap). Rejected: angle-based
  seamless unwrap (main piece crumples), voxel remesh of a solidified shell (spikes, strands lost).
- `bake_textures.py`: non-hair-coloured hair texels are misses (hair colour); `XOX_HAIR_DETAIL` 0.5 keeps half the
  baked variation. `setup_c001.py`: hair SpecColor warm (0.30, 0.15, 0.09); the grey default read as a grey patch.
- Found and fixed on the way: `make_face_shapes.py` had exported 33 stray MakeHuman helpers (eyelashes, tights;
  duplicate names escaped the cleanup) into the FBX since 7.2. FBX now has 9 meshes. LOD0 42,463 tris; validator 11/11;
  81 morphs; physics asset kept.
- Review: `Tools/ue/out/captures/closeup_hair_before_after.png` (left old, right new), `closeup_neutral.png`,
  `closeup_Expr_Happy.png`, `closeup_Expr_Angry.png` (local). Old stage outputs: `02_GameMesh/work/_pre_hair/`.
- Locks for a UE reimport: C001's `.uasset`s, `_Shared/Anims/**` AND `_Shared/SKEL_Fighter.uasset` (the curve bake
  saves all three; it logs "could not save" if any is read-only).

### VN close-up at 1080p (2026-12-13): the real render path (problem (1), the hair, is fixed above)

- `Tools/ue/render_closeup.py` `render(call_tool, exprs)`: in PIE, a bind-pose copy of Rin (forced LOD0, forced anim
  tick) shot through `CAM_C001_CloseUp` at 1920x1080 with single SceneCapture shots (`capture_every_frame=False`,
  default exposure), each expression applied with `set_morph_target`. Then `python Tools/encode_captures.py
  Tools/ue/out/captures/closeup_*.png` (captures are linear; this sRGB-encodes). `XOX_CLOSEUP_POSE=idle` uses the
  fight idle. Output (local): `Tools/ue/out/captures/closeup_neutral.png`, `closeup_Expr_*.png`, `closeup_sheet.png`.
- The earlier 7.2/7.3 stills (EV +10 manual, no sRGB encode, per-frame capture) were NOT representative; use this
  path for any look review. Morphs set on editor-world actors never reach the render: shoot in PIE.
- Result: head ~61% of frame (spec ≥60%); cel tones and ink read; surprised, happy, sad, pain read clearly,
  determined and angry weaker.
- Real asset problems, worst first: (1) hair shows faceted triangles (6k-tri decimated shell; needs a rebuild, not
  paint); (2) closed lids smear the painted lash line (happy/sad/pain); (3) blurry/blotchy top texture at the neckline;
  (4) flat grey mouth interior when open; (5) brows partly under the bangs (weakens angry/determined).
- Staging only: RigGym dev lighting; a stray glove behind the right shoulder is the staged C001_Rin's (it did not hide
  in the PIE copy); hide it properly in a re-render.

### Task 7.3 (2026-12-12): expressions, visemes, lip-sync; awaiting the director's sign-off

- Expressions: `ArtSource/Characters/C001_Rin/02_GameMesh/expressions.json` (ARKit weights per preset, matched to
  `00_Reference/v2/C001_Expressions_v2.jpeg`; weights above 1 overdrive; her resting mouth smiles, so flat/sad mouths
  need extra frown). `make_face_shapes.py` bakes them into Expr_* morphs when `XOX_FACE_EXPRESSIONS` points at it, and
  adds the 15 Meta visemes from `ArtSource/Shared/BaseMesh/visemes02/` (CC0). SK_C001_Body_Fight now has 81 morphs
  (52 ARKit, 14 visemes (sil is the rest face), 7 Expr, 8 correctives); validator 11/11; physics asset kept.
- Lip-sync (director: Rhubarb, offline, English): run Rhubarb on the WAV + transcript (`-r pocketSphinx -f json
  --extendedShapes GHX -d <txt>`), then `Tools/ue/bake_lipsync.py` `bake` (SoundWave to /Game/Characters/C001/VO, clip
  to /Game/Characters/_Shared/Anims/Test/A_VO_<line>), `check` (PIE: each cue's viseme leads at its middle) and `render`
  (cel close-up MP4 with audio). Test line: `ArtSource/Characters/C001_Rin/07_Audio/Test/VO_C001_Test01` (Windows TTS
  "Zira" stand-in; swap in a real recording later). Result: 26 cues, no unmapped visemes, check passes.
- Gotchas found: clips must be whole frames at 30 fps (a 60 fps clip with an odd frame count crashed the editor in
  AnimCompressionTypes.cpp); a SkeletalMeshActor nothing renders never evaluates its animation, so test actors set
  `visibility_based_anim_tick_option = ALWAYS_TICK_POSE_AND_REFRESH_BONES` (the 7.2 face-ROM check had passed only
  because its capture camera rendered the mesh); capture exposure: manual, bias +10.
- Review files (local): `Tools/ue/out/anim_previews/A_VO_C001_Test01.mp4`,
  `Tools/ue/out/anim_previews/face_rom/expressions_vs_sheet.png`.
- For the director: angry and determined are weaker than the sheet (the sheet's drawn, furrowed brows; Rin's brows sit
  under the bangs); happy closes the eyes but not into the sheet's "^ ^" arch; lash line and mouth-corner texture
  smear when lids/lips move; blush (happy) and sweat (pain) are material effects for 7.4.

### Task 7.2 (2026-12-12): 52 ARKit shapes in, validator 11/11; awaiting the director's look

- Source: MakeHuman's CC0 `faceunits01` targets (`ArtSource/Shared/BaseMesh/faceunits01/`, see its README), on the
  base mesh Rin is wrapped from: they land by vertex index on her body, eyes, teeth and tongue.
- `Tools/blender/make_face_shapes.py -- <work>/C001_Fight_corrected.blend <makehuman_base.obj> <faceunits01 dir>
  <03_Export>/SK_C001_Body_Fight.fbx C001_Fight`: a new pipeline stage after `make_correctives` (it writes the game FBX
  last). Offsets carried by ONE head rotation + a smoothed, clamped local scale (`XOX_FACE_CARRY=global`): per-vertex
  rotations tore the jaw and lips where the wrap reshaped the face most. Contact sheet of all 52 at full weight:
  `<work>/C001_Fight_face_sheet.png` (`XOX_FACE_SHEET_UNITS`, `XOX_FACE_TILE`, `XOX_FACE_CAM_DIST` for close-ups).
- UE: reimported (60 morphs = 52 ARKit + 8 correctives; physics asset kept), setup_c001, bake_corrective_curves,
  validator 11/11 (`arkit_curves` now passes). SKEL_Fighter flags the 52 names as morph-target curves (needed by
  Live Link Face too).
- Test ("recorded ARKit", no iPhone here): `Tools/ue/build_face_rom.py` builds `/Game/Characters/_Shared/Anims/Test/
  A_Face_ARKit_ROM` (26 s, each curve pulsed in turn, ARKit order) and checks in PIE: every curve reaches 1.0 at its
  peak with no crosstalk, no curve without a morph, none unflagged; no curve/morph warnings in the log. UE close-ups:
  `Tools/ue/out/anim_previews/face_rom/`. Note `get_morph_target` reads only manual overrides; read
  `AnimInstance.get_curve_value`.
- For the director (the route's "hand-correct for the anime face"): the blink drags the painted lash line over the
  closed lid (dark streaky band); jawOpen leaves a crease the cel outline draws across the chin; tongueOut is large for
  her mouth; the units are subtle by ARKit design. With an iPhone, a real Live Link Face session is the final check.

**No tech artist.** Only a line (2D) artist. The director reviews the ROM; Claude does all rigging and skinning fixes.
Never plan on hand-painted weights.

### Task 8.2 session 4 (2026-12-12): knockout PASSES; awaiting the director's review

- **Root cause of every failed knockout since 8.2 began: RigGym's `SM_Octagon_Fence` had ONE convex hull for
  collision, i.e. a solid 186 cm octagonal block filling the cage.** Every ragdoll dropped inside it was shoved out
  from the first frame (knees folding 85 deg in 50 ms, even with gravity off). Far from the cage the same ragdoll fell
  with every joint at 0.0 deg. Fixed: the fence uses complex-as-simple collision (its own triangles). All earlier
  knockout numbers (hand-built vs engine asset, "ROM mannequin jack-knife") were invalid.
- **Chaos ignores `angularRotationOffset`** (measured: the hinges stayed +-range/2 about the bind pose). `build_full`
  now turns the hinge's parent frame (priAxis2/secAxis2) about the hinge axis instead, by range/2 minus the bind
  pose's in-plane bend (elbows 40.6 deg, knees 6.5 deg at bind; the full 3D knee angle (18 deg) is wrong, as it counts
  the knees' inward turn). This also fixed the right elbow.
- Collarbones are slim capsules (r 4.5); only calf_l/calf_r touch at bind (collision off for that pair).
- `verify_physics.py`: swings checked per axis (Chaos limits each swing axis on its own; the old total-angle check
  flagged joints sitting exactly at their limits), hinge bend measured anatomically (0 = straight, in the parent
  bone's own frame; sign-safe).
- `Tools/ue/probe_constraints.py`: saved vs live constraints, with experiments (`XOX_PROBE_NOCOLL/LOCK/NOPROJ/
  NOMASSCOND/NOGRAV`, `XOX_PROBE_AT`). Saved == live: 22 joints, no stale duplicates (stale templates exist as
  objects but are not in the asset's list).
- Results (`Tools/ue/out/physics_check_SK_C001_Body_Fight{,_ko,_hinge}.json`): knockout: no joint past its limit,
  worst overlap 1.0 cm (spine_02/thigh_l, one sample), elbows -0.3..132, knees 1..141. Hit reaction: head 3.6 cm,
  hands/pelvis 0.0. Hinge stress test (`XOX_HINGE_TEST=1`): elbows -0.5..145, knees 27..143; only the right shoulder
  goes ~5 deg past 80/80 under that extreme push.
- Next: the director reviews the knockout (stills `Tools/ue/out/anim_previews/physics_SK_C001_Body_Fight/`; the side
  camera is now behind a fence panel); on approval mark 8.2 done.

### Task 8.2 resumed (2026-12-12, session 2): root causes found, fixes not yet built

- **The committed Physics Asset never held the limits.** On disk every joint was the engine default (45/45/45 swing/
  swing/twist, soft, parent-child collision on): every earlier knockout run measured an unlimited ragdoll. Now rebuilt
  with `build_physics_asset.py` `build_auto_all` (build_auto + `harden_all` + solver settings, saves, raises if the
  `.uasset` time did not change, returns `saved_limits` read back from the constraint templates). A PIE probe
  (`ConstraintInstanceBlueprintLibrary.get_angular_limits` on `get_constraint_by_name`) confirmed the live limits.
- Knockout still fails, for three reasons that are now clear:
  1. The engine's asset has 14 bodies: no lowerarm, clavicle, neck or spine_02-04. `hand -> upperarm` pivots where a
     STRAIGHT arm's wrist is; the idle's bent elbow starts the hand 30+ cm off that pivot and the solver yanks it
     (folds her in half). Same for the spine (4 vertebrae, one 12 deg limit; the idle alone is 36 deg). Fix: a body
     on every chain bone (lowerarm, clavicle, neck, spine_02-04), each joint with its own anatomical limit.
  2. Hinges are symmetric about straight: +-70 lets the knee hyperextend 70 deg (measured -77 dropped from rest). Fix:
     rotate the hinge's reference frame by half the range so it spans 0..140 (as `finish_hinges` does for the
     hand-built variant).
  3. Limbs pass through the torso (arms folded under the chest, 22 cm overlaps, even dropped from rest). Check the
     self-collision of non-adjacent bodies (Ragdoll profile, the asset's collision-disable table) and the
     penetration math in `verify_physics.py`.
- Tools that work over MCP: `PythonScriptingTools.execute_python` (call `read_me` first; it may be missing for a minute
  after the editor starts), `search_symbols(pattern=...)`, `get_symbol(name=...)`. Python cannot read
  `PhysicsAsset.constraint_setup`; use `ObjectToolset.GetProperties` on `PhysicsConstraintTemplate_N` sub-objects.

### Task 8.2 PAUSED (2026-12-12): physics asset in place, knockout joint limits not passing

- Live: `/Game/Characters/C001/SK_C001_Body_Fight_PhysicsAsset`, the ENGINE-GENERATED variant
  (`build_physics_asset.py` `build_auto`: CreateFromMesh pruned to the main chain, 14 bodies / 13 engine-made joints,
  anatomical limits; hinges symmetric about straight, i.e. knees/elbows can hyperextend up to half their range).
- Check `verify_physics.py` (PIE, RigGym; knockout now at (-130, 230): RigGym's ROM mannequin at the origin has
  collision and made her jack-knife). PASS: head-only hit reaction (head 1-6 cm off the animated twin, hands and
  pelvis 0.0). FAIL: joints measured 30-100 deg past their limits in the knockout, for the hand-built AND the
  engine-generated asset alike, even dropped from rest; visually she lands contorted but intact.
- Fixed along the way (hand-built variant `build_all`): AddConstraint leaves identity frames (`fix_frames`) and
  parent-child collision ON (`harden_limits` sets bDisableCollision); right-side hinge offsets are mirrored; scans of
  constraint templates must not stop at numbering gaps; the pelvis needs the hip vertices.
- Lock BOTH `SK_C001_Body_Fight.uasset` and `SK_C001_Body_Fight_PhysicsAsset.uasset` before any physics work: the
  physics asset's saves failed silently for a whole session (read-only LFS file) while PIE used the in-memory copy.
- Unresolved: because the engine's own asset fails the same way, suspect the PIE test setup (how a SkeletalMeshActor
  ragdolls when switched from an animation, or how bone transforms are read while simulating) before the asset.
  Next step if resumed: watch one ragdoll live in the Physics Asset Editor's Simulate, then compare.

### Task 8.3 done (2026-12-12): hit and hurt volumes on `BP_C001_Fighter`

- `Tools/ue/build_combat_volumes.py` measures the volumes from the mesh and creates or updates the Blueprint. Updating
  (the default when it exists) runs in the open editor over MCP and keeps the construction script. Creating anew
  (`XOX_RECREATE=1`) needs an editor started after the collision profiles were added (a second instance with
  `XOX_MAP=/Game/Maps/Dev/RigGym`), then the construction script written with the MCP `BlueprintDslToolset.Write` from
  `Tools/ue/combat_volumes_ucs.dsl`: CreateFromActor drops bone attachments, and Python can't set them.
- The open editor shows the volumes' collision as "Custom" until it is restarted (profiles in `DefaultEngine.ini`).
- Debug view: `render_clips.py` with `XOX_ACTOR_BP=/Game/Characters/C001/BP_C001_Fighter XOX_SHOW_VOLUMES=1`.
- Next: 8.2 physics asset (ragdoll + head hit reaction); MCP has `PhysicsToolsets.PhysicsAssetToolset`.

### Task 7.1 done (round 12, accepted by the director 2026-12-12)

After 11 rounds of weight and corrective patches, a capped side-by-side test found the root cause: the base-body fit
(`wrap_base.py`) had no knee landmark, so MakeHuman's knee landed 6 cm below Rin's sculpted and painted knee, and joint,
weights and texture disagreed. Round 12 pins the knee in the fit (`XOX_WRAP_KNEE_Z`, 48 for C001) and copies
MakeHuman's CC0 game-engine weights **by vertex index** (`XOX_WEIGHTS=makehuman`, default; file
`ArtSource/Shared/BaseMesh/weights.game_engine.json`). The director picked it from
`Tools/ue/out/anim_previews/skin_test_refit.png`. Tried and rejected in the same test: robust weight transfer (about
the same; `XOX_WEIGHT_COPY=robust` kept, off), UE geodesic voxel binding (binds to the shared skeleton's Quinn pose:
broken). Old mesh-stage files are in `work/_pre_round12/`. Still open, accepted for now: elbow crimp at full bend.
Top straps: `bake_textures.py` re-bakes texels the short rays miss with a longer reach (`XOX_BAKE_LONG_RAYS`, 2.5/5 cm)
before filling skin colour, except on the front of the neck (the choker would smudge it). The straps now run over the
shoulders; the racerback tops by the neck are still slightly ragged (hidden by hair from most angles).
Next: when the director accepts, mark 7.1 done; then 8.3 hit/hurt volumes.

The mesh pipeline must run from `wrap_base` for any change to the fit (all stages are automatic):
`wrap_base` → `fit_head` → `build_parts` → `uv_layout` → `bake_textures` → `pose_to_bind` → `skin_export` →
`make_correctives`, then UE `import_character` → `setup_c001` → `bake_corrective_curves` → `validate_character`.

Earlier: Round 10 (latest commit): the director said round 9 made the knee worse (notch above the knee on the outer outline,
crease across the kneecap). The real cause was the weights, not the sculpt: Quinn's thigh-to-calf handover sat wholly
above the knee pivot (calf 1.0 at the pivot, 0 about 10 cm up), so a bent knee bent the lower thigh. `knee_reweight()`
in `skin_export.py` (`XOX_KNEE_REWEIGHT`) centres it on the pivot: smoothstep along the leg, half-width 8 cm front /
6 cm back. Blender A/B renders (ROM guard with leg rotations x2.2 to match the jab stance; squat 4.0 s) showed it
smooth. The round-9 outline fill had little effect either way and is kept.

Round 9 answered the director's last notes: a sharp dent just above the knee in the jab stance, and a
white patch on the inner thigh in the ROM kick (5 s). The director said the shoulders were a "huge improvement".

- **Knee:** Rin's sculpt pinches the leg above the knee (thigh tapers into a narrow knee, calf widens again); a bent
  knee turned the pinch into a dent. `knee_outline_fill()` in `skin_export.py` fills the leg's outline around each knee
  up to its upper hull, per direction around the leg (front, sides; the back hollow is left to fold), max ~0.9 cm,
  smoothed. The round-8 knee corrective (CS_KneeBend) made the dent worse and is zero now.
- **Kick patch:** not the texture. Rin's inner thighs are one fused mesh from the leg split (64.3 cm) up to the shorts
  (~80 cm); in a high kick that strip stretches into a web. Crotch weights are a harmonic fill (leg rules re-applied)
  and CS_LegUp is smoothed harder. A small crumple at the shorts line may remain; removing it fully means separating
  the thighs in the mesh: a modelling decision for the director.
- **Review videos** (`Tools/ue/out/anim_previews/`): `C001_(Front_)Fighter_ROM`, `C001_(Front_)LeadJab`,
  `C001_(Front_)CrossPunch`. Key times in the ROM: guard 0.67 s, arms up 2.0 s, arms forward 2.6 s, squat 4.0 s,
  kick 5.3 s.
- **Next:** take the director's notes. When the ROM is approved, mark 7.1 done in `tasks.md` (update its note). Then
  look at the Meshy clinch clips (most shoulder folds left: 596) and render them on Rin.

### How C001's rig is built now (all automatic, rerun end to end)

Blender (absolute paths; `blender -b --python Tools/blender/<script> -- ...`):
1. `skin_export.py -- <work>/C001_Fight_A.blend <FighterSkeleton_Ref.blend> <03_Export>/SK_C001_Body_Fight.fbx C001_Fight`
   - bind-mesh repairs before skinning: shoulder ARAP re-solve against the clean T-pose `C001_Fight_baked.blend`
     (`XOX_SHOULDER_ARAP`), fold untangle (`XOX_UNTANGLE`), knee outline fill (`XOX_KNEE_FILL`);
   - (round 12 default: MakeHuman weights by vertex index, none of the repairs below. Legacy `XOX_WEIGHTS=quinn`:) Quinn's weights transferred and repaired: side rule, legs by connectivity (split 64.3 cm),
     pelvis fade, outlier repair, shoulder smoothing, shoulder re-weight (`XOX_SHOULDER_REWEIGHT`: back-of-shoulder
     harmonic fill, armpit side rule, posterior fold, no arm weight on the neck base), crotch fill (`XOX_CROTCH_FILL`);
     knee handover centred on the pivot (`XOX_KNEE_REWEIGHT`); choker rigid (neck_01 0.6 / neck_02 0.4). Report: `<work>/C001_Fight_skin.json`.
2. `make_correctives.py -- <work>/C001_Fight_skinned.blend <A_Fighter_ROM.fbx> <same fbx> C001_Fight`
   - live shapes: CS_LegUp_L/R (kick, 150 iterations), CS_HeadTurn_L/R, CS_HeadDown/Up, CS_HeadTilt_L/R;
   - zero by default (env > 0 brings back): CS_ArmUp (`XOX_CORR_SHOULDER_ITERS`), CS_ArmFwd (`XOX_CORR_FWD_ITERS`),
     CS_KneeBend (`XOX_CORR_KNEE_ITERS`). UE drops all-zero morphs: SK_C001_Body_Fight holds 8 morphs.
3. ROM changes only: `author_rom.py` (arm poses include shoulder-blade follow, `clav_follow()`), then step 2, then UE
   `import_animation.py` (`XOX_ANIM_FBX`, `XOX_ANIM_DEST=/Game/Characters/_Shared/Anims/Test`, `XOX_ANIM_NAME=A_Fighter_ROM`).

UE, inside the open editor over the MCP connection (works; no need to close the editor):
- tool `editor_toolset.toolsets.python_scripting.PythonScriptingTools` / `execute_python`, argument
  `script = {content, language: "Python"}`; run each `Tools/ue/*.py` with `runpy.run_path` after setting `os.environ`
  (`XOX_IMPORT_FBX/ID/NAME`, `XOX_VALIDATE_MESH`, `XOX_EXPECTED_HEIGHT_CM=165`, `XOX_FBX_CHECKS`).
- order: `import_character` → `setup_c001` → `bake_corrective_curves` → `validate_character`. Validator: 10/11 (only
  `arkit_curves`, task 7.2).
- driver curves (`bake_corrective_curves.py`): ArmUp × (1 − ArmFwd); each LegUp × (1 − other leg's LegUp) (the squat
  fired both and made a fin under the seat); KneeBend by knee angle.
- lock first: the FBX, every `Game/Content/Characters/C001/*.uasset`, the Mocap clips, `A_Fighter_ROM`, `SKEL_Fighter`
  (`git lfs lock`); after any UE step check the `.uasset` times changed (`find -newer <stamp>`); unlock after the push.

Renders (a separate editor instance; `render_clips.py` loads RigGym and quits the editor it runs in):
- `UnrealEditor.exe C:/DEV/XOX/Game/XOX.uproject -ExecCmds="py C:/DEV/XOX/Tools/ue/render_clips.py" -nosplash -unattended`
  with `XOX_CLIPS=Fighter_ROM,LeadJab,CrossPunch`, `XOX_MESH=/Game/Characters/C001/SK_C001_Body_Fight`,
  `XOX_PREFIX=C001_` (side) / `C001_Front_` + `XOX_CAM_DIR=0,1,0.12`. **The script path must be absolute** (a relative
  one silently never runs and the editor idles forever: 45 minutes lost on 2026-12-11). Wrap it in `timeout 1200`.
- each run rewrites `anim_previews/manifest.json`; merge the two runs' manifests before `python Tools/encode_clips.py --keep`.

### Lessons from this review (to avoid repeating)

- Look at the thing before tuning its physics: the first hood swung correctly but was a flat sheet the same colour as
  the hoodie, invisible from every angle; the director saw no hood and no movement. Compare against the design
  (Meshy views) before adding motion.
- Editor-world previews (`render_clips.py`, Sequencer) never evaluate a second component's own AnimBP; use
  `render_pie.py` (Simulate, fixed step) for anything driven by an AnimBP or physics.
- Clip-check counts for a garment that is meant to fold (a rolled rim, a hem tuck) mislead: read the worst-frame
  renders. Per-vertex pushes out of a surface fold neighbouring rows; cast rows along non-crossing rays instead.
- A stray `inspect.py` in the scratch folder shadowed Python's stdlib (numpy failed to import): never name scratch
  scripts after stdlib modules.

- **First check every joint against the sculpt** (textured bind render, ruler, joint markers): 12 passes on the knee
  were wasted because its joint was 6 cm too low. Never tune weights before the joints are confirmed.
- Check **where the weight blend sits against the joint pivot** (round 10's knee: the blend was all above the
  pivot). Fast check: A/B workbench renders in Blender of the skinned blend, posed from the ROM with leg rotations
  amplified to match the mocap stance.
- Look at the **bind pose** first. Round 7's shoulder fins and round 9's knee dent were both in the bind mesh
  (`pose_to_bind.py`'s T→A arm drop stretched and folded the shoulders; the sculpt pinches the knee). Weights and
  correctives can't fix geometry.
- Measure with **folded faces** (adjacent face normals dot < −0.3 per region, per frame), not vertex spikes; spikes
  missed the shoulder fins. Render close-ups in Blender (workbench, camera near the director's) before UE.
- Corrective Smooth correctives tuned on broken geometry hurt once the geometry is clean (ArmUp, ArmFwd, KneeBend).
- Check textured renders at bind before any paint fix (a "gusset" paint was wrong and reverted).
- Shell: a `COLOR=1` variable exists in this environment; scratch scripts must not read `COLOR` unset.
- **Launch UE renders from PowerShell, not Git Bash**: Git Bash rewrites `/Game/...` env values (XOX_MESH, XOX_ACTOR_BP)
  into `C:/Program Files/Git/Game/...`; the load fails and the clips render an empty stage (2026-12-14).

### Known follow-ups

- A live Pose Driver (post-process AnimBP) could replace the baked curves; author it over the MCP connection.
- The `A_Test_*` clips never move the clavicles (only the ROM does now).
- Paint-over list (now in `04_PaintOver/README.md` for the artist): neck/collarbone blotches, choker streaks, hair
  strands near the ears. The lumpy bind-pose shoulder cap (small flap on the right shoulder top) is geometry: Claude's.
- MCP setup: plugin `unreal-engine-skills-for-claude-code` in `.claude/settings.json`; in UE run
  `ModelContextProtocol.StartServer`; `.mcp.json` (untracked) points Claude Code at it. A second editor instance
  can't bind port 8000; that's harmless for renders.
