# C001 Facial Route Decision (design D3, task 2.5)

**Date:** 2026-12-10  **Decision:** **custom blendshapes**. MetaHuman is not used for Rin.

## Why
- **Style:** the v1 sheets show an anime-influenced face: enlarged eyes with heavy upper lash lines, a small simplified nose, a small mouth and soft jaw. MetaHuman's topology and DNA are built for realistic human proportions. Fitting it to this face (Mesh to MetaHuman) would pull it toward realism and lose the likeness, and its rig expects realistic eye shapes.
- **Budget:** a MetaHuman head is far heavier than our 20k-triangle head-plus-hair budget, and its rig logic is costly on the min-spec target (design D9).
- **Fit to spec:** the ARKit-52 naming standard (facial-rig spec) doesn't require MetaHuman. Sculpted ARKit-named morph targets still accept Live Link Face capture and audio-driven auto lip-sync.

## How
1. Sculpt the 52 ARKit shapes on the final head topology (task 7.2), using a blendshape-transfer tool from a generic ARKit base head as a starting point, then hand-correct them for the anime eye and mouth shapes.
2. Sculpt the seven VN expression presets as combinations of ARKit shapes plus corrective shapes, matched against the expression sheet once it arrives (task 7.3).
3. Map visemes for auto lip-sync from the ARKit mouth and jaw shapes. A smaller anime mouth needs smaller jaw-open ranges, so tune them per character.

## What would change this
If the director moves the art direction to realistic, revisit this before task 7.2. The body work is unaffected either way.
