# Proposal

## Why

The game (working title **XOX**) is a 3D MMA-style fighter fused with a visual novel: each chapter tells a story and ends in a cage/arena bout between that chapter's protagonist and antagonist. Every hour of story and every second of fighting runs through the same cast, so the first thing the team needs is a repeatable, documented path from the director's 2D character designs to an engine-ready, fully rigged 3D fighter. With no pipeline, every artist will invent their own proportions, skeleton, naming and export settings, and the fight animations (jabs, kicks, sidesteps, clinches, takedowns) will not transfer between characters. That gets very expensive by the third fighter.

This change sets that pipeline up and proves it end-to-end on **one pilot character** built from the director's images.

## What Changes

- **Engine decision recorded**: Unreal Engine 5 (5.5+ at kickoff) is the target engine. The reasons are in `design.md`: full-body IK, Control Rig, Motion Matching, physics-driven hit reactions, MetaHuman-grade facial tooling for the VN close-ups, and a large hiring pool.
- **Character reference package standard**: a defined intake format for the director's designs. **Character sheets are strongly preferred over loose images.** At minimum they should include an orthographic front, side and back turnaround in a neutral A-pose, a height and scale callout, face close-ups and expression sheets, and material and color callouts. Loose images are still accepted, but they go through an extra "sheet-ify" step before modeling starts.
- **Shared fighter skeleton standard**: one humanoid skeleton that every fighter uses. It is compatible with the UE5 Mannequin hierarchy, so the team can use Epic's retargeting tools, marketplace and mocap animation, and Motion Matching. It adds fighter-specific sockets and IK targets for grappling, clinches and strike contact points.
- **Model production standard**: polycount and LOD budgets, topology rules for extreme deformation (deep shoulder and hip rotations in kicks and grappling), UV and texel density, PBR texture sets, hair and cloth approach, and naming.
- **Facial rig standard**: ARKit-compatible blendshapes (52) plus a small set of VN-specific expressions, so the same head works for cinematic close-ups, dialogue lip-sync and in-fight pain and effort faces.
- **Engine integration and validation**: the import profile, Physics Asset, hit and hurt collision volumes, IK Retargeter setup, a "rig gym" test level, and an automated validation checklist a character must pass before it counts as done.
- **Pilot deliverable**: one character from the director's designs, rigged, skinned, with facial blendshapes, imported into UE5, playing retargeted locomotion, jab, kick and sidestep test animations, and passing validation.

## Capabilities

### New Capabilities
- `character-pipeline/reference-intake`: The required content and format of the character reference package (character sheets) and the review gate before modeling starts.
- `character-pipeline/model-production`: Mesh, topology, UV, texture, LOD and naming standards for fighter characters, including the source-file and export structure.
- `character-pipeline/fighter-skeleton`: The shared body skeleton, bone naming, fighter sockets and IK targets, skinning and deformation quality bars.
- `character-pipeline/facial-rig`: The facial blendshape and expression set that serves VN dialogue, cinematics and in-fight reactions.
- `character-pipeline/engine-integration`: UE5 import, physics and collision assets, retargeting, the rig-gym test level, and the validation gate that marks a character "engine-ready".

### Modified Capabilities
None. This is a greenfield project with no existing specs.

## Impact

- **Repository**: creates the initial project layout for art source, exports and the UE5 project (see `design.md` for the folder structure and the version-control choice: Perforce or Git LFS).
- **Tools and licenses**: Unreal Engine 5 (free until $1M revenue, then 5% royalty). Blender (free) is the baseline DCC, and Maya is optional per artist. ZBrush or Blender for sculpting. Substance 3D Painter for texturing. Optionally an AI image-to-3D tool for blockouts only.
- **Team and hiring**: defines the first roles to hire for this pipeline: a character artist, a technical artist/rigger, and part-time technical animator support. See `design.md`.
- **Downstream systems**: the combat system, animation library, VN presentation layer and cinematic camera work all depend on the skeleton and facial standards set here. Changing them later is expensive, so they are fixed in this change.
- **Out of scope**: the combat gameplay system, the animation library beyond test clips, the VN dialogue system, arena environments, and characters other than the pilot.
