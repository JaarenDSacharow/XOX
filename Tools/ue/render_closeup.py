"""VN close-up renders of C001 at 1080p through CAM_C001_CloseUp (close-up fidelity review; spec facial-rig
"Close-up fidelity": head >= 60% of a 1080p frame).

Runs inside the open editor over MCP, RigGym open (place_c001.py staged Rin and her cameras):
    import runpy; ns = runpy.run_path("C:/DEV/XOX/Tools/ue/render_closeup.py")
    await ns["render"](call_tool, ["", "Expr_Happy", ...])        # "" = neutral; env XOX_CLOSEUP_POSE=bind (default) or idle
    shots may also be dicts: {"name": "dmg06", "morph": "Expr_Pain", "cpd": {0: 0.6}, "yaw": 180} (yaw turns Rin) (Custom Primitive Data: 0 bruise,
    1 cut, 2 redness, 3 blush, 4 sweat; see M_XOX_Cel)
Writes Tools/ue/out/captures/closeup_<expr or neutral>.png (sRGB-encoded) and closeup_sheet.png.

The way a VN shot is set up: the level's own lights and auto exposure (no capture overrides), the highest LOD forced
(design: VN cameras force LOD0), face textures fully resident (setup_c001 marks them never-stream). A copy of Rin
stands where the staged C001_Rin does; the staged one is hidden while it renders. The camera keeps its 85 mm lens and
distance and is aimed at the eyes. Poses: "bind" (arms down: nothing in front of the face) or "idle" (the fight idle at
1.2 s: the guard can cover the chin). Expressions are applied as morph weights (the Expr_* presets at full weight).
The render target's export is linear: run `python Tools/encode_captures.py Tools/ue/out/captures/closeup_*.png`
afterwards (UE's Python has no numpy).
"""
import asyncio
import math
import os

import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "Tools", "ue", "out", "captures")
MESH = "/Game/Characters/C001/SK_C001_Body_Fight"
IDLE = "/Game/Characters/_Shared/Anims/Mocap/A_Mocap_FightingIdle"
eal = unreal.EditorAssetLibrary


async def render(call_tool, exprs, w=1920, h=1080, warm=1.0):
    os.makedirs(OUT, exist_ok=True)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    acts = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    cam, staged = acts["CAM_C001_CloseUp"], acts.get("C001_Rin")
    loc = staged.get_actor_location() if staged else unreal.Vector(0, 420, 0)
    rot = staged.get_actor_rotation() if staged else unreal.Rotator(0, 0, 180)
    rin = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, loc, rot)
    c = rin.skeletal_mesh_component
    c.set_skinned_asset_and_update(eal.load_asset(MESH))
    c.set_forced_lod(1)                                   # 1 = LOD0 (0 = automatic)
    c.set_editor_property("visibility_based_anim_tick_option",
                          unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    pose = os.environ.get("XOX_CLOSEUP_POSE", "bind")
    if pose == "idle":
        c.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
        pd = unreal.SingleAnimationPlayData()
        pd.set_editor_property("anim_to_play", eal.load_asset(IDLE))
        pd.set_editor_property("saved_position", 1.2)
        pd.set_editor_property("saved_playing", False)
        c.set_editor_property("animation_data", pd)
    if staged:
        staged.set_is_temporarily_hidden_in_editor(True)
        staged.set_actor_hidden_in_game(True)
    cc_ = cam.get_cine_camera_component()
    hfov = math.degrees(2 * math.atan(cc_.get_editor_property("filmback").sensor_width /
                                      (2 * cc_.get_editor_property("current_focal_length"))))
    rin.tags = ["XOX_CLOSEUP_RIN"]
    cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, cam.get_actor_location(), cam.get_actor_rotation())
    cap.tags = ["XOX_CLOSEUP_CAP"]
    cam_loc = cam.get_actor_location()
    files = []
    # in PIE: a morph weight set on an editor-world actor never reaches the render (all seven came out identical)
    try:
        await call_tool("EditorToolset.EditorAppToolset.StartPIE")
        pw = None
        for _ in range(600):
            await asyncio.sleep(0.05)
            pw = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
            if pw:
                break
        if not pw:
            raise RuntimeError("PIE did not start")
        await asyncio.sleep(warm)
        lc = unreal.GameplayStatics.get_all_actors_with_tag(pw, "XOX_CLOSEUP_RIN")[0].skeletal_mesh_component
        pcap = unreal.GameplayStatics.get_all_actors_with_tag(pw, "XOX_CLOSEUP_CAP")[0]
        rt = unreal.RenderingLibrary.create_render_target2d(pw, w, h, unreal.TextureRenderTargetFormat.RTF_RGBA8)
        sc = pcap.capture_component2d
        sc.set_editor_property("texture_target", rt)
        sc.set_editor_property("fov_angle", hfov)
        # single shots, as editor_screenshots.py: a capture that runs every frame lets auto exposure adapt to the
        # mostly dark frame (black floor) and blows the face out to white
        sc.set_editor_property("capture_every_frame", False)
        sc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        eye = (lc.get_socket_location("FACIAL_eye_l") + lc.get_socket_location("FACIAL_eye_r")) * 0.5
        look = unreal.Vector(eye.x, eye.y, eye.z - 4.0)
        pcap.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(cam_loc, look), False)
        for e in exprs:
            # a shot is an Expr_* name ("" = neutral) or {"name", "morph", "cpd": {index: value}} (task 7.4 damage)
            shot = e if isinstance(e, dict) else {"name": e or "neutral", "morph": e}
            lc.clear_morph_targets()
            owner = lc.get_owner()
            owner.set_actor_rotation(unreal.Rotator(rot.roll, rot.pitch, rot.yaw + float(shot.get("yaw", 0))), False)
            if shot.get("morph"):
                lc.set_morph_target(shot["morph"], 1.0, True)
            for i in range(8):
                lc.set_custom_primitive_data_float(i, float(shot.get("cpd", {}).get(i, shot.get("cpd", {}).get(str(i), 0.0))))
            await asyncio.sleep(0.3)
            sc.capture_scene()
            name = f"closeup_{shot['name']}.png"
            unreal.RenderingLibrary.export_render_target(pw, rt, OUT, name)
            files.append(os.path.join(OUT, name))
    finally:
        try:
            await call_tool("EditorToolset.EditorAppToolset.StopPIE")
        except Exception:
            pass
        eas.destroy_actor(cap)
        eas.destroy_actor(rin)
        if staged:
            staged.set_is_temporarily_hidden_in_editor(False)
            staged.set_actor_hidden_in_game(False)
    return files
