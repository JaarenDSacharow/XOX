"""Synchronous StoryReader PIE test. Uses fresh test slots, never the player's saves."""
import json
from pathlib import Path
import subprocess
import uuid
import unreal as u

g = u.GameplayStatics
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
hud = g.get_player_controller(world, 0).get_hud()
f = hud.get_editor_property
prefix = 'XOX_ReadTest_' + uuid.uuid4().hex
source = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).parent / 'Tools/ue'
runs = json.loads(subprocess.check_output(['node', str(source / 'story_traces.mjs')],
                                         creationflags=subprocess.CREATE_NO_WINDOW))
assert len(runs) == 8


def open_story(slot):
    hud.call_method('OpenStory', (slot,))


def press(confirm=True):
    hud.call_method('ReaderKeys', (False, False, False))
    keys = (confirm, False, not confirm)
    hud.call_method('ReaderKeys', keys)
    state = (f('Generation'), f('FocusIndex'), f('Position'))
    hud.call_method('ReaderKeys', keys)
    assert state == (f('Generation'), f('FocusIndex'), f('Position'))


def verify(step):
    assert not f('Failure'), f('Failure')
    assert f('Position') == step['position'], (f('Position'), step)
    assert [f('RowHeading')[i] for i in f('Picks')] == step['labels']
    for key, value in step['facts'].items():
        assert ('|f/' + key + '|' in f('Flags')) == value, (f('Flags'), step)
    for key, value in step['results'].items():
        assert '|r/' + key + '/' + value + '|' in f('Flags')


count = 0
for n, run in enumerate(runs):
    slot = prefix + str(n)
    open_story(slot)
    for step in run:
        verify(step)
        count += 1
        before = (f('Trail'), f('RunID'), f('Flags'), f('Generation'))
        open_story(slot)
        verify(step)
        assert before == (f('Trail'), f('RunID'), f('Flags'), f('Generation'))
        if f('Position') == 'before/spar':
            # Runner-only parity check. The live travel suite verifies the binding separately.
            for _ in range(step['select']):
                hud.call_method('MoveFocus', (1,))
            hud.call_method('AdvanceStory', ())
            hud.call_method('StorePage', ())
        else:
            for _ in range(step['select']):
                press(False)
            press()
    assert f('StepCode') == 0
    for suffix in ['_A', '_B']:
        g.delete_game_in_slot(slot + suffix, 0)

slot = prefix + 'recovery'
open_story(slot)
press()
assert f('Generation') == 2
# Model an interrupted generation by persisting an incomplete record, without its seal.
bad = g.load_game_from_slot(slot + '_A', 0)
bad.seal = ''
assert g.save_game_to_slot(bad, slot + '_A', 0)
open_story(slot)
assert f('Generation') == 1 and not f('Failure')
good = g.load_game_from_slot(slot + '_B', 0)
other = g.load_game_from_slot(slot + '_B', 0)
other.seal = other.seal.replace(other.book_id, 'other')
other.book_id = 'other'
assert g.save_game_to_slot(other, slot + '_B', 0)
open_story(slot)
assert 'Different story version' in f('Failure')
assert g.save_game_to_slot(good, slot + '_B', 0)
open_story(slot)
assert not f('Failure') and f('Generation') == 1
for suffix in ['_A', '_B']:
    g.delete_game_in_slot(slot + suffix, 0)
result = (len(runs), count, 'resume, held confirm, interrupted write and version recovery passed')
