"""FootworkDrill PIE. Run synchronously with keys released and the default seed."""
import unreal as u

world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
driver, = u.GameplayStatics.get_all_actors_with_tag(world, 'FootworkDriver')
f = driver.get_editor_property
white, red = f('WhiteFighter'), f('RedFighter')
results = {}


def call(event, *args):
    driver.call_method(event, args)


def step(n=1, side=0.):
    for _ in range(n):
        call('FightStep', 0., side)


def reset(mode):
    call('SelectPartner', mode)
    call('RestartFight')
    assert f('PartnerMode') == mode and f('ReplayIndex') == f('Decisions') == 0
    assert not f('VisibleFight') and not f('VisibleSelf')


def loop():
    call('RestartFight')
    assert f('PartnerMode') == 2 and f('ReplayIndex') == 0
    trace = []
    for tick in range(48):
        step()
        pos = white.get_actor_location()
        trace.append((f('WhiteMove'), f('WhiteCommits'), pos.x, pos.y))
        assert f('ReplayIndex') == (tick + 1) % 48
    assert trace[2][0] == 0 and trace[3][0] == 1 and trace[-1][1] == 1
    assert trace[-1][3] > 30.
    return trace


def observe(mode, delay, jab):
    reset(mode)
    red.set_actor_location(u.Vector(28, 0, 82.65), False, True)
    if jab:
        call('RedPress', 1, False)
        assert f('RedPending') and not f('RedMove')
    step(delay)
    assert f('Decisions') == 0 and white.get_actor_location().x == -112.
    step()
    assert f('Decisions') == 1 and f('SeenTick') == 0 and f('LastDecision') == delay
    fields = 'BotRoll BotAttack BotGuard BotSlip BotGrab WhiteForward WhiteCircle'.split()
    first = tuple(map(f, fields))
    step(5)
    assert f('Decisions') == 1
    step()
    assert f('Decisions') == 2 and f('SeenTick') == 6
    return first, tuple(map(f, fields))


try:
    reset(1)
    step(3)
    call('RedPress', 1, False)
    step()
    call('RedPress', 5, True)  # illegal during jab startup, still captured
    step(34)
    step(10, 1.)
    assert f('RecordCount') == 48 and f('RecordedEdges')[4].x == -5
    reset(2)
    assert loop() == loop()
    results['identical_ticks'] = 48
    call('RestartFight')
    step(2)
    call('WhitePress', 1, False)
    assert f('WhitePending')
    call('SelectPartner', 0)
    step(60)
    assert not f('WhiteCommits') and not f('WhiteCircle') and not f('WhitePending')
    reset(1)
    call('RedDefend', 2, -1)
    step()
    call('RedDefend', 0, 0)
    step(40)
    call('PairCommand', 1, 1)
    step()
    reset(2)
    red.set_actor_location(u.Vector(-22, 0, 82.65), False, True)
    step()
    assert f('WhiteGuardIntent') == 2 and f('WhiteSlipDir') == -1
    step(41)
    assert f('Lead') == 2 and f('PairPhase') == 1
    reset(1)
    step(600)
    assert f('RecordCount') == 600
    call('FightFrame', 0., 0., 3.5 / 60., False)
    assert abs(f('TickCredit') - .5) < .00001
    assert f('PartnerMode') == 2 and f('ReplayIndex') == 3 and len(f('RecordedAxes')) == 600
    results['limit'] = 600
    for mode, delay in enumerate((24, 16, 10), 3):
        quiet = observe(mode, delay, False)
        jab = observe(mode, delay, True)
        assert jab == observe(mode, delay, True)
        assert quiet[0] == jab[0] and quiet[1][2] == 0 and jab[1][2] == 1
        reset(mode)
        white.set_actor_location(u.Vector(-270, 0, 82.65), False, True)
        red.set_actor_location(u.Vector(-180, 0, 82.65), False, True)
        call('WhiteTrauma', 2, 98., True)
        assert f('WhiteStamina') == 2.
        for tick in range(300):
            step()
            p = white.get_actor_location()
            assert max(abs(p.x), abs(p.y)) <= 270.001 and f('WhiteStamina') >= 0.
            if tick == delay:
                assert p.x > -270. and not f('WhiteCommits') and not f('PairPhase')
        results[str(delay)] = 'delay, seed, guard and escape passed'
finally:
    reset(0)
