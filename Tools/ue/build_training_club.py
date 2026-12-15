"""Import Training Club into its own unlit preview map. Run with saved levels."""
from pathlib import Path
import unreal as u

root = Path(__file__).resolve().parents[2]
dest = "/Game/Arena/Dev"
level = "/Game/Maps/Dev/TrainingClub"
tools = u.AssetToolsHelpers.get_asset_tools()
lib = u.EditorAssetLibrary
mel = u.MaterialEditingLibrary
les = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
if u.EditorLoadingAndSavingUtils.get_dirty_map_packages():
    raise RuntimeError("Save open levels before switching to TrainingClub")


def load_file(filename, name, options=None):
    task = u.AssetImportTask()
    task.filename = str(filename)
    task.destination_path = dest
    task.destination_name = name
    task.automated = task.replace_existing = task.save = True
    if options:
        task.options = options
    tools.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError(name)
    return lib.load_asset(dest + "/" + name)



path = dest+"/M_XOX_TrainingClub"
if lib.does_asset_exist(path):
    m = lib.load_asset(path)
    mel.delete_all_material_expressions(m)
else:
    m = tools.create_asset("M_XOX_TrainingClub", dest, u.Material, u.MaterialFactoryNew())
m.set_editor_property("two_sided",True)
m.set_editor_property("shading_model",u.MaterialShadingModel.MSM_UNLIT)
node=mel.create_material_expression(m,u.MaterialExpressionCustom,-350,0)
sources={"WorldPos":u.MaterialExpressionWorldPosition,"Paint":u.MaterialExpressionVertexColor,
         "Normal":u.MaterialExpressionVertexNormalWS, "View":u.MaterialExpressionCameraVectorWS}
inputs=[]
for key in sources:
    item=u.CustomInput()
    item.set_editor_property("input_name",key)
    inputs.append(item)
node.set_editor_property("inputs",inputs)
node.set_editor_property("output_type",u.CustomMaterialOutputType.CMOT_FLOAT3)
node.set_editor_property("code",(root/"Tools/ue/training_club.ush").read_text())
for i,(key,cls) in enumerate(sources.items()):
    src=mel.create_material_expression(m,cls,-780,i*220)
    if not mel.connect_material_expressions(src,"",node,key):
        raise RuntimeError(key)
if not mel.connect_material_property(node,"",u.MaterialProperty.MP_EMISSIVE_COLOR):
    raise RuntimeError(path)
mel.recompile_material(m)
if not lib.save_loaded_asset(m, False):
    raise RuntimeError(path)

opts = u.FbxImportUI()
opts.import_mesh = True
opts.import_as_skeletal = opts.import_materials = opts.import_textures = opts.import_animations = False
opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
data = opts.static_mesh_import_data
for prop, val in (("combine_meshes", True), ("auto_generate_collision", False),
                  ("generate_lightmap_u_vs", False), ("vertex_color_import_option", u.VertexColorImportOption.REPLACE)):
    data.set_editor_property(prop, val)
flag = "Interchange.FeatureFlags.Import.FBX"
prev = u.SystemLibrary.get_console_variable_bool_value(flag)
try:
    u.SystemLibrary.execute_console_command(None, flag+" false")
    mesh = load_file(root/"ArtSource/Arena/Dev/SM_XOX_TrainingClub.fbx", "SM_XOX_TrainingClub", opts)
finally:
    u.SystemLibrary.execute_console_command(None, flag+(" true" if prev else " false"))
mesh.set_material(0,m)
if not lib.save_loaded_asset(mesh, False):
    raise RuntimeError("Cannot save venue mesh")

if editor.get_editor_world().get_name() != "TrainingClub":
    if not (les.load_level(level) if lib.does_asset_exist(level) else les.new_level(level)):
        raise RuntimeError(level)
for a in actors.get_all_level_actors():
    if "XOX_TrainingClub" in map(str, a.tags):
        actors.destroy_actor(a)


def spawn(cls, name, loc=u.Vector(), rot=u.Rotator()):
    a = actors.spawn_actor_from_class(cls, loc, rot)
    a.set_actor_label(name)
    a.tags = ["XOX_TrainingClub"]
    return a



shell=spawn(u.StaticMeshActor,"TrainingClub_Block")
shell.static_mesh_component.set_static_mesh(mesh)
shell.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)


def blocker(name, center, size):
    actor = spawn(u.StaticMeshActor, name, u.Vector(*center))
    component = actor.static_mesh_component
    component.set_static_mesh(lib.load_asset("/Engine/BasicShapes/Cube"))
    actor.set_actor_scale3d(u.Vector(*(cm/100 for cm in size)))
    component.set_visibility(False)
    component.set_cast_shadow(False)


blocker("Canvas", (0,0,-24), (690,690,48))
blocker("Club_Floor", (0,0,-58), (1732,1630,20))
for side in (-1,1):
    blocker(f"Rope_X_{side}", (side*305,0,85), (10,620,170))
    blocker(f"Rope_Y_{side}", (0,side*305,85), (620,10,170))
    start=spawn(u.TargetPoint, f"Start_{'Red' if side==1 else 'White'}",
                u.Vector(side*112,0,0),u.Rotator(yaw=180 if side==1 else 0))
pp = spawn(u.PostProcessVolume, "TrainingClub_Exposure")
pp.set_editor_property("unbound", True)
settings = pp.get_editor_property("settings")
for key, val in (("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
                 ("auto_exposure_apply_physical_camera_exposure", False),
                 ("auto_exposure_bias", 0.), ("tone_curve_amount", 0.),
                 ("bloom_intensity", .22), ("vignette_intensity", 0.)):
    settings.set_editor_property("override_"+key, True)
    settings.set_editor_property(key, val)
pp.set_editor_property("settings",settings)
loc = u.Vector(211,-567,209)
rotation = u.MathLibrary.find_look_at_rotation(loc,u.Vector(-22,50,71))
spawn(u.CameraActor,"CAM_TrainingClub",loc,rotation).camera_component.set_editor_property("field_of_view",87.)
editor.set_level_viewport_camera_info(loc,rotation)
if not les.save_current_level():
    raise RuntimeError("Cannot save TrainingClub")
