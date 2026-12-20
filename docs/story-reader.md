# XOX story reader

Open **/Game/Story/StoryReader** and press Play. The map overrides its own game mode and leaves standalone FootworkDrill independent. The committed book is the noncanonical two-chapter rehearsal under Story. Chapter Studio simulates the three results. Unreal launches the live bout.

| Action | Keyboard | Gamepad |
| --- | --- | --- |
| Advance a page or accept the displayed option | Enter or Space | South face button |
| Cycle options in authored order | Up / Down or W / S | D-pad or left stick up / down |
| Start a new run at the ending | R | North face button |

Release the controls between steps. The fraction shows the current option and the number available. At **Story bout**, confirm to enter FootworkDrill as Red against Standard AI. The pilot uses the training club setup. See [match controls](combat/matches.md). After the stoppage or decision, press **Enter** or **Start** to confirm. Winning earns the invitation, defeat opens the film room and a draw goes to Split opinions. Both film room responses lead onward. Only a promise made at the door enables the conversation at the gym.

## Leaving and recovering a bout

Backspace leaves an unconfirmed story fight. Returning to the reader or restarting the game at StoryReader offers a new attempt with a fresh ID. A missing result never counts as defeat. After confirmation, allow the return to finish before advancing again. If the combat result fails to save, correct the storage issue and press Continue again. If the story save fails after confirmation, press Enter to retry or reopen the reader. Keep the matching result file until the return is saved.

Each launch writes a verified pending checkpoint with the run, chapter and scene position, encounter, player side and reserved bout GUID. The combat driver reads the matching generation during BeginPlay and binds the reserved GUID after StartMatch initializes the bout. Story results are stored in `XOX_Bout_<run>_<bout>`. Continue saves BP_BoutResult before travelling. On resume the reader checks the expected ID and outcome, resolves draws first and applies effects from the player's perspective. The next checkpoint includes the consumed report, route and cleared pending fields in one write. Older reports are retained for recovery and ignored without a matching pending checkpoint. Standalone training, replay and XOX_LastBout use the existing path.

Within a run the Reports field stores records in the order `|bout|chapter/scene|encounter|player|winner|method|round|ticks|red points|white points;`. The checkpoint's run ID and book version scope those records. Do not rename report files or combine unrelated save slots.

## Import a reviewed release

1. In Chapter Studio, download a frozen release and copy its full catalogue version. Retain the previous release JSON and version for rollback. Keep private downloads outside Content. This importer accepts playable JSON only. A version identifies bytes, so get it from the director's release record independently.
2. Have Node 22 on the Unreal editor's PATH. In XOX, stop PIE. Use the Python console to run the following, replacing the file and version.

```python
exec(open('C:/DEV/XOX/Tools/ue/import_story.py', encoding='utf8').read())
file = r'C:/path/to/release.json'
version = 'full lower-case catalogue version'
data = stage(file)
print(data['version'], data['issues'])
```

3. Compare the version and review warnings. From the repository lock `Game/Content/Story/BP_StoryMode.uasset` with Git LFS. For a new version also lock `Game/Content/Story/BP_Book_<first 12 version characters>.uasset`. Run `publish(file, version)` in the same editor session. To use the bundled fixture run `publish('--sample')`. Never publish a draft backup. The release-only check is an operator workflow, not an online signature check.
4. The shared Studio checker rejects errors before any asset write. The compiler generates parallel Blueprint columns containing pages, condition checks, actions, effects and destinations. The child HUD holds the immutable data. The importer saves and reloads the child, compares every column, then switches and reloads BP_StoryMode. Play the map, inspect asset timestamps and commit changed assets before unlocking. The runtime has no Node, Python or network dependency.
5. To roll back, publish the previous matching file and version. The prior book stays in Content. Switch back to the sample with the sample command above. Preserve saves for both versions. If visual bindings change for an existing version, verification will reject differing columns. Restore the matching assets before reusing that book.

Portraits resolve to `/Game/Story/Portraits/T_<portrait or speaker>_<expression>` and backgrounds to `/Game/Story/Backgrounds/T_<key>` at staging. Missing art uses T_StoryPortrait and T_StoryCity. The speaker and expression remain visible. Marked blank dialogue gets a short cue. Dialogue wraps into pages of four lines. Keep choice captions and scene titles short as they use single rows.

## Checkpoints

The reader alternates XOX_Story_v1_A and XOX_Story_v1_B at user index 0. Each record stores the version, run ID, generation, page or interaction, choices, encounter outcomes and flags. A save is reread and compared before accepting more input. A damaged newest record can fall back to the previous intact generation. A different version or missing position stops playback with a recovery message. Keep both files, restore the matching catalogue or restore a backed-up pair while the game is closed. To start over on another version, archive the pair outside SaveGames first. Leave XOX_LastBout alone.

## Fight handoff tests

Use StoryReader PIE with the checked-in sample. Execute the scripts under Tools/ue in the editor Python console. The tests reserve XOX_ReadTest_ slots and generated run-specific report slots.

- Run verify_handoff.py for Red and White report fixtures, stale attempts, duplicate notifications, missing reports and interrupted commits. Start with BP_BoutResult clean. This fixture temporarily populates its class defaults and restores them in a finally block. If Unreal marks the class dirty, reload it from disk after stopping PIE.
- Execute verify_travel.py and call `launch()`. Once FootworkDrill opens, execute the script again for the new world and call `finish('loss')`. The helper applies deterministic damage, runs the real stoppage logic and injects Enter. After the reader has drawn eight frames, execute the script in the new world and call `aftermath('loss')`. It releases Enter and checks each beat, choice and fact through the ending against Studio. Repeat with `win` and `draw`. To test abandonment, press Backspace before confirmation, check the encounter remains pending and confirm a new attempt. Compare the old and new GUIDs.
- Run verify_match.py separately in standalone FootworkDrill PIE to verify the original training, round, decision, result, replay and presentation paths.

## Verification and rebuild

- In Tools/ChapterStudio run `npm run build` and `npm test` for the shared diagnostic fixtures, wrapping and browser routes. `node story_cards.mjs` regenerates the two original transparent or opaque fallback PNG sources under Tools/ue/out. Reimport as UI textures if needed.
- In the editor with import_story.py loaded and PIE stopped, `verify_rejection()` checks the missing loss route against a byte snapshot of all Story assets. Run it after generating the sample assets.
- For a graph rebuild lock the Story Blueprints, call `prepare()`, then `await graphs(call_tool)` through the Unreal MCP Python tool. Publish the selected book again and run `open_map()`. The DSL files in Tools/ue are the source for the shared reader. The child carries only compiled data.
- In StoryReader PIE with the sample active, execute `exec(open('C:/DEV/XOX/Tools/ue/verify_story.py', encoding='utf8').read())` and inspect `result`. The test compares all eight paths against the actual Studio player at every page, tests held input, resumes in isolated slots and exercises recovery. Stop PIE afterward.
- To capture the opening, append `/Game/Story/StoryReader -game -windowed -ResX=1920 -ResY=1080 -ForceRes -XOXStoryCapture` to the UnrealEditor project launch command. This optional capture mode skips player saves, takes a screenshot and quits the standalone process.
