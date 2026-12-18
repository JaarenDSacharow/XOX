"""Run in FootworkDrill PIE with keys released. Exercise the paired timeline."""
import unreal as u

world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
driver, = u.GameplayStatics.get_all_actors_with_tag(world,'FootworkDriver')
f = driver.get_editor_property
red,white = f('RedFighter'),f('WhiteFighter')
results = {}


def call(event,*args):
    driver.call_method(event,args)


def step(n):
    for _ in range(n):
        call('FightStep',0.,0.)


def command(side,action,n=1):
    call('PairCommand',side,action)
    step(n)


def reset(d=90):
    call('RestartFight')
    red.set_actor_location(u.Vector(-112+d,0,82.65),False,True)


def phase(expected):
    assert f('PairPhase')==expected,(expected,f('PairPhase'),f('PairAge'),f('Lead'))
    assert f('RedPaired')==f('WhitePaired')==bool(expected)
    assert bool(f('PairID'))==bool(expected)
    assert f('GroundView')==(expected in (4,5,6,7,9))
    if not expected:
        assert not any(f(k) for k in ('Lead','HoldSlot','Progress','RedAction','WhiteAction'))


def setup(stage,side=1):
    reset()
    command(side,1,1 if stage==1 else 12)
    if stage in (3,4,5,6,7,9):
        command(side,2,1 if stage==3 else 15)
    if stage==5:
        command(3-side,1)
    if stage==6:
        command(side,1)
    if stage in (7,8):
        command(side,3)
    if stage==9:
        command(side,4)
    phase(stage)


def entry():
    reset(95)
    command(1,1,11)
    phase(1)
    command(2,1)
    phase(0)
    assert f('RedLag')==18 and f('RedStamina')==90
    call('RedPress',1,False)
    step(18)
    assert not f('RedLag') and not f('RedCommits')
    reset(96)
    command(1,1)
    phase(0)
    assert f('RedLag')==18
    reset()
    red.set_actor_rotation(u.Rotator(yaw=100),False)
    command(1,1)
    phase(0)
    reset()
    call('RedTrauma',2,91.,True)
    command(1,1)
    phase(0)
    assert f('RedStamina')==9
    reset()
    call('WhitePress',1,False)
    step(2)
    command(1,1)
    phase(0)
    reset()
    command(1,1,11)
    red.set_actor_location(u.Vector(-10,0,82.65),False,True)
    step(1)
    phase(0)
    reset()
    for actor,x in [(red,-210),(white,-270)]:
        actor.set_actor_location(u.Vector(x,0,82.65),False,True)
    command(1,1)
    phase(0)
    assert f('RedLag')==18 and red.get_actor_location().x==-210 and white.get_actor_location().x==-270
    results['entry'] = ['late denial','recovery','range','facing','energy','busy','lost alignment','wall']


def ground():
    for side in (1,2):
        setup(2,side)
        ident = f('PairID')
        command(3-side,3,13)
        phase(0)
        setup(3,side)
        step(13)
        call(('White' if side==1 else 'Red')+'Defend',2,0)
        step(1)
        phase(2)
        assert f('PairID')!=ident
        setup(4,side)
        assert f('Lead')==side and f(('Red' if side==1 else 'White')+'Stamina')==75
        command(3-side,1,14)
        call(('Red' if side==1 else 'White')+'Defend',1,0)
        step(1)
        phase(4)
        assert f('Lead')==side
        call(('Red' if side==1 else 'White')+'Defend',0,0)
        command(3-side,1,15)
        assert f('Lead')==3-side
        command(side,3,28)
        phase(0)
        setup(6,side)
        step(39)
        assert f('Progress')==40
        call(('White' if side==1 else 'Red')+'Defend',1,0)
        step(19)
        assert f('Progress')==2
        step(1)
        phase(4)
        assert f('WhiteBodyHP')==f('RedBodyHP')==100
        setup(6,side)
        step(118)
        assert not f('Outcome') and f('Progress')==119
        step(1)
        phase(0)
        command(side,1,10)
        assert f('Outcome')==5+side and f('Stops')==1
    results['submission'] = ['40 - 20x2','120 both roles']
    results['transitions'] = ['break','stuff','take down','deny sweep','reverse','stand']


def interruptions():
    for stage in range(1,10):
        for end in ('RestartFight','ReleasePair','KO','stun'):
            setup(stage)
            if end in ('KO','stun'):
                call('WhiteTrauma',1,100. if end=='KO' else 18.,True)
                call('ResolveOutcome')
                assert f('Outcome')==int(end=='KO')
            else:
                call(end)
            phase(0)
    results['cleanup_cases'] = 36


try:
    entry()
    ground()
    interruptions()
finally:
    reset(224)
