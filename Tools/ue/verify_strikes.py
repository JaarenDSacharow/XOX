"""Run in FootworkDrill PIE. Synchronous fixtures keep the live hurt components still."""
from pathlib import Path
import runpy
import unreal as u

world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
dr, = u.GameplayStatics.get_all_actors_with_tag(world,'FootworkDriver')
assert dr.is_actor_tick_enabled(), 'Wait for socket verification to finish'
moves = runpy.run_path(str(Path(__file__).with_name('strike_moves.py')))['moves']
f = dr.get_editor_property
red, white = f('RedFighter'),f('WhiteFighter')
results = {}


def call(event,*args):
    dr.call_method(event,args)


def distance(d):
    red.set_actor_location(u.Vector(-112+d,0,82.65),False,True)


def reset(d=95):
    call('RestartFight')
    distance(d)


def step(n):
    for _ in range(n):
        call('FightStep',0.,0.)


def check(label, ok):
    if not ok:
        observed = {k:f('Red'+k) for k in 'Move Age Hits Region Damage Stamina Pending Chain'.split()}
        raise AssertionError((label,observed,f('WhiteHits'),f('CallCount')))
    results[label] = True


def one_two(counter=False):
    reset()
    call('RedPress',1,False)
    step(11)
    call('RedPress',2,False)
    call('RedPress',3,False)
    step(6)
    check('buffer waits',f('RedMove')==1 and f('RedPending')==2)
    step(1)
    check('six ticks early',f('RedMove')==2 and f('RedAge')==1)
    step(20)
    if counter:
        call('WhitePress',3,False)
    step(8)
    check('two clean',f('RedHits')==2 and f('RedChain')==2 and f('RedDamage')==19)


try:
    for i,m in moves.items():
        for low in [False,True]:
            reset([95,100,95,143,162][i-1])
            call('RedPress',i,low)
            step(m.startup)
            check(m.name+' windup',f('RedHits')==0 and f('RedStamina')==100-m.cost)
            step(m.active+m.recovery)
            expected = ([2,3] if i<=3 else [4,5,6,7]) if low else [1,2]
            check(m.name+(' low' if low else ' high'),f('RedHits')==1 and f('RedDamage')==m.damage
                  and f('RedRegion') in expected and not f('RedMove') and f('RedCommits')==1)
    # Equal sweep times must choose the head first. Restore the live binding.
    reset(100)
    torso = f('WhiteTorsoBox')
    try:
        dr.set_editor_property('WhiteTorsoBox',f('WhiteHeadBox'))
        call('RedPress',2,False)
        step(16)
        check('overlap tie',f('RedRegion')==1 and f('RedHits')==1 and f('RedDamage')==13)
    finally:
        dr.set_editor_property('WhiteTorsoBox',torso)
    reset()
    call('RedPress',1,False)
    step(8)
    distance(150)
    step(15)
    check('escape after commitment',not f('RedHits') and not f('RedMove') and f('RedStamina')==95)
    reset()
    call('RedPress',1,False)
    step(10)
    call('RedPress',2,False)
    step(24)
    check('seven ticks early',f('RedCommits')==1 and not f('RedPending'))
    reset()
    call('RedPress',1,False)
    call('WhitePress',1,False)
    step(11)
    check('trade',f('RedHits')==f('WhiteHits')==1 and f('RedLastTick')==f('WhiteLastTick'))
    reset()
    for _ in range(6):
        call('RedPress',5,False)
        step(59)
    check('exhausted',f('RedCommits')==5 and f('RedStamina')==5 and not f('RedPending'))
    for hz in [30,60,120]:
        reset()
        call('RedPress',1,False)
        for _ in range(hz):
            call('FightFrame',0.,0.,1/hz,False)
        check(str(hz)+' Hz',f('FightTick')==60 and f('RedHits')==1 and f('RedStamina')==95)
    one_two()
    step(40)
    check('no auto finisher',f('RedCommits')==2 and not f('CallCount') and not f('RedChain'))
    one_two(counter=True)
    call('RedPress',3,False)
    step(1)
    check('commit cue',f('CallCount')==1 and f('RedDamage')==19 and f('CallClip').duration>0)
    step(42)
    check('counter hook',f('WhiteHits')==1 and f('WhiteRegion')==1)
    check('interrupted',not f('RedChain') and f('RedDamage')==19 and f('CallCount')==1)
    one_two()
    call('RedPress',3,False)
    step(40)
    check('finisher',f('RedHits')==3 and f('RedDamage')==38 and f('CallCount')==1)
    call('RequestCall')
    check('call cooldown',f('CallCount')==1)
finally:
    call('RestartFight')
