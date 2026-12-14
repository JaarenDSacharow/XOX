"""Render a fighter Blueprint playing clips in Simulate (PIE), frames -> Tools/ue/out/anim_previews/<prefix><clip>/.

render_clips.py scrubs the editor world with Sequencer, which evaluates only the animated mesh: a component with its own
AnimBP (the street outfit: copy pose + the hood's AnimDynamics, task 6.6 S6) never ticks there. Here the RigGym level
runs in Simulate, so every component ticks as in the game and physics-driven bones move with real time.

  UnrealEditor.exe Game/XOX.uproject -ExecCmds="py C:/DEV/XOX/Tools/ue/render_pie.py" -nosplash
  "-ini:EditorPerProjectUserSettings:[/Script/UnrealEd.EditorPerformanceSettings]:bThrottleCPUWhenNotForeground=False"
  -UseFixedTimeStep -FPS=30      (fixed game step: frames evenly spaced in game time, physics as at 30 fps)
Env: XOX_ACTOR_BP (default BP_C001_Fighter), XOX_STREET=1 (street outfit), XOX_CLIPS=name,name (Mocap clip names or
Fighter_ROM), XOX_PREFIX, XOX_CAM_DIR (x,y,z; she faces +Y: back view 0,-1,0.12), XOX_FPS (match -FPS, default 30),
XOX_FRAME (framed size, cm), XOX_CENTRE_Z, XOX_FOLLOW (bone the camera follows, e.g. spine_05). One fighter, clips played back to back
(the hood keeps its state between them). Then python Tools/encode_clips.py --keep as for render_clips.
"""
import json
import math
import os

import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "Tools", "ue", "out", "anim_previews")
FPS = int(os.environ.get("XOX_FPS", 30))
W, H, HFOV = 1280, 720, 40.0
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
BP = os.environ.get("XOX_ACTOR_BP", "/Game/Characters/C001/BP_C001_Fighter")
STREET = os.environ.get("XOX_STREET", "0") == "1"
PREFIX = os.environ.get("XOX_PREFIX", "PIE_")
CLIPS = os.environ.get("XOX_CLIPS", "Fighter_ROM").split(",")
CAM = [float(x) for x in os.environ.get("XOX_CAM_DIR", "0.75,1.0,0.18").split(",")]


def clip_path(n):
    return ("/Game/Characters/_Shared/Anims/Test/A_" + n) if n == "Fighter_ROM" else \
        ("/Game/Characters/_Shared/Anims/Mocap/A_Mocap_" + n)


unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Dev/RigGym")
ANIMS = {n: eal.load_asset(clip_path(n)) for n in CLIPS}     # EditorAssetLibrary refuses to load during PIE
cls = eal.load_blueprint_class(BP)
actor = eas.spawn_actor_from_class(cls, unreal.Vector(0, 0, 90), unreal.Rotator(roll=0, pitch=0, yaw=90))
actor.set_actor_label("XOX_PIE_Fighter")
if STREET:
    actor.set_editor_property("StreetOutfit", True)
    actor.call_method("ApplyOutfit")
centre = unreal.Vector(0, 0, 95)
d = unreal.Vector(*CAM)
d = d * (1.0 / d.length())
SIZE = float(os.environ.get("XOX_FRAME", 230))         # framed width/height in cm
centre.z = float(os.environ.get("XOX_CENTRE_Z", 95))
FOLLOW = os.environ.get("XOX_FOLLOW", "")                # a bone to keep centred (e.g. spine_05), else a fixed shot
dist = 0.5 * SIZE / math.tan(math.radians(HFOV / 2)) + 30
cam_loc = centre + d * dist
rt = unreal.RenderingLibrary.create_render_target2d(ues.get_editor_world(), W, H,
                                                    unreal.TextureRenderTargetFormat.RTF_RGBA8)
cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, cam_loc, unreal.MathLibrary.find_look_at_rotation(cam_loc, centre))
cap.set_actor_label("XOX_PIE_Capture")
cc = cap.capture_component2d
cc.set_editor_property("texture_target", rt)
cc.set_editor_property("fov_angle", HFOV)
cc.set_editor_property("capture_every_frame", False)
cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
keep = {a.get_name() for a in eas.get_all_level_actors() if a.get_actor_label() == "Octagon_Floor"}
keep.add(actor.get_name())

S = {"phase": "start", "wait": 300, "clip": -1, "frame": 0, "t0": 0.0, "manifest": {}, "hood": {}}
HOOD = ["hood_01", "hood_02", "hood_03"]


def swing(q_ref, q):
    """Angle (deg) of a hood bone's local rotation away from its rest, and its outward part (about local X;
    negative X = out of the back)."""
    dq = q_ref.inversed() * q
    w = max(-1.0, min(1.0, abs(dq.w)))
    s_ = 1 if dq.w >= 0 else -1
    return round(math.degrees(2 * math.acos(w)), 1), round(math.degrees(2 * math.asin(max(-1, min(1, s_ * dq.x)))), 1)


def finish():
    unreal.unregister_slate_post_tick_callback(S["handle"])
    json.dump(S["manifest"], open(os.path.join(OUT, f"{PREFIX}manifest.json"), "w"), indent=1)
    json.dump(S["hood"], open(os.path.join(OUT, f"{PREFIX}hood_swing.json"), "w"))   # per frame [total, outward] deg
    unreal.SystemLibrary.execute_console_command(None, "t.MaxFPS 0")
    les.editor_request_end_play()
    unreal.SystemLibrary.quit_editor()


def tick(dt):
    try:
        _tick()
    except Exception as e:                                 # never leave a headless editor spinning on errors
        unreal.log_error(f"[XOX] pie render failed: {type(e).__name__}: {e}")
        finish()


def _tick():
    if S["wait"] > 0:                                      # shader / DDC warm-up, then PIE start-up
        S["wait"] -= 1
        if S["wait"] == 0 and S["phase"] == "start":
            unreal.SystemLibrary.execute_console_command(None, f"t.MaxFPS {FPS}")
            les.editor_play_simulate()
            S.update(phase="pie", wait=60)
        return
    gw = ues.get_game_world()
    if gw is None:
        return
    if S["phase"] == "pie":                                # find the PIE copies, hide the rest
        acts = unreal.GameplayStatics.get_all_actors_of_class(gw, unreal.Actor)
        S["fighter"] = next(a for a in acts if a.get_name() == actor.get_name())
        S["cap"] = next(a for a in acts if a.get_name() == cap.get_name()).capture_component2d
        S["cap"].set_editor_property("primitive_render_mode",
                                     unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST)
        S["cap"].set_editor_property("show_only_actors", [a for a in acts if a.get_name() in keep])
        S["phase"] = "next"
    if S["phase"] == "next":
        S["clip"] += 1
        if S["clip"] >= len(CLIPS):
            finish()
            return
        name = CLIPS[S["clip"]]
        clip = ANIMS[name]
        m = S["fighter"].get_editor_property("mesh")
        m.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
        m.play_animation(clip, False)
        S.update(phase="play", frame=0, len=clip.get_play_length(), dir=os.path.join(OUT, PREFIX + name), name=name)
        os.makedirs(S["dir"], exist_ok=True)
        return
    m = S["fighter"].get_editor_property("mesh")
    if FOLLOW:                                             # camera follows her upper back (same world direction)
        c_ = m.get_socket_location(FOLLOW)
        S["cap"].get_owner().set_actor_location_and_rotation(
            c_ + d * dist, unreal.MathLibrary.find_look_at_rotation(c_ + d * dist, c_), False, True)
    S["cap"].capture_scene()
    unreal.RenderingLibrary.export_render_target(gw, S["cap"].get_editor_property("texture_target"), S["dir"],
                                                 f"{S['frame']:04d}.png")
    o = next((c for c in S["fighter"].get_components_by_class(unreal.SkeletalMeshComponent)
              if c.get_name().startswith("Outfit")), None)
    if o is not None and o.get_bone_index("hood_01") >= 0:
        S["hood"].setdefault(S["name"], []).append(                 # vs the outfit mesh's own reference pose
            [swing(o.get_ref_pose_transform(o.get_bone_index(b)).rotation, o.get_socket_transform(b, unreal.RelativeTransformSpace.RTS_PARENT_BONE_SPACE).rotation)
             for b in HOOD])
    S["frame"] += 1
    if S["frame"] % 15 == 0:
        unreal.log(f"[XOX] pie {S['name']} f{S['frame']} t {m.get_position():.2f}")
    if S["frame"] > S["len"] * FPS + FPS // 2:              # half a second past the end: the hood settles
        S["manifest"][PREFIX + S["name"]] = {"frames": S["frame"], "seconds": round(S["len"], 2),
                                                     "clips": [S["name"] + " (PIE)"]}
        S["phase"] = "next"


os.makedirs(OUT, exist_ok=True)
S["handle"] = unreal.register_slate_post_tick_callback(tick)
