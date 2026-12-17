"""Run once in PIE and inspect Tools/ue/work/socket_check.json after 100 frames.
Hold each pose through a render update to compare the actual skeletal mesh to the sweep data.
"""
from pathlib import Path
import json
import runpy
import unreal as u

folder = Path(__file__).parent
moves = runpy.run_path(str(folder/'strike_moves.py'))['moves']
paths = json.loads((folder/'strike_paths.json').read_text())
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
dr, = u.GameplayStatics.get_all_actors_with_tag(world,'FootworkDriver')
mesh = dr.get_editor_property('RedFighter').mesh
report = folder/'work/socket_check.json'
report.parent.mkdir(exist_ok=True)
report.write_text('{}')


def poses():
    for i,m in moves.items():
        for low in [False, True]:
            dr.call_method('RestartFight',())
            dr.call_method('RedPress',(i,low))
            for _ in range(m.startup-1):
                dr.call_method('FightStep',(0.,0.))
            for j,v in enumerate(paths[m.name+('Low' if low else '')]):
                dr.call_method('FightStep',(0.,0.))
                yield
                yield
                actual = mesh.get_socket_transform(m.socket,u.RelativeTransformSpace.RTS_COMPONENT).translation
                errors[f'{m.name}-{low}-{j}'] = (actual-u.Vector(*v)).length()


def update(delta):
    try:
        next(frames)
    except Exception as exc:
        u.unregister_slate_post_tick_callback(handle)
        if not isinstance(exc,StopIteration):
            errors['error'] = str(exc)
        report.write_text(json.dumps(errors))
        dr.call_method('RestartFight',())
        dr.set_actor_tick_enabled(True)


errors = {}
frames = poses()
dr.set_actor_tick_enabled(False)
handle = u.register_slate_post_tick_callback(update)
