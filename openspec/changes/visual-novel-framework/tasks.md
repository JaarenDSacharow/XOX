# Tasks

## 1. Hosted workspace

- [x] 1.1 Set up Tools/ChapterStudio and an isolated XOX hosting target with a sign-in shell. Document deployment and rollback. Verify the target guard rejects Fog and the public build contains no story records or private credentials.
- [x] 1.2 Add invited artist and director access with server-enforced membership and revocation. Test signed-out, nonmember, revoked, self-promotion and cross-project requests against the rules emulator.
- [x] 1.3 Build a shared library with incomplete drafts and immutable revisions. Test concurrent saves, lost acknowledgments, retry, comparison and restore without overwriting another editor's changes.
- [ ] 1.4 Deploy the staging workspace and demonstrate an artist saving a draft and the director opening it from a second browser on another machine. Verify revocation and document invitation and recovery steps.
  *Deployed https://xox-chapter-studio-8f27.web.app/ with director access only, as requested. Two isolated Chrome contexts passed the shared draft and revocation checks against the emulator. The live two-machine check awaits artist access. See Tools/ChapterStudio/README.md.*

## 2. Story records and checks

- [x] 2.1 Define versioned backup and playable formats with stable references, facts and asset keys. Document both with a two-chapter placeholder fixture and verify round-trip preservation and private-note exclusion.
- [x] 2.2 Implement graph diagnostics and add fixtures for duplicate IDs, missing targets, unsupported expressions, empty choices, closed cycles, unreachable scenes, cross-chapter breaks and placeholder warnings. Verify source field locations.
- [x] 2.3 Check every encounter's win, loss and draw links. Verify an immediate ending, a forced retry and a shared win/loss destination fail while three distinct aftermaths with a later merge pass.

## 3. Artist workspace

- [x] 3.1 Build the scene list, dialogue rows, asset pickers and live placeholder stage. Verify a writer can add, reorder and revise scenes without entering IDs or code.
- [x] 3.2 Build choice, condition, effect and fight editors with linked branch map and inline scene creation. Verify incoming links, undo, duplicate, rename and delete checks.
- [x] 3.3 Add backup, import-as-copy, check and clickable diagnostics. Test lost connectivity and recovery in a fresh profile. Publish a short artist walkthrough verified against the staging site.

## 4. Preview, review and release

- [x] 4.1 Add browser rehearsal, editable test facts, step back, simulated results and route history. Verify both opening choices, all three outcomes and both loss responses with no draft mutation.
- [x] 4.2 Add revision-specific submissions, feedback and director approvals. Test direct artist approval denial and a later edit during review. Verify the reviewed snapshot stays fixed.
- [x] 4.3 Freeze release manifests and export checked bundles. Test a mixed chapter catalogue, a stale approval and exclusion of private notes. Document how to reproduce a reviewed export.
- [ ] 4.4 Deploy the hosted writer workflow with restricted access. Run the artist walkthrough remotely from a clean browser and verify creation, review and handoff with both development workstations offline.
  *2026-12-20 — Deployed to XOX. Verified hosted files, anonymous denial and sign-in redirect. Two isolated Chrome sessions passed against demo Firestore. Live artist acceptance remains pending under director-only access.*

## 5. Unreal reader

- [ ] 5.1 Implement staged editor import with the shared fixtures. Compare Studio and importer diagnostics and verify an invalid bundle leaves the previous playable catalogue intact. Document import and rollback.
- [ ] 5.2 Add a dedicated story map and reader with narration, portraits, expressions, dialogue, choices and fallbacks. Test wrapping at 1080p, missing assets, keyboard and gamepad focus and held confirm.
- [ ] 5.3 Implement conditional routes and durable checkpoints. Test save and resume at choices and chapter boundaries, incompatible revisions and interrupted writes. Compare visible beats and facts to preview traces.

## 6. Fight handoff

- [ ] 6.1 Bind the story run, player side and generated bout ID before live combat. Test an interrupted launch, abandonment and fresh attempt. Verify standalone saves and practice remain independent.
- [ ] 6.2 Commit the matching confirmed result with the destination and effects. Test all methods, both player perspectives, double stoppage, tied cards, duplicate callbacks, stale results and interrupted saves. Document recovery.
- [ ] 6.3 Play through the two-chapter sample in Unreal with actual victory, defeat and draw results. Verify a loss opens the film room and continues without retry, reload retains the outcome and later dialogue matches browser preview. Rerun the existing match suite.
