"""Build the GPU profiling maps (task 5.4): /Game/Maps/Dev/GpuProfile_F0, _F1, _F2.

Same arena as RigGym (octagon floor + fence, key/fill/rim + sky, PPV_CelColour) with 0, 1 or 2 fighters
(SK_FighterRef_F with the cel material + outline overlay, looping A_Mocap_FightingIdle, facing each other 120 cm
apart) and a fixed gameplay camera (CameraActor, auto-activated for player 0). Identical except for the fighter
count, so per-character GPU cost = GPU time difference between the maps (Tools/run_gpu_profile.py).
"""
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
MESH = eal.load_asset("/Game/Characters/_Shared/SK_FighterRef_F")
IDLE = eal.load_asset("/Game/Characters/_Shared/Anims/Mocap/A_Mocap_FightingIdle")
FLOOR = eal.load_asset("/Game/Arena/Dev/SM_Octagon_Floor")
FENCE = eal.load_asset("/Game/Arena/Dev/SM_Octagon_Fence")
V = unreal.Vector


def R(pitch=0.0, yaw=0.0):
    return unreal.Rotator(roll=0.0, pitch=pitch, yaw=yaw)


def movable(comp):
    comp.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)


def build(n):
    path = f"/Game/Maps/Dev/GpuProfile_F{n}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    les.new_level(path)
    for m, label in ((FLOOR, "Octagon_Floor"), (FENCE, "Octagon_Fence")):
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, V(0, 0, 0), R())
        a.static_mesh_component.set_static_mesh(m)
        movable(a.static_mesh_component)
        a.set_actor_label(label)
    key = eas.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 500), R(pitch=-50, yaw=-125))
    key.light_component.set_editor_property("intensity", 6.0)
    movable(key.light_component)
    for loc, inten in ((V(-350, 300, 220), 2500.0), (V(250, -400, 260), 4000.0)):
        pl = eas.spawn_actor_from_class(unreal.PointLight, loc, R())
        pl.point_light_component.set_editor_property("intensity", inten)
        pl.point_light_component.set_editor_property("attenuation_radius", 2000.0)
    eas.spawn_actor_from_class(unreal.SkyAtmosphere, V(0, 0, 0), R())
    sky = eas.spawn_actor_from_class(unreal.SkyLight, V(0, 0, 300), R())
    sky.light_component.set_editor_property("real_time_capture", True)
    movable(sky.light_component)
    ppv = eas.spawn_actor_from_class(unreal.PostProcessVolume, V(0, 0, 0), R())
    ppv.set_editor_property("unbound", True)
    pps = ppv.get_editor_property("settings")
    for prop, val in (("tone_curve_amount", 0.0), ("expand_gamut", 0.0)):
        pps.set_editor_property(f"override_{prop}", True)
        pps.set_editor_property(prop, val)
    ppv.set_editor_property("settings", pps)
    for i in range(n):
        a = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, V(0, -60 if i == 0 else 60, 0), R(yaw=0 if i == 0 else 180))
        c = a.skeletal_mesh_component
        c.set_editor_property("skeletal_mesh_asset", MESH)
        c.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
        pd = unreal.SingleAnimationPlayData()
        pd.set_editor_property("anim_to_play", IDLE)
        pd.set_editor_property("saved_looping", True)
        pd.set_editor_property("saved_playing", True)
        pd.set_editor_property("saved_position", 0.7 * i)       # de-synchronise the two idles
        c.set_editor_property("animation_data", pd)
        a.set_actor_label(f"Fighter_{i}")
    # broadcast-style gameplay framing from the side, inside the cage (the dev fence panels are opaque)
    cam = eas.spawn_actor_from_class(unreal.CameraActor, V(420, 0, 150), R(pitch=-8, yaw=180))
    cam.camera_component.set_editor_property("field_of_view", 60.0)
    cam.set_editor_property("auto_activate_for_player", unreal.AutoReceiveInput.PLAYER0)
    cam.set_actor_label("CAM_Profile")
    les.save_current_level()
    unreal.log(f"[XOX] built {path}")


for n in (0, 1, 2):
    build(n)
