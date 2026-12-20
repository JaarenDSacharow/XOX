"""Run in StoryReader PIE. All test saves use disposable run and bout IDs."""
import uuid
import unreal as u

g = u.GameplayStatics
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
reader = g.get_player_controller(world, 0).get_hud()
f = reader.get_editor_property
base = 'XOX_ReadTest_' + uuid.uuid4().hex
owned = set()


def call(name, *args):
    reader.call_method(name, args)


def start():
    slot = base + uuid.uuid4().hex[:6]
    owned.update([slot + '_A', slot + '_B'])
    call('OpenStory', slot)
    for _ in range(2):
        call('ReaderKeys', False, False, False)
        call('ReaderKeys', True, False, False)
    assert f('Position') == 'before/spar'
    return slot


def bind(side):
    call('PrepareEncounter', side)
    assert not f('Failure') and f('Encounter') == 'first_spar'
    path = 'XOX_Bout_' + f('RunID') + '_' + f('PendingID')
    owned.add(path)
    return path


def fixture(slot, bout, winner, method):
    values = dict(BoutID=bout, Winner=winner, Method=method, RoundNumber=2,
                  ElapsedTicks=9876, RedPoints=19, WhitePoints=20)
    report = u.get_default_object(u.load_class(None, '/Game/Combat/BP_BoutResult.BP_BoutResult_C'))
    original = {k: report.get_editor_property(k) for k in values}
    try:
        report.set_editor_properties(values)
        assert g.save_game_to_slot(report, slot, 0)
    finally:
        report.set_editor_properties(original)
    saved = g.load_game_from_slot(slot, 0)
    assert all(saved.get_editor_property(k) == v for k, v in values.items())


count = 0
try:
    for side in ['RED', 'WHITE']:
        outcomes = [('DRAW', 'DECISION'), ('DRAW', 'DOUBLE STOPPAGE')]
        for method in ['KO', 'TKO', 'SUBMISSION', 'DECISION']:
            outcomes.extend([('RED', method), ('WHITE', method)])
        for winner, method in outcomes:
            slot = start()
            abandoned = bind(side)
            stale = f('PendingID')
            call('OpenStory', slot)
            call('ReconcileBout')
            assert f('PendingID') == stale and f('Position') == 'before/spar'
            report = bind(side)
            bout = f('PendingID')
            assert bout and bout != stale
            fixture(abandoned, stale, winner, method)
            fixture(report, stale, winner, method)
            call('ReconcileBout')
            assert f('PendingID') == bout and not f('Reports')
            fixture(report, bout, winner, method)
            call('OpenStory', slot)
            assert f('PendingID') == bout and f('PlayerSide') == side
            before = f('Generation')
            call('ReconcileBout')
            target = 'split' if winner == 'DRAW' else 'invitation' if side == winner else 'film'
            assert f('Position').startswith('before/' + target + '/'), (f('Position'), side, winner)
            expected = '|' + bout + '|before/spar|first_spar|' + side + '|' + winner + '|' + method + '|2|9876|19|20;'
            assert f('Reports') == expected, f('Reports')
            assert not f('PendingID') and not f('Failure')
            assert ('|f/invited|' in f('Flags')) == (winner == side)
            call('ReconcileBout')
            call('OpenStory', slot)
            call('ReconcileBout')
            assert f('Generation') == before + 1 and f('Reports') == expected
            # Incomplete return write leaves the prior pending generation and report.
            newest = slot + ('_A' if f('Generation') % 2 == 0 else '_B')
            broken = g.load_game_from_slot(newest, 0)
            broken.seal = ''
            assert g.save_game_to_slot(broken, newest, 0)
            call('OpenStory', slot)
            assert f('Generation') == before and f('PendingID') == bout
            call('ReconcileBout')
            assert f('Reports') == expected and f('Generation') == before + 1
            count += 1
finally:
    for path in owned:
        if g.does_save_game_exist(path, 0):
            g.delete_game_in_slot(path, 0)
result = count
