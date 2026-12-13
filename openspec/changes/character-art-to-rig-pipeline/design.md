# Design

## Context

This is a greenfield project: no code, assets or engine project exist yet. See `proposal.md` (Why) for the motivation. The director will provide 2D character designs, which may be loose illustrations or proper character sheets. The team does not exist yet, so this design also has to work as a hiring brief: it names the roles and tools a candidate needs to know.

The requirements are in `specs/character-pipeline/*`. This document explains how to meet them and why.

Design constraints that shape the approach:
- **Combat genre**: MMA-style fighting means close-quarters body contact. Grapples, clinches and takedowns need two characters' skeletons to line up precisely, and strikes need per-fighter reach. That is a harder rigging problem than a typical action game.
- **VN genre**: dialogue scenes put faces in full-screen close-ups. A typical fighting-game head (low facial detail, few blendshapes) is not good enough.
- **Small team at first**: the pipeline has to work for 1–3 artists without a pipeline-engineering department.

## Goals / Non-Goals

**Goals:**
- One documented, repeatable pipeline from director art to engine-ready fighter, proven on a pilot character.
- Lock the decisions that are expensive to change later (skeleton, facial standard, scale, naming) before any animation work starts.
- Keep the toolchain hireable and affordable (industry-standard tools, free options where they are good enough).

**Non-Goals:**
- Building the combat system, animation state machines or the VN dialogue system.
- Producing a full animation library. Only the test clips the rig gym needs.
- Automating the pipeline end-to-end. Validation is scripted; creation stays artist-driven.
- Hair/cloth simulation tuning beyond "works in the rig gym within budget".

## Decisions

### D1. Engine: Unreal Engine 5 (5.5+ at kickoff, pinned per milestone)
**Why**: UE5 covers almost everything the hybrid needs out of the box:
- **Combat animation**: Control Rig and Full-Body IK for grapple alignment and foot planting, Motion Warping to line up strikes and takedowns with an opponent, Motion Matching for responsive footwork and sidesteps, and Physical Animation plus Chaos ragdoll for hit reactions and knockouts.
- **VN presentation**: the MetaHuman facial standard, Live Link Face capture, Sequencer for cinematics, and high-end skin and hair rendering.
- **Content and hiring**: the largest pool of character tech artists who know the UE Mannequin skeleton, plus a big library of compatible mocap content.
- **Cost**: free until $1M gross per product, then 5% royalty.

**Alternatives considered**:
- *Unity 6*: a capable engine and a good fit for VN tools, but it needs third-party packages for full-body IK and motion matching, has a weaker built-in high-end human rendering path, and still carries trust concerns after the 2023 pricing episode.
- *Godot 4*: free and open source, but its 3D character animation tooling (IK, retargeting, facial capture) is well behind what a realistic grappling fighter needs.
- *Custom engine*: not justified for a team of this size.

A VN layer is easy to build in UE (UMG widgets plus a dialogue data asset system, or a plugin such as a Yarn/Ink integration). The engine choice is driven by the fighting side, which is the harder half.

**Re-checked against the director's minimum hardware** (Windows 10 / Ubuntu 22.04 / macOS, 4-core x86-64-v3 CPU, GTX 1050 Ti / RX 570 class GPU with 2 GB VRAM and Vulkan 1.3, 8–16 GB RAM, SSD; fidelity baseline: UFC 4, a PS4-generation game). UE5 still holds. That GPU class is roughly PS4-level, and UE5 fighters already ship at this tier (Tekken 8 lists a GTX 1050 Ti as its minimum). UE5 builds for Windows (DX11/DX12), Linux (Vulkan) and macOS (Metal), so the "Vulkan 1.3" line applies to Linux; macOS uses Metal. Reaching the target depends on the lean profile in D9, not on changing engines.

### D2. Skeleton: Mannequin-compatible "Fighter Skeleton" with added combat sockets
Use the UE5 Mannequin bone names and hierarchy, and add combat sockets and IK bones (see `specs/character-pipeline/fighter-skeleton`).
**Why**: Mannequin compatibility gives free access to Epic's retargeting, Motion Matching sample data, Lyra/Game Animation Sample content, marketplace mocap (including MMA packs) and the MetaHuman body. Sockets are cheap to add, and they are what the combat code relies on.
**Alternatives**: a custom skeleton with a bespoke hierarchy. That gives full control but cuts the project off from the content ecosystem and needs a retarget step for every external clip. Rejected.

**Bone set (as built)**: the Mannequin "Simple" set (core, twist and IK bones) plus `FACIAL_jaw` and `FACIAL_eye_l/r`, 92 bones in total. The full Mannequin's 69 corrective helper bones are excluded for skinning cost on the min-spec target (D9). `SKEL_Fighter` is marked compatible with `SK_Mannequin`, and the retargeter blends legs to source to keep feet planted (see `docs/pipeline/skeleton.md`).

**Per-character proportions**: all fighters share one Skeleton asset. Different heights and builds are expressed through each mesh's own reference pose (bone translations). UE plays animations with proportional translation retargeting, and IK cleans up the extremities. If a character falls far outside the 150–215 cm range, it gets a compatible skeleton plus an IK Retargeter instead.

### D3. Character creation route: custom sculpt by default, MetaHuman as an accelerator for realistic styles
Every character follows the custom route by default, because it works for any art style:

```
Reference package ─► Blockout ─► High-poly sculpt ─► Retopology ─► UVs ─► Bake ─► Texture
   (sheet)          (Blender)    (ZBrush/Blender)    (Blender/Maya)       (Substance Painter)
                                                          │
                                                          ▼
                               Skin to Fighter Skeleton ─► Facial blendshapes (ARKit 52 + VN) ─► FBX export
                                       (Blender/Maya)          (sculpted, or via MetaHuman DNA)
                                                          │
                                                          ▼
                                UE5 import ─► Physics Asset ─► Hit/Hurt volumes ─► Rig gym ─► Validation gate
```

**Accelerator branch (decided after the pilot images arrive)**: if the director's style is realistic or semi-realistic, the head can go through **MetaHuman Creator / Mesh to MetaHuman** to get a production facial rig (ARKit-compatible, Live Link ready) in days instead of weeks. The body stays custom on the Fighter Skeleton. If the style is stylized (anime, comic or exaggerated proportions), MetaHuman is skipped, and blendshapes are sculpted by hand or transferred with a blendshape-transfer tool.
**Why**: the facial rig is the most expensive part of a VN-quality character. MetaHuman saves the most time there, but only when the art style fits.

**AI image-to-3D tools** (for example Meshy, Tripo, Rodin) MAY be used only for the **blockout** stage, to speed up proportion and silhouette exploration. Their output topology is not deformation-ready and their textures are not production quality, so they never ship.

**Pilot route for C001 (director decision, 2026-12-11): wrap a clean base topology onto the approved Meshy likeness.** The studio's artist draws but doesn't sculpt, and the Meshy model (fit to the blockout, head v2, tuned textures) was approved as Rin's look. So the "high-poly sculpt" stage for C001 *is* that approved Meshy model, used as the shape and colour source only. Its topology and textures still never ship:
1. **Base topology**: the MakeHuman base mesh (CC0 1.0, released September 2020; body + head with eye, mouth and eyelid loops, ~13k quads) is posed and wrapped onto the Meshy surface (landmark alignment + iterative projection with smoothing). Tight fight gear (top, shorts, wraps) lives in the body's textures; hair, gloves and the choker are separate low-poly shells.
2. UVs on the wrapped mesh, then the Meshy colour is baked across and painted into the cel set (D10).
3. Skin to the Fighter Skeleton in A-pose, then the custom ARKit blendshapes on the wrapped head (`facial-route.md`).
4. The artist reviews each stage and paints corrections; the director signs off on likeness (6.2) against the reference package, using the approved Meshy model as the benchmark.

### D4. Character sheets are the required intake format
Character sheets are strongly preferred, and they are required before modeling (see `specs/character-pipeline/reference-intake`).
**Why**: modelers work from orthographic front, side and back views loaded as image planes. Loose posed illustrations hide proportions behind perspective, foreshortening and pose, and make the artist guess. Every guess is a likeness revision later. A single A-pose turnaround with a height callout removes most of that risk.

**What the director should provide for the pilot (ideal)**:
1. Full-body turnaround: front, side and back (3/4 optional), in an A-pose matching the bind pose, at one scale on one page.
2. Height in cm, plus a build note (weight class, musculature).
3. Head sheet: front, side and 3/4, with eyes, hair and ears clear.
4. Expression sheet: neutral, happy, angry, sad, surprised, determined, pain/effort.
5. Callouts: skin tone, eye color, hair, tattoos/scars, and each costume piece with its material (leather, cotton, mesh, tape).
6. Variants: fight outfit vs story outfit, and any damage states.
7. Fighting style and stance (for example "Muay Thai, orthodox").

If only illustrations exist, task group 2 produces a derived sheet for approval first.

### D5. DCC baseline: Blender, with Maya allowed
Blender is the studio's baseline for retopology, UVs, rigging and export: it is free, its UE FBX export is mature, and artists can use it at home. Maya is accepted per artist, as long as the export matches the same FBX profile. The validator checks the exported FBX and the UE asset, not the DCC file, so the tool choice doesn't matter to the pipeline.
Sculpting uses ZBrush or Blender. Texturing uses **Substance 3D Painter** or hand-painting in Blender, exporting to the cel set in D10 (BaseColor / ShadeColor / ILM). The cel set is mostly flat color, so Painter is optional; a character artist can paint it in any tool. Hair uses cards only (see D9). Groom/strand hair is not used, even for cinematics, because it would not fit the min-spec budget.

### D6. Validation as an Editor Utility / Python script in UE
Automated checks (scale, triangles, LODs, slots, UV overlap, naming, influences, ARKit curves, sockets) run as a UE Python editor script that writes a JSON and Markdown report next to the asset. Manual sign-offs (ROM, close-up, likeness) are recorded in the same report.
**Why**: running checks in the engine validates what actually ships, and it is easy to add to CI later.
**Alternatives**: DCC-side validators per tool. They duplicate effort across Blender and Maya, and they miss import-time problems.

### D7. Version control: Git LFS now (director decision, 2026-12-10), Perforce when the team grows
Git LFS is in place now (`.gitattributes`: `.uasset`, `.umap`, `.blend`, `.fbx`, `.psd` and similar are LFS-tracked and **lockable**). File locking needs a hosted LFS server (for example GitHub); a local or file:// remote can store LFS objects but cannot lock. Revisit Perforce (free up to 5 users, better UE integration) when concurrent editing of `.uasset` files becomes common.
**Repository layout**:
```
/ArtSource/Characters/<C###_Name>/
    00_Reference/   (versioned reference package + director approvals)
    01_Blockout/
    02_Sculpt/
    03_Retopo_UV/
    04_Texture/     (Substance .spp)
    05_Rig/         (.blend / .ma)
    06_Export/      (FBX handed to engine)
/Game/  (UE project Content)
    Characters/_Shared/  (FighterSkeleton, IK Rig, Retargeter, ROM anims, master materials)
    Characters/<C###>/   (meshes, materials, textures, physics asset, validation report)
    Maps/Dev/RigGym
```

### D8. Hiring: first roles for this pipeline
| Role | Load | Must-have | Owns |
|---|---|---|---|
| **Character Artist** | Full-time | Realistic/stylized anatomy sculpting, game retopo, Substance Painter, a portfolio with game-ready humans | Specs: reference-intake (derived sheets), model-production |
| **Technical Artist / Character Rigger** | Full-time | UE5 skeletons, Control Rig, IK Retargeter, skinning, Python, blendshapes/MetaHuman | Specs: fighter-skeleton, facial-rig, engine-integration, validator |
| **Technical Animator** | Part-time/contract for the pilot | Mocap cleanup, retargeting, combat animation | ROM and test clips, grapple pairing check |
| **Concept Artist** (optional) | Contract | Turnaround sheets | Turning loose director art into sheets if needed |

The Technical Artist is the **critical first hire**. They own the skeleton standard that everything else depends on.

### D9. Lean scalability profile ("PS4-generation" target)
The director's priority is a solid fighting experience on modest hardware; the VN side adapts to that. The pipeline therefore targets the min-spec machine from day one instead of scaling down later:
- **Rendering**: Lumen, Nanite and Virtual Shadow Maps are **off** in the shipping Low/Medium presets. The arena is small and its lighting fixed, so it uses **baked lightmaps** plus one dynamic key light for character shadows. Higher presets can turn on extras, but nothing about the characters depends on them.
- **Frame target**: locked 60 fps at 1080p, Low preset, on GTX 1050 Ti / RX 570 class hardware. Characters get 3.0 ms of GPU time combined, and 150 MB of GPU memory each (see the engine-integration spec).
- **Character budgets**: LOD0 at 60k triangles or fewer (head and hair at 20k or fewer). Textures are authored at 4K and shipped at 2K or below. Texture memory is 128 MB or less at High and 48 MB or less at Low (see the model-production spec).
- **Secondary motion instead of simulation**: no Chaos Cloth on fighters. The fight gear is tight-fitting and needs none. Loose story-outfit pieces (hood, hoodie hem, cargo pockets, drawstrings) get a few physics-driven bones (AnimDynamics / Rigid Body node), which cost far less than cloth simulation.
- **Hair cards**, as above. Short hairstyles like Rin's bob suit cards well.
- **Facial animation**: morph targets on the GPU. Lip-sync is **automatic from voice audio** (director decision), using a runtime or offline audio-to-viseme tool. Hand-keyed lip-sync is not budgeted.

**Alternatives**: Godot 4 (its own requirements match the director's minimum-spec text almost word for word) would run lighter, but the D1 reasons (IK, motion warping, physical animation, retargeting ecosystem) still apply. UE5 with this profile hits the same hardware.

### D10. Art direction: anime/cel shading (director decision, 2026-12-10)
- **Lighting model** (as built, `M_XOX_Cel`): an **Unlit** material with custom lighting in one HLSL Custom node. A Material Parameter Collection (`MPC_XOX_Lighting`) carries the key light direction and color. Unlit gives exact control of the anime split and costs less than Default Lit. Trade-off: no received shadows from other objects (self-shading comes from the N·L step). Add a shadow-receiving variant only if the arena needs it. The material does a hard step on N·L, offset by the ILM shadow bias, between Base Color and Shade Color, plus a stepped rim and a specular highlight from the ILM mask. No Substrate, SSS or ray tracing is used. This is **cheaper than PBR skin** and suits the min spec.
- **Faces**: face normals are edited (transferred from a sphere/proxy) and a face shadow threshold map (SDF-style) is used, so nose and cheek shadows fall in clean anime shapes as the light turns, instead of the blotchy N·L shadows you get on a face.
- **Outlines** (as built, `M_XOX_Outline`): a UE **Overlay Material** pass. It is two-sided and masked to back faces via TwoSidedSign, pushed out along the normal, with width scaled by camera distance and optional vertex-color R. It is one extra draw per mesh, with no post-process cost.
- **Colour pipeline**: cel colours must render as painted. Levels and arenas get an unbound post-process volume with **Tone Curve Amount = 0** and **Expand Gamut = 0** (`PPV_CelColour` in RigGym). The filmic tone curve crushed and over-saturated darks (chestnut hair measured S 0.94 / V 0.15). The shadow tint is near-neutral (≈0.86, 0.80, 0.82) so shadows don't shift hue.
- **Eye and line definition**: the cel material has an **InkCrush** option (InkLow/InkHigh) that pulls near-black texels (lashes, liner) back to black after texture filtering. It is on for faces. **VN close-ups must have face textures fully resident**: with streaming, the camera cut sampled low mips and the irises smeared (measured lash luminance 0.20 vs 0.01 when resident). Use non-streamed or pre-streamed face/eye textures for VN shots, and keep eye detail in a dedicated eye texture for the game mesh.
- **Damage states (bruising, cuts, redness)**: masks in the cel material, driven by per-zone scalar parameters, drawn as flat-toned shapes. As built (task 7.4): growth-field masks in the face's UV1 front projection (authored as front-view zones in `damage.json`), thresholded by per-character amounts in Custom Primitive Data (0 bruise, 1 cut, 2 redness, 3 blush, 4 sweat), so two fighters sharing the materials differ and a change costs nothing at runtime. Blush (happy) and sweat (pain) use the same path.
- **Alternatives**: post-process toon (screen-space). It is simpler to start with but costs full-screen passes on the min-spec GPU and gives less art control. Rejected.

### D11. Fight-capable story outfits
Rin can fight in her street clothes. Fight-capable outfits therefore pass the same ROM and combat tests as fight gear and get their own hit/hurt volumes. The open hoodie and baggy cargo pants rely on physics bones (D9), with corrective blendshapes or bone-driven scaling at the hip and knee to stop clipping in high kicks. No cloth simulation is used.

## Risks / Trade-offs

- **[Grapple alignment between very different body sizes]** → Motion Warping plus FBIK hand alignment to grab sockets. The rig gym grapple station tests the extreme pair (smallest vs largest) early, not only the pilot.
- **[Stylized art fights MetaHuman's realistic topology]** → decide the D3 branch once the pilot images arrive. The custom blendshape route is the default and always works, just more slowly.
- **[Close-up quality vs. fight performance budget]** → VN and cinematic cameras force LOD0, and VN scenes contain at most a few characters with no fight simulation running, so they have budget to spare. The perf requirement is measured in the harder two-fighter arena case.
- **[2 GB VRAM ceiling]** → per-character memory caps, 2K maximum shipped textures, and streaming pools sized for the Low preset. Check early in task 5.4 with stand-in meshes, before C001's textures exist.
- **[macOS support]** → newer UE5 releases favor Apple Silicon. Confirm Intel-Mac support for the pinned engine version; if it is dropped, the macOS minimum becomes Apple Silicon.
- **[Contractor-made designs]** → confirm that the contractor's agreement assigns copyright in the character designs to the studio before the designs are used in a shipping product.
- **[Director's designs change after modeling starts]** → versioned reference packages with deltas, so the cost of each change is visible.
- **[AI-generated blockouts leak into production]** → validation rejects non-standard topology indirectly (ROM and deformation tests). The rule in D3 makes it explicit.
- **[UE version churn]** → pin the engine version per milestone, and only upgrade between milestones after the rig gym re-validates.
- **[Single shared skeleton is too rigid for an extreme design (for example a non-human or giant antagonist)]** → the escape hatch in D2: a compatible skeleton plus a retargeter. Flag such characters at intake.

## Migration Plan

Not applicable (greenfield). Rollout order:
1. Engine project, repository and shared skeleton first. Everything else depends on them.
2. Pilot character runs the full pipeline.
3. The pipeline documentation is revised with what the pilot taught, before character #2 starts.

Rollback: there is no rollback for the pilot, but changes to the skeleton standard after the pilot MUST go through a new OpenSpec change, because they affect every animation.

## Open Questions

Resolved:
- Pilot character: **C001 Rin Kawamura**, the main character (director, 2026-12-10).
- Minimum spec: GTX 1050 Ti / RX 570 class, 2 GB VRAM, 8 GB RAM, Windows/Linux/macOS, with UFC 4 as the fidelity baseline (director, 2026-12-10). See D9.
- Lip-sync: automatic from audio (director, 2026-12-10). Tool: Rhubarb Lip Sync, offline, English (director, 2026-12-12).
- Shading: anime/cel (director, 2026-12-10). See D10.
- Damage states: bruising, cuts, redness (director, 2026-12-10).
- Street outfit: fight-capable (director, 2026-12-10). See D11.
- Reference sources: the director generates the sheets from the contractor's designs; no layered files exist. Copyright is held by the studio (director, 2026-12-10).

Still open:
- ~~Which audio-to-viseme tool to use for auto lip-sync.~~ **Decided 2026-12-12 (director): Rhubarb Lip Sync, offline, English voice.** Rhubarb runs on each voice WAV plus its transcript; `Tools/ue/bake_lipsync.py` maps its mouth shapes to the 15 Meta viseme morphs (`Tools/ue/lipsync_map.json`) and bakes them into a clip per line. No runtime cost on min spec.
