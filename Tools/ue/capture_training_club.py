"""Run in TrainingClub. Encode exported PNGs with Tools/encode_captures.py."""
import os
import unreal as u

out = os.path.join(os.path.dirname(__file__), "out", "anim_previews", "arena")
os.makedirs(out, exist_ok=True)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
arena = [a for a in actors.get_all_level_actors() if a.get_actor_label()=="TrainingClub_Block"]
assert len(arena)==1, "Open TrainingClub"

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
                            ("auto_exposure_bias", 0.0), ("bloom_intensity", .22),
                            ("vignette_intensity", .18), ("tone_curve_amount", 0.0)):
            pp.set_editor_property("override_" + prop, True)
            pp.set_editor_property(prop, value)
        cc.set_editor_property("post_process_settings", pp)
        cc.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, out, f"{name}.png")
    finally:
        actors.destroy_actor(cam)


capture("XOX_Club",u.Vector(211,-567,209),u.Vector(-22,50,71),87)
capture("XOX_Drills",u.Vector(0,-274,130),u.Vector(0,55,89),93)
capture("XOX_Training",u.Vector(-285,-238,157),u.Vector(65,168,85),91)
capture("XOX_Gym",u.Vector(-523,-334,194),u.Vector(35,68,69),92)
capture("XOX_CornerPad",u.Vector(208,-260,154),u.Vector(-268,235,74),85)
capture("XOX_Ropes",u.Vector(-363,-231,161),u.Vector(-22,301,107),82)
