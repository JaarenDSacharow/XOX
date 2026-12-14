"""6.6 S4: C001's street outfit in UE: the outfit mesh, the street body variant, their materials, outline and LODs.

Run inside the open editor (MCP execute_python / runpy) after create_cel_materials.py (it has the lining option).
1. Imports (Tools/ue/import_character.py, the standard profile, SKEL_Fighter):
   03_Export/SK_C001_Outfit_Street.fbx -> /Game/Characters/C001/SK_C001_Outfit_Street
   03_Export/SK_C001_Body_Street.fbx   -> /Game/Characters/C001/SK_C001_Body_Street
2. T_C001_Street_Outfit_BC (sRGB) -> /Game/Characters/C001/Textures (from <work>/textures; XOX_TEX_DIR).
3. MI_C001_Street_Outfit (M_XOX_Cel): two-sided, BaseColor/ShadeColor = the bake, the body's shade tint, no ILM,
   UseLining = 1 (back faces = the hoodie lining, sRGB #A15666).
4. Outfit mesh: that MI, the outline overlay, LOD0-3. Street body: the fight body's MIs by slot name, the outline,
   LOD0-3, the fight body's physics asset (same skeleton and bones).
Report: Tools/ue/out/setup_c001_street.json
"""
import json
import os
import runpy
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
C = "/Game/Characters/C001"
EXPORT = os.path.join(ROOT, "ArtSource", "Characters", "C001_Rin", "03_Export")
TEX_DIR = os.environ.get("XOX_TEX_DIR", os.path.join(ROOT, "ArtSource", "Characters", "C001_Rin", "02_GameMesh", "work",
                                                      "textures"))
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
sms = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()
rep = {}

# ---------- 1. imports ----------
for name in ("SK_C001_Outfit_Street", "SK_C001_Body_Street"):
    os.environ.update({"XOX_IMPORT_FBX": os.path.join(EXPORT, f"{name}.fbx"), "XOX_IMPORT_ID": "C001",
                       "XOX_IMPORT_NAME": name})
    runpy.run_path(os.path.join(ROOT, "Tools", "ue", "import_character.py"))
    rep[f"import_{name}"] = json.load(open(os.path.join(ROOT, "Tools", "ue", "out", f"import_{name}.json")))

# ---------- 2. texture ----------
t = unreal.AssetImportTask()
t.filename = os.path.join(TEX_DIR, "T_C001_Street_Outfit_BC.png")
t.destination_path = f"{C}/Textures"
t.automated = t.replace_existing = t.save = True
tools.import_asset_tasks([t])
bc = eal.load_asset(f"{C}/Textures/T_C001_Street_Outfit_BC")
bc.set_editor_property("srgb", True)
eal.save_asset(bc.get_path_name())
rep["texture"] = [bc.blueprint_get_size_x(), bc.blueprint_get_size_y()]

# ---------- 3. material ----------
path = f"{C}/Materials/MI_C001_Street_Outfit"
mi = eal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(
    "MI_C001_Street_Outfit", f"{C}/Materials", unreal.MaterialInstanceConstant,
    unreal.MaterialInstanceConstantFactoryNew())
mel.set_material_instance_parent(mi, eal.load_asset("/Game/Characters/_Shared/Materials/M_XOX_Cel"))
mel.set_material_instance_texture_parameter_value(mi, "BaseColorTex", bc)
mel.set_material_instance_texture_parameter_value(mi, "ShadeColorTex", bc)
mel.set_material_instance_vector_parameter_value(mi, "BaseTint", unreal.LinearColor(1, 1, 1, 1))
mel.set_material_instance_vector_parameter_value(mi, "ShadeTint", unreal.LinearColor(0.70, 0.58, 0.62, 1))
mel.set_material_instance_scalar_parameter_value(mi, "RimWidth", 0.12)
mel.set_material_instance_scalar_parameter_value(mi, "UseLining", 1.0)
mel.set_material_instance_vector_parameter_value(mi, "LiningColor", unreal.LinearColor(0.356, 0.093, 0.133, 1))
ov = mi.get_editor_property("base_property_overrides")
ov.set_editor_property("override_two_sided", True)
ov.set_editor_property("two_sided", True)
mi.set_editor_property("base_property_overrides", ov)
mel.update_material_instance(mi)
eal.save_asset(path)

# ---------- 4. meshes ----------
outline = eal.load_asset("/Game/Characters/_Shared/Materials/M_XOX_Outline")
fight_mis = {s: eal.load_asset(f"{C}/Materials/MI_C001_Fight_{s}") for s in ("Body", "Face", "Hair", "Gear", "Eyes")}


def finish(mesh_path, pick):
    mesh = eal.load_asset(mesh_path)
    mats = mesh.get_editor_property("materials")
    slots = []
    for i, sm in enumerate(mats):
        nm = str(sm.material_slot_name)
        m = pick(nm)
        if m:
            sm.material_interface = m
            mats[i] = sm
        slots.append({"slot": nm, "material": m.get_name() if m else None})
    mesh.set_editor_property("materials", mats)
    sms.set_skeletal_mesh_overlay_material(mesh, outline)
    regen = bool(sms.regenerate_lod(mesh, 4, True, True))
    lods = [l.num_triangles for l in sms.list_lo_ds(mesh)]
    eal.save_asset(mesh_path)
    return {"slots": slots, "lod_regenerate": regen, "lod_triangles": lods, "morphs": len(mesh.get_all_morph_target_names())}


rep["outfit"] = finish(f"{C}/SK_C001_Outfit_Street", lambda nm: mi)
rep["body"] = finish(f"{C}/SK_C001_Body_Street",
                     lambda nm: next((v for k, v in fight_mis.items() if nm.endswith(k)), None))
body = eal.load_asset(f"{C}/SK_C001_Body_Street")
body.set_editor_property("physics_asset", eal.load_asset(f"{C}/SK_C001_Body_Fight_PhysicsAsset"))
eal.save_asset(f"{C}/SK_C001_Body_Street")
rep["body"]["physics_asset"] = str(body.get_editor_property("physics_asset").get_path_name())
json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", "setup_c001_street.json"), "w"), indent=1)
unreal.log("[XOX] setup c001 street: " + json.dumps({k: rep[k] for k in ("outfit", "body", "texture")}))
