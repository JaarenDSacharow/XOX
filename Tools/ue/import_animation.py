"""Import an animation FBX onto SKEL_Fighter and verify key poses in-engine (task 3.4 / 5.2).

Env: XOX_ANIM_FBX, XOX_ANIM_DEST (e.g. /Game/Characters/_Shared/Anims/Test), XOX_ANIM_NAME,
     XOX_ANIM_CHECKS (optional JSON: [{"t": sec, "expr": "<python using P(bone) -> Vector cm>"}])
Report: Tools/ue/out/anim_<name>.json
"""
import json
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
eal = unreal.EditorAssetLibrary
FBX, DEST, NAME = os.environ["XOX_ANIM_FBX"], os.environ["XOX_ANIM_DEST"], os.environ["XOX_ANIM_NAME"]
CHECKS = json.loads(os.environ.get("XOX_ANIM_CHECKS", "[]"))
REF_MESH = "/Game/Characters/_Shared/SK_FighterRef_F"

t = unreal.AssetImportTask()
t.filename, t.destination_path, t.destination_name = FBX, DEST, NAME
t.automated = t.replace_existing = t.save = True
o = unreal.FbxImportUI()
o.import_mesh = False
o.import_animations = True
o.import_materials = o.import_textures = False
o.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
o.skeleton = eal.load_asset("/Game/Characters/_Shared/SKEL_Fighter")
o.anim_sequence_import_data.set_editor_property("import_bone_tracks", True)
o.anim_sequence_import_data.set_editor_property("animation_length", unreal.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
t.options = o
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
imported = [str(p) for p in t.imported_object_paths]
anim = next((eal.load_asset(p.split(".")[0]) for p in imported if isinstance(eal.load_asset(p.split(".")[0]), unreal.AnimSequence)), None)
rep = {"fbx": FBX, "imported": imported}
if anim is None:
    rep["error"] = "no AnimSequence imported"
else:
    eal.save_asset(anim.get_path_name(), only_if_is_dirty=False)
    rep["asset"] = anim.get_path_name()
    rep["skeleton"] = anim.get_editor_property("skeleton").get_path_name()
    rep["length_s"] = round(unreal.AnimationLibrary.get_sequence_length(anim), 3)
    rep["frames"] = unreal.AnimationLibrary.get_num_frames(anim)
    opts = unreal.AnimPoseEvaluationOptions()
    opts.should_retarget = False
    opts.optional_skeletal_mesh = eal.load_asset(REF_MESH)
    results = []
    for c in CHECKS:
        pose = unreal.AnimPoseExtensions.get_anim_pose_at_time(anim, c["t"], opts)

        def P(b, pose=pose):
            return unreal.AnimPoseExtensions.get_bone_pose(pose, b, unreal.AnimPoseSpaces.WORLD).translation

        try:
            ok = bool(eval(c["expr"], {"P": P}))
        except Exception as e:
            ok = f"error: {e}"
        results.append({"name": c.get("name"), "t": c["t"], "pass": ok})
    rep["checks"] = results
    rep["all_pass"] = all(r["pass"] is True for r in results)
os.makedirs(os.path.join(ROOT, "Tools", "ue", "out"), exist_ok=True)
json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", f"anim_{NAME}.json"), "w"), indent=1)
unreal.log(f"[XOX] anim {NAME}: {rep.get('all_pass')}")
