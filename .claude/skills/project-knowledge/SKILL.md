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

## Handoff (updated 2026-12-11)

**Progress:** 28 of 41 tasks are done (sections 1–6 and 8 mostly). Open:

- 1.3 toolchain second-machine check.
- 6.2 director likeness sign-off.
- 6.6 modular street outfit.
- 7.1 to 7.4: skin/ROM, ARKit, VN expressions, damage.
- 8.2 physics asset, 8.3 hit/hurt volumes.
- 9.x sign-offs.

**In progress: task 7.1, the ROM review of C001's skinning.**

- **Round 1:** the director reported broad, collapsing shoulders and a neck that dislocated on head turns.
  - Fixed by a narrower shoulder girdle and anatomical pivots (commit `b101376`).
- **Round 2:** the head stretched and leaned when turning.
  - Weights were replaced by Quinn's hand-painted weights, transferred in `skin_export.py` with `XOX_WEIGHTS=quinn` (commit `3907095`).
- **Round 3 (current):** the director saw the shoulders pinch inward and bulge at the bottom of the joint when the arms are raised.
  - **Shapes:** 8 corrective shapes were added: `CS_ArmUp_L/R`, `CS_HeadTurn_L/R`, `CS_HeadDown`, `CS_HeadUp`, `CS_HeadTilt_L/R`. They are generated by `Tools/blender/make_correctives.py` (Corrective Smooth delta mapped back to bind space).
  - **Drivers:** the shapes are driven by curves baked into the ROM and mocap clips by `Tools/ue/bake_corrective_curves.py`, since Python can't author an AnimBP Pose Driver.
  - **Status (2026-12-11, late):** all eight morphs are on the UE mesh and switch on. Three silent failures were found and fixed on the way:
    - the editor held files open, so saves failed;
    - the stored import settings had morph targets off;
    - SKEL_Fighter lacked the morph-target flag on the curves.
  - Head shapes now use a radial neck mask, so they no longer spike the shoulder tops.
  - Renders: `C001_Fighter_ROM.mp4` and `C001_Front_Fighter_ROM.mp4`, waiting for the director's review.
  - Known remaining issue: the choker still stretches into a wedge under the chin when looking up. It has no corrective of its own.
- **Then:** once the director approves the ROM, mark 7.1 done. Update its stale note in `tasks.md`, which still says "auto weights".

**Known follow-ups:**

- A live Pose Driver (post-process AnimBP) should replace the baked corrective curves.
- Paint-over list: neck/collarbone blotches, choker streaks, hair strands near the ears.
- The Unreal Engine MCP server and the `unreal-engine-skills-for-claude-code` plugin were enabled in `.claude/settings.json` on 2026-12-11.
  - A `.mcp.json` pointing at the editor's MCP URL is still needed: `claude mcp add --transport http unreal <url> --scope project`.
  - With a live editor connection, check whether the retarget modes and a Pose Driver AnimBP can be authored directly.
