"""Render RigGym views to PNG via SceneCapture2D (task 5.1 visual check). Needs -AllowCommandletRendering.

  UnrealEditor-Cmd Game/XOX.uproject -run=pythonscript -script=Tools/ue/capture_riggym.py -AllowCommandletRendering
Writes Tools/ue/out/captures/riggym_{closeup,gameplay,overview}.png and closeup_measure.json
"""
import json
import math
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUTD = os.path.join(ROOT, "Tools", "ue", "out", "captures")
os.makedirs(OUTD, exist_ok=True)
world = unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Dev/RigGym")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
actors = {a.get_actor_label(): a for a in eas.get_all_level_actors()}


def capture(name, loc, rot, hfov_deg, w=1920, h=1080):
    rt = unreal.RenderingLibrary.create_render_target2d(world, w, h, unreal.TextureRenderTargetFormat.RTF_RGBA8)  # exports LINEAR values: run Tools/encode_captures.py afterwards
    cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, loc, rot)
    cc = cap.capture_component2d
    cc.set_editor_property("texture_target", rt)
    cc.set_editor_property("fov_angle", hfov_deg)
    cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cc.capture_scene()
    unreal.RenderingLibrary.export_render_target(world, rt, OUTD, f"riggym_{name}.png")
    eas.destroy_actor(cap)


def cine_hfov(cam):
    c = cam.get_cine_camera_component()
    return math.degrees(2 * math.atan(c.get_editor_property("filmback").sensor_width / (2 * c.get_editor_property("current_focal_length"))))


cu, gp = actors["CAM_VN_CloseUp"], actors["CAM_Gameplay"]
capture("closeup", cu.get_actor_location(), cu.get_actor_rotation(), cine_hfov(cu))
capture("gameplay", gp.get_actor_location(), gp.get_actor_rotation(), cine_hfov(gp))
capture("overview", unreal.Vector(900, 1300, 650), unreal.Rotator(roll=0, pitch=-28, yaw=-125), 70)
unreal.log("[XOX] captures written to " + OUTD)
