"""Import a likeness-reference static mesh, give it the cel + outline look, and stage it in RigGym.

Env: XOX_REF_FBX, XOX_REF_NAME (e.g. SM_C001_Fight_LikenessRef), XOX_REF_X (actor X in cm, default -220)
Creates MI_<name>_<slot> (parent M_XOX_Cel, Base/Shade = imported colour texture), outline overlay on the actor,
cameras CAM_<name>_Full / CAM_<name>_Face. Run with -AllowCommandletRendering.
"""
import json
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FBX, NAME = os.environ["XOX_REF_FBX"], os.environ["XOX_REF_NAME"]
X = float(os.environ.get("XOX_REF_X", "-220"))
DEST = "/Game/Characters/C001/Reference"
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
ar = unreal.AssetRegistryHelpers.get_asset_registry()
rep = {}

t = unreal.AssetImportTask()
t.filename, t.destination_path, t.destination_name = FBX, DEST, NAME
t.automated = t.replace_existing = t.save = True
o = unreal.FbxImportUI()
o.import_mesh, o.import_as_skeletal = True, False
o.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
o.import_materials = o.import_textures = True
o.static_mesh_import_data.set_editor_property("combine_meshes", True)
t.options = o
tools.import_asset_tasks([t])
rep["imported"] = [str(p) for p in t.imported_object_paths]
mesh = eal.load_asset(f"{DEST}/{NAME}")
b = mesh.get_bounds()
rep["bounds_cm"] = [round(b.box_extent.x * 2, 1), round(b.box_extent.y * 2, 1), round(b.box_extent.z * 2, 1)]

dep_opts = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True)


def texture_of(mat):
    for d in ar.get_dependencies(mat.get_outermost().get_name(), dep_opts) or []:
        for a in ar.get_assets_by_package_name(str(d)):
            obj = a.get_asset()
            if isinstance(obj, unreal.Texture2D):
                return obj
    return None


cel = eal.load_asset("/Game/Characters/_Shared/Materials/M_XOX_Cel")
slots = mesh.static_materials
new_slots = []
rep["slots"] = {}
texmap_path = os.path.splitext(FBX)[0] + "_textures.json"
texmap = json.load(open(texmap_path)) if os.path.exists(texmap_path) else {}


def import_tex(png, name):
    it = unreal.AssetImportTask()
    it.filename, it.destination_path, it.destination_name = png, DEST, name
    it.automated = it.replace_existing = it.save = True
    tools.import_asset_tasks([it])
    tx = eal.load_asset(f"{DEST}/{name}")
    tx.set_editor_property("max_texture_size", 2048)   # runtime texture budget (model-production spec)
    eal.save_asset(tx.get_path_name(), only_if_is_dirty=False)
    return tx


for i, s in enumerate(slots):
    src_mat = s.material_interface
    slot = str(s.material_slot_name)
    tex = import_tex(texmap[slot], f"T_{NAME}_{i}") if slot in texmap else (texture_of(src_mat) if src_mat else None)
    mi_name = f"MI_{NAME}_{i}"
    path = f"{DEST}/{mi_name}"
    mi = eal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(
        mi_name, DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, cel)
    if tex:
        mel.set_material_instance_texture_parameter_value(mi, "BaseColorTex", tex)
        mel.set_material_instance_texture_parameter_value(mi, "ShadeColorTex", tex)
    mel.set_material_instance_vector_parameter_value(mi, "BaseTint", unreal.LinearColor(1, 1, 1, 1))
    mel.set_material_instance_vector_parameter_value(mi, "ShadeTint", unreal.LinearColor(0.70, 0.58, 0.62, 1))
    mel.set_material_instance_scalar_parameter_value(mi, "RimWidth", 0.12)
    eal.save_asset(path, only_if_is_dirty=False)
    s.material_interface = mi
    new_slots.append(s)
    rep["slots"][str(s.material_slot_name)] = {"texture": tex.get_path_name() if tex else None, "mi": path}
mesh.static_materials = new_slots
eal.save_asset(mesh.get_path_name(), only_if_is_dirty=False)

# stage in RigGym
world = unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Dev/RigGym")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
TAG = f"XOX_{NAME}"
for a in eas.get_all_level_actors():
    if TAG in [str(x) for x in a.tags]:
        eas.destroy_actor(a)
act = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(X, 0, 0), unreal.Rotator())
act.static_mesh_component.set_static_mesh(mesh)
act.static_mesh_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
OUTW = float(os.environ.get("XOX_REF_OUTLINE", "0.12"))   # dense AI meshes have thin overlapping shells: keep it thin
ol_path = f"{DEST}/MI_{NAME}_Outline"
ol = eal.load_asset(ol_path) if eal.does_asset_exist(ol_path) else tools.create_asset(
    f"MI_{NAME}_Outline", DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
mel.set_material_instance_parent(ol, eal.load_asset("/Game/Characters/_Shared/Materials/M_XOX_Outline"))
mel.set_material_instance_scalar_parameter_value(ol, "OutlineWidth", OUTW)
eal.save_asset(ol_path, only_if_is_dirty=False)
if OUTW > 0:
    act.static_mesh_component.set_overlay_material(ol)
rep["outline_width"] = OUTW
act.tags = [TAG]
act.set_actor_label(NAME)
H = b.box_extent.z * 2


def cam(label, loc, yaw, focal):
    c = eas.spawn_actor_from_class(unreal.CineCameraActor, loc, unreal.Rotator(roll=0, pitch=0, yaw=yaw))
    c.get_cine_camera_component().set_editor_property("current_focal_length", focal)
    c.tags = [TAG]
    c.set_actor_label(label)


# full body (fits the T-pose span) and face close-up (same framing rule as CAM_VN_CloseUp: head ~65% of frame)
cam(f"CAM_{NAME}_Full", unreal.Vector(X, 400, H / 2), -90, 24.0)   # inside the cage (fence panels are opaque)
cam(f"CAM_{NAME}_Face", unreal.Vector(X, 215, H - 12), -90, 85.0)
unreal.EditorLoadingAndSavingUtils.save_map(world, "/Game/Maps/Dev/RigGym")
json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", f"likeness_{NAME}.json"), "w"), indent=1)
unreal.log("[XOX] likeness placed: " + json.dumps(rep))
