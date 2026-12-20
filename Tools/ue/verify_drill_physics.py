"""Run in FootworkDrill PIE. Sample the actual KO for four game seconds.
Uses the same swing/twist decomposition, hinge conventions and 5 degree
tolerance as verify_physics.py, with the mesh reference pose as baseline.
"""
import json
import math
import runpy
from pathlib import Path
import unreal as u

folder = Path(__file__).parent
report = folder/'work'/'drill_physics.json'
report.parent.mkdir(exist_ok=True)
report.write_text('{}')
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
driver, = u.GameplayStatics.get_all_actors_with_tag(world,'FootworkDriver')
field = driver.get_editor_property
mesh = field('WhiteFighter').mesh
data = json.loads((folder/'out/physics_SK_C001_Body_Fight.json').read_text())
limits = runpy.run_path(str(folder/'build_physics_asset.py'))['FULL_LIMITS']
parents = {b:c['parent'] for b,c in data['constraints'].items()}
assert len(parents)==22 and mesh.skeletal_mesh_asset.get_editor_property('physics_asset').get_path_name()==data['physics_asset']
tip = {'lowerarm_'+s:'hand_'+s for s in 'lr'}
tip.update({'calf_'+s:'foot_'+s for s in 'lr'})
bind = {}
for i in range(mesh.get_num_bones()):
    b = mesh.get_bone_name(i)
    r = mesh.get_ref_pose_transform(i).rotation
    bind[str(b)] = bind[str(mesh.get_parent_bone(b))]*r if i else r
forward = u.Vector(0,1,0)


def violations():
    rotations = {b:mesh.get_socket_transform(b,u.RelativeTransformSpace.RTS_WORLD).rotation for b in bind}
    for child,parent in parents.items():
        reference = bind[parent].inversed()*bind[child]
        delta = reference.inversed()*rotations[parent].inversed()*rotations[child]
        twist = u.Quat(delta.x,0,0,delta.w).normalized()
        swing = delta*twist.inversed()
        angles = [math.degrees(2*math.atan2(abs(x),abs(y))) for x,y in
                  [(swing.z,swing.w),(swing.y,swing.w),(twist.x,twist.w)]]
        lim = limits[child]
        if lim[0]=='hinge':
            pos = mesh.get_socket_location
            axis = rotations[parent].rotate_vector(bind[parent].unrotate_vector(forward))
            if child.startswith('calf'):
                axis = axis * -1.
            lo = (pos(tip[child])-pos(child)).normal()
            up = (pos(child)-pos(parent)).normal()
            bend = math.degrees(math.atan2(lo.dot(axis),lo.dot(up)))
            if not -5 <= bend <= lim[1]+5 or angles[2]>10:
                yield child,[round(bend,2),round(angles[2],2)]
        elif any(a>bound+5 for a,bound in zip(angles,lim)):
            yield child,[round(a,2) for a in angles]


def call(event,*args):
    driver.call_method(event,args)


def sample(dt):
    try:
        global start
        if start is None:
            if u.GameplayStatics.get_time_seconds(world)-warmup < .8:
                return
            call('WhiteTrauma',1,100.,True)
            call('ResolveOutcome')
            start = u.GameplayStatics.get_time_seconds(world)
            return
        t = u.GameplayStatics.get_time_seconds(world)-start
        if t < .05:
            return
        for bone,angles in violations():
            results['violations'].setdefault(bone,[round(t,3),angles])
        results['frames'] += 1
        if t<4.:
            return
        results['pelvis_z'] = mesh.get_socket_location('pelvis').z
        results['simulating'] = mesh.is_simulating_physics('pelvis')
        results['stops'] = field('Stops')
    except Exception as error:
        results['error'] = str(error)
    u.unregister_slate_post_tick_callback(handle)
    settings.set_editor_property(prop,previous)
    report.write_text(json.dumps(results))
    call('RestartFight')


call('RestartFight')
results = {'frames':0,'joints':len(parents),'violations':{}}
settings = u.get_default_object(u.load_class(None,'/Script/UnrealEd.EditorPerformanceSettings'))
prop = 'bThrottleCPUWhenNotForeground'
previous = settings.get_editor_property(prop)
warmup = u.GameplayStatics.get_time_seconds(world)
start = None
handle = u.register_slate_post_tick_callback(sample)
settings.set_editor_property(prop,False)
