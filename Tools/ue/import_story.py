"""Run in the XOX Unreal editor. See docs/story-reader.md for staging and rollback."""
import json
import subprocess
from pathlib import Path
import unreal as u

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).parent
src = root / 'Tools/ue'
lib, bp = u.EditorAssetLibrary, u.BlueprintEditorLibrary
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
folder = '/Game/Story/'
assert not levels.is_in_play_in_editor()


def asset(name, parent, fields):
    path = folder + 'BP_' + name
    obj = lib.load_asset(path) if lib.does_asset_exist(path) else bp.create_blueprint_asset_with_parent(path, parent)
    existing = set(map(str, bp.list_member_variable_names(obj)))
    for kind, names in fields.items():
        pin = bp.get_object_reference_type(u.Texture2D) if kind == 'texture[]' else bp.get_basic_type_by_name(kind.rstrip('[]'))
        if kind.endswith('[]'):
            pin = bp.get_array_type(pin)
        for key in names.split():
            if key not in existing:
                assert bp.add_member_variable(obj, key, pin), key
    if name == 'StorySave':
        for field in ['Seal', 'BookID']:
            bp.set_blueprint_variable_instance_editable(obj, field, True)
    bp.compile_blueprint(obj)
    assert lib.save_loaded_asset(obj, False)
    return obj


def prepare():
    asset('StorySave', u.SaveGame, {'string':'BookID RunID Flags Trail Position Seal PendingID PlayerSide Encounter Reports', 'int':'Generation ResumeRow'})
    asset('StoryMode', u.GameModeBase, {})
    asset('StoryHUD', u.HUD, {
        'string':'BookID RunID Flags Trail Position SlotPrefix Failure Stamp PendingID PlayerSide Encounter Reports',
        'int':'EntryRow Cursor Generation FocusIndex StepCode ScanIndex BestGeneration ResumeRow LastRow',
        'bool':'Held Ready Seeking Travelling',
        'double':'Unit MarginX MarginY',
        'texture[]':'RowFace RowLocation',
        'int[]':'RowOp RowJump RowAnchor Picks',
        'string[]':'RowPlace RowKey RowBackdrop RowToken RowHeading RowCopyA RowCopyB RowCopyC RowCopyD RowPortrait RowExpression RowSide'})


async def graphs(call_tool):
    hud = folder + 'BP_StoryHUD'
    for name in ['reader', 'checkpoint', 'story_bout', 'reader_input', 'reader_hud']:
        result = await call_tool('BlueprintToolsets.BlueprintDslToolset.Write', assetPath=hud,
                                 dsl=(src / (name + '.dsl')).read_text(encoding='utf8'))
        assert result.get('dsl'), str(result)[:300]
    obj = lib.load_asset(hud)
    bp.compile_blueprint(obj)
    assert lib.save_loaded_asset(obj, False)
    assert 'UP_TO_DATE' in str(obj.get_editor_property('status'))
    return 'compiled'


def stage(file):
    run = subprocess.run(['node', str(src / 'story_stage.mjs'), str(file)], capture_output=True,
                         creationflags=subprocess.CREATE_NO_WINDOW)
    if not run.stdout:
        raise ValueError(run.stderr.decode('utf8')[:400])
    data = json.loads(run.stdout)
    if run.returncode:
        raise ValueError([i for i in data['issues'] if i['severity'] == 'error'])
    def texture(key, group, fallback):
        path = folder + group + '/T_' + key
        if not key or not lib.does_asset_exist(path):
            path = folder + fallback
        value = lib.load_asset(path)
        assert isinstance(value, u.Texture2D), path
        return value
    col = data['columns']
    col['RowLocation'] = [texture(key, 'Backgrounds', 'T_StoryCity') for key in col['RowBackdrop']]
    col['RowFace'] = [texture(k + '_' + e.lower().replace(' ', '_') if k else '', 'Portraits', 'T_StoryPortrait')
                      for k, e in zip(col['RowPortrait'], col['RowExpression'])]
    return data


def verify(book, data):
    default = u.get_default_object(book.generated_class())
    assert default.get_editor_property('BookID') == data['version']
    assert default.get_editor_property('EntryRow') == data['entry']
    for key, values in data['columns'].items():
        assert list(default.get_editor_property(key)) == values, key


def publish(file, expected=None):
    data = stage(file)
    if str(file) != '--sample' and data['version'] != expected:
        raise ValueError('Select the catalogue version from the frozen release')
    path = folder + 'BP_Book_' + data['version'][:12]
    if not lib.does_asset_exist(path):
        parent = lib.load_blueprint_class(folder + 'BP_StoryHUD')
        book = bp.create_blueprint_asset_with_parent(path, parent)
        bp.compile_blueprint(book)
        default = u.get_default_object(book.generated_class())
        default.set_editor_property('BookID', data['version'])
        default.set_editor_property('EntryRow', data['entry'])
        for key, values in data['columns'].items():
            default.set_editor_property(key, values)
        verify(book, data)
        assert lib.save_loaded_asset(book, False)
        ok, msg = u.EditorLoadingAndSavingUtils.reload_packages([book.get_outermost()])
        assert ok, str(msg)
    book = lib.load_asset(path)
    assert 'UP_TO_DATE' in str(book.get_editor_property('status')), 'Book needs compilation'
    verify(book, data)
    mode = lib.load_asset(folder + 'BP_StoryMode')
    default = u.get_default_object(mode.generated_class())
    old = default.get_editor_property('hud_class')
    default.set_editor_property('hud_class', book.generated_class())
    if not lib.save_loaded_asset(mode, False):
        default.set_editor_property('hud_class', old)
        raise RuntimeError('Catalogue switch failed')
    ok, msg = u.EditorLoadingAndSavingUtils.reload_packages([mode.get_outermost()])
    assert ok, str(msg)
    current = u.get_default_object(lib.load_blueprint_class(folder + 'BP_StoryMode'))
    assert current.get_editor_property('hud_class') == lib.load_blueprint_class(path)
    return path, len(data['issues'])


def verify_rejection():
    """A real editor import with a missing defeat destination must have no side effects."""
    from tempfile import TemporaryDirectory
    import hashlib
    def snapshot():
        hud = u.get_default_object(lib.load_blueprint_class(folder + 'BP_StoryMode')).get_editor_property('hud_class')
        files = root / 'Game/Content/Story'
        return hud.get_path_name(), {p.name: hashlib.sha256(p.read_bytes()).digest() for p in files.glob('*.uasset')}
    before = snapshot()
    (src / 'out').mkdir(exist_ok=True)
    with TemporaryDirectory(dir=src / 'out') as tmp:
        story = json.loads((root / 'Story/catalogue.json').read_bytes())
        story['chapters'] = [json.loads((root / 'Story/Chapters' / (key + '.json')).read_bytes())
                             for key in story.pop('files')]
        del story['chapters'][0]['scenes'][1]['exit']['loss']
        invalid = Path(tmp) / 'invalid.json'
        invalid.write_text(json.dumps(story), encoding='utf8')
        try:
            publish(invalid, 'invalid')
        except ValueError as err:
            assert '/exit/loss' in str(err), err
        else:
            raise AssertionError('Accepted invalid loss route')
    assert before == snapshot()
    return before[0]


def open_map():
    assert not u.EditorLoadingAndSavingUtils.get_dirty_map_packages()
    path = folder + 'StoryReader'
    if lib.does_asset_exist(path):
        return levels.load_level(path)
    assert levels.new_level(path)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    world.get_world_settings().set_editor_property('default_game_mode', lib.load_blueprint_class(folder + 'BP_StoryMode'))
    return levels.save_current_level()
