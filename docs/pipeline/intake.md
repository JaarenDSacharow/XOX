# Character Intake Procedure

Spec: `character-pipeline/reference-intake`. Owner: Character Artist (review) + Director (sign-off).

## Steps
1. **Assign an ID.** Take the next free `C###`. Create `ArtSource/Characters/C###_<Name>/` by copying `_Template/`.
2. **File the images.** Put the received images in `00_Reference/v1/`, renamed to `<C###>_<Kind>_<Variant>_v1.png`. Keep the originals unchanged.
3. **Fill in `character.md`** with the vitals and fighting-style metadata the director supplied. Where you read color values off the art, mark them *proposed*.
4. **Run `intake-checklist.md`.** Measure the resolution in pixels; don't eyeball it.
5. **Set the status:**
   - *Intake Complete*: all A and B items pass.
   - *Blockout Only*: A passes, B (resolution) fails.
   - *Intake Incomplete*: any A item fails. List every missing item.
   - Section C (expression sheet) blocks only facial rig acceptance, not modeling.
6. **Request the missing items** from whoever owns the art (director or contractor), with the checklist's missing-items list attached.
7. **Get sign-off.** The director confirms the package version and any *proposed* values in `approval-record.md`. Modeling starts only after this, and only as far as the status allows.

## Design changes
A change to an approved design gets a new `v<N+1>/` folder, a new checklist section and a new approval row listing the delta. The modeler then updates the work in progress against that delta only.

## Loose images
If only illustrations arrive (no orthographic views), a concept or character artist produces a derived turnaround and expression sheet first (task 2.4), and those go through this same procedure.

## Dry run: placeholder package (procedure test, 2026-12-10)
Placeholder `C000_Placeholder`, with one front illustration, no side or back view, no height:
- A1 ✓ (front only), A2 ✗, A3 ✗, A4 ✗, A5–A10 ✗ → **Intake Incomplete**.
- Missing-items list produced: side view, back view, height, face front and 3/4, callouts, metadata, variants, sign-off.
- Loose-image rule triggered → derived-sheet step (task 2.4) applies.

Result: the procedure gives a clear status and an actionable request list. No changes needed.
