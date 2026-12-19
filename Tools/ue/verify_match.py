"""Run synchronously in FootworkDrill PIE. Only writes a dedicated test SaveGame."""
import unreal as u

world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
g = u.GameplayStatics
driver, = g.get_all_actors_with_tag(world, 'FootworkDriver')
f = driver.get_editor_property
red = f('RedFighter')
results = {}
slot = 'XOX_Phase8_Test'
original = f('ResultSlot')


def call(event, *args):
    driver.call_method(event, args)


def ticks(n):
    while n > 0:
        call('FightFrame', 0., 0., min(n, 60) / 60., False)
        n -= 60


def start():
    call('SelectPartner', 0)
    call('RestartFight')
    call('OpenBout', False)
    call('RedPress', 2, False)
    call('PairCommand', 1, 1)
    call('RedDefend', 1, 1)
    assert not any(f(k) for k in ('RedPending','RedAction','RedGuardIntent','RedSlipRequest'))
    ticks(179)
    assert f('MatchPhase') == 1 and not f('FightTick')
    ticks(1)
    assert f('MatchPhase') == 2 and f('ClockLeft') == 10800


def deliver():
    assert f('MatchPhase') == 4 and f('Stops') == 1
    before = f('FightTick')
    ticks(60)
    assert f('FightTick') == before
    call('ContinueStory')
    call('ContinueStory')
    assert f('Deliveries') == 1 and f('MatchPhase') == 5
    saved = g.load_game_from_slot(slot, 0).get_editor_property
    for key in ('BoutID', 'Winner', 'Method', 'RoundNumber', 'RedPoints', 'WhitePoints'):
        assert saved(key) == f(key), key
    assert saved('ElapsedTicks') == before
    return f('BoutID')


try:
    driver.set_editor_property('ResultSlot', slot)
    start()
    call('RedPress', 1, False)
    call('TogglePause')
    call('WhitePress', 2, False)
    assert not f('WhitePending')
    ticks(90)
    assert not f('RedPending') and f('ClockLeft') == 10800
    call('TogglePause')
    ticks(10791)
    assert not f('RedCommits')
    red.set_actor_location(u.Vector(-40, 0, 82.65), False, True)
    call('WhiteTrauma', 1, 95., True)
    call('RedPress', 1, False)
    ticks(8)
    assert f('ClockLeft') == 1 and not f('Outcome')
    ticks(1)
    assert f('Outcome') == 1 and f('Method') == 'KO' and f('RedPoints') == 0
    first = deliver()
    call('StartMatch')
    assert f('BoutID') != first and not f('Deliveries')
    results['bell'] = 'jab KO on tick 10800, one saved result and fresh replay ID'

    start()
    red.set_actor_location(u.Vector(-22, 0, 82.65), False, True)
    for action, duration in [(1, 12), (2, 15), (1, 120)]:
        call('PairCommand', 1, action)
        ticks(duration)
    assert f('Outcome') == 6 and f('Method') == 'SUBMISSION' and not f('PairPhase')
    deliver()
    results['ground'] = f('FightTick')

    start()
    for index in range(3):
        ticks(10800)
        assert f('RedPoints') == f('WhitePoints') == 10 * (index + 1)
        if index < 2:
            assert f('MatchPhase') == 3 and f('ClockLeft') == 1200
            ticks(1200)
    assert f('Winner') == 'DRAW' and f('FightTick') == 32400
    deliver()
    results['draw'] = '30-30'

    start()
    ticks(10799)
    call('WhiteTrauma', 2, 70., True)
    ticks(1)
    assert f('WhiteBodyHP') == 30. and abs(f('WhiteStamina') - 70.2) < .001, f('WhiteStamina')
    assert f('RedPoints') == 10 and f('WhitePoints') == 9
    ticks(1200)
    assert f('WhiteBodyHP') == 30. and f('RoundNumber') == 2 and f('WhiteStartHP') == 330.
    ticks(10800)
    assert f('RedPoints') == 20 and f('WhitePoints') == 19
    ticks(1200)
    ticks(10780)
    red.set_actor_location(u.Vector(-22, 0, 82.65), False, True)
    call('PairCommand', 1, 1)
    ticks(20)
    assert f('Winner') == 'RED' and f('RedPoints') == 30 and f('WhitePoints') == 28
    assert not f('PairPhase')
    deliver()
    results['decision'] = 'damage, even round, clinch control'

    start()
    ticks(10791)
    red.set_actor_location(u.Vector(-40, 0, 82.65), False, True)
    call('RedTrauma', 1, 6., True)
    call('RedPress', 1, False)
    ticks(9)
    assert f('RedClean') == 1 and f('WhitePoints') == 9
    results['clean'] = 'equal damage, one clean jab'
    call('RestartFight')
    call('RequestCall')
    call('NotifyImpact', True, True, False, False, True)
    call('FlushCall')
    assert not f('CallCount') and f('PortraitReady') == 900
    call('NotifyImpact', False, True, False, False, False)
    ticks(899)
    call('NotifyImpact', True, True, False, False, True)
    assert not f('PortraitUntil')
    ticks(1)
    call('NotifyImpact', True, True, False, False, True)
    assert f('PortraitReady') == 1800
    results['cues'] = 'reaction priority and 900 live ticks'
    call('RestartFight')
    panel, clip = f('PortraitPanel'), f('CallClip')
    try:
        driver.set_editor_property('PortraitPanel', None)
        driver.set_editor_property('CallClip', None)
        call('NotifyImpact', True, True, False, False, True)
        call('RequestCall')
        ticks(1)
        assert f('CaptionUntil') > f('FightTick') and not f('PortraitReady')
        ticks(59)
        assert f('FightTick') == 60 and f('CallCount') == 1
    finally:
        driver.set_editor_property('PortraitPanel', panel)
        driver.set_editor_property('CallClip', clip)
    settings = {key: f(key) for key in ('DisablePortraits', 'ReducedMotion')}
    try:
        traces = []
        for off, reduced in [(False, False), (True, False), (False, True)]:
            driver.set_editor_property('DisablePortraits', off)
            driver.set_editor_property('ReducedMotion', reduced)
            call('SelectPartner', 4)
            call('StartMatch')
            ticks(180)
            trace = []
            for _ in range(180):
                ticks(1)
                trace.append(tuple(f(k) for k in ('ClockLeft', 'RedHeadHP', 'RedBodyHP',
                                                   'WhiteStamina', 'WhiteMove', 'PairPhase', 'Outcome')))
            traces.append(trace)
        assert traces[0] == traces[1] == traces[2]
        results['presentation'] = 'missing art/audio, 180 live ticks of AI parity'
    finally:
        for key, value in settings.items():
            driver.set_editor_property(key, value)
finally:
    driver.set_editor_property('ResultSlot', original)
    call('SelectPartner', 0)
    call('RestartFight')
