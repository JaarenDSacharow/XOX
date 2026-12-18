"""PIE rendered checks. Read Tools/ue/work/grapple_poses.json after 35 frames."""
import json
from pathlib import Path
import unreal as u

world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
driver, = u.GameplayStatics.get_all_actors_with_tag(world,'FootworkDriver')
f = driver.get_editor_property
red,white = f('RedFighter'),f('WhiteFighter')
report = Path(__file__).parent/'work'/'grapple_poses.json'
report.parent.mkdir(exist_ok=True)
report.write_text('{}')
results = {}
V = u.Vector


def call(name,*args):
    driver.call_method(name,args)


def step(n):
    for _ in range(n):
        call('FightStep',0.,0.)


def command(side,action,n):
    call('PairCommand',side,action)
    step(n)


def cases():
    for side in (1,2):
        attacker,defender = (red,white) if side==1 else (white,red)
        for a,d in [(160,205),(205,160),(205,205),(160,160),(165,165)]:
            call('RestartFight')
            red.set_actor_location(V(-22,0,82.65),False,True)
            attacker.mesh.set_world_scale3d(V(1,1,1)*(a/165))
            defender.mesh.set_world_scale3d(V(1,1,1)*(d/165))
            command(side,1,12)
            assert f('PairPhase')==2
            yield
            yield
            # RigGym grab_neck +/- 4 cm, scaled along the defender mesh's X axis.
            neck = defender.mesh.get_socket_location('grab_neck')
            x = defender.mesh.get_forward_vector()
            errors = []
            for time in [1,59]:
                step(time)
                for sign,hand in [(1,'hand_l'),(-1,'hand_r')]:
                    target = neck+x*(sign*4*d/165)
                    errors.append((attacker.mesh.get_socket_location(hand)-target).length())
                yield
            results[f'{side}_{a}_{d}'] = max(errors)
            assert max(errors)<3,errors
        command(side,2,15)
        assert f('PairPhase')==4
        for striker in [side,3-side]:
            step(1)
            yield
            yield
            name = 'Red' if striker==1 else 'White'
            before = f(name+'Stamina')
            command(striker,4,8)
            assert f(name+'Hits')==0 and f(name+'Stamina')==before-5
            step(3)
            assert f(name+'Hits')==1,(side,striker,f('PairStrikeZone'))
            step(16)
            assert f(name+'Hits')==1 and f(name+'Dealt')==6 and f('PairPhase')==4
            results[f'strike_{side}_{striker}'] = f('PairStrikeZone')
    results['complete'] = True


def update(delta):
    try:
        next(frames)
        return
    except StopIteration:
        pass
    except Exception as exc:
        results['error'] = repr(exc)
    u.unregister_slate_post_tick_callback(handle)
    report.write_text(json.dumps(results))
    for actor in (red,white):
        actor.mesh.set_world_scale3d(V(1,1,1))
    call('RestartFight')
    driver.set_actor_tick_enabled(True)


assert driver.is_actor_tick_enabled()
driver.set_actor_tick_enabled(False)
frames = cases()
handle = u.register_slate_post_tick_callback(update)
