"""Build /Game/Maps/Dev/RigGym (tasks 5.1, 5.2). Idempotent: re-running replaces actors tagged XOX_RigGym.

Contents: 30 ft octagon, 3-point "turntable" lighting + sky, the reference fighter at centre playing the ROM,
a playback row of every test clip (labelled), a VN close-up CineCamera and a gameplay camera.
Report: Tools/ue/out/riggym_report.json (incl. close-up head framing fraction).
"""
import json
import math
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
TAG = "XOX_RigGym"
MAP = "/Game/Maps/Dev/RigGym"
REF_MESH = "/Game/Characters/_Shared/SK_FighterRef_F"
ANIMS = "/Game/Characters/_Shared/Anims/Test"
rep = {"actors": []}

# ---------- arena meshes ----------
def import_static(fbx, name):
    path = f"/Game/Arena/Dev/{name}"
    if not eal.does_asset_exist(path):
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = fbx, "/Game/Arena/Dev", name
        t.automated = t.replace_existing = t.save = True
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_as_skeletal = True, False
        o.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
        o.import_materials = o.import_textures = o.import_animations = False
        o.static_mesh_import_data.set_editor_property("combine_meshes", True)
        t.options = o
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    return eal.load_asset(path)


floor = import_static(os.path.join(ROOT, "ArtSource/Arena/Dev/SM_Octagon_Floor.fbx"), "SM_Octagon_Floor")
fence = import_static(os.path.join(ROOT, "ArtSource/Arena/Dev/SM_Octagon_Fence.fbx"), "SM_Octagon_Fence")

# ---------- level ----------
unreal.EditorLoadingAndSavingUtils.load_map(MAP)  # load_level does not set an editor world in a commandlet
for a in eas.get_all_level_actors():
    if TAG in [str(t) for t in a.tags]:
        eas.destroy_actor(a)


def tag(a, label):
    a.tags = [TAG]
    a.set_actor_label(label)
    rep["actors"].append(label)
    return a


def V(x, y, z):
    return unreal.Vector(x, y, z)


def R(pitch=0.0, yaw=0.0, roll=0.0):
    return unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw)


def static(mesh_asset, label):  # spawn_actor_from_object needs editor actor factories (absent in commandlets)
    a = eas.spawn_actor_from_class(unreal.StaticMeshActor, V(0, 0, 0), R())
    a.static_mesh_component.set_static_mesh(mesh_asset)
    # RigGym is lit dynamically (no lighting build needed); the shipping arena will use baked lightmaps (design D9)
    a.static_mesh_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    return tag(a, label)


static(floor, "Octagon_Floor")
static(fence, "Octagon_Fence")

# ---------- lighting: key / fill / rim + sky ----------
key = tag(eas.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 500), R(pitch=-50, yaw=-125)), "Light_Key")
key.light_component.set_editor_property("intensity", 6.0)
key.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
for label, loc, inten, color in (("Light_Fill", V(-350, 300, 220), 2500.0, unreal.LinearColor(0.85, 0.9, 1.0, 1)),
                                 ("Light_Rim", V(250, -400, 260), 4000.0, unreal.LinearColor(1.0, 0.95, 0.9, 1))):
    pl = tag(eas.spawn_actor_from_class(unreal.PointLight, loc, R()), label)
    pl.point_light_component.set_editor_property("intensity", inten)
    pl.point_light_component.set_editor_property("light_color", color.to_rgbe() if hasattr(color, "to_rgbe") else unreal.Color(r=int(color.r * 255), g=int(color.g * 255), b=int(color.b * 255)))
    pl.point_light_component.set_editor_property("attenuation_radius", 2000.0)
tag(eas.spawn_actor_from_class(unreal.SkyAtmosphere, V(0, 0, 0), R()), "SkyAtmosphere")
sky = tag(eas.spawn_actor_from_class(unreal.SkyLight, V(0, 0, 300), R()), "SkyLight")
sky.light_component.set_editor_property("real_time_capture", True)
sky.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)

# ---------- post process: cel colours render as painted (design D10) ----------
# The filmic tone curve crushes darks and over-saturates them (measured: chestnut hair -> S 0.94, V 0.15).
ppv = tag(eas.spawn_actor_from_class(unreal.PostProcessVolume, V(0, 0, 0), R()), "PPV_CelColour")
ppv.set_editor_property("unbound", True)
pps = ppv.get_editor_property("settings")
for prop, val in (("tone_curve_amount", 0.0), ("expand_gamut", 0.0)):
    pps.set_editor_property(f"override_{prop}", True)
    pps.set_editor_property(prop, val)
ppv.set_editor_property("settings", pps)

# ---------- fighters ----------
mesh = eal.load_asset(REF_MESH)


def fighter(label, loc, anim_path, yaw=0.0):
    a = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, loc, R(yaw=yaw))
    c = a.skeletal_mesh_component
    c.set_editor_property("skeletal_mesh_asset", mesh)
    if anim_path and eal.does_asset_exist(anim_path):
        c.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
        pd = unreal.SingleAnimationPlayData()
        pd.set_editor_property("anim_to_play", eal.load_asset(anim_path))
        pd.set_editor_property("saved_looping", True)
        pd.set_editor_property("saved_playing", True)
        c.set_editor_property("animation_data", pd)
    t = eas.spawn_actor_from_class(unreal.TextRenderActor, unreal.Vector(loc.x, loc.y + 60, 205), R(yaw=90 + yaw))
    t.text_render.set_editor_property("text", label.replace("Fighter_", ""))
    t.text_render.set_editor_property("world_size", 14.0)
    t.text_render.set_editor_property("horizontal_alignment", unreal.HorizTextAligment.EHTA_CENTER)
    tag(t, f"Label_{label}")
    return tag(a, label)


fighter("Fighter_Main_ROM", V(0, 0, 0), f"{ANIMS}/A_Fighter_ROM")
MOCAP = "/Game/Characters/_Shared/Anims/Mocap"
row = [f"{MOCAP}/A_Mocap_FightingIdle", f"{MOCAP}/A_Mocap_LeadJab", f"{MOCAP}/A_Mocap_CrossPunch",
       f"{MOCAP}/A_Mocap_RoundhouseKick", f"{MOCAP}/A_Mocap_RoundhouseKickB", f"{MOCAP}/A_Mocap_LongLeftSideStep",
       f"{MOCAP}/A_Mocap_LongRightSideStep", f"{ANIMS}/A_Test_ClinchEntry", f"{ANIMS}/MF_Unarmed_Jog_Fwd_SK_FighterRef_F"]
rep["playback_row"] = {}
for i, clip in enumerate(row):
    x = -760 + i * 190
    ok = eal.does_asset_exist(clip)
    rep["playback_row"][clip.rsplit("/", 1)[1]] = ok
    short = clip.rsplit("/", 1)[1].replace("A_Mocap_", "").replace("A_Test_", "").replace("_SK_FighterRef_F", "")
    fighter(f"Fighter_{short}", V(x, 900, 0), clip)

# ---------- cameras ----------
pose = unreal.AnimPoseExtensions.get_reference_pose(mesh.skeleton)


def P(b):
    return unreal.AnimPoseExtensions.get_bone_pose(pose, b, unreal.AnimPoseSpaces.WORLD).translation


crown = mesh.get_imported_bounds().origin.z + mesh.get_imported_bounds().box_extent.z
chin = P("FACIAL_jaw").z - 6.0                       # chin ~6 cm below the jaw pivot on an adult head
head_extent = crown - chin
head_c = unreal.Vector(0.0, P("head").y, (crown + chin) / 2)
SENSOR_W, SENSOR_H, FOCAL, TARGET_FRAC = 23.76, 13.365, 85.0, 0.65
dist = FOCAL * (head_extent / TARGET_FRAC) / SENSOR_H     # cm: projected head height / sensor height = TARGET_FRAC
cu = eas.spawn_actor_from_class(unreal.CineCameraActor, unreal.Vector(head_c.x, head_c.y + dist, head_c.z), R(yaw=-90))
cc = cu.get_cine_camera_component()
fb = cc.get_editor_property("filmback")
fb.set_editor_property("sensor_width", SENSOR_W)
fb.set_editor_property("sensor_height", SENSOR_H)
cc.set_editor_property("filmback", fb)
cc.set_editor_property("current_focal_length", FOCAL)
fs = cc.get_editor_property("focus_settings")
fs.set_editor_property("manual_focus_distance", dist)
cc.set_editor_property("focus_settings", fs)
tag(cu, "CAM_VN_CloseUp")
frac = (head_extent * FOCAL / dist) / SENSOR_H
rep["closeup"] = {"head_extent_cm": round(head_extent, 1), "distance_cm": round(dist, 1), "focal_mm": FOCAL,
                  "sensor_mm": [SENSOR_W, SENSOR_H], "head_fraction_of_frame_height": round(frac, 3),
                  "pass_ge_0.60": frac >= 0.60, "note": "1080p frame = 16:9 sensor; fraction is resolution-independent"}
gp = eas.spawn_actor_from_class(unreal.CineCameraActor, V(400, 0, 150), R(pitch=-8, yaw=180))  # inside the cage (panels are opaque in the dev mesh)
gp.get_cine_camera_component().set_editor_property("current_focal_length", 24.0)
tag(gp, "CAM_Gameplay")
ov = eas.spawn_actor_from_class(unreal.CineCameraActor, V(0, -1500, 1300), R(pitch=-38, yaw=90))
ov.get_cine_camera_component().set_editor_property("current_focal_length", 16.0)
tag(ov, "CAM_Overview")

unreal.EditorLoadingAndSavingUtils.save_map(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(), MAP)
rep["level"] = MAP
json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", "riggym_report.json"), "w"), indent=1)
unreal.log("[XOX] riggym built: " + json.dumps(rep["closeup"]))
