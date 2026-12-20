"""Run in FootworkDrill PIE. Project the standing and ground pose envelopes in camera space."""
import math
import itertools
import unreal as u

w = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
assert w and w.get_name().endswith('FootworkDrill')
g = u.GameplayStatics
driver, = g.get_all_actors_with_tag(w, 'FootworkDriver')
red, white, cam = [driver.get_editor_property(k) for k in ('RedFighter','WhiteFighter','DrillCamera')]


def frame(x, y, dx, dy, ground=False, snap=True):
    for actor, sign in ((red,-1), (white,1)):
        actor.set_actor_location(u.Vector(x+sign*dx/2,y+sign*dy/2,82.65),False,True)
    driver.set_editor_property('GroundView',ground)
    driver.call_method('FramePair',(1/60,snap))
    return driver.get_editor_property('Retraction')


def project(p):
    q = cam.get_actor_transform().inverse_transform_location(p)
    assert q.x>0, q
    half = q.x*math.tan(math.radians(cam.camera_component.field_of_view/2))
    return .5+.5*q.y/half, .5-.5*q.z/(half*9/16)


def margins(ground):
    # Ground fixtures use a wider horizontal envelope in place of future paired clips.
    width, depth, height = (80,36,84) if ground else (43,28,170)
    points=[]
    for f in [red,white]:
        loc=f.get_actor_location()
        for dx,dy,z in itertools.product([-width,width],[-depth,depth],[0,height]):
            points.append(project(u.Vector(loc.x+dx,loc.y+dy,z)))
    return tuple(min(min(v,1-v) for v in vals) for vals in zip(*points))


def check():
    report={}
    for ground in [False,True]:
        cases=[]
        for span in [60,61,90,224,360,480,540,600]:
            for y in [-270,0,270]:
                # Exactly 6 m exercises the lens at the rope planes, beyond legal footwork.
                for x in {0,max(0,270-span/2),min(0,span/2-270)}:
                    frame(x,y,-span,0,ground)
                    h,v=margins(ground)
                    assert h>=.10 and v>=.05,(x,y,span,ground,h,v)
                    cases.append((h,v))
        report['ground' if ground else 'standing']=[len(cases),*[round(min(v),4) for v in zip(*cases)]]
    frame(0,0,-224,0)
    start=cam.get_actor_rotation().yaw
    for span in (-61,-60,-5,0,5,60,61,224):
        frame(0,0,span,0,False,False)
        assert abs(cam.get_actor_rotation().yaw-start)<.1
    assert project(red.get_actor_location())[0]>.5
    assert frame(0,-216,-224,0)>0, 'expected foreground rope hit'
    for ticks in range(1,19):
        if frame(0,90,-224,0,False,False)==0:
            break
    assert driver.get_editor_property('Retraction')==0
    report['clear_ms']=round(ticks*1000/60)
    frame(0,0,-224,0)
    prev=cam.get_actor_rotation().yaw
    for i in range(1,361):
        theta=math.radians(i)
        frame(0,0,-224*math.cos(theta),224*math.sin(theta),False,False)
        yaw=cam.get_actor_rotation().yaw
        assert abs((yaw-prev+180)%360-180)<2
        assert project(red.get_actor_location())[0]<.5<project(white.get_actor_location())[0]
        prev=yaw
    report['orbit_degrees']=360
    return report


try:
    results=check()
finally:
    driver.set_editor_property('GroundView',False)
    driver.call_method('StepFootwork',(0.,0.,0.,True))
u.log('[XOX] Camera passed '+str(results))
