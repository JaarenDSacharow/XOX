# Training Club footwork drill

Open `/Game/Maps/Dev/FootworkDrill` in UE 5.9, choose **Play** with one player and click the viewport. Use Play rather than Simulate for control. The original TrainingClub and default startup map are unchanged.

You control Rin on the red mark, initially on screen left. White is a stationary copy who turns to face you. Both hold the existing fighting idle. Try closing distance, circling around the partner, then backing into a rope.

| Action | Keyboard | Controller |
| --- | --- | --- |
| Advance / retreat | W / S | Left stick up / down |
| Circle to the fighter's left / right | A / D | Left stick left / right |
| Reset both positions and facing | R | View / Back |

Directions follow your opponent even after you change sides. Release input to stop. Holding reset overrides movement. Both use the same outfit. The fixed camera can lose sight of Red near the camera or directly behind White. Reset to recover the starting shot. Directional foot animations and attacks are outside this drill.

## Verification

In Play in Editor after both guards appear, run the following in the Unreal Python console. Release movement first. This checks the live controller in the PIE world and restores both fighters in a finally block.

```python
import runpy
runpy.run_path("C:/DEV/XOX/Tools/ue/verify_footwork.py")["results"]
```

On December 17, 2026 the Blueprint produced the following measurements at supplied time steps. These are simulation checks, not GPU frame-rate measurements.

| Test | Result |
| --- | --- |
| Half-second advance at 30, 60 and 120 updates/s | 224 cm to 114 cm at all three rates |
| Full advance, escape and retreat | 60 cm closest separation, immediate escape, 270 cm maximum X |
| One second of orbit at 60 updates/s | 225.793 cm on both sides, facing error below 0.1° |
| Full diagonal | 220 cm/s |
| Reset, released input, cleared partner reference | Passed |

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

The level-placed BP_Footwork polls player zero and calls StepFootwork. The possessed Red Character sweeps a capsule. Both movement components are inactive for this drill. The 82.5 cm half-height needs 0.15 cm floor clearance for reliable sweeps. Travel uses a maximum of 50 ms per update. The project disables independent left-axis dead zones in DefaultInput.ini so the graph applies one radial threshold of 0.18. Other consumers of these axes must account for raw drift. Right stick settings are unchanged.

Only rebuild after locking `Game/Content/Combat/BP_Footwork.uasset` and `Game/Content/Maps/Dev/FootworkDrill.umap`. Save any open level and stop PIE. In UE run the following preparation step.

```python
import runpy
runpy.run_path("C:/DEV/XOX/Tools/ue/build_footwork.py", init_globals={"stage":"prepare"})
```

Use Unreal MCP BlueprintToolsets.BlueprintDslToolset.Write on `/Game/Combat/BP_Footwork` with `Tools/ue/footwork.dsl`. For a new graph write the StepFootwork event first to declare its pins, then the complete file. Run the placement step below to compile, save and bind the three level references. It replaces actors tagged Footwork. Existing drill maps retain their copy of the gym.

```python
runpy.run_path("C:/DEV/XOX/Tools/ue/build_footwork.py", init_globals={"stage":"place"})
```

Verify the asset timestamps, replay the checks and release locks after committing.
