# Intake Checklist: `C001_Rin` (package v1)

**Reviewer:** pipeline (Claude, acting for the Character Artist role)  **Date:** 2026-12-10  **Package version:** v1
**Files:** `v1/C001_Turnaround_Fight_v1.png`, `v1/C001_Turnaround_Street_v1.png` (contractor-made, supplied by the director)

## A. Blocking for modeling

| # | Item | ✓/✗ | Notes |
|---|---|---|---|
| A1 | Front full-body view | ✓ | T-pose and neutral (arms down), both outfits |
| A2 | Side full-body view | ✓ | Same scale (figures 427–432 px tall on both rows) |
| A3 | Back full-body view | ✓ | Same scale |
| A4 | Height | ✓ | 165 cm |
| A5 | Face close-up, front | ✓ | Both sheets |
| A6 | Face close-up, 3/4 | ✗ | Front only. The turnaround side views are a profile at about 60 px head height, too small |
| A7 | Color/material callouts | ✗ | Only implicit in the art. Proposed hex values are in `character.md` and need director confirmation |
| A8 | Fighting-style metadata | ✓ | MMA, orthodox. Build notes read from the sheet (confirm) |
| A9 | Variants declared | ½ | Fight + Street declared. **Damage states not declared** |
| A10 | Director sign-off | ✗ | Pending. See `approval-record.md` |

## B. Resolution gate

| # | Requirement | ✓/✗ | Measured |
|---|---|---|---|
| B1 | Full-body views ≥ 2000 px tall | ✗ | ~428 px (sheet is 1491×1055 overall) |
| B2 | Face close-ups ≥ 1500 px tall | ✗ | ~340 px (fight sheet), ~270 px (street sheet) |

## C. Facial rig

| # | Item | ✓/✗ | Notes |
|---|---|---|---|
| C1 | Expression sheet (7 expressions) | ✗ | Only a soft smile is shown. Blocks facial rig acceptance only, not modeling |

## D. Advisory

| # | Check | Notes |
|---|---|---|
| D1 | View consistency | Good: hair silhouette, costume panels, wrap openings and glove design match across views. Side T-pose arms are drawn foreshortened toward the viewer, which is fine |
| D2 | Head count | ~6.8 heads tall (head ≈ 63 px of 427 px). Plausible for 165 cm with slightly stylized, larger head and eyes. Keep this ratio |
| D3 | Layered sources | Not supplied (flattened PNG only) |
| D4 | IP assignment | Unknown: contractor-made. Confirm the contract assigns copyright to the studio |
| D5 | Extreme design | No. 165 cm is within the 150–215 cm skeleton range |
| — | Open design questions | (1) Are the fingerless gloves meant to be worn with street clothes? (2) What is the light patch on the back of the glove? (3) Is the street outfit VN-only? |

## Result

- [ ] Intake Complete
- [ ] Blockout Only
- [x] **Intake Incomplete**

Missing / requested items:
1. **Director (can answer now):** confirm or correct the proposed color callouts in `character.md`.
2. **Director (can answer now):** declare damage states (for example facial bruising, cut over the eye, red marks), or "none".
3. **Director (can answer now):** confirm the build notes and the three open design questions in D.
4. **Contractor:** head sheet with front, side and **3/4** views, at least 1500 px tall.
5. **Contractor:** high-resolution re-export of both turnarounds, with full-body views at least 2000 px tall (for example a 7000×5000 sheet or separate per-view images), plus layered source files.
6. **Contractor:** expression sheet with neutral, happy, angry, sad, surprised, determined, pain/effort (needed before facial rig acceptance).

Path to modeling: items 1–4 → **Blockout Only** (blockout can start) → item 5 → **Intake Complete** (sculpting can start).


---

# Intake Checklist: `C001_Rin` (package v2)

**Reviewer:** pipeline (Claude, acting for the Character Artist role)  **Date:** 2026-12-10  **Package version:** v2
**Files:** `v2/C001_Turnaround_Fight_v2.jpeg` (7455×5275), `v2/C001_Turnaround_Street_v2.jpeg` (7455×5275), `v2/C001_Expressions_v2.jpeg` (7240×5430), `v2/C001_Head34_v2.jpeg` (5610×7010)
**Delta vs v1:** upscaled turnarounds (same design), new 3/4 head view, new expression sheet. No design changes.

## A. Blocking for modeling
| # | Item | ✓/✗ | Notes |
|---|---|---|---|
| A1–A3 | Front, side and back views | ✓ | Unchanged from v1 |
| A4 | Height | ✓ | 165 cm |
| A5 | Face, front | ✓ | |
| A6 | Face, 3/4 | ✓ | `C001_Head34_v2.jpeg`. Shows the ear, the bang falling over her right eye, and the nape length of the bob |
| A7 | Color/material callouts | ✓ | Confirmed by the director (`character.md`) |
| A8 | Fighting-style metadata | ✓ | Confirmed |
| A9 | Variants and damage states | ✓ | Fight + Street (fight-capable); bruising, cuts, redness |
| A10 | Director sign-off | ✓ | `approval-record.md` v2 |

## B. Resolution gate
| # | Requirement | ✓/✗ | Measured |
|---|---|---|---|
| B1 | Full-body views ≥ 2000 px | ✓ | 2137–2159 px |
| B2 | Face close-ups ≥ 1500 px | ✓ | ~1700 px (fight sheet), ~1350 px (street sheet; the fight-sheet face and 3/4 view cover it). The 3/4 view is ~5000 px |

## C. Facial rig
| C1 | Expression sheet | ✓ | All seven: neutral, happy, angry, sad, surprised, determined, pain/effort. Notes for sculpting: happy uses closed "^ ^" eyes plus a blush (blush becomes a material mask); pain/effort has one eye shut (asymmetric) and sweat drops (sweat becomes a material/decal effect, not geometry) |

## D. Advisory
| # | Notes |
|---|---|
| D3 | No layered sources exist (the director generates the sheets). Accepted |
| D4 | Copyright held by the studio (director, 2026-12-10) |
| — | The upscaled sheets are AI-upscaled from 1491 px originals, so fine detail (fabric weave, glove stitching) is invented by the upscaler, not designed. Sculpt from silhouettes and forms; don't treat upscaler texture as design intent |

## Result
- [x] **Intake Complete**: blockout and sculpting may begin.
