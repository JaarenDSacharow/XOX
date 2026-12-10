# Intake Checklist: `<C###_Name>` (package v`<N>`)

Copy this file into `ArtSource/Characters/<C###_Name>/00_Reference/` and fill it in for each package version.
Source spec: `openspec/.../specs/character-pipeline/reference-intake/spec.md`.

**Reviewer:** ____  **Date:** ____  **Package version:** v__

## A. Blocking for modeling (any ✗ → "Intake Incomplete")

| # | Item | Requirement | ✓/✗ | Notes / file |
|---|---|---|---|---|
| A1 | Front full-body view | Orthographic, A-pose or T-pose | | |
| A2 | Side full-body view | Same scale as A1 | | |
| A3 | Back full-body view | Same scale as A1 | | |
| A4 | Height | In cm | | |
| A5 | Face close-up, front | | | |
| A6 | Face close-up, 3/4 | | | |
| A7 | Color/material callouts | Skin, hair, eyes, each costume piece | | |
| A8 | Fighting-style metadata | Style/discipline, stance, build notes | | |
| A9 | Variants declared | Every costume variant + damage states, or "none" | | |
| A10 | Director sign-off | Name, date, package version (see `approval-record.md`) | | |

## B. Resolution gate

| # | Item | Requirement | ✓/✗ | Measured |
|---|---|---|---|---|
| B1 | Full-body views | At least 2000 px tall each | | |
| B2 | Face close-ups | At least 1500 px tall | | |

B fails, A passes → status **"Blockout Only"**: blockout may start, sculpting may not.

## C. Blocking for facial rig acceptance only

| # | Item | Requirement | ✓/✗ | Notes |
|---|---|---|---|---|
| C1 | Expression sheet | Neutral, happy, angry, sad, surprised, determined, pain/effort, on this character's face; or a director waiver | | |

## D. Advisory (non-blocking; record for the modeler)

| # | Check | Notes |
|---|---|---|
| D1 | Views consistent with each other (hair shape, costume seams, proportions) | |
| D2 | Height vs. head count plausible | |
| D3 | Layered source files available | |
| D4 | IP/copyright assignment confirmed for contractor-made art | |
| D5 | Extreme design (outside 150–215 cm, non-human)? → flag the skeleton escape hatch | |

## Result

- [ ] **Intake Complete**: all of A and B pass
- [ ] **Blockout Only**: A passes, B fails
- [ ] **Intake Incomplete**: missing items listed below

Missing / requested items:
1.
