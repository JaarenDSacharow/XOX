# Striking practice in FootworkDrill

Use one-player Play in Editor and click the viewport. [Controls](footwork.md) include keyboard and pad mappings. White faces you and waits for practice commands. R restarts the drill, including after a stoppage.

From reset, hold W for about 0.6 seconds and release. At roughly 95 cm try J, then I about 0.25 seconds later, then Left Shift + J about 0.5 seconds after I. Release each button between attacks. A clean jab and cross unlock the hook callout. The timing is deliberately tight. A miss breaks the combination. At about 160 cm try L for a head kick. A kick can sail past the target if you crowd them.

| Strike | Startup / active / recovery ticks | Cost | Base damage | Max cm | Clean links |
| --- | --- | --- | --- | --- | --- |
| Jab | 8 / 3 / 12 | 5 | 6 | 112 | Cross, hook |
| Cross | 13 / 3 / 19 | 9 | 13 | 124 | Hook, rear kick |
| Hook | 15 / 4 / 21 | 12 | 19 | 98 | None |
| Lead kick | 18 / 5 / 24 | 13 | 15 | 156 | Cross |
| Rear kick | 23 / 5 / 31 | 19 | 23 | 174 | None |

At 60 ticks/s, the final six recovery ticks accept a link. You can buffer one valid press up to six ticks before that. A strike spends stamina even on a miss. The drill starts at 100 and restores one point per five ticks after 60 idle ticks. R resets both fighters and cooldowns. V and B independently toggle the temporary voice and development subtitle. Calls have a 10 second cooldown. Clean head impacts worth at least 18 trigger the Phase 2 portrait rules. O and M show toggle feedback in PIE.

## Fighter condition

Each fighter starts at 100 stamina and 100 integrity per region. Low punches drain torso integrity and stamina together. Damage to either leg below 40 integrity caps movement at 165 cm/s. A fighter below 25 stamina at commitment deals 80% damage. Idle recovery adds 0.2 per tick after 60 idle ticks.

Clean hits of at least 18 to the head interrupt attacks and trigger a 24-tick neck and head reaction. Head damage drives the bruise, cut and redness channels on Rin's mesh. Zero head integrity triggers a KO. Zero torso integrity triggers a TKO. Both fighters going down on the same tick results in a draw. Input and scoring stop until reset. The full HUD is planned for Phase 8.

## Defense practice

At about 95 cm, hold Space and tap 2 to have White throw a cross. If it reaches your head, a timely block reduces 13 to 1.3. Hold Left Ctrl with Space and tap 2 to practice a body block. Left Ctrl also lowers the target of White's requested attack. Try Q + D together with 2 to slip the cross, then try the same against 3. A hook can catch a leaning fighter.

Tap T to cycle White through high guard, low guard and neutral. A number key clears White's guard mode and requests one attack. R resets fighters and retains the selected practice mode. See [practice recordings and AI](opponents.md) for automatic attacks.

Guard protects the actual contact region after two full ticks. Changing levels restarts the delay. Release drops cover immediately. Each block spends half the incoming base damage rounded up from shared stamina. Torso hits also drain the remaining damage after reduction. The last block still reduces damage. A break disables cover for the next 30 ticks and raising guard requires positive stamina. From zero, the first 0.2 normally returns on idle tick 61. Guard and slip take priority over simultaneous attacks. A committed attack prevents starting either defense.

A slip costs six stamina. Four ticks of entry lead into eight at full lean and twelve of recovery. The prototype rotates the mesh about its base and moves the attached hurt components. Feet can tilt. Clean contact during recovery after an opponent's miss earns a counter tag with normal damage.

## Implementation

FightStep resolves guard and counter eligibility for both sides before scoring. Damage tracks raw contact totals. NetDamage accumulates post-block damage and Dealt is the latest amount. Each fresh Contact applies Dealt to the opposing fighter before ResolveOutcome checks both fighters. Outcome codes are 0 live, 1 Red KO win, 2 White KO win, 3 draw, 4 Red TKO win and 5 White TKO win. Terminal results override reactions. Paired is reserved for grappling.

The runtime is Blueprint only. FightFrame samples elapsed time and FightStep advances both fighters before scoring either contact. Each swing tests the previous and current retargeted socket samples against seven live components on the opponent. A sphere has radius 10 cm for hands and 12 cm for feet. Equal times favor head, upper torso, body, left thigh, left shin, right thigh, right shin in that order. A connected swing cannot score twice. Each fighter stores commits, last scoring tick, move, region, hits and total base damage on the driver.

The atlas uses ten 64-frame slots. Each pose occupies one stored key at the asset's 30 Hz compression target. The graph seeks one key per 60 Hz simulation tick. High and low versions share timing. The hook bends and redirects the lead jab arm. Expect sliding and abrupt guard returns until dedicated transitions are authored. The temporary “Ikuzo!” is Windows Zira reading “Ee koo zoh!” at rate 3. Replace it before release.

## Rebuild

1. Stop PIE, open FootworkDrill and lock BP_Footwork, FootworkDrill, A_DrillStrikes and S_IkuzoTemp in Git LFS. Keep the existing camera and movement layers unless rebuilding those separately.
2. In Unreal Python, run `runpy.run_path("C:/DEV/XOX/Tools/ue/bake_strikes.py")` after changes to poses, timing, skeleton, sockets or retargeting. It updates the atlas and strike_paths.json. Run build_strikes.py with the default prepare stage. Existing audio is reused. A fresh import requires Tools/ue/out/anim_previews/S_IkuzoTemp.wav.
3. Keep the saved A_DrillDefense or lock it and run bake_defense.py to refresh both poses. From the repository run `python Tools/ue/generate_strikes.py`. Use Unreal MCP BlueprintDslToolset.Write on /Game/Combat/BP_Footwork for each generated Tools/ue/work file in order — zones, cue, cover, defense, start, queue, pose, finish, bind, physics, condition. Then write Tools/ue/reactions.dsl, defense_input.dsl, outcomes.dsl, fight.dsl and footwork.dsl. For an older graph declare MovePair and StepFootwork from footwork.dsl before fight.dsl. The camera's FramePair event must already exist.
4. Include the [paired events](grappling.md#rebuild) before writing outcomes.dsl, fight.dsl and footwork.dsl. Run build_strikes.py with `init_globals={"stage":"place"}` after any camera placement. Verify disk timestamps and reload the map. BeginPlay binds the live hurt components. Leave the map's box fields empty. Unlock after committing.

## Verification

In PIE release all buttons, then run each script separately. Socket verification uses rendered frames. Wait for the report to contain 50 entries before running any other checks.

```python
import runpy
runpy.run_path("C:/DEV/XOX/Tools/ue/verify_socket_paths.py")
runpy.run_path("C:/DEV/XOX/Tools/ue/verify_strikes.py")["results"]
runpy.run_path("C:/DEV/XOX/Tools/ue/verify_defense.py")["results"]
runpy.run_path("C:/DEV/XOX/Tools/ue/verify_simulation.py")["results"]
runpy.run_path("C:/DEV/XOX/Tools/ue/verify_drill_physics.py")
```

The simulation check records 100 ticks in Tools/ue/work/phase5_exchange.json and checks replay, thresholds and reset. The physics check temporarily disables editor background throttling. Keep PIE running until Tools/ue/work/drill_physics.json contains the frame count, 22 joints, an empty violations object and one stop. The checker restores the previous editor throttle setting at completion. The drill applies tighter joint limits during a fall and restores the C001 limits on reset. Verify those values in generate_simulation.py if the shared physics asset changes.

On December 17 the largest error in Tools/ue/work/socket_check.json was 0.0061 cm. The saved map passed the five high and low moves, overlap tie, range escape, exhaustion, trade, queue boundaries, 30/60/120 Hz input rates and callout checks. A clean three-hit string scored 38. A counter hook during the last windup left Red at 19. Holding J committed once. Unreal input injection covered LB + West and Ctrl + I. A physical pad remains untested.
