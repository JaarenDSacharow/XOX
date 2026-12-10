"""Import the Fighter Skeleton reference mesh -> SKEL_Fighter, add combat sockets, verify (tasks 3.1, 3.2).

UnrealEditor-Cmd.exe Game/XOX.uproject -run=pythonscript -script="Tools/ue/import_fighter_skeleton.py"
Report: Tools/ue/out/fighter_skeleton_ue.json
"""
import json
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "Tools", "ue", "out")
FBX = os.path.join(ROOT, "ArtSource", "Shared", "FighterSkeleton", "SK_FighterRef_F.fbx")
DEST = "/Game/Characters/_Shared"
eal = unreal.EditorAssetLibrary
report = {"warnings": []}

# ---------- 1. import (creates the skeleton once; later characters import against it) ----------
mesh_path = f"{DEST}/SK_FighterRef_F"
if not eal.does_asset_exist(mesh_path):
    t = unreal.AssetImportTask()
    t.filename = FBX
    t.destination_path = DEST
    t.destination_name = "SK_FighterRef_F"
    t.automated = True
    t.replace_existing = True
    t.save = True
    o = unreal.FbxImportUI()
    o.import_mesh = True
    o.import_as_skeletal = True
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    o.import_animations = False
    o.import_materials = False
    o.import_textures = False
    o.create_physics_asset = False
    o.skeletal_mesh_import_data.set_editor_property("import_morph_targets", True)
    o.skeletal_mesh_import_data.set_editor_property("convert_scene", True)
    o.skeletal_mesh_import_data.set_editor_property("use_t0_as_ref_pose", False)
    t.options = o
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    report["imported"] = list(t.imported_object_paths)

mesh = eal.load_asset(mesh_path)
skel = mesh.skeleton
# Rename the auto-created skeleton to the project name
skel_target = f"{DEST}/SKEL_Fighter"
if skel.get_path_name().split(".")[0] != skel_target:
    if eal.does_asset_exist(skel_target):
        report["warnings"].append("SKEL_Fighter already exists; mesh uses " + skel.get_path_name())
    else:
        tools = unreal.AssetToolsHelpers.get_asset_tools()
        tools.rename_assets([unreal.AssetRenameData(asset=skel, new_package_path=DEST, new_name="SKEL_Fighter")])
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
        eal.save_asset(mesh_path, only_if_is_dirty=False)
        mesh = eal.load_asset(mesh_path)
        skel = mesh.skeleton
report["skeleton"] = skel.get_path_name()

# ---------- 2. reference pose (world, cm) ----------
pose = unreal.AnimPoseExtensions.get_reference_pose(skel)
names = [str(n) for n in unreal.AnimPoseExtensions.get_bone_names(pose)]
W = {n: unreal.AnimPoseExtensions.get_bone_pose(pose, n, unreal.AnimPoseSpaces.WORLD) for n in names}
report["bone_count"] = len(names)
# Guard against the Blender "x100 root scale" pitfall: local bone scales must be 1 and lengths in cm.
L = {n: unreal.AnimPoseExtensions.get_bone_pose(pose, n, unreal.AnimPoseSpaces.LOCAL) for n in names}
bad_scale = [n for n, t in L.items() if max(abs(t.scale3d.x - 1), abs(t.scale3d.y - 1), abs(t.scale3d.z - 1)) > 1e-3]
calf_len = abs(L["calf_l"].translation.length())
report["unit_check"] = {"bones_with_scale": bad_scale, "calf_l_local_len_cm": round(calf_len, 2),
                        "pass": not bad_scale and 30 < calf_len < 70}
if not report["unit_check"]["pass"]:
    unreal.log_error("[XOX] unit check FAILED: " + str(report["unit_check"]))

def p(n):
    return W[n].translation

mann = json.load(open(os.path.join(OUT, "mannequin_skeleton.json")))
mann_names = [b["name"] for b in mann["bones"]]
report["missing_vs_mannequin"] = [n for n in mann_names if n not in names]
report["extra_vs_mannequin"] = [n for n in names if n not in mann_names]

fwd_sign = 1.0 if p("ball_l").y > p("foot_l").y else -1.0
FWD = unreal.Vector(0, fwd_sign, 0)
UP = unreal.Vector(0, 0, 1)
report["facing"] = "+Y" if fwd_sign > 0 else "-Y"

b = mesh.get_bounds()
report["bounds_height_cm"] = round(b.box_extent.z * 2, 2)
report["feet_z_min_cm"] = round(b.origin.z - b.box_extent.z, 2)

# ---------- 3. combat sockets (spec fighter-skeleton: Combat sockets) ----------
def add(v, s, d):
    return unreal.Vector(v.x + d.x * s, v.y + d.y * s, v.z + d.z * s)

eye_c = (p("FACIAL_eye_l") + p("FACIAL_eye_r")) * 0.5
SOCKETS = {
    # name: (bone, world target)
    "hit_fist_l": ("hand_l", p("middle_01_l")),
    "hit_fist_r": ("hand_r", p("middle_01_r")),
    "hit_foot_l": ("foot_l", p("ball_l")),
    "hit_foot_r": ("foot_r", p("ball_r")),
    "hit_knee_l": ("calf_l", add(p("calf_l"), 5, FWD)),
    "hit_knee_r": ("calf_r", add(p("calf_r"), 5, FWD)),
    "hit_elbow_l": ("lowerarm_l", add(p("lowerarm_l"), -4, FWD)),
    "hit_elbow_r": ("lowerarm_r", add(p("lowerarm_r"), -4, FWD)),
    "hit_head": ("head", add(p("head"), 9, UP)),
    "grab_collar": ("spine_05", add(add(p("spine_05"), 8, UP), 8, FWD)),
    "grab_waist": ("pelvis", add(p("pelvis"), 8, UP)),
    "grab_wrist_l": ("lowerarm_l", p("hand_l")),
    "grab_wrist_r": ("lowerarm_r", p("hand_r")),
    "grab_neck": ("neck_01", add(p("neck_01"), -5, FWD)),
    "fx_face": ("head", add(eye_c, 3, FWD)),
    "cam_focus_head": ("head", eye_c),
}

sms = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
existing = {str(i.socket_name) if hasattr(i, "socket_name") else str(i) for i in sms.list_sockets(mesh)}
added = []
for sname, (bone, target) in SOCKETS.items():
    if sname in existing:
        continue
    local = W[bone].inverse_transform_location(target)
    sms.add_socket(mesh, sname, bone, unreal.Transform(location=local), True)  # True = on the shared skeleton
    added.append(sname)
eal.save_asset(mesh.get_path_name(), only_if_is_dirty=False)
eal.save_asset(skel.get_path_name(), only_if_is_dirty=False)
report["sockets_added"] = added
found = {n: mesh.find_socket(n) for n in SOCKETS}
report["sockets_missing"] = [n for n, v in found.items() if v is None]
report["socket_world_cm"] = {}
for n, sk in found.items():
    if sk is None:
        continue
    bt = W[str(sk.bone_name)]
    w = bt.transform_location(sk.relative_location)
    report["socket_world_cm"][n] = [round(w.x, 1), round(w.y, 1), round(w.z, 1)]

# ---------- 4. compatible skeleton: Mannequin anims can play on fighters directly ----------
mann_skel = eal.load_asset("/Game/Characters/Mannequins/Meshes/SK_Mannequin")
try:
    skel.add_compatible_skeleton(mann_skel)
    mann_skel.add_compatible_skeleton(skel)
    eal.save_asset(skel.get_path_name())
    eal.save_asset(mann_skel.get_path_name())
    report["compatible_with_mannequin"] = True
except Exception as e:
    report["compatible_with_mannequin"] = f"failed: {e}"

with open(os.path.join(OUT, "fighter_skeleton_ue.json"), "w") as f:
    json.dump(report, f, indent=1)
unreal.log("[XOX] " + json.dumps({k: v for k, v in report.items()}, default=str))
