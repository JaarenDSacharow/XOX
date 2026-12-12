"""Stage C001 Rin in RigGym with her own VN close-up and gameplay cameras (tasks 6.5 / 8.4 visual checks).

  UnrealEditor-Cmd.exe Game/XOX.uproject -run=pythonscript -script=Tools/ue/place_c001.py
Idempotent: replaces actors tagged XOX_C001. Rin plays the fight idle at (0, 420, 0) facing the cameras (-Y side).
Cameras: CAM_C001_CloseUp (85 mm, head ~65% of frame height), CAM_C001_Gameplay (24 mm, full body, side-on).
Shoot with: XOX_SHOTS=CAM_C001_CloseUp,CAM_C001_Gameplay  (Tools/ue/editor_screenshots.py)
"""
import os

import unreal

eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
TAG = "XOX_C001"
world = unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Dev/RigGym")
for a in eas.get_all_level_actors():
    if TAG in [str(t) for t in a.tags]:
        eas.destroy_actor(a)
mesh = eal.load_asset("/Game/Characters/C001/SK_C001_Body_Fight")
idle = eal.load_asset("/Game/Characters/_Shared/Anims/Mocap/A_Mocap_FightingIdle")
LOC = unreal.Vector(0, 420, 0)
rin = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, LOC, unreal.Rotator(roll=0, pitch=0, yaw=180))
c = rin.skeletal_mesh_component
c.set_editor_property("skeletal_mesh_asset", mesh)
if os.environ.get("XOX_C001_BIND", "0") != "1":        # XOX_C001_BIND=1: no animation (bind / reference pose check)
    c.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    pd = unreal.SingleAnimationPlayData()
    pd.set_editor_property("anim_to_play", idle)
    pd.set_editor_property("saved_looping", True)
    pd.set_editor_property("saved_playing", True)
    c.set_editor_property("animation_data", pd)
rin.tags = [TAG]
rin.set_actor_label("C001_Rin")


def cine(label, loc, rot, focal, focus):
    cam = eas.spawn_actor_from_class(unreal.CineCameraActor, loc, rot)
    cc = cam.get_cine_camera_component()
    fb = cc.get_editor_property("filmback")
    fb.set_editor_property("sensor_width", 23.76)
    fb.set_editor_property("sensor_height", 13.365)
    cc.set_editor_property("filmback", fb)
    cc.set_editor_property("current_focal_length", focal)
    fs = cc.get_editor_property("focus_settings")
    fs.set_editor_property("manual_focus_distance", focus)
    cc.set_editor_property("focus_settings", fs)
    cam.tags = [TAG]
    cam.set_actor_label(label)
    return cam


# yaw 180 puts Rin's front (+Y in the asset) toward -Y: cameras on the -Y side look along +Y
head_z = 152.0                                   # head height in the fight idle (she stands tall in it)
dist = 85.0 * (24.0 / 0.65) / 13.365                        # head ~24 cm tall at 65% of the frame height
cine("CAM_C001_CloseUp", unreal.Vector(LOC.x, LOC.y - dist, head_z), unreal.Rotator(roll=0, pitch=0, yaw=90), 85.0, dist)
cine("CAM_C001_Gameplay", unreal.Vector(LOC.x + 260, LOC.y - 260, 120), unreal.Rotator(roll=0, pitch=-8, yaw=135), 24.0, 370)
unreal.EditorLoadingAndSavingUtils.save_map(world, "/Game/Maps/Dev/RigGym")
unreal.log("[XOX] C001 staged in RigGym")
