"""Import validator fixtures into UE (task 4.1 verification).

C900 = known-good (standard import profile, 4 LODs).  C901 = deliberately broken.
  UnrealEditor-Cmd Game/XOX.uproject -run=pythonscript -script=Tools/ue/setup_validation_fixtures.py
"""
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FX = os.path.join(ROOT, "Tools", "fixtures")
eal = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
sms = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
log = []


def fbx_task(fbx, dest, name, skeleton=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = fbx, dest, name
    t.automated = t.replace_existing = t.save = True
    o = unreal.FbxImportUI()
    o.import_mesh = o.import_as_skeletal = True
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    o.import_animations = o.import_materials = o.import_textures = o.create_physics_asset = False
    if skeleton:
        o.skeleton = eal.load_asset(skeleton)
    o.skeletal_mesh_import_data.set_editor_property("import_morph_targets", True)
    t.options = o
    tools.import_asset_tasks([t])
    return eal.load_asset(f"{dest}/{name}")


# ---------- C900 good ----------
good = fbx_task(os.path.join(FX, "SK_C900_Body_TestGood.fbx"), "/Game/Characters/C900", "SK_C900_Body_TestGood",
                "/Game/Characters/_Shared/SKEL_Fighter")
ok = sms.regenerate_lod(good, 4, True, False)
eal.save_asset(good.get_path_name(), only_if_is_dirty=False)
log.append(f"good lods={sms.get_lod_count(good)} regen={ok} morphs={len(good.get_all_morph_target_names())}")

# ---------- C901 bad ----------
bad = fbx_task(os.path.join(FX, "body_final_v3.fbx"), "/Game/Characters/C901", "body_final_v3")  # own skeleton
# 8K uncompressed texture in a material on slot 0
it = unreal.AssetImportTask()
it.filename = os.path.join(FX, "T_C901_Bad_8k.png")
it.destination_path, it.destination_name = "/Game/Characters/C901", "T_C901_Bad_8k"
it.automated = it.replace_existing = it.save = True
tools.import_asset_tasks([it])
tex = eal.load_asset("/Game/Characters/C901/T_C901_Bad_8k")
tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP)
tex.set_editor_property("max_texture_size", 0)
eal.save_asset(tex.get_path_name(), only_if_is_dirty=False)
mat_path = "/Game/Characters/C901/M_C901_Bad"
mat = eal.load_asset(mat_path) if eal.does_asset_exist(mat_path) else tools.create_asset(
    "M_C901_Bad", "/Game/Characters/C901", unreal.Material, unreal.MaterialFactoryNew())
mel = unreal.MaterialEditingLibrary
node = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -300, 0)
node.set_editor_property("texture", tex)
node.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
mel.connect_material_property(node, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
try:
    mel.recompile_material(mat)  # needs a renderer; not required for texture references
except Exception as e:
    log.append('material not compiled (commandlet, no RHI)')
eal.save_asset(mat_path, only_if_is_dirty=False)
first_slot = str(sms.list_material_slots(bad)[0].name)
sms.set_material_slot_properties(bad, first_slot, {"MaterialInterface": f"/Script/Engine.Material'{mat_path}.M_C901_Bad'"})
eal.save_asset(bad.get_path_name(), only_if_is_dirty=False)
# groom binding (to exercise the hair-cards rule), if the HairStrands plugin can create one
try:
    gb = tools.create_asset("GB_C901_Bad", "/Game/Characters/C901", unreal.GroomBindingAsset, unreal.GroomBindingFactory())
    log.append(f"groom binding created: {bool(gb)}")
    if gb:
        eal.save_asset(gb.get_path_name(), only_if_is_dirty=False)
except Exception as e:
    log.append(f"groom binding not created: {e}")
log.append(f"bad lods={sms.get_lod_count(bad)} slots={len(sms.list_material_slots(bad))} skel={bad.skeleton.get_path_name()}")
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
open(os.path.join(ROOT, "Tools", "ue", "out", "fixtures_setup.txt"), "w").write("\n".join(log))
unreal.log("[XOX] fixtures: " + " | ".join(log))
