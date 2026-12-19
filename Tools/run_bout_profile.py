"""Standalone Low 1080p FootworkDrill profile. Use --capture for a separate HUD shot."""
import argparse
import csv
import json
import os
import re
import math
from pathlib import Path
import statistics
import shutil
import subprocess


root = Path(__file__).resolve().parents[1]
out = root / 'Tools/ue/out'
out.mkdir(parents=True, exist_ok=True)
editor = os.environ.get('XOX_UE_EDITOR', r'C:\Users\jaare\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe')
locations = [root / 'Game/Saved', Path(os.environ['LOCALAPPDATA']) / 'UnrealEngine/5.9/Saved']


def reports():
    return {p for d in locations for p in (d / 'Profiling/CSV').glob('*.csv')}


def summarize(path, log):
    end = re.search(r'XOX_PROFILE_END=(\d+)', log)
    if not end or not 60 < int(end[1]) <= 600:
        raise RuntimeError('Missing live combat end marker. Check bout_profile.log and BP_Footwork.')
    csv.field_size_limit(1 << 30)
    with path.open(newline='') as stream:
        rows = list(csv.reader(stream))
    header = next(r for r in reversed(rows) if 'FrameTime' in r)
    meta = dict(zip(rows[-1][::2], rows[-1][1::2]))
    gpu = meta['[gpu]']
    resolution = meta['[systemresolution.resx]'] + 'x' + meta['[systemresolution.resy]']
    # Unreal writes the commas in ExecCmds as CSV separators.
    command = ','.join(rows[-1][rows[-1].index('[commandline]') + 1:])
    if resolution != '1920x1080' or 'scalability 0,r.ScreenPercentage 100' not in command:
        raise ValueError('Expected Low at native 1920x1080. Check CSV metadata.')
    if path.name not in log or 'Cmd: csvprofile STOP' not in log:
        raise ValueError('Expected matching benchmark log and completed CSV')
    index = header.index('FrameTime')
    data = [r for r in rows if len(r) > index and r[index].strip().replace('.', '', 1).isdigit()]
    timings = [float(r[index]) for r in data]
    frames = sorted(timings)
    if not frames or frames[0] <= 0:
        raise ValueError('Invalid frame timing data')
    expected_ms = (int(end[1]) - 60) * 1000 / 60
    if abs(sum(frames) - expected_ms) > max(250, expected_ms * .1):
        raise ValueError('CSV duration does not agree with the live combat clock')
    report = dict(csv=str(path), gpu=gpu, driver=meta.get('[gpudriver]'), cpu=meta.get('[cpu]'),
                  engine=meta.get('[enginereleaseversion]'), preset='Low', resolution=resolution,
                  live_ticks=int(end[1]) - 60, samples=len(frames), fps=1000 / statistics.mean(frames),
                  median_ms=statistics.median(frames), p95_ms=frames[math.ceil(.95 * len(frames))-1],
                  worst_ms=frames[-1], worst_frame_index=timings.index(frames[-1]),
                  over_budget=sum(x > 1000 / 60 for x in frames))
    if 'GPUTime' in header:
        report['gpu_ms'] = statistics.median(float(r[header.index('GPUTime')]) for r in data)
    return report


def profile(capture):
    before = reports()
    shots = {p for base in locations for p in (base / 'Screenshots').rglob('ScreenShot*.png')}
    cmd = [editor, str(root / 'Game/XOX.uproject'), '/Game/Maps/Dev/FootworkDrill',
           '-game', '-windowed', '-ResX=1920', '-ResY=1080', '-ForceRes', '-nosplash',
           '-XOXBenchmark', '-XOXProfile', '-csvGpuStats',
           '-ExitAfterCsvProfiling', '-ExecCmds=scalability 0,r.ScreenPercentage 100,r.VSync 0,t.MaxFPS 0',
           '-abslog=' + str(out / 'bout_profile.log')]
    if capture:
        cmd.append('-XOXCapture')
    subprocess.run(cmd, timeout=180, check=True)
    log = (out / 'bout_profile.log').read_text(errors='replace')
    path, = [p for p in reports() - before if p.name in log]
    report = summarize(path, log)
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
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--capture', action='store_true')
    mode.add_argument('--analyze', type=Path, nargs=2, metavar=('CSV', 'LOG'))
    args = parser.parse_args()
    if args.analyze:
        path, log = args.analyze
        print(json.dumps(summarize(path, log.read_text(errors='replace')), indent=2))
    else:
        profile(args.capture)
