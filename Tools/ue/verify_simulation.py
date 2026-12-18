"""Run in FootworkDrill PIE. Replay fixed input ticks, then exercise boundary events."""
from pathlib import Path
import json
import unreal as u

world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
driver, = u.GameplayStatics.get_all_actors_with_tag(world,'FootworkDriver')
f = driver.get_editor_property
red,white = f('RedFighter'),f('WhiteFighter')
results = {}


def call(name,*args):
    driver.call_method(name,args)


def step(n,advance=0.):
    for _ in range(n):
        call('FightStep',advance,0.)


def reset(distance=224):
    call('RestartFight')
    red.set_actor_location(u.Vector(distance-112,0,82.65),False,True)


def hit(side,zone,amount,clean=True):
    call(side+'Trauma',zone,float(amount),clean)


def exchange():
    reset(96)
    commands = {0:('Red',1,False),13:('Red',2,False),60:('White',2,True)}
    trace = []
    for tick in range(100):
        if tick in commands:
            side,i,low = commands[tick]
            call(side+'Press',i,low)
        step(1)
        row = dict(tick=tick,command=commands.get(tick))
        for side in ['Red','White']:
            row[side] = {k:round(f(side+k),5) for k in
                         'Move Age Contact Dealt Stamina HeadHP BodyHP LeftHP RightHP'.split()}
        trace.append(row)
    assert f('RedHits')==2 and f('WhiteHits')==1 and f('RedBodyHP')==87
    return trace


def fatigue():
    reset()
    hit('Red',2,80)
    call('RedPress',1,False)
    step(23+60)
    assert f('RedStamina')==15 and f('RedHits')==0
    step(60)
    assert abs(f('RedStamina')-27)<1e-5
    for reserve,power in [(25,6),(24,4.8)]:
        reset(95)
        hit('Red',3,100-reserve)
        call('RedPress',1,False)
        step(11)
        assert abs(f('RedDealt')-power)<1e-5 and f('RedStamina')==reserve-5
    results['fatigue'] = [20,15,27]


def movement():
    for zone,leg,other in [(4,'LeftHP','RightHP'),(7,'RightHP','LeftHP')]:
        reset()
        hit('Red',zone,60)
        step(1,1.)
        a = red.get_actor_location().x
        hit('Red',zone,1)
        step(1,1.)
        assert abs((112-a)*60-220)<.01 and abs((a-red.get_actor_location().x)*60-165)<.01
        assert f('Red'+leg)==39 and f('Red'+other)==100 and f('RedHeadHP')==100
    results['speeds'] = [220,165]


def reaction():
    reset()
    hit('White',1,17)
    call('ResolveOutcome')
    assert not f('WhiteStunned') and f('WhiteMajorCount')==0
    hit('White',1,53,False)
    call('ResolveOutcome')
    call('WhitePress',5,False)
    step(2)
    hit('White',1,18)
    call('ResolveOutcome')
    call('ResolveOutcome')
    assert f('WhiteHeadHP')==12 and f('WhiteMajorCount')==1 and f('WhiteStunLeft')==24
    assert white.mesh.is_simulating_physics('head') and not white.mesh.is_simulating_physics('pelvis')
    assert not white.mesh.is_simulating_physics('hand_l') and not f('WhiteMove')
    call('WhitePress',1,False)
    step(23)
    assert f('WhiteStunned') and f('WhiteStunLeft')==1 and not f('WhiteMove')
    step(1)
    assert not f('WhiteStunned') and not white.mesh.is_simulating_physics('head')
    assert not f('WhitePending') and f('WhiteHits')==0
    results['stun'] = 24


def stoppage():
    for zone,result in [(1,1),(2,4)]:
        reset()
        call('NotifyImpact',True,True,False,False,True)
        hit('White',zone,120)
        call('ResolveOutcome')
        assert f('Outcome')==result and f('WhiteFallen') and not f('PortraitUntil')
        assert white.mesh.is_simulating_physics('pelvis') and not red.mesh.is_simulating_physics('pelvis')
        hit('Red',1,120)
        call('RedPress',1,False)
        step(60)
        call('ResolveOutcome')
        assert f('Stops')==1 and f('RedHeadHP')==100 and not f('RedPending') and not f('FightTick')
    # Set both fighters to five head points. Find a range where both
    # crosses contact the head in the same tick of the current idle pose.
    for distance in (90,95,100,105,110,85,80):
        reset(distance)
        for side in ('Red','White'):
            hit(side,1,95,False)
            call(side+'Press',2,False)
        step(16)
        if f('Outcome')==3:
            break
    assert f('RedLastTick')==f('WhiteLastTick') and f('RedRegion')==f('WhiteRegion')==1
    assert f('Outcome')==3 and f('Stops')==1 and f('WhiteFallen') and f('RedFallen')
    reset()
    for actor in (red,white):
        assert not actor.mesh.is_simulating_physics('pelvis')
        assert actor.mesh.get_attach_parent()==actor.capsule_component
        assert abs(actor.mesh.relative_location.z+82.5)<.01
        assert actor.capsule_component.get_collision_enabled()==u.CollisionEnabled.QUERY_AND_PHYSICS
    results['outcomes'] = ['KO','TKO','draw','reset']


try:
    trace = exchange()
    assert trace==exchange()
    folder = Path(__file__).parent/'work'
    folder.mkdir(exist_ok=True)
    (folder/'phase5_exchange.json').write_text(json.dumps(trace,indent=2))
    results['replayed_ticks'] = len(trace)
    fatigue()
    movement()
    reaction()
    stoppage()
finally:
    reset()
