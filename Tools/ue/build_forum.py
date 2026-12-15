"""Import Blender Forum into its own unlit preview map. Run with saved levels."""
from pathlib import Path
import unreal as u

root = Path(__file__).resolve().parents[2]
dest = "/Game/Arena/Dev"
level = "/Game/Maps/Dev/ForumPreview"
tools = u.AssetToolsHelpers.get_asset_tools()
lib = u.EditorAssetLibrary
mel = u.MaterialEditingLibrary
les = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
if u.EditorLoadingAndSavingUtils.get_dirty_map_packages():
    raise RuntimeError("Save open levels before switching to ForumPreview")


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


def material(name, texture=None):
    path = dest + "/" + name
    if lib.does_asset_exist(path):
        m = lib.load_asset(path)
        mel.delete_all_material_expressions(m)
    else:
        m = tools.create_asset(name, dest, u.Material, u.MaterialFactoryNew())
    m.set_editor_property("two_sided", True)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    cls = u.MaterialExpressionTextureSample if texture else u.MaterialExpressionVertexColor
    source = mel.create_material_expression(m, cls, -400, 0)
    if texture:
        source.set_editor_property("texture", texture)
        # Give the board a graphic backdrop around the warm-toned portrait.
        graphic = mel.create_material_expression(m, u.MaterialExpressionCustom, -180, 0)
        inputs = []
        for key in ["Picture", "UV"]:
            item = u.CustomInput()
            item.set_editor_property("input_name", key)
            inputs.append(item)
        graphic.set_editor_property("inputs", inputs)
        graphic.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
        graphic.set_editor_property("code", """
float2 q = UV - .5;
float3 col = Picture;
if ((Picture.b > Picture.r && UV.y < .42) ||
    (max(Picture.r,max(Picture.g,Picture.b)) < .003 && abs(q.x) > .13)) {
    float3 accent = q.x < 0 ? float3(.98,.018,.094) : float3(.012,.55,.98);
    float stripe = frac((q.x + q.y*.38)*12);
    col = accent * (stripe < .19 ? .21 : .87);
}
return col * (frac(UV.y*76) < .18 ? .72 : 1.0);
""")
        uv = mel.create_material_expression(m, u.MaterialExpressionTextureCoordinate, -400, 420)
        mel.connect_material_expressions(source, "", graphic, "Picture")
        mel.connect_material_expressions(uv, "", graphic, "UV")
        source = graphic
    if not mel.connect_material_property(source, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError(name)
    mel.recompile_material(m)
    if not lib.save_loaded_asset(m, False):
        raise RuntimeError(path)
    return m


tex = lib.load_asset(dest+"/T_XOX_Board") if lib.does_asset_exist(dest+"/T_XOX_Board") else None
if not tex:
    tex = load_file(root/"Tools/ue/out/captures/closeup_Expr_Angry.png", "T_XOX_Board")
paint = material("M_XOX_Forum")
screen = material("M_XOX_Board", tex)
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
    mesh = load_file(root/"ArtSource/Arena/Dev/SM_XOX_Forum.fbx", "SM_XOX_Forum", opts)
finally:
    u.SystemLibrary.execute_console_command(None, flag+(" true" if prev else " false"))
if mesh.get_num_sections(0) != 2:
    raise RuntimeError("Expected Forum and Board sections")
for i, slot in enumerate(mesh.get_editor_property("static_materials")):
    label = str(slot.get_editor_property("material_slot_name"))
    mesh.set_material(i, screen if "Board" in label else paint)
if not lib.save_loaded_asset(mesh, False):
    raise RuntimeError("Cannot save venue mesh")

if editor.get_editor_world().get_name() != "ForumPreview":
    if not (les.load_level(level) if lib.does_asset_exist(level) else les.new_level(level)):
        raise RuntimeError(level)
for a in actors.get_all_level_actors():
    if "XOX_Forum" in map(str, a.tags):
        actors.destroy_actor(a)


def spawn(cls, name, loc=u.Vector(), rot=u.Rotator()):
    a = actors.spawn_actor_from_class(cls, loc, rot)
    a.set_actor_label(name)
    a.tags = ["XOX_Forum"]
    return a


for label in ["Octagon_Floor", "Octagon_Fence", "XOX_Forum"]:
    a = spawn(u.StaticMeshActor, label)
    comp = a.static_mesh_component
    comp.set_static_mesh(lib.load_asset(dest+"/SM_"+label))
    if label == "XOX_Forum":
        comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
pp = spawn(u.PostProcessVolume, "Forum_Exposure")
pp.set_editor_property("unbound", True)
settings = pp.get_editor_property("settings")
for key, val in (("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
                 ("auto_exposure_apply_physical_camera_exposure", False),
                 ("auto_exposure_bias", 0.), ("tone_curve_amount", 0.),
                 ("bloom_intensity", 0.), ("vignette_intensity", 0.)):
    settings.set_editor_property("override_"+key, True)
    settings.set_editor_property(key, val)
pp.set_editor_property("settings",settings)
loc = u.Vector(0,-1810,990)
rotation = u.MathLibrary.find_look_at_rotation(loc,u.Vector(0,0,230))
spawn(u.CameraActor,"CAM_Forum",loc,rotation).camera_component.set_editor_property("field_of_view",82.)
editor.set_level_viewport_camera_info(loc,rotation)
if not les.save_current_level():
    raise RuntimeError("Cannot save ForumPreview")
