"""Exercise paired portraits and replay parity in FootworkDrill PIE.
Damage, outcome and commands come from a synthetic event stream until phases 3-8.
"""
import hashlib
import json
import unreal as u

world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
assert world and world.get_name().endswith('FootworkDrill')
g = u.GameplayStatics
driver, = g.get_all_actors_with_tag(world,'FootworkDriver')
panel = driver.get_editor_property('PortraitPanel')
assert panel.get_collision_enabled() == u.CollisionEnabled.NO_COLLISION
red, white, cam = [driver.get_editor_property(n) for n in ('RedFighter','WhiteFighter','DrillCamera')]
saved = {k:driver.get_editor_property(k) for k in ('ReducedMotion','DisablePortraits','GroundView')}


def field(key):
    return driver.get_editor_property(key)


def step(forward=0., circle=0., reset=False):
    driver.call_method('StepFootwork',(forward,circle,1/60,reset))


def hit(major=True, damaging=True, trade=False, transition=False, left=True):
    driver.call_method('NotifyImpact',(major,damaging,trade,transition,left))
    driver.call_method('UpdatePortrait',(False,))
    return panel.is_visible()


def pose(actor):
    return tuple(round(n,4) for n in actor.get_actor_location().to_tuple()+actor.get_actor_rotation().to_tuple())


def replay(mode):
    driver.set_editor_property('ReducedMotion',mode=='reduced')
    driver.set_editor_property('DisablePortraits',mode=='off')
    step(reset=True)
    timeline=[]
    for tick in range(120):
        command = (1.,0.) if tick<36 else (0.,1.) if tick<90 else (-1.,0.)
        step(*command)
        # An immutable stand-in for the future strike resolver's output.
        damage = {35:19,44:5,119:76}.get(tick,0)
        result = 'KO' if tick==119 else 'live'
        if damage:
            shown=hit(major=damage>=18,transition=result=='KO')
            assert shown == (mode=='full' and tick==35)
        timeline.append((tick,command,pose(red),pose(white),pose(cam),damage,result))
    return timeline


try:
    for key in saved:
        driver.set_editor_property(key,False)
    step(reset=True)
    assert not hit(False,False) and not hit(True,False) and not hit(trade=True)
    assert hit(left=False) and field('PortraitSide')==-1
    now=g.get_time_seconds(world)
    assert .27<field('PortraitUntil')-now<.29
    assert abs(field('NextPortrait')-now-15)<.01
    assert not hit(False) and not hit(), 'second contact must cancel without requeue'
    step(reset=True)
    assert hit() and not hit(transition=True)
    step(reset=True)
    assert hit()
    driver.set_editor_property('PortraitUntil',now-.01)
    step()
    assert not panel.is_visible()
    step(reset=True)
    assert hit()
    driver.set_editor_property('ReducedMotion',True)
    step()
    assert not panel.is_visible()
    clock=g.get_global_time_dilation(world)
    base=replay('full')
    assert base==replay('reduced')==replay('off')
    assert clock==g.get_global_time_dilation(world)
    results={'identical_ticks':len(base),'modes':3,'duration_ms':280,
             'digest':hashlib.sha256(json.dumps(base).encode()).hexdigest()}
finally:
    for k,v in saved.items():
        driver.set_editor_property(k,v)
    step(reset=True)
u.log('[XOX] Reactions passed '+str(results))
