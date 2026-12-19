"""Standalone Low 1080p FootworkDrill profile. Use --capture for a separate HUD shot."""
import csv
import json
import os
from pathlib import Path
import statistics
import shutil
import subprocess
import sys


root = Path(__file__).resolve().parents[1]
out = root / 'Tools/ue/out'
out.mkdir(parents=True, exist_ok=True)
editor = os.environ.get('XOX_UE_EDITOR', r'C:\Users\jaare\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe')
locations = [root / 'Game/Saved', Path(os.environ['LOCALAPPDATA']) / 'UnrealEngine/5.9/Saved']


def reports():
    return {p for d in locations for p in (d / 'Profiling/CSV').glob('*.csv')}


def profile(capture):
    before = reports()
    shots = {p for base in locations for p in (base / 'Screenshots').rglob('ScreenShot*.png')}
    cmd = [editor, str(root / 'Game/XOX.uproject'), '/Game/Maps/Dev/FootworkDrill',
           '-game', '-windowed', '-ResX=1920', '-ResY=1080', '-ForceRes', '-nosplash',
           '-XOXBenchmark', '-csvprofile', '-csvCaptureFrames=1800', '-csvGpuStats',
           '-ExitAfterCsvProfiling', '-ExecCmds=scalability 0,r.ScreenPercentage 100,r.VSync 0,t.MaxFPS 0',
           '-abslog=' + str(out / 'bout_profile.log')]
    if capture:
        cmd.append('-XOXCapture')
    subprocess.run(cmd, timeout=600, check=True)
    path = max(reports() - before, key=lambda p: p.stat().st_mtime)
    csv.field_size_limit(1 << 30)
    with path.open(newline='') as stream:
        rows = list(csv.reader(stream))
    header = next(r for r in reversed(rows) if 'FrameTime' in r)
    index = header.index('FrameTime')
    data = [r for r in rows if len(r) > index and r[index].strip().replace('.', '', 1).isdigit()][300:1800]
    assert len(data) >= 1450, (path, len(data))
    frames = sorted(float(r[header.index('FrameTime')]) for r in data)
    report = dict(csv=str(path), samples=len(frames), fps=1000 / statistics.mean(frames),
                  median_ms=statistics.median(frames), p95_ms=frames[int(.95 * len(frames))],
                  over_budget=sum(x > 1000 / 60 for x in frames))
    if 'GPUTime' in header:
        report['gpu_ms'] = statistics.median(float(r[header.index('GPUTime')]) for r in data)
    print(json.dumps(report, indent=2))
    if capture:
        new = {p for base in locations for p in (base / 'Screenshots').rglob('ScreenShot*.png')} - shots
        shot, = new
        target = out / 'anim_previews/Phase8Bout.png'
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(shot, target)
    else:
        (out / 'bout_profile.json').write_text(json.dumps(report, indent=2))


if __name__ == '__main__':
    profile('--capture' in sys.argv)
