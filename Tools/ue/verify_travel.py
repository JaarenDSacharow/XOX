"""StoryReader PIE travel suite. Run each phase in its indicated map after travel settles."""
import json
from pathlib import Path
import subprocess
import unreal as u

g = u.GameplayStatics
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
hud = g.get_player_controller(world, 0).get_hud()
f = hud.get_editor_property
slot = 'XOX_ReadTest_Live'
source = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).parent / 'Tools/ue'


def press():
    hud.call_method('ReaderKeys', (False, False, False))
    hud.call_method('ReaderKeys', (True, False, False))


def launch():
    assert 'StoryReader' in world.get_path_name()
    assert not any(g.does_save_game_exist(slot + s, 0) for s in ['_A', '_B'])
    hud.call_method('OpenStory', (slot,))
    press()
    press()
    assert f('Position') == 'before/spar'
    press()
    assert f('Travelling') and f('PendingID')
    return f('PendingID')


def finish(outcome):
    driver, = g.get_all_actors_with_tag(world, 'FootworkDriver')
    get = driver.get_editor_property
    previous = max((g.load_game_from_slot(slot + suffix, 0) for suffix in ['_A', '_B']),
                   key=lambda record: record.get_editor_property('Generation'))
    assert previous and previous.get_editor_property('PendingID') == get('BoutID')
    assert get('ResultSlot') == 'XOX_Bout_' + previous.get_editor_property('RunID') + '_' + get('BoutID')
    assert get('PartnerMode') == 4

    def call(name, *args):
        driver.call_method(name, args)

    for _ in range(4):
        if get('MatchPhase') != 1:
            break
        call('FightFrame', 0., 0., 1., False)
    assert get('MatchPhase') == 2
    # Drive real damage and stoppage code deterministically without assigning a result.
    if outcome != 'win':
        call('RedTrauma', 1, 100., True)
    if outcome != 'loss':
        call('WhiteTrauma', 1, 100., True)
    call('ResolveOutcome')
    call('FinishRound')
    assert get('Winner') == {'win':'RED', 'loss':'WHITE', 'draw':'DRAW'}[outcome]
    assert get('MatchPhase') == 4 and not g.does_save_game_exist(get('ResultSlot'), 0)
    u.SystemLibrary.execute_console_command(world, 'Input.+key Enter')
    return get('Winner'), get('Method'), get('BoutID')


def aftermath(outcome):
    u.SystemLibrary.execute_console_command(world, 'Input.-key Enter')
    assert f('SlotPrefix') == slot and f('Ready') and f('ScanIndex') == 8
    traces = json.loads(subprocess.check_output(['node', str(source / 'story_traces.mjs')],
                                                creationflags=subprocess.CREATE_NO_WINDOW))
    route = traces[{'win':0, 'loss':1, 'draw':3}[outcome]][3:]
    report = f('Reports')
    assert report and not f('PendingID') and report.count(';') == 1
    for step in route:
        assert f('Position') == step['position'], (f('Position'), step['position'])
        hud.call_method('OpenStory', (slot,))
        hud.call_method('ReconcileBout', ())
        assert f('Reports') == report and f('Position') == step['position']
        assert not f('Failure') and '|r/first_spar/' + outcome + '|' in f('Flags')
        assert [f('RowHeading')[i] for i in f('Picks')] == step['labels']
        assert all(('|f/' + k + '|' in f('Flags')) == v for k,v in step['facts'].items())
        press()
    assert f('StepCode') == 0
    result = 'XOX_Bout_' + f('RunID') + '_' + report.split('|')[1]
    for path in [slot + '_A', slot + '_B', result]:
        assert g.delete_game_in_slot(path, 0)
    return route[0]['position'], route[-1]['position'], report
