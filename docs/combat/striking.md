# Striking practice in FootworkDrill

Use one-player Play in Editor and click the viewport. [Controls](footwork.md) include keyboard and pad mappings. White faces you and stays in guard stance. Damage is a running training tally. Defense, health loss and physical hit reactions come later.

From reset, hold W for about 0.6 seconds and release. At roughly 95 cm try J, then I about 0.25 seconds later, then Left Shift + J about 0.5 seconds after I. Release each button between attacks. A clean jab and cross unlock the hook callout. The timing is deliberately tight. A miss breaks the combination. At about 160 cm try L for a head kick. A kick can sail past the target if you crowd them.

| Strike | Startup / active / recovery ticks | Cost | Base damage | Max cm | Clean links |
| --- | --- | --- | --- | --- | --- |
| Jab | 8 / 3 / 12 | 5 | 6 | 112 | Cross, hook |
| Cross | 13 / 3 / 19 | 9 | 13 | 124 | Hook, rear kick |
| Hook | 15 / 4 / 21 | 12 | 19 | 98 | None |
| Lead kick | 18 / 5 / 24 | 13 | 15 | 156 | Cross |
| Rear kick | 23 / 5 / 31 | 19 | 23 | 174 | None |

At 60 ticks/s, the final six recovery ticks accept a link. You can buffer one valid press up to six ticks before that. A strike spends stamina even on a miss. The drill starts at 100 and restores one point per five ticks after 60 idle ticks. R resets both fighters and cooldowns. V and B independently toggle the temporary voice and development subtitle. Calls have a 10 second cooldown. Clean head impacts worth at least 18 trigger the Phase 2 portrait rules. O and M show toggle feedback in PIE.

## Implementation

The runtime is Blueprint only. FightFrame samples elapsed time and FightStep advances both fighters before scoring either contact. Each swing tests the previous and current retargeted socket samples against seven live components on the opponent. A sphere has radius 10 cm for hands and 12 cm for feet. Equal times favor head, upper torso, body, left thigh, left shin, right thigh, right shin in that order. A connected swing cannot score twice. Each fighter stores commits, last scoring tick, move, region, hits and total base damage on the driver.

The atlas uses ten 64-frame slots. Each pose occupies one stored key at the asset's 30 Hz compression target. The graph seeks one key per 60 Hz simulation tick. High and low versions share timing. The hook bends and redirects the lead jab arm. Expect sliding and abrupt guard returns until dedicated transitions are authored. The temporary “Ikuzo!” is Windows Zira reading “Ee koo zoh!” at rate 3. Replace it before release.

## Rebuild

1. Stop PIE, open FootworkDrill and lock BP_Footwork, FootworkDrill, A_DrillStrikes and S_IkuzoTemp in Git LFS. Keep the existing camera and movement layers unless rebuilding those separately.
2. In Unreal Python, run `runpy.run_path("C:/DEV/XOX/Tools/ue/bake_strikes.py")` after changes to poses, timing, skeleton, sockets or retargeting. It updates the atlas and strike_paths.json. Run build_strikes.py with the default prepare stage. Existing audio is reused. A fresh import requires Tools/ue/out/anim_previews/S_IkuzoTemp.wav.
3. From the repository run `python Tools/ue/generate_strikes.py`. Use Unreal MCP BlueprintDslToolset.Write on /Game/Combat/BP_Footwork for each generated Tools/ue/work file in order — zones, cue, start, queue, pose, finish, bind. Then write Tools/ue/reactions.dsl, fight.dsl and footwork.dsl. For an older graph declare MovePair and StepFootwork from footwork.dsl before fight.dsl. The camera's FramePair event must already exist.
4. Run build_strikes.py with `init_globals={"stage":"place"}` after any camera placement. Verify disk timestamps and reload the map. BeginPlay binds the live hurt components. Leave the map's box fields empty. Unlock after committing.

## Verification

In PIE release all buttons, then run each script separately. Socket verification uses rendered frames. Wait for the report to contain 50 entries before running any other checks.

```python
import runpy
runpy.run_path("C:/DEV/XOX/Tools/ue/verify_socket_paths.py")
runpy.run_path("C:/DEV/XOX/Tools/ue/verify_strikes.py")["results"]
```

On December 17 the largest error in Tools/ue/work/socket_check.json was 0.0061 cm. The saved map passed the five high and low moves, overlap tie, range escape, exhaustion, trade, queue boundaries, 30/60/120 Hz input rates and callout checks. A clean three-hit string scored 38. A counter hook during the last windup left Red at 19. Holding J committed once. Unreal input injection covered LB + West and Ctrl + I. A physical pad remains untested.
