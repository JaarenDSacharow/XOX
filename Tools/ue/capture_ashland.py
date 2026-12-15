"""Run in AshlandNight. Encode exported PNGs with Tools/encode_captures.py."""
import os
import unreal as u

out = os.path.join(os.path.dirname(__file__), "out", "anim_previews", "arena")
os.makedirs(out, exist_ok=True)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
arena = [a for a in actors.get_all_level_actors() if a.get_actor_label()=="Ashland_Block"]
assert len(arena)==1, "Open AshlandNight"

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
                            ("auto_exposure_bias", 0.0), ("bloom_intensity", .72),
                            ("vignette_intensity", .34), ("tone_curve_amount", 0.0)):
            pp.set_editor_property("override_" + prop, True)
            pp.set_editor_property(prop, value)
        cc.set_editor_property("post_process_settings", pp)
        cc.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, out, f"{name}.png")
    finally:
        actors.destroy_actor(cam)


capture("XOX_Ashland", u.Vector(980,-525,282),u.Vector(-48,0,122),76)
capture("XOX_Street", u.Vector(0,-598,136),u.Vector(0,0,95),74)
capture("XOX_Block", u.Vector(-430,-625,360),u.Vector(155,170,213),98)
capture("XOX_Motel",u.Vector(-810,-592,367),u.Vector(240,106,165),80)
