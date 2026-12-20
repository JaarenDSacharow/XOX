"""Run in RigGym or ForumPreview, then run Tools/encode_captures.py on the PNGs."""
import os
import unreal as u

out = os.path.join(os.path.dirname(__file__), "out", "anim_previews", "arena")
os.makedirs(out, exist_ok=True)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
arena = [a for a in actors.get_all_level_actors()
         if a.get_actor_label() in ("Octagon_Floor", "Octagon_Fence")]
forum = world.get_name() == "ForumPreview"
if forum:
    arena.extend(a for a in actors.get_all_level_actors() if a.get_actor_label() == "XOX_Forum")
assert len(arena) == (3 if forum else 2), "Open RigGym or ForumPreview first"


def capture(name, eye, target, fov):
    rt = u.RenderingLibrary.create_render_target2d(
        world, 2560, 1440, u.TextureRenderTargetFormat.RTF_RGBA8)
    cam = actors.spawn_actor_from_class(
        u.SceneCapture2D, eye, u.MathLibrary.find_look_at_rotation(eye, target), transient=True)
    try:
        cc = cam.capture_component2d
        cc.set_editor_property("capture_every_frame", False)
        cc.set_editor_property("texture_target", rt)
        cc.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        cc.set_editor_property("fov_angle", fov)
        cc.set_editor_property("primitive_render_mode",
                               u.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST)
        for actor in arena:
            cc.show_only_actor_components(actor)
        pp = cc.get_editor_property("post_process_settings")
        for prop, value in (("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
                            ("auto_exposure_apply_physical_camera_exposure", False),
                            ("auto_exposure_bias", 0.0), ("bloom_intensity", 0.0),
                            ("vignette_intensity", 0.0), ("tone_curve_amount", 0.0)):
            pp.set_editor_property("override_" + prop, True)
            pp.set_editor_property(prop, value)
        cc.set_editor_property("post_process_settings", pp)
        cc.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, out, f"{name}.png")
    finally:
        actors.destroy_actor(cam)


if forum:
    capture("XOX_Forum", u.Vector(0, -1810, 990), u.Vector(0, 0, 230), 82)
    capture("XOX_Balcony", u.Vector(795, -1570, 750), u.Vector(0, 0, 240), 85)
    capture("XOX_Floor", u.Vector(135, -935, 165), u.Vector(0, 0, 180), 88)
else:
    capture("XOX_Overview", u.Vector(0, -1460, 1210), u.Vector(0, 0, -39), 51)
    capture("XOX_Ringside", u.Vector(95, -419, 305), u.Vector(0, 55, 35), 81)
    capture("XOX_Corner", u.Vector(625, -1450, 968), u.Vector(0, 0, -22), 51)
