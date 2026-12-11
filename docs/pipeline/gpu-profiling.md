# GPU profiling (two fighters in the arena)

Measures what each fighter costs on the GPU, so the 3.0 ms two-fighter budget (design D9, engine-integration spec
"Performance budget in arena context") can be checked. Task 5.4 built the setup; task 9.2 runs it on min-spec hardware.

## How it works

| Piece | What it does |
|---|---|
| `Tools/ue/build_gpu_profile.py` | Builds `/Game/Maps/Dev/GpuProfile_F0`, `_F1`, `_F2`: the RigGym arena (octagon, key/fill/rim + sky, `PPV_CelColour`) with 0, 1 or 2 fighters looping the fight idle, and a fixed side-on gameplay camera. The maps differ only in fighter count. |
| `Tools/run_gpu_profile.py` | Runs each map in standalone game mode (`-game`, 1920×1080 windowed, scalability preset 0 = Low, vsync off, uncapped) under the CSV profiler with GPU stats. One warm-up run compiles shaders, then each map runs `--rounds` times in alternating order. It takes the median `GPUTime` over frames 600–3000 of each run. |
| Result | `Tools/ue/out/gpu_profile.json`: the median GPU frame time per map, the per-character cost, and per-pass differences. Raw CSVs stay in `%LOCALAPPDATA%/UnrealEngine/5.9/Saved/Profiling/CSV` (not committed). |

Per-character cost = (F2 − F0) / 2. It is cross-checked against F1 − F0 (the first fighter) and F2 − F1 (the second).

```
python Tools/run_gpu_profile.py --rounds 3                         # Low preset, 1080p
python Tools/run_gpu_profile.py --preset 3 --label epic            # any other preset/resolution: --res 2560x1440
```

Rebuild the maps after changing the arena, the fighter mesh or materials:
`UnrealEditor-Cmd.exe Game/XOX.uproject -run=pythonscript -script=Tools/ue/build_gpu_profile.py`.

## Baseline (2026-12-11, development machine)

RTX 4060 (8 GB), Windows 11. Low preset, 1080p. Stand-in fighter: `SK_FighterRef_F` (~46k vertices, 22 material
slots), cel material + outline overlay, looping mocap idle. No facial rig or secondary motion yet.

| Map | GPU frame (median of 3 rounds) |
|---|---|
| F0 (arena only) | 0.776 ms |
| F1 | 0.895 ms |
| F2 | 0.935 ms |

- **Per character: 0.08 ms** (the first fighter 0.119 ms, the second 0.040 ms). The first one also pays one-off costs: the GPU skin cache dispatch and the extra shadow and occlusion setup.
- **Two fighters combined: 0.16 ms**, against the 3.0 ms budget.
- **Where it goes, per character:** base pass 0.012 ms, GPU skin cache 0.011 ms, unattributed 0.023 ms (outline overlay and small passes), lights 0.002 ms.
- **Stability:** the rounds agree within 0.002 ms.

**What this does and doesn't prove.**
- The setup produces a repeatable per-character figure, which is task 5.4's requirement.
- It doesn't verify the budget on the minimum spec. A GTX 1050 Ti has about a seventh of an RTX 4060's shader throughput and about two-fifths of its memory bandwidth. Scaling by those ratios puts the two fighters at roughly 0.4–1.1 ms there. That's an estimate, not a measurement.
- Rin's game mesh will be lighter in geometry (≤ 60k triangles, ≤ 6 slots, against the stand-in's 22 slots). It will add morph-target facial animation and secondary motion, which the stand-in doesn't have.
- Task 9.2 reruns this script with C001 on a GTX 1050 Ti / RX 570 class machine. That run is the pass/fail check.

**Not covered yet:** GPU memory per character (the 150 MB cap). It needs C001's real textures; check it alongside 9.2.
