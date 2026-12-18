# Practice partner

In FootworkDrill, choose Play and click the viewport. Red stays under your control. Partner shortcuts use the keyboard. The recording accepts both keyboard and controller fighting inputs.

## Rehearse a counter

1. Tap **C** to reset and record as Red. Walk in with W, release it, jab with J, pause and circle with D.
2. Tap **C** again. Both fighters reset and White repeats those inputs relative to Red. Try slipping the jab or backing out of reach.
3. Tap **X** to replay from the starting marks. Tap **Z** to stop and return to neutral. A committed strike finishes normally.

Recording ends automatically after 600 live ticks (10 seconds). Each loop repeats commands with the current spacing, damage and stamina. **R** resets the fighters, retains the mode and rewinds playback. During recording, R restarts the take. Starting another recording or ending Play discards the previous take.

**T** selects fixed high guard, low guard or neutral and exits AI or playback. Manual White controls (1–5 and H/U/Y/N) work in manual and recording modes. Only Red's commands are recorded.

## Spar

Tap **F** to reset and cycle Beginner, Standard and Advanced. Their earliest reactions are 24, 16 and 10 combat ticks (400, 267 and 167 ms at 60 Hz). Decisions occur every six ticks after that. White sees delayed range, visible attacks and guard, grapple position, fatigue band and wall clearance. White can circle, close distance, cover, slip, strike or grapple. Reset restores seed 173 and clears observation history. Difficulty changes timing. Both fighters use the same movement, costs and legality checks.

## Rebuild and verify

Follow the [grappling build](grappling.md). Run build_strikes.py in prepare mode before writing events. Regenerate the strike sources and include work/queue.dsl. Write practice.dsl, bot.dsl and partner.dsl in that order before updating defense_input.dsl, grapple.dsl, footwork.dsl and fight.dsl. Run the place stage and reopen the map.

In a fresh Play session with keys released, run the following in Unreal Python. This test replaces the recording and leaves White neutral.

```python
import runpy
runpy.run_path("C:/DEV/XOX/Tools/ue/verify_partner.py")["results"]
```
