"""Prepare before writing the Phase 8 graphs. Run with stage='place' after compilation."""
import unreal as u

lib, bp = u.EditorAssetLibrary, u.BlueprintEditorLibrary
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
assert world.get_name() == 'FootworkDrill' and not levels.is_in_play_in_editor()


def asset(name, parent, fields):
    path = '/Game/Combat/BP_' + name
    obj = lib.load_asset(path) if lib.does_asset_exist(path) else bp.create_blueprint_asset_with_parent(path, parent)
    existing = set(map(str, bp.list_member_variable_names(obj)))
    for kind, names in fields.items():
        pin = bp.get_basic_type_by_name(kind) if isinstance(kind, str) else bp.get_object_reference_type(kind)
        for key in names.split():
            if key not in existing:
                assert bp.add_member_variable(obj, key, pin), key
    if name == 'Footwork':
        bp.set_blueprint_variable_instance_editable(obj, 'ResultSlot', True)
    bp.compile_blueprint(obj)
    assert lib.save_loaded_asset(obj, False)
    return obj


result = asset('BoutResult', u.SaveGame, {
    'string': 'BoutID Method Winner',
    'int': 'RoundNumber ElapsedTicks RedPoints WhitePoints'})
driver = asset('Footwork', u.Actor, {
    'int': 'MatchPhase RoundNumber ClockLeft RedPoints WhitePoints RedClean WhiteClean RedControl WhiteControl PortraitReady CaptionUntil Deliveries HistoryGuard',
    'bool': 'Suspended PendingCall HeldPause HeldContinue HeldTraining',
    'double': 'RedStartHP WhiteStartHP',
    'string': 'BoutID Method Winner Inputs ResultSlot',
    u.AudioComponent: 'BarkAudio'})
hud = asset('DrillHUD', u.HUD, {driver.generated_class(): 'MatchDriver', 'double': 'Unit MarginX MarginY'})
mode = asset('DrillMode', u.GameModeBase, {})
defaults = u.get_default_object(mode.generated_class())
defaults.set_editor_property('hud_class', hud.generated_class())
assert lib.save_loaded_asset(mode, False)
if globals().get('stage') == 'place':
    world.get_world_settings().set_editor_property('default_game_mode', mode.generated_class())
    assert levels.save_current_level()
