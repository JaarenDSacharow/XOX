# Chapter data v1

The noncanonical rehearsal uses catalogue.json and one UTF-8 file per chapter in Chapters. The file list orders the sources. The manifest's start ID and each chapter's entry scene determine playback. Reordering scenes or changing titles preserves links.

## Portable files

- **Project backup** uses `{"format":"xox-backup/v1","story":{...},"author":{...}}`. The story may be unfinished. Keep library metadata, draft notes and layout inside author, keyed by stable IDs. Restoring a backup returns both objects. Keep backups private.
- **Playable** uses `{"format":"xox-playable/v1","manifest":{...},"chapters":[...]}`. This is the validated story object alone. Only declared fields pass. An accidental notes field on a scene blocks export. A backup can preserve unsupported draft fields until the writer repairs them.
- **Existing hosted drafts** remain free-text revision records. The Phase 1 single-draft JSON download is distinct from the new project backup. No existing Firestore data is migrated.

The browser-compatible modules in Tools/ChapterStudio/story expose backup and restore in format.mjs and check, exportPlayable and importPlayable in index.mjs. Both playable directions use the same checker. Unknown versions fail closed. The catalogue supplies speaker, portrait, expression, background, preset and boolean fact keys. Each key starts with a lowercase ASCII letter and uses up to 64 lowercase letters, digits, underscores or hyphens. Keys are opaque identifiers. Never interpret them as paths or scripts.

## Records

| Record | Required and optional fields |
| --- | --- |
| Chapter | id, title, entry, scenes |
| Scene | id, title, ordered beats, exit and optional background |
| Beat | id, text or explicit placeholder=true. Optional speaker, portrait, expression, side (left or right), when. Missing speaker means narration |
| Exit | type next with a local target, transfer with a chapter and scene target, choice with options, fight with id, preset and three routes, or end |
| Option | id, label, target, optional when and set |
| Fight route | win, loss and draw each carry target and optional set |
| Target | A local scene ID or an object with chapter and scene IDs |

Use unique chapter IDs, unique scene IDs per chapter, unique beat and option IDs within their respective chapter collections and globally unique encounter IDs. Art keys are optional. Missing requested assets fall back to temporary art. Empty unmarked lines are errors.

Facts start false. A when array combines tests with AND, for example `[{"fact":"promised","is":true},{"encounter":"first_spar","is":"loss"}]`. Encounter results start unset and become win, loss or draw. An absent or empty array is unconditional. Apply set assignments such as `{"asked":true}` after choosing and before entering the destination.

## Rehearsal

From Tools/ChapterStudio run `npm run check:story` for the example, or `npm run check:story -- path/to/bundle.json` for a project backup or playable file. Errors return a nonzero status. Warnings allow export. Each diagnostic has a severity, stable code, message and JSON Pointer into the assembled story (zero-based array positions). Fix record shape first, then ID and link errors, then route errors. Reachability follows all declared links. To avoid a hidden conditional option being the only escape, the checker also searches backwards from explicit endings through unconditional options and fight exits.

The test fixtures in Tools/ChapterStudio/test apply one change at a time to this example. Each field specifies a pointer, value supplies a replacement (null removes a field), and path specifies the expected diagnostic location. Run `npm test` after building Studio to verify these and the public build checks.

Both opening answers reach first_spar. A win grants an invitation. A loss enters Film room and offers help or solo study. A draw shows two reactions. All three reach Return, where the result selects a line and the promise unlocks a conversation. The ordinary warm-up route remains available.

Each fight requires three explicit links to scenes with at least one unconditional beat. Win and loss destinations must differ. Draw may share either destination. Starting with the loss scene, follow unconditional choices, scene links or chapter transfers to a different readable scene. It must be possible to finish without returning to the same encounter. An optional rematch is allowed. A hidden option cannot serve as the only escape. This is a structural check, independent of simulated combat or particular save data.
