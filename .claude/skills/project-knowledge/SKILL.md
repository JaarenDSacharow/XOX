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
  - Blender scripts in order: `wrap_base` → `fit_head` → `build_parts` → `uv_layout` → `bake_textures` → `pose_to_bind` → `skin_export` → `make_correctives`.
  - Then UE: `import_character` → `setup_c001` → `bake_corrective_curves` → `validate_character` → `place_c001` → render.

## Handoff (updated 2026-12-11, end of session)

**Progress:** 28 of 41 tasks are done (sections 1–6 and 8 mostly). Open:

- 1.3 toolchain second-machine check.
- 6.2 director likeness sign-off.
- 6.6 modular street outfit.
- 7.1 to 7.4: skin/ROM, ARKit, VN expressions, damage.
- 8.2 physics asset, 8.3 hit/hurt volumes.
- 9.x sign-offs.

**No tech artist.** The project has only a line (2D) artist. The director reviews the ROM, and Claude does all rigging and skinning fixes. Don't plan work that assumes a tech artist hand-paints weights.

**In progress: task 7.1, the ROM review of C001's skinning.** Round 8 (knees, kick crotch) is committed and awaits the director's review.

Pipeline:

- **Weights:** Quinn's hand-painted weights, transferred and repaired in `Tools/blender/skin_export.py` (`XOX_WEIGHTS=quinn`). Repairs:
  - left/right side rule;
  - leg sides by mesh connectivity (the legs split at 64.3 cm);
  - pelvis fade on the inner thighs;
  - outlier repair, with the leg rules re-applied last;
  - shoulder smoothing;
  - round 8 crotch fill (`XOX_CROTCH_FILL=1`): harmonic fill over |x| < 7 cm from 8 cm below to 10 cm above the leg split, then the leg rules again;
  - round 7 shoulder re-solve (`XOX_SHOULDER_ARAP=1`): each shoulder re-solved as-rigid-as-possible against the clean T-pose (`<name>_baked.blend`, same topology), torso and arm fixed; then a fold untangle pass (`XOX_UNTANGLE=1`, Taubin);
  - round 6 shoulder re-weight (`XOX_SHOULDER_REWEIGHT=1`): harmonic fill behind the shoulder with a clavicle bias on the scapula; armpit side rule by vertex normal; posterior-fold smoothing; no arm weight within 6–10 cm of the neck axis;
  - the choker is a rigid band (neck_01 0.6 / neck_02 0.4).
- **Corrective shapes:** 14 shapes built by `Tools/blender/make_correctives.py` (CS_ArmUp/ArmFwd zero since round 7, so UE holds 10 morphs):
  - `CS_ArmUp_L/R`, `CS_ArmFwd_L/R`, `CS_LegUp_L/R` (150 iterations), `CS_KneeBend_L/R` (ROM guard, 100 iterations, not the inner knee);
  - `CS_HeadTurn_L/R`, `CS_HeadDown`, `CS_HeadUp`, `CS_HeadTilt_L/R`.
- **Driver curves:** `Tools/ue/bake_corrective_curves.py` bakes them into `A_Fighter_ROM` and the mocap clips, and flags them as morph curves on SKEL_Fighter.
- **Full rebuild order:**
  - Blender: `skin_export` → `make_correctives`.
  - Full rebuild after a ROM change: `author_rom` → `make_correctives` → UE `import_animation` (ROM) first.
  - UE: either commandlets with the editor closed, or inside the open editor over MCP (`execute_python` with `runpy.run_path` on each `Tools/ue/*.py`, env set in `os.environ`; script arg is a CodeBlock `{content, language: Python}`): `import_character` → `setup_c001` → `bake_corrective_curves` → `validate_character` → render.
  - Renders need their own editor instance (`render_clips.py` loads RigGym and quits the editor; never run it inside the user's editor). Use absolute paths for Blender script args, and an absolute `py C:/DEV/XOX/Tools/ue/render_clips.py` in `-ExecCmds` (a relative path resolves against the engine Binaries folder, the script never runs, and the editor idles forever).
  - Renders: `XOX_CLIPS=Fighter_ROM`, `XOX_PREFIX=C001_` and `C001_Front_` with `XOX_CAM_DIR=0,1,0.12`.
- **Validator:** 10/11 pass. Only `arkit_curves` fails, pending task 7.2.

ROM review rounds:

- **Fixed:**
  - Rounds 1–2: shoulder width, neck dislocation, head stretch and lean.
  - Round 3: armpit fins when the arms are raised; head-turn spikes.
  - Round 4: choker stretch.
  - Round 5: skin caught between the legs in the kick.
  - Round 6 (2026-12-11): arms-forward shoulders. Diagnosis: Quinn's weights had a hard arm/spine edge behind the shoulder, swapped sides across Rin's narrower armpit (shards), and up to 0.3 arm weight on the neck base. Re-weighted in `skin_export.py`; ArmUp gated by (1 − ArmFwd). Blender spike counts (>3 cm off neighbours) at ROM 2.6 s: 18 → 0; arms-up 44 → 0; guard 10 → 0.
- Round 7 (2026-12-11): director still saw fins on the shoulders whenever the arms extend forward (punching). Root cause: the bind mesh itself. `pose_to_bind.py`'s T→A arm drop stretched triangles over the shoulder (edges to 9.8 cm vs 1.7 median) and folded them; my spike metric missed it. Fixed by the ARAP re-solve in `skin_export.py`. On the clean shoulder the CS_ArmUp / CS_ArmFwd correctives made fins, so they are zero by default (`XOX_CORR_SHOULDER_ITERS` / `XOX_CORR_FWD_ITERS` > 0 bring them back); UE drops the empty morphs (8 morphs now), their curves drive nothing.
  - Measure with folded faces, not spikes: scratch `posed_folds.py` approach (adjacent face normals dot < −0.3 in the shoulder region, per frame over a clip). Jab 133 → 21, cross 141 → 23, guard 357 → 0, ROM key poses 83 → 54 (the rest: armpit/chest crease under the arm, elbow crease). Meshy clinch 965 → 596, not yet inspected.
  - Squat (4.0 s) fin under the seat: not the shorts; both CS_LegUp shapes fired and stacked at the crotch midline. Gated in `bake_corrective_curves.py`: LegUp_s × (1 − LegUp_other); kick keeps 1.0, squat ≤ 0.25. A ~2 cm ragged crotch seam remains under the seat.
- Round 8 (2026-12-12): director flagged a sharp dent just above the knee (jab stance) and a white patch on the inner thigh in the ROM kick (5 s).
  - Knee: bind geometry is clean; Quinn's thigh→calf handover sits wholly above the joint (calf 1.0 at the knee). Re-centring the weights only moved the dent to a kneecap lip, so it is a corrective instead: CS_KneeBend_L/R, driven by knee angle (thigh/shin), 1.0 at the guard's ~31° and beyond.
  - Kick patch: NOT the texture. Rin's inner thighs are fused (one mesh) from the leg split 64.3 cm up to the shorts hem ~80 cm; in a high kick that strip stretches into a web. Crotch weights jumped (pelvis 0→0.8 across an edge): harmonic crotch fill; CS_LegUp at 150 iterations (folds 14→6). A small crumple may remain; removing it fully means separating the thighs in the mesh (modelling decision for the director).
  - A wrong turn, reverted: I painted the "gusset" black assuming the skin between the thighs was unpainted shorts; the shorts were correct. Check textured renders at bind before any paint fix.
- **Awaiting the director's review of round 8.** Videos: C001_(Front_)Fighter_ROM, C001_(Front_)LeadJab, C001_(Front_)CrossPunch. Rendering several clips in two views: `render_clips.py` rewrites `manifest.json` per run, so merge or rewrite it before `encode_clips.py`.
  - Shoulder-blade follow added to the ROM (director-approved, 2026-12-11): `clav_follow()` in `author_rom.py` rotates the clavicle forward/up, then restores the upper arm's world rotation (arm direction unchanged, joint moves 3–5 cm). Arms forward 20°/10°, squat 18°/8°, arms up 0°/20°, guard 10°/5°. ROM re-imported in UE with `import_animation.py` (XOX_ANIM_FBX/DEST/NAME), then the full rebuild. The test clips (A_Test_*) still don't move the clavicles.
  - For review: a small ridge where the trapezius meets the choker with the arms forward; squared-looking shoulder tops in the squat from the front (same as before the change: deltoid end-on plus the lumpy bind-pose shoulder).
  - Small flap on the right shoulder-cap top is the lumpy bind-pose shoulder (paint-over item 4), not weights.
- **Then:** once the director approves the ROM, mark 7.1 done. Update its note in `tasks.md`.

**Known follow-ups:**

- A live Pose Driver (post-process AnimBP) should replace the baked corrective curves. Try it through the UE MCP connection.
- The crotch seam (63–71 cm) still stretches somewhat in a high kick. That's expected; check it in the director's review.
- Paint-over list: neck/collarbone blotches, choker streaks, hair strands near the ears.
- **UE MCP setup (2026-12-11):**
  - The `unreal-engine-skills-for-claude-code` plugin is enabled in `.claude/settings.json`.
  - The editor's MCP server is started in the UE console with `ModelContextProtocol.StartServer`.
  - Claude Code connects through `.mcp.json`, added with `claude mcp add --transport http unreal <url> --scope project`.
  - With the live connection:
    - check that retarget modes and a Pose Driver AnimBP can be authored directly;
    - remember that the open editor locks assets, so close it (or save from inside it) before running commandlets.
