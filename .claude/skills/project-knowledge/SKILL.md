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

**In progress: task 7.1, the ROM review of C001's skinning.** The latest commit is `afbf596`.

Pipeline:

- **Weights:** Quinn's hand-painted weights, transferred and repaired in `Tools/blender/skin_export.py` (`XOX_WEIGHTS=quinn`). Repairs:
  - left/right side rule;
  - leg sides by mesh connectivity (the legs split at 64.3 cm);
  - pelvis fade on the inner thighs;
  - outlier repair, with the leg rules re-applied last;
  - shoulder smoothing;
  - the choker is a rigid band (neck_01 0.6 / neck_02 0.4).
- **Corrective shapes:** 12 shapes built by `Tools/blender/make_correctives.py`:
  - `CS_ArmUp_L/R`, `CS_ArmFwd_L/R`, `CS_LegUp_L/R`;
  - `CS_HeadTurn_L/R`, `CS_HeadDown`, `CS_HeadUp`, `CS_HeadTilt_L/R`.
- **Driver curves:** `Tools/ue/bake_corrective_curves.py` bakes them into `A_Fighter_ROM` and the mocap clips, and flags them as morph curves on SKEL_Fighter.
- **Full rebuild order:**
  - Blender: `skin_export` → `make_correctives`.
  - UE, with the editor closed: `import_character` → `setup_c001` → `bake_corrective_curves` → `validate_character` → render.
  - Renders: `XOX_CLIPS=Fighter_ROM`, `XOX_PREFIX=C001_` and `C001_Front_` with `XOX_CAM_DIR=0,1,0.12`.
- **Validator:** 10/11 pass. Only `arkit_curves` fails, pending task 7.2.

ROM review rounds:

- **Fixed:**
  - Rounds 1–2: shoulder width, neck dislocation, head stretch and lean.
  - Round 3: armpit fins when the arms are raised; head-turn spikes.
  - Round 4: choker stretch.
  - Round 5: skin caught between the legs in the kick.
- **Still open (round 5): the shoulders with the arms forward** (ROM 2.6 s, and the squat at 4.0 s).
  - The skin at the back of the shoulder stays with spine_04/05 and the clavicle while the arm moves forward. It sticks out behind her (shoulder-top peaks from the front), and the choker separates from the back of the neck.
  - This is a **weighting** problem. Stronger Corrective Smooth made it worse (300 iterations folded the back of the shoulder).
  - Agreed next step: re-weight the back of the shoulder (scapula / posterior deltoid) automatically. Shift weight from the spine toward the clavicle and upper arm, then smooth.
  - Also gate the arms-up driver: the ArmUp curve is 0.34 with the arm horizontal, so it overlaps ArmFwd. Use ArmUp × (1 − ArmFwd) in `bake_corrective_curves.py`.
  - Rebuild and re-render both views, then the director reviews.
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
