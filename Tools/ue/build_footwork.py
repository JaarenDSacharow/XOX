"""Run in UE editor with stage='prepare', write footwork.dsl via MCP, then stage='place'.
Lock BP_Footwork and FootworkDrill first. Leave TrainingClub and C001 unchanged.
"""
import unreal as u

lib = u.EditorAssetLibrary
bp = u.BlueprintEditorLibrary
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
path = "/Game/Combat/BP_Footwork"
level = "/Game/Maps/Dev/FootworkDrill"
stage = globals().get("stage", "prepare")
if levels.is_in_play_in_editor() or u.EditorLoadingAndSavingUtils.get_dirty_map_packages():
    raise RuntimeError("End PIE and save the active map first")

if not lib.does_asset_exist(path):
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", u.Actor)
    asset = u.AssetToolsHelpers.get_asset_tools().create_asset("BP_Footwork", "/Game/Combat", u.Blueprint, factory)
else:
    asset = lib.load_asset(path)

if stage == "prepare":
    for key, cls in (("RedFighter", u.Character), ("WhiteFighter", u.Character), ("DrillCamera", u.CameraActor)):
        if key not in map(str, bp.list_member_variable_names(asset)):
            if not bp.add_member_variable(asset, key, bp.get_object_reference_type(cls)):
                raise RuntimeError(key)
        bp.set_blueprint_variable_instance_editable(asset, key, True)
    bp.compile_blueprint(asset)
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError(path)


def spawn(cls, label, loc, rot):
    actor = actors.spawn_actor_from_class(cls, loc, rot)
    actor.set_actor_label(label)
    actor.tags = ["Footwork", label]
    return actor


def fighter(name, possessed):
    mark = marks["Start_"+name]
    # Leave 1.5 mm clearance. Exact floor contact blocks horizontal capsule sweeps.
    pos = mark.get_actor_location() + u.Vector(0, 0, 82.65)
    f = spawn(lib.load_blueprint_class("/Game/Characters/C001/BP_C001_Fighter"),
              "Drill_"+name, pos, mark.get_actor_rotation())
    f.set_editor_property("auto_possess_player", u.AutoReceiveInput.PLAYER0 if possessed else u.AutoReceiveInput.DISABLED)
    f.set_editor_property("auto_possess_ai", u.AutoPossessAI.DISABLED)
    f.set_editor_property("use_controller_rotation_yaw", False)
    f.character_movement.set_editor_property("default_land_movement_mode", u.MovementMode.MOVE_NONE)
    f.character_movement.set_editor_property("auto_activate", False)
    f.mesh.set_editor_property("animation_mode", u.AnimationMode.ANIMATION_SINGLE_NODE)
    play = u.SingleAnimationPlayData()
    play.set_editor_property("anim_to_play", lib.load_asset("/Game/Characters/_Shared/Anims/Mocap/A_Mocap_FightingIdle"))
    play.set_editor_property("saved_looping", True)
    play.set_editor_property("saved_playing", True)
    play.set_editor_property("saved_position", 0.0 if possessed else 0.45)
    f.mesh.set_editor_property("animation_data", play)
    return f


if stage == "place":
    bp.compile_blueprint(asset)
    if asset.get_editor_property("status") != u.BlueprintStatus.BS_UP_TO_DATE or not lib.save_loaded_asset(asset, False):
        raise RuntimeError("Footwork graph not ready")
    if editor.get_editor_world().get_name() != "FootworkDrill":
        if lib.does_asset_exist(level):
            if not levels.load_level(level):
                raise RuntimeError(level)
        elif not levels.new_level_from_template(level, "/Game/Maps/Dev/TrainingClub"):
            raise RuntimeError(level)
    marks = {a.get_actor_label(): a for a in actors.get_all_level_actors()}
    for actor in actors.get_all_level_actors():
        if "Footwork" in map(str, actor.tags):
            actors.destroy_actor(actor)
    red = fighter("Red", True)
    white = fighter("White", False)
    eye = u.Vector(0, -289, 191)
    rotation = u.MathLibrary.find_look_at_rotation(eye, u.Vector(0, 0, 85))
    cam = spawn(u.CameraActor, "FootworkCamera", eye, rotation)
    cam.camera_component.set_editor_property("field_of_view", 93.0)
    driver = spawn(lib.load_blueprint_class(path), "FootworkDriver", u.Vector(), u.Rotator())
    for name, actor in (("RedFighter", red), ("WhiteFighter", white), ("DrillCamera", cam)):
        driver.set_editor_property(name, actor)
    editor.set_level_viewport_camera_info(eye, rotation)
    if not levels.save_current_level():
        raise RuntimeError(level)
