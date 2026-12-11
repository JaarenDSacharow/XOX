"""Full-editor screenshots of RigGym through its cameras (visual check for task 5.1).

Run in the real editor (needs rendering + ticking, unlike commandlets):
  UnrealEditor.exe Game/XOX.uproject -ExecCmds="py Tools/ue/editor_screenshots.py"
(-ExecutePythonScript quits as soon as the script body returns, before the tick callback fires.)
Waits for shader compilation to settle, shoots each camera to Tools/ue/out/captures/editor_<cam>.png, quits.
"""
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUTD = os.path.join(ROOT, "Tools", "ue", "out", "captures")
os.makedirs(OUTD, exist_ok=True)
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Dev/RigGym")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
cams = {a.get_actor_label(): a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("CAM_")}
state = {"ticks": 0, "shot": 0, "handle": None}
SHOTS = [("CAM_VN_CloseUp", "editor_closeup.png"), ("CAM_Gameplay", "editor_gameplay.png"), ("CAM_Overview", "editor_overview.png")]
if os.environ.get("XOX_SHOTS"):  # e.g. XOX_SHOTS=CAM_SM_C001_Fight_LikenessRef_Full,CAM_SM_C001_Fight_LikenessRef_Face
    SHOTS = [(c, f"editor_{c}.png") for c in os.environ["XOX_SHOTS"].split(",")]
WARMUP_TICKS = int(os.environ.get("XOX_WARMUP", 600))   # shaders/DDC settle (ticks run even when the window is unfocused)
BETWEEN = 30


import math
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def capture(cam, fname, w=1920, h=1080):
    c = cam.get_cine_camera_component()
    hfov = math.degrees(2 * math.atan(c.get_editor_property("filmback").sensor_width / (2 * c.get_editor_property("current_focal_length"))))
    rt = unreal.RenderingLibrary.create_render_target2d(world, w, h, unreal.TextureRenderTargetFormat.RTF_RGBA8)  # exports LINEAR values: run Tools/encode_captures.py afterwards
    cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, cam.get_actor_location(), cam.get_actor_rotation())
    cc = cap.capture_component2d
    cc.set_editor_property("texture_target", rt)
    cc.set_editor_property("fov_angle", hfov)
    cc.set_editor_property("capture_every_frame", False)
    cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cc.capture_scene()
    unreal.RenderingLibrary.export_render_target(world, rt, OUTD, fname)
    eas.destroy_actor(cap)


def tick(dt):
    state["ticks"] += 1
    t = state["ticks"]
    if t < WARMUP_TICKS:
        return
    i = (t - WARMUP_TICKS) // BETWEEN
    if (t - WARMUP_TICKS) % BETWEEN == 0 and i < len(SHOTS):
        label, fname = SHOTS[i]
        capture(cams[label], fname)   # SceneCapture: works even when the editor window is unfocused/throttled
        unreal.log(f"[XOX] screenshot {fname}")
    if i >= len(SHOTS) + 1:
        unreal.unregister_slate_post_tick_callback(state["handle"])
        unreal.SystemLibrary.quit_editor()


state["handle"] = unreal.register_slate_post_tick_callback(tick)
