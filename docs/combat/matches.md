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

Continue writes BP_BoutResult to SaveGame slot `XOX_LastBout`, user 0. A successful write locks the result screen against duplicate delivery. A failed write can be retried. A replay gets a fresh GUID. The next confirmed result replaces the previous one. No visual novel scene exists yet. Its eventual reader should retain the last consumed BoutID in the story save to prevent duplicate rewards on reload.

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

Run `python Tools/run_bout_profile.py --capture` for warm-up and a separate HUD screenshot, then `python Tools/run_bout_profile.py` for the timed sample. The standalone game starts directly in live Standard AI combat with Red idle. CSV profiling uses Low scalability, 1920×1080, 100% screen percentage, vsync off and uncapped rendering. Discard the first 300 frames. Local output goes to Tools/ue/out/bout_profile.json. The screenshot is in anim_previews/Phase8Bout.png.

On December 19, 2026 the RTX 4060 8 GB sample averaged 567 fps over 1,500 measured frames. Median frame time was 1.70 ms, p95 was 2.53 ms, median GPU time was 1.03 ms and zero frames exceeded 16.67 ms. This short opening exchange measures the development machine only. Minimum-spec GTX 1050 Ti / 2 GB verification remains open.
