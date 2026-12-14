"""Standard character import profile (spec engine-integration: Standard import profile; task 4.3).

Imports a character FBX against the shared SKEL_Fighter, never creating a skeleton.

  set XOX_IMPORT_FBX=<path.fbx>  XOX_IMPORT_ID=<C001>  XOX_IMPORT_NAME=<SK_C001_Body_Fight>
  UnrealEditor-Cmd.exe Game/XOX.uproject -run=pythonscript -script="Tools/ue/import_character.py"

Report: Tools/ue/out/import_<name>.json  (skeletons_before/after, warnings, pass)
"""
import json
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "Tools", "ue", "out")
SKELETON = "/Game/Characters/_Shared/SKEL_Fighter"

FBX = os.environ["XOX_IMPORT_FBX"]
CID = os.environ["XOX_IMPORT_ID"]
NAME = os.environ["XOX_IMPORT_NAME"]
DEST = f"/Game/Characters/{CID}"
eal = unreal.EditorAssetLibrary
ar = unreal.AssetRegistryHelpers.get_asset_registry()


def skeletons():
    flt = unreal.ARFilter(class_paths=[unreal.TopLevelAssetPath("/Script/Engine", "Skeleton")], recursive_paths=True,
                          package_paths=["/Game"])
    return sorted(str(a.package_name) for a in ar.get_assets(flt))


def build_options():
    """The standard profile. Change it here only (and in docs/pipeline/toolchain.md)."""
    o = unreal.FbxImportUI()
    o.import_mesh = True
    o.import_as_skeletal = True
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    o.skeleton = eal.load_asset(SKELETON)          # shared skeleton: never auto-generate one
    o.import_animations = False
    o.import_materials = False                     # materials are authored in UE (cel master, design D10)
    o.import_textures = False
    o.create_physics_asset = False                 # physics assets are built per character (task 8.2)
    d = o.skeletal_mesh_import_data
    d.set_editor_property("import_morph_targets", True)
    d.set_editor_property("convert_scene", True)
    d.set_editor_property("use_t0_as_ref_pose", False)
    d.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    d.set_editor_property("import_uniform_scale", 1.0)
    return o


# Interchange (UE 5.x default for FBX) flags Blender's bind poses as invalid and rebinds the skin, which distorts
# fighters whose bones were moved to their own proportions (C001: humped shoulders, neck). The legacy FBX importer
# reads the skin clusters' bind matrices directly.
if os.environ.get("XOX_LEGACY_FBX", "1") == "1":
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX false")
before = skeletons()
# a re-import over an existing mesh reuses the import settings stored on the asset, not the task's options: switch on
# morph targets there too (C001's original import stored import_morph_targets=False and silently dropped the correctives)
_existing = eal.load_asset(f"{DEST}/{NAME}") if eal.does_asset_exist(f"{DEST}/{NAME}") else None
if _existing:
    _d = _existing.get_editor_property("asset_import_data")
    if _d and not _d.get_editor_property("import_morph_targets"):
        _d.set_editor_property("import_morph_targets", True)
t = unreal.AssetImportTask()
t.filename = FBX
t.destination_path = DEST
t.destination_name = NAME
t.automated = True
t.replace_existing = True
t.save = True
t.options = build_options()
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
after = skeletons()
# a mesh with bones the shared skeleton lacks (C001's hood physics bones) merges them into SKEL_Fighter in memory
# only: save the skeleton too, or the AnimBPs never see those bones (lock SKEL_Fighter.uasset before such an import)
_skel = eal.load_asset(SKELETON)
_skel_bones = len(unreal.AnimPoseExtensions.get_bone_names(unreal.AnimPoseExtensions.get_reference_pose(_skel)))
_skel_saved = bool(eal.save_loaded_asset(_skel, only_if_is_dirty=True))

mesh = eal.load_asset(f"{DEST}/{NAME}")
rep = {
    "fbx": FBX, "asset": f"{DEST}/{NAME}", "imported": list(t.imported_object_paths),
    "skeletons_before": before, "skeletons_after": after,
    "new_skeletons": [s for s in after if s not in before],
    "skeleton_bones": _skel_bones, "skeleton_saved": _skel_saved,
    "mesh_skeleton": mesh.skeleton.get_path_name() if mesh and mesh.skeleton else None,
}
rep["morph_targets"] = [m_.get_name() for m_ in mesh.get_editor_property("morph_targets")] if mesh else []
rep["pass"] = bool(mesh) and not rep["new_skeletons"] and (rep["mesh_skeleton"] or "").startswith(SKELETON)
with open(os.path.join(OUT, f"import_{NAME}.json"), "w") as f:
    json.dump(rep, f, indent=1)
unreal.log(f"[XOX] import {NAME}: pass={rep['pass']}")
