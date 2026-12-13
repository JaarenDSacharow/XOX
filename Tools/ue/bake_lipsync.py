"""Automatic lip-sync from voice audio, offline (task 7.3; director decision 2026-12-12: Rhubarb Lip Sync, English).

1. Outside UE: Rhubarb reads the voice WAV (+ its transcript) and writes timed mouth shapes:
     rhubarb.exe -r pocketSphinx -f json --extendedShapes GHX -d <line>.txt -o <line>.rhubarb.json <line>.wav
2. Here, inside the open editor over MCP:
     import runpy; ns = runpy.run_path("C:/DEV/XOX/Tools/ue/bake_lipsync.py")
     ns["bake"](wav, rhubarb_json, "A_VO_C001_Test01")   # SoundWave + a clip with the viseme curves
     await ns["check"](call_tool, "A_VO_C001_Test01")     # in PIE: each cue's viseme drives the face at its middle
   Shapes map to Meta viseme morphs through Tools/ue/lipsync_map.json; a shape that is not in the map is an unmapped
   viseme and fails the bake. Each cue holds its viseme at 1 with a short crossfade (XFADE) into the next; X / sil is
   the rest face (no curve). The skeleton flags the viseme and Expr_* curves as morph-target curves.
Writes Tools/ue/out/lipsync_<clip>.json.
"""
import asyncio
import json
import os

import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MESH = os.environ.get("XOX_MESH", "/Game/Characters/C001/SK_C001_Body_Fight")
SKEL = "/Game/Characters/_Shared/SKEL_Fighter"
DEST = "/Game/Characters/_Shared/Anims/Test"
SOUND_DEST = "/Game/Characters/C001/VO"
# 30 fps: UE resamples clips to its 30 fps sampling rate, and a 60 fps clip with an odd frame count (341 for a 5.68 s
# line) left a fractional frame and crashed the editor (assert in AnimCompressionTypes.cpp, 2026-12-12)
FPS, XFADE = 30, 0.04          # Rhubarb cues can be 40 ms: a longer crossfade never reaches 1
MAP = {k: v for k, v in json.load(open(os.path.join(os.path.dirname(__file__), "lipsync_map.json"))).items()
       if not k.startswith("_")}
VISEMES = ["viseme_PP", "viseme_FF", "viseme_TH", "viseme_DD", "viseme_kk", "viseme_CH", "viseme_SS", "viseme_nn",
           "viseme_RR", "viseme_aa", "viseme_E", "viseme_I", "viseme_O", "viseme_U"]
EXPRS = ["Expr_Neutral", "Expr_Happy", "Expr_Angry", "Expr_Sad", "Expr_Surprised", "Expr_Determined", "Expr_PainEffort"]
eal = unreal.EditorAssetLibrary
AL = unreal.AnimationLibrary
F = unreal.RawCurveTrackTypes.RCT_FLOAT


def weights(cues, t):
    """Viseme weights at time t: the active cue's viseme at 1, crossfading linearly over XFADE around each boundary."""
    w = {}
    for i, c in enumerate(cues):
        v = MAP[c["value"]]
        if v == "viseme_sil":
            continue
        a, b = c["start"], c["end"]
        if t < a - XFADE / 2 or t > b + XFADE / 2:
            continue
        up = 1.0 if i == 0 else min(1.0, max(0.0, (t - (a - XFADE / 2)) / XFADE))
        down = 1.0 if i == len(cues) - 1 else min(1.0, max(0.0, ((b + XFADE / 2) - t) / XFADE))
        w[v] = max(w.get(v, 0.0), min(up, down))
    return w


def flag_morph_curves():
    skel = eal.load_asset(SKEL)
    names = [str(x) for x in skel.get_curve_meta_data_names()]
    changed = []
    for n in VISEMES + EXPRS:
        if n not in names:
            skel.add_curve_meta_data(n)
        if not skel.get_curve_meta_data_morph_target(n):
            skel.set_curve_meta_data_morph_target(n, True)
            changed.append(n)
    if changed and not eal.save_asset(SKEL, only_if_is_dirty=False):
        raise RuntimeError("SKEL_Fighter did not save (git lfs lock it first)")
    return changed


def bake(wav, rhubarb_json, clip):
    data = json.load(open(rhubarb_json))
    cues = data["mouthCues"]
    unmapped = sorted({c["value"] for c in cues if c["value"] not in MAP})
    if unmapped:
        raise RuntimeError(f"unmapped viseme(s) from Rhubarb: {unmapped} (add them to lipsync_map.json)")
    dur = float(data["metadata"]["duration"])
    # the voice line as a SoundWave
    task = unreal.AssetImportTask()
    task.filename = wav
    task.destination_path = SOUND_DEST
    task.destination_name = os.path.splitext(os.path.basename(wav))[0]
    task.replace_existing = True
    task.automated = True
    task.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    # the clip: viseme curves only (the body stays in its bind pose; a VN scene layers it over the body animation)
    path = f"{DEST}/{clip}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    fac = unreal.AnimSequenceFactory()
    fac.set_editor_property("target_skeleton", eal.load_asset(SKEL))
    anim = unreal.AssetToolsHelpers.get_asset_tools().create_asset(clip, DEST, unreal.AnimSequence, fac)
    ctl = anim.get_editor_property("controller")
    n = int(round(dur * FPS))           # whole frames at the sampling rate
    ctl.open_bracket(unreal.Text("XOX lip-sync"), True)
    ctl.set_frame_rate(unreal.FrameRate(FPS, 1), True)
    ctl.set_number_of_frames(unreal.FrameNumber(n), True)
    ctl.close_bracket(True)
    times = [i / FPS for i in range(n + 1)]
    used = sorted({MAP[c["value"]] for c in cues} - {"viseme_sil"})
    vals = {v: [] for v in used}
    for t in times:
        w = weights(cues, t)
        for v in used:
            vals[v].append(round(w.get(v, 0.0), 4))
    for v in used:
        AL.add_curve(anim, v, F, False)
        AL.add_float_curve_keys(anim, v, times, vals[v])
    eal.save_asset(path, only_if_is_dirty=False)
    rep = {"clip": path, "sound": f"{SOUND_DEST}/{task.destination_name}", "duration": dur, "cues": len(cues),
           "shapes_used": sorted({c["value"] for c in cues}), "visemes_used": used, "unmapped": unmapped,
           "skeleton_flags_set": flag_morph_curves()}
    json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", f"lipsync_{clip}.json"), "w"), indent=1)
    return rep


async def check(call_tool, clip, rhubarb_json):
    """In PIE: at the middle of every cue, the mapped viseme's curve is the strongest and near 1 (sil: all near 0)."""
    cues = json.load(open(rhubarb_json))["mouthCues"]
    mesh = eal.load_asset(MESH)
    anim = eal.load_asset(f"{DEST}/{clip}")
    morphs = {m.get_name() for m in mesh.get_editor_property("morph_targets")}
    skel = eal.load_asset(SKEL)
    rep = {"clip": clip, "no_morph": [v for v in set(MAP.values()) - {"viseme_sil"} if v not in morphs],
           "not_flagged": [v for v in set(MAP.values()) - {"viseme_sil"} if not skel.get_curve_meta_data_morph_target(v)],
           "bad_cues": []}
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    a = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 5000, 0), unreal.Rotator(0, 0, 0))
    a.tags = ["XOX_LIPSYNC"]
    c = a.skeletal_mesh_component
    c.set_skinned_asset_and_update(mesh)
    c.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    pd = unreal.SingleAnimationPlayData()               # the clip must be assigned before PIE: play_animation on the
    pd.set_editor_property("anim_to_play", anim)       # PIE copy alone never evaluated its curves (all read 0)
    pd.set_editor_property("saved_playing", False)
    c.set_editor_property("animation_data", pd)
    # a SkeletalMeshActor only evaluates its animation while rendered: nothing looks at this one, so force the tick
    c.set_editor_property("visibility_based_anim_tick_option",
                          unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    try:
        await call_tool("EditorToolset.EditorAppToolset.StartPIE")
        world = None
        for _ in range(600):
            await asyncio.sleep(0.05)
            world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
            if world:
                break
        if not world:
            raise RuntimeError("PIE did not start")
        await asyncio.sleep(0.5)
        lc = unreal.GameplayStatics.get_all_actors_with_tag(world, "XOX_LIPSYNC")[0].skeletal_mesh_component
        lc.play_animation(anim, False)
        lc.set_play_rate(0.0)
        for cue in cues:
            mid = (cue["start"] + cue["end"]) / 2.0
            lc.set_position(mid, False)
            await asyncio.sleep(0.08)
            ai = lc.get_anim_instance()
            w = {v: ai.get_curve_value(v) for v in VISEMES}
            want = MAP[cue["value"]]
            top = max(w, key=w.get)
            # short cues (40 ms) don't reach 1 through the crossfade: the right viseme must lead and be well open
            ok = (max(w.values()) < 0.1) if want == "viseme_sil" else (top == want and w[want] >= 0.6)
            if not ok:
                rep["bad_cues"].append({"t": round(mid, 3), "shape": cue["value"], "want": want,
                                        "got": {k: round(x, 2) for k, x in w.items() if x > 0.05}})
    finally:
        try:
            await call_tool("EditorToolset.EditorAppToolset.StopPIE")
        except Exception:
            pass
        eas.destroy_actor(a)
    rep["cues_checked"] = len(cues)
    rep["pass"] = not (rep["no_morph"] or rep["not_flagged"] or rep["bad_cues"])
    json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", f"lipsync_check_{clip}.json"), "w"), indent=1)
    return rep


async def render(call_tool, clip, wav, out_dir=None, size=720):
    """A front close-up of the face playing the clip, frame by frame in PIE (30 fps PNGs), then an MP4 with the voice
    line under it (ffmpeg): what the director reviews. Exposure is fixed (auto exposure blew the captures out)."""
    out_dir = out_dir or os.path.join(ROOT, "Tools", "ue", "out", "anim_previews")
    frames_dir = os.path.join(out_dir, f"_{clip}_frames")
    os.makedirs(frames_dir, exist_ok=True)
    for f in os.listdir(frames_dir):
        os.remove(os.path.join(frames_dir, f))
    mesh = eal.load_asset(MESH)
    anim = eal.load_asset(f"{DEST}/{clip}")
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    a = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 5000, 0), unreal.Rotator(0, 0, 0))
    a.tags = ["XOX_LIPSYNC"]
    c = a.skeletal_mesh_component
    c.set_skinned_asset_and_update(mesh)
    c.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    pd = unreal.SingleAnimationPlayData()
    pd.set_editor_property("anim_to_play", anim)
    pd.set_editor_property("saved_playing", False)
    c.set_editor_property("animation_data", pd)
    c.set_editor_property("visibility_based_anim_tick_option",
                          unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    capa = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 5100, 150), unreal.Rotator(0, 0, 0))
    capa.tags = ["XOX_LIPSYNC_CAP"]
    n = int(round(anim.get_play_length() * FPS))
    try:
        await call_tool("EditorToolset.EditorAppToolset.StartPIE")
        world = None
        for _ in range(600):
            await asyncio.sleep(0.05)
            world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
            if world:
                break
        if not world:
            raise RuntimeError("PIE did not start")
        await asyncio.sleep(0.5)
        lc = unreal.GameplayStatics.get_all_actors_with_tag(world, "XOX_LIPSYNC")[0].skeletal_mesh_component
        cap = unreal.GameplayStatics.get_all_actors_with_tag(world, "XOX_LIPSYNC_CAP")[0]
        rt = unreal.RenderingLibrary.create_render_target2d(world, size, size, unreal.TextureRenderTargetFormat.RTF_RGBA8)
        cc = cap.capture_component2d
        cc.set_editor_property("texture_target", rt)
        cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        cc.set_editor_property("fov_angle", 20.0)
        pp = cc.get_editor_property("post_process_settings")
        for k, v in (("override_auto_exposure_method", True),
                     ("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL),
                     ("override_auto_exposure_bias", True),
                     ("auto_exposure_bias", float(os.environ.get("XOX_LIPSYNC_EV", 10.0)))):
            pp.set_editor_property(k, v)
        cc.set_editor_property("post_process_settings", pp)
        cc.set_editor_property("post_process_blend_weight", 1.0)
        lc.play_animation(anim, False)
        lc.set_play_rate(0.0)
        lc.set_position(0.0, False)
        await asyncio.sleep(0.2)
        head = lc.get_socket_location("head")
        eye = (lc.get_socket_location("FACIAL_eye_l") + lc.get_socket_location("FACIAL_eye_r")) * 0.5
        look = unreal.Vector(eye.x, eye.y, eye.z - 4.0)
        d = eye - head
        d.z = 0.0
        d = d * (1.0 / max(d.length(), 1e-3))
        loc = look + d * 75.0
        cap.set_actor_location(loc, False, False)
        cap.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(loc, look), False)
        evs = [float(x) for x in os.environ.get("XOX_LIPSYNC_EV_TRY", "").split(",") if x]
        if evs:                                  # exposure trial: one frame (at 0.37 s) per bias, no video
            lc.set_position(0.37, False)
            await asyncio.sleep(0.1)
            for ev in evs:
                pp.set_editor_property("auto_exposure_bias", ev)
                cc.set_editor_property("post_process_settings", pp)
                await asyncio.sleep(0.05)
                cc.capture_scene()
                unreal.RenderingLibrary.export_render_target(world, rt, frames_dir, f"ev_{ev:+.1f}.png")
            n = 0
        for i in range(n):
            lc.set_position(i / FPS, False)
            await asyncio.sleep(0.03)
            cc.capture_scene()
            unreal.RenderingLibrary.export_render_target(world, rt, frames_dir, f"{i:04d}.png")
    finally:
        try:
            await call_tool("EditorToolset.EditorAppToolset.StopPIE")
        except Exception:
            pass
        eas.destroy_actor(a)
        eas.destroy_actor(capa)
    if n == 0:
        return {"ev_trial": frames_dir}
    mp4 = os.path.join(out_dir, f"{clip}.mp4")
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(frames_dir, "%04d.png"),
        "-i", wav, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", mp4)
    await proc.wait()
    return {"mp4": mp4, "frames": n, "ffmpeg_rc": proc.returncode}
