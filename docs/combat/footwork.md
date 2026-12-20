# Training Club footwork drill

Open `/Game/Maps/Dev/FootworkDrill` in UE 5.9, choose **Play** with one player and click the viewport. Use Play rather than Simulate for control. The original TrainingClub and default startup map are unchanged.

You control Rin on the red mark, initially on screen left. White turns to face you and waits for practice commands. Close distance before attacking. See [striking practice](striking.md) for combinations and [grappling practice](grappling.md) for the clinch and ground controls.

| Action | Keyboard | Controller |
| --- | --- | --- |
| [Start a match, continue after a result or replay](matches.md) | Enter | — |
| Pause / resume | Tab | — |
| Leave the bout and reset to neutral training | Backspace | — |
| Advance / retreat | W / S | Left stick up / down |
| Circle to the fighter's left / right | A / D | Left stick left / right |
| Jab / cross | J / I | West / North |
| Lead hook | Left Shift + J | LB + West |
| Lead kick / rear roundhouse | K / L | South / East |
| Aim hands at body or kicks at legs | Left Ctrl | LT |
| Hold high guard / low guard | Space / Left Ctrl + Space | RT / LT + RT |
| Slip left or right | Tap Q with A or D | Tap RB with lateral stick |
| Grab, deny entry, submit from top or sweep from bottom | G | RT + West |
| Takedown from clinch | W + G | Forward + RT + West |
| Break clinch or stand up | S + G | Back + RT + West |
| Short strike on ground | J | West |
| White grab / takedown / exit / short strike | H / U / Y / N | — |
| Cycle White AI through Beginner, Standard and Advanced | F | — |
| Start recording Red / finish and loop as White | C | — |
| Replay from reset / return to neutral | X / Z | — |
| Cycle White between neutral, high guard and low guard | T | — |
| Request jab, cross, hook, lead kick or rear kick from White | 1 through 5 | — |
| Toggle voice / subtitles | V / B | — |
| Reset positions, facing, camera and reaction cooldown in training | R | View / Back |
| Preview a major hit in training | P | — |
| Toggle reduced motion | M | — |
| Toggle portraits | O | — |

Try **F** for a sparring partner or **C** to [record a drill](opponents.md). Directions follow your opponent even after you change sides. Release input to stop. Holding reset overrides movement. Both use the same outfit. Footwork still uses a sliding guard loop and pauses during committed strikes.

The camera follows both fighters at 16:9. It retracts against obstructions and fades nearby gym geometry in this map. Set GroundView on the driver to test the lower framing intended for grappling.

Tap P while circling to preview the 280 ms reaction. Press R to skip the 15 second cooldown between previews. Both reduced motion and disabling portraits clear the panels and suppress new ones. The portraits use cached angry and surprised expressions from Rin. The strike resolver calls NotifyImpact on contact. A new damaging contact cancels active panels. Only clean major damage outside transitions can trigger a pair.

## Verification

In Play in Editor after both guards appear, run the following in the Unreal Python console. Release movement first. This checks the live controller in the PIE world and restores both fighters in a finally block.

```python
import runpy
runpy.run_path("C:/DEV/XOX/Tools/ue/verify_footwork.py")["results"]
runpy.run_path("C:/DEV/XOX/Tools/ue/verify_camera.py")["results"]
runpy.run_path("C:/DEV/XOX/Tools/ue/verify_reactions.py")["results"]
```

On December 17, 2026 the Blueprint produced the following measurements at supplied time steps. These are simulation checks, not GPU frame-rate measurements.

| Test | Result |
| --- | --- |
| Half-second advance at 30, 60 and 120 updates/s | 224 cm to 114 cm at all three rates |
| Full advance, escape and retreat | 60 cm closest separation, immediate escape, 270 cm maximum X |
| One second of orbit at 60 updates/s | 225.793 cm on both sides, facing error below 0.1° |
| Full diagonal | 220 cm/s |
| Reset, released input, cleared partner reference | Passed |
| 60 standing bounds tests, minimum horizontal / vertical margins | 12.09% / 16.43% |
| 60 ground bounds tests, minimum horizontal / vertical margins | 12.50% / 27.13% |
| Obstruction recovery at 60 updates/s | 250 ms |
| 120 replay ticks with full, reduced and disabled presentation | Matching fighter and camera transforms |

Ground tests use proxy bounds. Replay uses synthetic hit and outcome data. Repeat with live combat and grappling as those systems become available.

To check device routing, enter the commands below individually in the PIE console, with a few frames between them. Each pressed key needs the matching release. The test used Unreal input injection. A physical pad has not been tested.

```text
Input.+key W
Input.-key W
Input.+key Gamepad_Special_Left
Input.-key Gamepad_Special_Left
Input.+key Gamepad_LeftY 0.17
Input.-key Gamepad_LeftY
Input.+key Gamepad_LeftY 0.5
Input.-key Gamepad_LeftY
Input.+key R
Input.-key R
```

W advanced and both resets returned Red to X +112. Opposed W/S canceled. A 0.17 stick input left Red stationary and 0.5 registered as 0.5 after a cold load. D and negative left-stick X circled in opposite directions.

## Implementation and rebuild

The steps below cover the original movement and camera layers. Include the [Phase 3 preparation and event order](striking.md#rebuild) for the current graph before writing footwork.dsl or replacing actors.

The level-placed BP_Footwork polls player zero and calls StepFootwork. The possessed Red Character sweeps a capsule. Both movement components are inactive for this drill. The 82.5 cm half-height needs 0.15 cm floor clearance for reliable sweeps. Travel uses a maximum of 50 ms per update. The project disables independent left-axis dead zones in DefaultInput.ini so the graph applies one radial threshold of 0.18. Other consumers of these axes must account for raw drift. Right stick settings are unchanged.

Lock `Game/Content/Maps/Dev/FootworkDrill.umap` and the five assets under `Game/Content/Combat/` named BP_Footwork, M_TrainingSight, M_Reaction, T_RinFocus and T_RinImpact. Stop PIE, save your work and open FootworkDrill. The camera builder reuses saved portrait textures. Fresh imports require closeup_Expr_Angry.png and closeup_Expr_Surprised.png in Tools/ue/out/captures.

```python
import runpy
runpy.run_path("C:/DEV/XOX/Tools/ue/build_footwork.py", init_globals={"stage":"prepare"})
runpy.run_path("C:/DEV/XOX/Tools/ue/build_combat_camera.py", init_globals={"stage":"prepare"})
```

Use Unreal MCP BlueprintToolsets.BlueprintDslToolset.Write on `/Game/Combat/BP_Footwork` with the files in Tools/ue in order. Write camera.dsl, reactions.dsl and finally footwork.dsl. For a new graph declare StepFootwork before writing the full footwork file. The first placement replaces actors tagged Footwork. Always finish with camera placement to restore the portrait attachment and bindings.

```python
runpy.run_path("C:/DEV/XOX/Tools/ue/build_footwork.py", init_globals={"stage":"place"})
runpy.run_path("C:/DEV/XOX/Tools/ue/build_combat_camera.py", init_globals={"stage":"place"})
```

Verify the asset timestamps, replay the checks and release locks after committing.
