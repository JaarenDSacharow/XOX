# Grappling practice

Open FootworkDrill, use Play and click the viewport. R resets. White waits for practice inputs. Keep the pair near ring center for takedowns.

1. Walk forward with W until close. Release W and tap G within 95 cm. Wait for CLINCH.
2. Release G between actions. Press W + G for a takedown. Wait for GROUND / RED ON TOP.
3. Tap J for a short strike. Wait for recovery. Tap G to attempt a submission. Two seconds of uncontested control wins.
4. For the bottom position, reset and repeat the clinch. Tap U to have White take you down. Tap G to sweep, or have White start a submission with H and hold Space to escape.

| Situation | Red | White practice input |
| --- | --- | --- |
| Grab, deny entry, submit from top or sweep from bottom | G | H |
| Takedown from clinch | W + G | U |
| Break or stand up | S + G | Y |
| Ground strike | J | N |
| Stuff a takedown | Left Ctrl + Space | Cycle T to low guard |
| Defend submission or sweep | Hold Space | Cycle T to either guard |

On a pad use RT + West for grab, stick toward or away for direction, RT to defend, LT + RT to stuff a shot and West alone for a ground strike. Release the grab chord between actions. Keyboard practice keys control White.

## Timing and integration

The shared PairID lasts from entry through ground control. PairCommand accepts side 1 for Red or 2 for White. Action 1 is grab, 2 forward grab, 3 back grab, 4 ground strike. GuardIntent supplies held defense. PairStep runs before individual attacks. The driver discards commands during committed transitions.

| PairPhase | Action | Rules at 60 Hz |
| --- | --- | --- |
| 0 | Standing | Entry costs 10 stamina. Failed alignment or denial costs 18 ticks of recovery. |
| 1 | Entry | 12 ticks. Facing, range, swept capsules and ring bounds checked before commitment and again before alignment. |
| 2 | Clinch | Both sides can break or shoot. Takedowns require both centers inside ±200 cm on both axes for ground clearance. |
| 3 | Takedown | 15 ticks, 15 stamina. A low guard returns the pair to clinch. |
| 4 | Ground | Lead identifies the top fighter. |
| 5 | Sweep | Guard during the 15 ticks to retain top position. |
| 6 | Submission | Gain one tick of control or lose two against guard. Zero returns to guard. At 120, outcome 6 is a Red submission win and 7 is a White win. |
| 7 / 8 | Stand / break | 27 / 12 ticks after the request. |
| 9 | Short strike | 8 startup, 3 active, 16 recovery. Costs 5 stamina and deals 6 base damage on contact. |

Call ReleasePair before a future timeout hands the fighters to the match framework. RestartFight and ResolveOutcome handle reset, stun and stoppage. Release removes both pose overrides together. There are no persistent target actors.

## Rebuild

Lock BP_Footwork, FootworkDrill and A_DrillGrapple before edits. In the editor with the drill open and PIE stopped, use build_strikes.py prepare, then bake_grapple.py if changing poses. The bake uses the shared clinch clips and a two-link arm solve against RigGym's grab_neck offsets. Holds are baked for the pilot and 160/205 cm test pairs. New proportions need new solves. If punch motion changes, refresh the hit_fist_l endpoints in ground.dsl from frames 223/229/234/239 and 287/293/298/303.

Use the [striking build](striking.md#rebuild) for the existing events. Write pair.dsl, clinch.dsl, ground.dsl and grapple.dsl before the updated outcomes, fight, reactions and footwork events. For a fresh graph declare ResolveOutcome before GroundContact. Include the generated defense events for entry recovery. Finish with build_strikes.py place and reload the saved map.

## Verification

Run in PIE with keys released. Let the second check finish before resuming play.

```python
import runpy
runpy.run_path("C:/DEV/XOX/Tools/ue/verify_grapple.py")["results"]
runpy.run_path("C:/DEV/XOX/Tools/ue/verify_grapple_poses.py")
```

Check Tools/ue/work/grapple_poses.json for complete=true. The rendered check scales Rin's mesh on the existing drill capsules. It measures both attacking wrists relative to the defender's neck targets and scores strikes in both roles. The timeline test covers nine phases and four interruptions each, including the timeout release hook. The round clock comes in Phase 8.
