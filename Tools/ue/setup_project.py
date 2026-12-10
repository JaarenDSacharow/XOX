"""One-time project setup (task 1.1) + mannequin introspection/export (task 3.1 prep).

Run headless:
  UnrealEditor-Cmd.exe Game/XOX.uproject -run=pythonscript -script="Tools/ue/setup_project.py" -unattended -nosplash
Outputs go to Tools/ue/out/.
"""
import json
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "Tools", "ue", "out")
os.makedirs(OUT, exist_ok=True)

eal = unreal.EditorAssetLibrary

# 1. Folder layout (design D7)
for d in ["/Game/Characters/_Shared", "/Game/Characters/_Shared/Anims/Test",
          "/Game/Characters/_Shared/Materials", "/Game/Maps/Dev"]:
    if not eal.does_directory_exist(d):
        eal.make_directory(d)
    unreal.log(f"[XOX] dir ok: {d}")

# 2. Empty RigGym map (filled in by task 5.1)
if not eal.does_asset_exist("/Game/Maps/Dev/RigGym"):
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.new_level("/Game/Maps/Dev/RigGym")
    les.save_current_level()
unreal.log(f"[XOX] RigGym exists: {eal.does_asset_exist('/Game/Maps/Dev/RigGym')}")

# 3. Dump mannequin bone names + world-space ref pose (hierarchy is read from the FBX in Blender)
mesh = eal.load_asset("/Game/Characters/Mannequins/Meshes/SKM_Quinn_Simple")
skel = mesh.skeleton
ref = []
try:
    pose = unreal.AnimPoseExtensions.get_reference_pose(skel)
    for b in unreal.AnimPoseExtensions.get_bone_names(pose):
        t = unreal.AnimPoseExtensions.get_bone_pose(pose, b, unreal.AnimPoseSpaces.WORLD)
        ref.append({"name": str(b), "world": [round(t.translation.x, 3), round(t.translation.y, 3), round(t.translation.z, 3)]})
except Exception as e:
    unreal.log_warning(f"[XOX] pose dump failed: {e}")
with open(os.path.join(OUT, "mannequin_skeleton.json"), "w") as f:
    json.dump({"skeleton": skel.get_path_name(), "bones": ref}, f, indent=1)
unreal.log(f"[XOX] dumped {len(ref)} bones")

# 4. Export Quinn (female mannequin, closest to C001 proportions) to FBX for Blender
for asset_path, fname in [("/Game/Characters/Mannequins/Meshes/SKM_Quinn_Simple", "SKM_Quinn_Simple.fbx"),
                          ("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple", "SKM_Manny_Simple.fbx")]:
    task = unreal.AssetExportTask()
    task.object = eal.load_asset(asset_path)
    task.filename = os.path.join(OUT, fname)
    task.automated = True
    task.replace_identical = True
    task.prompt = False
    opts = unreal.FbxExportOption()
    opts.ascii = False
    opts.export_morph_targets = True
    opts.level_of_detail = False
    task.options = opts
    ok = unreal.Exporter.run_asset_export_task(task)
    unreal.log(f"[XOX] export {fname}: {ok}")

unreal.log("[XOX] setup_project done")
