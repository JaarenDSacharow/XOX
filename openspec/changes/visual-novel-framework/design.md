# Design

## Context

XOX runs on Unreal 5.9. The Blueprint project has no story scene. In Tools/ue/story.dsl, ContinueStory writes BP_BoutResult only after Continue. The default XOX_LastBout slot holds a single replaceable result. Tools/ue/match_input.dsl starts a new bout on replay. A global check for the most recent winner could attach yesterday's practice opponent to today's story.

Fog Over the Commons Case Studio already gives the writer a draft library, structured editing, validation, import and download. Adopt that working pattern. XOX needs direct control over the actual dialogue and a way to rehearse losing a fight.

## Goals / Non-Goals

**Goals**

- Let one artist script and preview a playable chapter in a browser without Unreal, JSON editing or generated prose.
- Make loss as deliberate and testable as victory. Preserve earlier choices when routes converge.
- Support end-to-end play with temporary text and missing art.

**Non-Goals**

- Texture changes, final performances, canonical plotting, combat redesign, generated scripts and a general scripting language.
- Live character-by-character coediting and automatic deployment of game content. Both people can work concurrently using independent chapter revisions.

## Decisions

### 1. Chapter Studio comes first

Build Tools/ChapterStudio as a hosted, invite-only web app with a sample project. After sign-in open **Shared chapters** with New, Duplicate, Import and Resume. The writing view has an ordered scene list on the left, dialogue rows and an exit picker in the middle, and a live stage preview on the right. A branch view shows named arrows with text labels, unresolved links and incoming links. Selecting an arrow opens its exit controls. The list supports the same work without dragging nodes.

The writer adds a scene, picks a speaker and expression, types lines or marks them as placeholders, then selects Next, Choice, Fight, Next chapter or End. A Fight card shows three permanent destination pickers. Each has Create scene and Preview from here. A small **Remember** control sets a named fact and **Show if** selects a condition from the same list. Keep technical keys hidden by default.

### Hosted collaboration from day one

Follow the hosted Case Studio model. Propose a separate XOX Firebase project with Hosting, Google sign-in and Firestore. Keep the artist's workflow entirely in the browser. Both users can work while the other computer is off. Never deploy into Fog, reuse its membership data or ship credentials with the site. An offline file editor would put the burden of merging revisions on the writer.

Serve a public sign-in shell with no project content. Enforce enabled membership and project scope on every request through database rules and any server endpoints. Provision memberships through a trusted director operation. Keep privileged credentials off clients. Reject self-enrollment, cross-project access, history rewrites and artist approvals. On revocation, deny further requests and clear the authenticated view. Previously downloaded backups remain outside service control.

The cloud library is authoritative. Store stable chapter identity and a head revision pointer separately from immutable snapshots. Record author, server time, parent ID and change note. Commit a new snapshot and compare-and-advance its head in one transaction. Give each save a request ID so retry after an unknown response is safe. Keep editor layout and preview state per user. Display Saving, Saved, Unsynced or Conflict accurately. Preserve edits on connection loss and offer backup. On conflict show both versions and allow a separate copy or explicit reconciliation. Restore by creating a new revision. Importing a backup creates a separate shared copy. Duplicating for a new chapter remaps internal links.

The artist sends a revision for review. The director opens that exact version, previews the branches and approves or requests changes with a note. Review status is separate from content. Freeze an approved release manifest of chapter revision IDs and catalogue version. Validate that exact set again on export. A new draft never changes an existing release. Both roles can download drafts for backup and export test bundles. Only the director can issue a release bundle. Game integration remains an explicit import step, independent of hosting deployment.

### 2. Separate private drafts from playable content

Use versioned UTF-8 JSON. A project backup contains chapters, library metadata, layout, notes and unfinished fields. A playable bundle contains a manifest and validated chapter records projected through a field allowlist. Keep one editable source per chapter under Story/Chapters and a catalogue of speakers, expressions, backgrounds, encounters and declared boolean facts. Use stable machine IDs independent of display names and list order.

| Record | Fields and behavior |
| --- | --- |
| Chapter | ID, title, entry scene and scenes |
| Scene | ID, title, background key, ordered beats and one exit |
| Beat | ID, narration or speaker, portrait key, expression, left/right placement, text or explicit placeholder, optional visibility test |
| Choice | Ordered options with IDs, labels, conditions, assignments and targets. Include an unconditional fallback |
| Fight | Encounter ID, approved fight preset, win/loss/draw targets and per-result assignments |
| Target | Local scene ID or explicit chapter and scene pair |
| Facts | Declared booleans default false. Encounter results are keyed by encounter ID with unset, win, loss or draw values |

Evaluate all conditions as equality tests joined by AND. Choices use the state visible when confirmed. Apply assignments once before evaluating the destination. Store the most recent result for a repeated encounter and retain the individual bout records. Avoid free-form expressions, filesystem paths and embedded executable code.

Use a shared set of valid and invalid fixtures and expected route traces for Studio and the Unreal importer. Verify uniqueness, references, fallback options, reachable content, closed cycles and loss continuation. Follow unconditional links through empty scenes. Reject automatic loops and loss paths that can only end or replay the same encounter before the next story beat. The loss destination must have an unconditional beat and an unconditional onward path to another playable beat. An optional rematch can coexist with that path.

### 3. Preview and game follow the same steps

Resolve a beat, show it, then wait for a fresh confirmation. At the end of a scene resolve its exit. Preview offers a result selector in place of combat and keeps a stack of isolated state snapshots for Back. Show the traversed scenes, chosen options and fact changes. Resolve portrait keys through a catalogue and show a labeled silhouette on failure. Blank marked lines display a neutral cue such as [Rin · dialogue pending]. Keep private author instructions out of the preview's player view and all game data.

Use an editor-time importer under Tools/ue to validate a bundle in staging and generate Blueprint-readable tables and a catalogue in /Game/Story. Switch the catalogue reference only after a successful load check. Retain the previous version for rollback. This keeps parsing and Python out of the packaged game. A dedicated story map and reader widget handle text, portraits, choices, keyboard and gamepad focus. Keep the combat HUD confined to combat. Test long lines by wrapping and paging at 1080p.

### 4. Correlate a fight before it starts

1. Save the encounter checkpoint. Launch the existing fight through a story entry point. After NewIdentity and before live input, bind the actual BoutID to the story run, chapter, scene, encounter and player side. The pilot uses the current Red controls. Test White perspective with a result fixture.
2. For story fights only, use the existing ResultSlot parameter with a slot scoped to the story run and pending bout. Preserve XOX_LastBout for standalone matches. Suppress practice shortcuts in story mode. Leaving a fight without confirming a result returns to the encounter checkpoint.
3. On Continue, require a successful BP_BoutResult write and match its GUID to the checkpoint. Map DRAW first, then compare the winner to the recorded player side. Store the entire report. A loss always enters the authored loss scene.
4. Commit the destination, effects, consumed ID and cleared pending state in one story snapshot before displaying the next scene. Repeated notifications for consumed IDs do nothing. Keep a pending result until the checkpoint succeeds. If the save fails, offer retry from the saved report without forcing another fight.
5. On resume, reconcile a matching pending report first. With no match, offer to restart the encounter with a new ID. Never infer defeat from a missing result.

Persist story run ID, content version, stable position, choices, facts, pending encounter and consumed reports in alternating save slots. Write the next generation to the inactive slot and verify it before acknowledging progress. Recover the latest valid generation. Preserve incompatible saves and offer recovery rather than silently clearing progress.

### 5. Noncanonical rehearsal

| Step | What the writer tests |
| --- | --- |
| Chapter 1 · Before the bell | Promise to return or decline. Both paths reach the same sparring match |
| Win · Invitation | A placeholder line offers Rin a place on the card |
| Loss · Film room | Rin studies the opening she missed and chooses whether to ask for help. Both options continue |
| Draw · Split opinions | Two placeholder reactions leave the decision unresolved |
| Chapter 2 · Back at the gym | All three routes meet. The promise changes an available conversation. A result-specific line remembers the fight |

Run all six opening choice and fight combinations, including both responses in the film room. Verify the game and preview agree on visible line IDs, choices and facts. This is a workflow fixture the artist can replace.

## Risks / Trade-offs

- A graph alone can overwhelm a writer. Keep linear writing primary and provide searchable destinations and clickable diagnostics.
- Separate runtime and preview engines can diverge. Compare traces on each example revision and fail publication on validation disagreement.
- Imported files may be stale or malformed. Treat text as data, reject unsupported versions and keep the last usable catalogue.
- Connectivity and simultaneous saves can interrupt writing. Warn on unsynced exit and test conflict, recovery and backup restore across two browser profiles.

## Migration Plan

Deploy an isolated staging site with test memberships and verify remote access before inviting the artist to the XOX site. Keep the previous web build available for rollback without deleting drafts. Ship the hosted example first, then import it into a separate development story map. Gate the new handoff on an explicit story launch. Roll back by restoring the prior catalogue or disabling story entry. Preserve existing combat save slots and keep FootworkDrill available independently.
