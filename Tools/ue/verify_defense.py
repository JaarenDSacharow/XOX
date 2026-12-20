"""Run synchronously in FootworkDrill PIE with inputs released.
Use live volumes and determine first contact from the current idle pose.
"""
from pathlib import Path
import runpy
import unreal as u

world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
driver, = u.GameplayStatics.get_all_actors_with_tag(world,'FootworkDriver')
f = driver.get_editor_property
red = f('RedFighter')
moves = runpy.run_path(str(Path(__file__).with_name('strike_moves.py')))['moves']
results = {}


def call(name,*args):
    driver.call_method(name,args)


def gap(d):
    red.set_actor_location(u.Vector(-112+d,0,82.65),False,True)


def reset(d=95):
    call('RestartFight')
    gap(d)


def step(n,side=0.):
    for _ in range(n):
        call('FightStep',0.,side)


def strike(i,low,d):
    reset(d)
    call('RedPress',i,low)


def coverage(i,m,low):
    # Test actual regional hits. A high strike can brush a shoulder first.
    candidates = [95,90,98,80,85,75,70,100,105,110,115,120] if i<=3 else list(range(m.reach-10,m.reach-49,-2))
    for d in candidates:
        strike(i,low,d)
        step(m.startup+m.active)
        region = f('RedRegion')
        if (not low and region==1) or (low and region in ([2,3] if i<=3 else [4,5,6,7])):
            break
    else:
        raise AssertionError(('no matching contact',i,low))
    first = f('RedLastTick')
    level = 2 if low else 1
    for lead,cover,blocks in [(2,level,True),(1,level,False),(3,3-level,False)]:
        strike(i,low,d)
        step(first-lead)
        call('WhiteDefend',cover,0)
        step(lead+1)
        assert f('RedRegion')==region and f('RedBlocked')==blocks,(i,low,lead,region,f('RedRegion'))
        assert abs(f('RedNetDamage')-m.damage*(.1 if blocks else 1.))<1e-6
        cost = (m.damage+1)//2 if blocks else 0
        drain = f('RedDealt') if region in (2,3) else 0.
        assert abs(f('WhiteStamina')-(100-cost-drain))<1e-5
        assert f('RedChain')==int(not blocks)
        if blocks:
            assert not f('PortraitUntil')
            step(m.startup+m.active-first)
            assert f('RedHits')==1 and f('WhiteBlocks')==1
    return first


def check_guards():
    for i,m in moves.items():
        for low in (False,True):
            coverage(i,m,low)
    results['guard_cases'] = 30
    reset()
    call('WhiteDefend',1,0)
    step(3)
    call('WhiteDefend',2,0)
    step(1)
    assert f('WhiteCoverAge')==1
    call('WhiteDefend',0,0)
    step(1)
    assert not f('WhiteCover')
    call('RedPress',2,False)
    step(1)
    call('RedDefend',1,1)
    step(2)
    assert not f('RedCover') and not f('RedSlipAge')
    reset()
    call('RedDefend',1,0)
    call('RedPress',1,False)
    step(3)
    call('RedDefend',0,0)
    step(8)
    assert not f('RedCommits')
    reset(220)
    for _ in range(5):
        call('WhitePress',5,False)
        step(59)
    assert f('WhiteStamina')==5
    gap(95)
    call('WhiteDefend',2,0)
    call('RedPress',2,True)
    step(16)
    assert f('WhiteStamina')==0 and f('RedBlocked') and abs(f('RedNetDamage')-1.3)<1e-6
    assert f('WhiteBreakUntil')==f('RedLastTick')+31
    while f('FightTick')<f('WhiteBreakUntil'):
        step(1)
        assert not f('WhiteCover')
    step(40)
    assert f('WhiteCover')==2
    results['break_lockout'] = 30


def check_slips():
    for direction in (-1,1):
        reset()
        before = f('WhiteHeadBox').get_world_location()
        call('WhiteDefend',0,direction)
        step(5)
        delta = f('WhiteHeadBox').get_world_location()-before
        assert delta.y*direction>28 and f('WhiteStamina')==94
        step(7)
        assert f('WhiteSlipAge')==12
        step(12)
        assert not f('WhiteSlipAge') and (f('WhiteHeadBox').get_world_location()-before).length()<.01
    for d in [95,90,98,85,80]:
        regions = []
        for i in [2,3]:
            strike(i,False,d)
            step(moves[i].startup-4)
            call('WhiteDefend',0,1)
            step(4+moves[i].active)
            regions.append(f('RedRegion'))
        if regions==[0,1]:
            break
    assert regions==[0,1],regions
    results['slip_cm'] = d
    reset()
    start = f('RedHeadBox').get_world_location()
    step(8,1.)
    assert (f('RedHeadBox').get_world_location()-start).length()>15
    for late in (0,1):
        reset(150)
        call('WhitePress',1,False)
        step(14+late)
        gap(90)
        call('RedPress',1,False)
        step(9)
        assert f('WhiteHits')==0 and f('RedHits')==1
        assert f('RedCounters')==1-late and f('RedNetDamage')==6
        step(25)
        assert f('RedCommits')==1
    results['counter_ticks'] = [22,23]


try:
    check_guards()
    check_slips()
finally:
    call('RestartFight')
