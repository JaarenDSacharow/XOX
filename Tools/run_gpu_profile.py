"""Two-fighter GPU profile (task 5.4; the min-spec capture is task 9.2).

  python Tools/run_gpu_profile.py [--frames 1200] [--skip 300] [--res 1920x1080] [--preset 0] [--rounds 2] [--label NAME]

Runs /Game/Maps/Dev/GpuProfile_F0/_F1/_F2 (built by Tools/ue/build_gpu_profile.py) in standalone game mode with the
CSV profiler (GPU stats on, vsync off, uncapped frame rate, scalability preset 0 = Low by default). One warm-up run
compiles shaders first; then each map runs `rounds` times in alternating order. Per map: median GPU frame time over
frames [skip, frames). Per-character GPU cost = (F2 - F0) / 2, cross-checked against F1 - F0.
Report: Tools/ue/out/gpu_profile[_<label>].json (+ raw CSVs stay in Game/Saved/Profiling/CSV, git-ignored).
"""
import argparse
import csv
import glob
import json
import os
import platform
import re
import statistics
import subprocess
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
UE = os.environ.get("XOX_UE_EDITOR", r"C:\Users\jaare\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe")
PROJECT = os.path.join(ROOT, "Game", "XOX.uproject")
# -game with editor binaries writes to the engine user dir, cooked builds to the project's Saved dir: watch both
CSV_DIRS = [os.path.join(ROOT, "Game", "Saved", "Profiling", "CSV"),
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "UnrealEngine", "5.9", "Saved", "Profiling", "CSV")]
csv.field_size_limit(1 << 30)


def all_csvs():
    return {f for d in CSV_DIRS for f in glob.glob(os.path.join(d, "*.csv"))}
LOGS = os.path.join(ROOT, "Tools", "ue", "out")

ap = argparse.ArgumentParser()
ap.add_argument("--frames", type=int, default=3000)
ap.add_argument("--skip", type=int, default=600)
ap.add_argument("--res", default="1920x1080")
ap.add_argument("--preset", type=int, default=0)
ap.add_argument("--rounds", type=int, default=2)
ap.add_argument("--label", default="")
ap.add_argument("--maps", default="0,1,2")
args = ap.parse_args()
rx, ry = args.res.split("x")


def run(n, tag):
    before = all_csvs()
    log = os.path.join(LOGS, f"gpu_run_F{n}_{tag}.log")
    cmd = [UE, PROJECT, f"/Game/Maps/Dev/GpuProfile_F{n}", "-game", "-windowed", f"-ResX={rx}", f"-ResY={ry}",
           "-nosplash", "-NoSound", "-csvprofile", f"-csvCaptureFrames={args.frames}", "-csvGpuStats",
           "-ExitAfterCsvProfiling", f"-ExecCmds=scalability {args.preset},r.VSync 0,t.MaxFPS 0", f"-abslog={log}"]
    t0 = time.time()
    subprocess.run(cmd, timeout=900, check=False)
    new = sorted(all_csvs() - before, key=os.path.getmtime)
    if not new:
        raise RuntimeError(f"F{n} {tag}: no CSV written (see {log})")
    return new[-1], round(time.time() - t0, 1), log


def gpu_column(header):
    for c in ("GPUTime", "GPU/Total", "FrameGPUTime"):
        if c in header:
            return c
    cands = [h for h in header if "gpu" in h.lower() and "total" in h.lower()]
    if cands:
        return cands[0]
    raise RuntimeError(f"no GPU time column in {header[:40]}")


def parse(path):
    with open(path, newline="") as f:
        rows = list(csv.reader(f))
    # new stats add columns mid-capture; the complete header row is the last one naming the columns
    header = [r for r in rows if "FrameTime" in r][-1]
    col = gpu_column(header)
    i = header.index(col)

    def num(r, j):
        try:
            return float(r[j])
        except (IndexError, ValueError):
            return None

    data = [r for r in rows if r is not header and num(r, i) is not None]
    vals = [num(r, i) for r in data[args.skip:]]
    fi = header.index("FrameTime") if "FrameTime" in header else None
    ft = [v for v in (num(r, fi) for r in data[args.skip:]) if v is not None] if fi is not None else []
    passes = {}
    for j, h in enumerate(header):
        if h.startswith("GPU/"):
            pv = [v for v in (num(r, j) for r in data[args.skip:]) if v is not None]
            if pv:
                passes[h[4:]] = round(statistics.median(pv), 4)
    return {"column": col, "frames_used": len(vals), "gpu_ms_median": round(statistics.median(vals), 3), "passes": passes,
            "gpu_ms_p95": round(sorted(vals)[int(0.95 * (len(vals) - 1))], 3),
            "frame_ms_median": round(statistics.median(ft), 3) if ft else None, "csv": os.path.relpath(path, ROOT)}


def adapter(log):
    txt = open(log, encoding="utf-8", errors="ignore").read()
    m = re.search(r"Found D3D12 adapter 0: (.+?) \(", txt) or re.search(r"GPU Brand[^:]*:\s*(.+)", txt)
    return m.group(1).strip()[:120] if m else "unknown"


maps = [int(x) for x in args.maps.split(",")]
rep = {"settings": {"resolution": args.res, "scalability_preset": args.preset, "frames": args.frames, "skip": args.skip,
                    "rounds": args.rounds, "vsync": 0, "max_fps": 0, "mode": "standalone -game, editor binaries (uncooked)"},
       "machine": {"os": platform.platform(), "cpu": platform.processor()}, "runs": []}
csv0, secs, log0 = run(max(maps), "warmup")
rep["machine"]["gpu"] = adapter(log0)
rep["warmup"] = {"csv": os.path.relpath(csv0, ROOT), "seconds": secs}
per = {n: [] for n in maps}
for r in range(args.rounds):
    for n in (maps if r % 2 == 0 else list(reversed(maps))):
        path, secs, _ = run(n, f"r{r}")
        res = parse(path)
        res.update({"map": f"F{n}", "round": r, "seconds": secs})
        rep["runs"].append(res)
        per[n].append(res["gpu_ms_median"])
        print(f"F{n} round {r}: GPU {res['gpu_ms_median']} ms ({res['column']}, {res['frames_used']} frames)")
med = {n: round(statistics.median(v), 3) for n, v in per.items()}
rep["gpu_ms_median_by_fighters"] = {f"F{n}": v for n, v in med.items()}
if {0, 1, 2} <= set(med):
    rep["per_character_gpu_ms"] = {"from_F2_minus_F0_over_2": round((med[2] - med[0]) / 2, 3),
                                   "from_F1_minus_F0": round(med[1] - med[0], 3),
                                   "second_character_F2_minus_F1": round(med[2] - med[1], 3)}
if {0, 2} <= set(med):
    def pass_med(n, name):
        v = [r["passes"].get(name) for r in rep["runs"] if r["map"] == f"F{n}" and r["passes"].get(name) is not None]
        return statistics.median(v) if v else None
    names = sorted({k for r in rep["runs"] for k in r["passes"]})
    deltas = {k: round((pass_med(2, k) - pass_med(0, k)) / 2, 4) for k in names
              if pass_med(2, k) is not None and pass_med(0, k) is not None}
    rep["per_character_pass_ms"] = dict(sorted(((k, v) for k, v in deltas.items() if abs(v) >= 0.002),
                                               key=lambda kv: -abs(kv[1])))
out = os.path.join(LOGS, f"gpu_profile{('_' + args.label) if args.label else ''}.json")
json.dump(rep, open(out, "w"), indent=1)
print(json.dumps({k: rep[k] for k in ("machine", "gpu_ms_median_by_fighters", "per_character_gpu_ms", "per_character_pass_ms") if k in rep}, indent=1))
