"""ARKit face range-of-motion clip and curve check (task 7.2: "a recorded ARKit test with no missing-curve warnings").

Runs inside the open editor over MCP:
    import runpy; ns = runpy.run_path("C:/DEV/XOX/Tools/ue/build_face_rom.py")
    ns["build"]()                 # the clip + the skeleton's morph-target curve flags (lock SKEL_Fighter first)
    await ns["check"](call_tool)  # in PIE: drives the mesh with the clip, reads every morph's weight at its curve's peak
Writes Tools/ue/out/face_rom_<mesh>.json.

The clip `A_Face_ARKit_ROM` stands in for a Live Link Face recording: all 52 ARKit curves, by their exact names, each
pulsed 0 -> 1 -> 0 in turn (STEP s each, ARKit order), the body in its bind pose. UE applies a curve to a morph target
only when the skeleton flags that curve name as a morph-target curve; Live Link Face needs the same flags.
Check: for each curve, the morph target of the same name must reach ~1 at its peak while the others stay ~0; and the
mesh must have no morph target that is not driven, nor a curve without a morph.
"""
import asyncio
import json
import os

import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MESH = os.environ.get("XOX_MESH", "/Game/Characters/C001/SK_C001_Body_Fight")
SKEL = "/Game/Characters/_Shared/SKEL_Fighter"
DEST, CLIP = "/Game/Characters/_Shared/Anims/Test", "A_Face_ARKit_ROM"
STEP, FPS = 0.5, 30
ARKIT = ["eyeBlinkLeft", "eyeLookDownLeft", "eyeLookInLeft", "eyeLookOutLeft", "eyeLookUpLeft", "eyeSquintLeft",
         "eyeWideLeft", "eyeBlinkRight", "eyeLookDownRight", "eyeLookInRight", "eyeLookOutRight", "eyeLookUpRight",
         "eyeSquintRight", "eyeWideRight", "jawForward", "jawLeft", "jawRight", "jawOpen", "mouthClose", "mouthFunnel",
         "mouthPucker", "mouthLeft", "mouthRight", "mouthSmileLeft", "mouthSmileRight", "mouthFrownLeft",
         "mouthFrownRight", "mouthDimpleLeft", "mouthDimpleRight", "mouthStretchLeft", "mouthStretchRight",
         "mouthRollLower", "mouthRollUpper", "mouthShrugLower", "mouthShrugUpper", "mouthPressLeft", "mouthPressRight",
         "mouthLowerDownLeft", "mouthLowerDownRight", "mouthUpperUpLeft", "mouthUpperUpRight", "browDownLeft",
         "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight", "cheekPuff", "cheekSquintLeft",
         "cheekSquintRight", "noseSneerLeft", "noseSneerRight", "tongueOut"]
eal = unreal.EditorAssetLibrary
AL = unreal.AnimationLibrary
F = unreal.RawCurveTrackTypes.RCT_FLOAT


SHOTS = ["eyeBlinkLeft", "jawOpen", "mouthSmileLeft", "mouthSmileRight", "browInnerUp", "mouthPucker"]
SHOT_DIR = os.path.join(ROOT, "Tools", "ue", "out", "anim_previews", "face_rom")
_cap = {}


def shot(world, comp, name):
    """A close-up of the face from the front, to see the morph really move (not only the curve)."""
    if "cap" not in _cap:
        os.makedirs(SHOT_DIR, exist_ok=True)
        cap = unreal.GameplayStatics.get_all_actors_with_tag(world, "XOX_FACE_CAP")[0]   # placed before PIE
        rt = unreal.RenderingLibrary.create_render_target2d(world, 720, 720, unreal.TextureRenderTargetFormat.RTF_RGBA8)
        cc = cap.capture_component2d
        cc.set_editor_property("texture_target", rt)
        cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        cc.set_editor_property("fov_angle", 22.0)
        _cap.update(cap=cap, rt=rt)
    head = comp.get_socket_location("head")
    eye = (comp.get_socket_location("FACIAL_eye_l") + comp.get_socket_location("FACIAL_eye_r")) * 0.5
    look = unreal.Vector(eye.x, eye.y, eye.z - 3.0)
    d = eye - head
    d.z = 0.0
    d = d * (1.0 / max(d.length(), 1e-3))
    loc = look + d * 70.0
    _cap["cap"].set_actor_location(loc, False, False)
    _cap["cap"].set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(loc, look), False)
    _cap["cap"].capture_component2d.capture_scene()
    unreal.RenderingLibrary.export_render_target(world, _cap["rt"], SHOT_DIR, name + ".png")


def peak(i):
    return i * STEP + STEP / 2.0


def build():
    path = f"{DEST}/{CLIP}"
    skel = eal.load_asset(SKEL)
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    fac = unreal.AnimSequenceFactory()
    fac.set_editor_property("target_skeleton", skel)
    anim = unreal.AssetToolsHelpers.get_asset_tools().create_asset(CLIP, DEST, unreal.AnimSequence, fac)
    ctl = anim.get_editor_property("controller")
    n = int(round(len(ARKIT) * STEP * FPS))
    ctl.open_bracket(unreal.Text("XOX face ROM"), True)
    ctl.set_frame_rate(unreal.FrameRate(FPS, 1), True)
    ctl.set_number_of_frames(unreal.FrameNumber(n), True)
    ctl.close_bracket(True)
    for i, u in enumerate(ARKIT):
        AL.add_curve(anim, u, F, False)
        t0 = i * STEP
        # a short hold at 1 around the peak: a lone peak key between two frames only reaches 1 - 1/15 when played
        AL.add_float_curve_keys(anim, u, [t0, peak(i) - 0.05, peak(i) + 0.05, t0 + STEP], [0.0, 1.0, 1.0, 0.0])
    eal.save_asset(path, only_if_is_dirty=False)
    names = [str(x) for x in skel.get_curve_meta_data_names()]
    added = []
    for u in ARKIT:
        if u not in names:
            skel.add_curve_meta_data(u)
            added.append(u)
        skel.set_curve_meta_data_morph_target(u, True)
    if not eal.save_asset(SKEL, only_if_is_dirty=False):
        raise RuntimeError("SKEL_Fighter did not save (git lfs lock it first)")
    return {"clip": path, "frames": n, "seconds": n / FPS, "metadata_added": len(added)}


async def check(call_tool):
    mesh = eal.load_asset(MESH)
    skel = eal.load_asset(SKEL)
    anim = eal.load_asset(f"{DEST}/{CLIP}")
    morphs = [m.get_name() for m in mesh.get_editor_property("morph_targets")]
    curves = [str(c) for c in AL.get_animation_curve_names(anim, F)]
    rep = {"mesh": MESH, "clip": anim.get_path_name(), "missing_morph_for_curve": [c for c in curves if c not in morphs],
           "arkit_missing_curve": [u for u in ARKIT if u not in curves],
           "not_flagged_morph_curve": [u for u in ARKIT if not skel.get_curve_meta_data_morph_target(u)],
           "morphs_not_arkit": [m for m in morphs if m not in ARKIT], "peaks": {}, "crosstalk": {}}
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    a = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 5000, 0), unreal.Rotator(0, 0, 0))
    a.tags = ["XOX_FACE_ROM"]
    capa = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 5100, 150), unreal.Rotator(0, 0, 0))
    capa.tags = ["XOX_FACE_CAP"]
    _cap.clear()
    c = a.skeletal_mesh_component
    c.set_skinned_asset_and_update(mesh)
    c.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    pd = unreal.SingleAnimationPlayData()
    pd.set_editor_property("anim_to_play", anim)
    pd.set_editor_property("saved_playing", False)
    c.set_editor_property("animation_data", pd)
    # only evaluated while rendered otherwise (the capture camera made it pass by luck before, 2026-12-12)
    c.set_editor_property("visibility_based_anim_tick_option",
                          unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    try:                                       # editor-world components don't evaluate animation: read it in PIE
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
        lc = unreal.GameplayStatics.get_all_actors_with_tag(world, "XOX_FACE_ROM")[0].skeletal_mesh_component
        lc.play_animation(anim, False)
        lc.set_play_rate(0.0)
        lc.set_position(0.0, False)
        await asyncio.sleep(0.1)
        shot(world, lc, "neutral")
        for i, u in enumerate(ARKIT):
            lc.set_position(peak(i), False)
            await asyncio.sleep(0.1)
            ai = lc.get_anim_instance()      # curve values as evaluated (get_morph_target only reports manual overrides)
            w = {m: ai.get_curve_value(m) for m in ARKIT}
            if u in SHOTS:
                shot(world, lc, u)
            rep["peaks"][u] = round(w[u], 3)
            others = {m: round(v, 3) for m, v in w.items() if m != u and v > 0.05}
            if others:
                rep["crosstalk"][u] = others
    finally:
        try:
            await call_tool("EditorToolset.EditorAppToolset.StopPIE")
        except Exception:
            pass
        eas.destroy_actor(a)
        eas.destroy_actor(capa)
    rep["weak_peaks"] = {u: v for u, v in rep["peaks"].items() if v < 0.95}
    rep["pass"] = not (rep["missing_morph_for_curve"] or rep["arkit_missing_curve"] or rep["not_flagged_morph_curve"]
                       or rep["weak_peaks"] or rep["crosstalk"])    # morphs_not_arkit: the body correctives, expected
    json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", f"face_rom_{MESH.rsplit('/', 1)[1]}.json"), "w"),
              indent=1)
    return rep


EXPRS = ["Expr_Neutral", "Expr_Happy", "Expr_Angry", "Expr_Sad", "Expr_Surprised", "Expr_Determined", "Expr_PainEffort"]
REF_SHEET = os.path.join(ROOT, "ArtSource", "Characters", "C001_Rin", "00_Reference", "v2", "C001_Expressions_v2.jpeg")


async def expression_stills(call_tool, size=600, ev=10.0):
    """The seven VN presets (Expr_* morphs at full weight) as cel close-ups in PIE, tiled in the sheet's order above
    the reference expression sheet: Tools/ue/out/anim_previews/face_rom/expressions_vs_sheet.png (task 7.3 review)."""
    os.makedirs(SHOT_DIR, exist_ok=True)
    mesh = eal.load_asset(MESH)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    a = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 5000, 0), unreal.Rotator(0, 0, 0))
    a.tags = ["XOX_EXPR"]
    c = a.skeletal_mesh_component
    c.set_skinned_asset_and_update(mesh)
    c.set_editor_property("visibility_based_anim_tick_option",
                          unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    capa = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 5100, 150), unreal.Rotator(0, 0, 0))
    capa.tags = ["XOX_EXPR_CAP"]
    files = []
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
        lc = unreal.GameplayStatics.get_all_actors_with_tag(world, "XOX_EXPR")[0].skeletal_mesh_component
        cap = unreal.GameplayStatics.get_all_actors_with_tag(world, "XOX_EXPR_CAP")[0]
        rt = unreal.RenderingLibrary.create_render_target2d(world, size, size, unreal.TextureRenderTargetFormat.RTF_RGBA8)
        cc = cap.capture_component2d
        cc.set_editor_property("texture_target", rt)
        cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        cc.set_editor_property("fov_angle", 22.0)
        pp = cc.get_editor_property("post_process_settings")
        for k, v in (("override_auto_exposure_method", True), ("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL),
                     ("override_auto_exposure_bias", True), ("auto_exposure_bias", ev)):
            pp.set_editor_property(k, v)
        cc.set_editor_property("post_process_settings", pp)
        head = lc.get_socket_location("head")
        eye = (lc.get_socket_location("FACIAL_eye_l") + lc.get_socket_location("FACIAL_eye_r")) * 0.5
        look = unreal.Vector(eye.x, eye.y, eye.z - 4.0)
        d = eye - head
        d.z = 0.0
        d = d * (1.0 / max(d.length(), 1e-3))
        loc = look + d * 80.0
        cap.set_actor_location(loc, False, False)
        cap.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(loc, look), False)
        for e in EXPRS:
            lc.clear_morph_targets()
            lc.set_morph_target(e, 1.0, True)
            await asyncio.sleep(0.15)
            cc.capture_scene()
            unreal.RenderingLibrary.export_render_target(world, rt, SHOT_DIR, f"{e}.png")
            files.append(os.path.join(SHOT_DIR, f"{e}.png"))
    finally:
        try:
            await call_tool("EditorToolset.EditorAppToolset.StopPIE")
        except Exception:
            pass
        eas.destroy_actor(a)
        eas.destroy_actor(capa)
    return files
