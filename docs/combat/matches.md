# Fighting a bout in FootworkDrill

Choose Play and click the viewport. Training is untimed. Use F to select a [sparring partner](opponents.md), then press **Enter** to fight. Starting from manual or recording mode selects Standard. Both sides currently use Rin. The left HUD card always shows Red's data, even after crossing sides.

| Key | Effect |
| --- | --- |
| Enter | Start from training, save the result from the final card or replay from the saved screen |
| Tab | Pause or resume the simulation and discard queued commands |
| Backspace | Abandon the bout and return to neutral training without saving |
| R | Reset training and retain the selected drill |
| M / O | Toggle reduced motion / portraits |
| V / B | Toggle voice / captions independently |

Training displays recent inputs, separation in centimeters, move frame and active interval. A frame inside that interval can score contact. The high and low guard labels, stamina numbers and injury warnings supplement the colored bars. A major reaction can appear for 280 ms once per 900 live ticks. A committed finisher can trigger a call every 600 live ticks. A finish cancels both. A reaction takes priority over a simultaneous call. The temp voice and pilot portraits remain placeholders.

## Rules

After a three-second countdown, fight up to three rounds of 10,800 ticks at 60 Hz. Only live combat advances elapsed time. On the last tick, resolve both contacts before judging. A KO, TKO, double stoppage or submission ends the bout immediately. Score only completed rounds that reached the bell.

Compare total regional integrity lost this round, then clean hits, then uncontested dominant clinch or ground ticks. Award 10–9 to the leader or 10–10 on equality. Equal final totals give a draw. Each 20-second break resets positions, plans and temporary conditions and restores 40 stamina up to 100. Regional injuries carry over.

## Story integration

Standalone Continue writes BP_BoutResult to SaveGame slot `XOX_LastBout`, user 0. A successful write locks the result screen against duplicate delivery. A failed write can be retried. A replay gets a fresh GUID. The next confirmed result replaces the previous one.

Launching from [StoryReader](../story-reader.md) starts a bound Red bout automatically. Backspace returns to the encounter. Enter or Start confirms the outcome into a separate run-and-bout slot and returns to the story. Rebuild the story save fields before writing bout_entry.dsl, story.dsl, match_input.dsl and footwork.dsl into BP_Footwork. The drill HUD also needs hud.dsl.

| Field | Meaning |
| --- | --- |
| BoutID | GUID string |
| Winner | RED, WHITE or DRAW |
| Method | KO, TKO, DOUBLE STOPPAGE, SUBMISSION or DECISION |
| RoundNumber, ElapsedTicks | Last round and total live combat ticks |
| RedPoints, WhitePoints | Sum of judged rounds |

## Verification and rebuild

In a fresh PIE session with keys released, run `runpy.run_path("C:/DEV/XOX/Tools/ue/verify_match.py")["results"]` after importing runpy. This uses slot XOX_Phase8_Test. The suite covers a jab KO at tick 10,800, a submission, a 30–30 draw, a 30–28 decision, a clean-hit tiebreaker, break recovery, pause, delivery, cue priority, optional assets and AI replay parity.

Follow the Phase 7 build in [opponents.md](opponents.md). Run build_match.py after build_strikes.py prepare to create the new classes and fields. Regenerate strike sources. Write story.dsl, presentation.dsl, rounds.dsl and match_input.dsl into BP_Footwork before refreshing work/cue, work/queue, work/cover, pair, defense_input, fight, footwork and reactions. Write hud.dsl into BP_DrillHUD. Run build_strikes.py and build_match.py with stage set to place, then reopen the level. BP_DrillMode is a map override.

## Performance

Run `python Tools/run_bout_profile.py --capture` for warm-up and a separate HUD screenshot, then `python Tools/run_bout_profile.py` for the timed sample. Set XOX_UE_EDITOR to the UnrealEditor.exe path if installed elsewhere. The standalone game starts directly in live Standard AI combat with Red idle. CSV profiling uses Low scalability, 1920×1080, 100% screen percentage, vsync off and uncapped rendering. With -XOXProfile the driver starts capture after tick 60 and stops at the finish or tick 600, whichever comes first. This excludes startup and the result screen even at lower frame rates.

The timed report in Tools/ue/out/bout_profile.json lists the CSV path and GPU. Keep that CSV and the matching Tools/ue/out/bout_profile.log together before running another pass. To check an existing capture use `python Tools/run_bout_profile.py --analyze "<csv path>" "<log path>"` with the original CSV filename. Record the installed VRAM alongside the report. The analyzer checks the requested settings, recorded resolution, stop event and duration against the live clock.

December 19, 2026 on RTX 4060 8 GB, driver 610.88 and i7-14700F, both passes covered 540 live ticks.

| Pass | Frames | Median | p95 | Worst | Frames over 16.67 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Warm-up with screenshot | 5,674 | 1.54 ms | 2.09 ms | 23.45 ms | 1 (first frame) |
| Timed | 5,783 | 1.51 ms | 2.04 ms | 5.92 ms | 0 |

The timed sample averaged 642.5 fps with median GPU time of 1.03 ms. These measurements cover the opening exchange on the development machine. Minimum-spec GTX 1050 Ti / 2 GB verification remains open.
