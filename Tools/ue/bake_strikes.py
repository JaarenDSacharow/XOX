"""Bake the drill-only motion atlas and sample its active sockets in mesh space."""
import json
import math
import runpy
from pathlib import Path
import unreal as u

folder = Path(__file__).parent
data = runpy.run_path(str(folder/'strike_moves.py'))
moves, start_frame = data['moves'], data['start_frame']
lib = u.EditorAssetLibrary
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
driver, = u.GameplayStatics.get_all_actors_with_tag(world,'FootworkDriver')
mesh = driver.get_editor_property('RedFighter').mesh
opts = u.AnimPoseEvaluationOptions()
opts.should_retarget = False
opts.optional_skeletal_mesh = mesh.skeletal_mesh_asset
A = u.AnimPoseExtensions
cs = u.AnimPoseSpaces.WORLD
bones = [str(mesh.get_bone_name(i)) for i in range(mesh.get_num_bones())]


def source(name):
    return lib.load_asset('/Game/Characters/_Shared/Anims/Mocap/A_Mocap_'+name)


def sample(clip, frame):
    return A.get_anim_pose_at_time(clip,frame/60,opts)


def smooth(x):
    x = max(0.,min(1.,x))
    return x*x*(3-2*x)


def aim(pose, local, bone, origin, tip, target, weight):
    # Swing the bone in component space while preserving twist.
    a, b = (tip-origin).normal(), (target-origin).normal()
    v = a.cross(b)
    q = u.Quat(v.x,v.y,v.z,1+a.dot(b)).normalized()
    parent = A.get_bone_pose(pose,mesh.get_parent_bone(bone),cs).rotation
    r = local[bone].rotation
    local[bone].rotation = r.slerp_quat(parent.inversed()*q*parent*r,weight)


idle = sample(source('FightingIdle'),0)
base = {b:A.get_bone_pose(idle,b) for b in bones}


def key(i,m,low,t,clip):
    # Peak near the center of the active window. Blend both ends into guard.
    peak = m.startup + (m.active+1)//2
    dt = t-peak
    # Keep the hand chambered until the first active sweep.
    if i in (1,2):
        dt -= (5 if i==1 else 6)*min(1., max(0.,-dt/2))*smooth(t/m.startup)
    power = smooth(t/(m.startup*.78))*smooth((m.length-t)/(m.recovery*.78))
    weight = smooth(1-abs(dt)/(peak if dt<0 else m.recovery*.73))
    pose = sample(clip,max(0,m.peak+dt*(1.25 if dt<0 else .85)))
    local = {b:A.get_bone_pose(pose,b) for b in bones}
    opts.should_retarget = True
    pose = sample(clip,max(0,m.peak+dt*(1.25 if dt<0 else .85)))
    opts.should_retarget = False
    side = m.socket[-1]
    leg = 'foot' in m.socket
    joint = ('thigh_' if leg else 'upperarm_')+side
    pos = lambda b:A.get_bone_pose(pose,b,cs).translation
    tip = A.get_socket_pose(pose,m.socket,cs).translation
    # Root is unscaled. Pelvis translations would be rescaled by the skeleton.
    offset = u.Vector([0,0,0,-6,20][i-1],[-11,19,-16,16,9][i-1],0)*weight
    local['root'].translation = local['root'].translation + offset
    height = (48 if leg else 99) if low else (173 if leg else 160)
    target = u.Vector(0,m.reach,height)-offset
    if leg:
        target.x = max(-58.,min(58.,dt*(13 if side=='r' else -13)))
    if i == 3:
        # Fold the elbow, then arc the bent arm across the center line.
        elbow = pos('lowerarm_l')
        direction = u.Vector(-.95,.31,.12).normal()
        aim(pose,local,'lowerarm_l',elbow,tip,elbow+direction,weight)
        tip = elbow+((tip-elbow).normal()*(1-weight)+direction*weight).normal()*(tip-elbow).length()
        target.x = max(-30.,min(50.,-dt*16))
    aim(pose,local,joint,pos(joint),tip,target,max(weight,power) if i != 3 else weight)
    for b,tr in local.items():
        tr.translation = base[b].translation*(1-power)+tr.translation*power
        tr.rotation = base[b].rotation.slerp_quat(tr.rotation,power)
    return local


path = '/Game/Combat/A_DrillStrikes'
atlas = lib.load_asset(path) if lib.does_asset_exist(path) else None
if not globals().get('sample_only'):
    frames = [base]*642
    for i,m in moves.items():
        clip = source(m.source)
        for low in (False,True):
            for t in range(m.length):
                frames[start_frame(i,low)+t] = key(i,m,low,t,clip)
    if not atlas:
        factory = u.AnimSequenceFactory()
        factory.target_skeleton = source('FightingIdle').get_editor_property('skeleton')
        atlas = u.AssetToolsHelpers.get_asset_tools().create_asset('A_DrillStrikes','/Game/Combat',u.AnimSequence,factory)
    atlas.set_editor_property('allow_frame_stripping',False)
    # Editor compresses new sequences at 30 samples/sec. Store one key per
    # simulation tick and address by frame at runtime (60 seeks/sec).
    ctrl = atlas.get_editor_property('controller')
    ctrl.open_bracket('Drill strikes',False)
    try:
        ctrl.remove_all_bone_tracks(False)
        ctrl.set_frame_rate(u.FrameRate(30,1),False)
        ctrl.set_number_of_frames(u.FrameNumber(len(frames)-1),False)
        for bone in bones:
            ctrl.add_bone_track(bone,False)
            tracks = [[getattr(f[bone],k) for f in frames] for k in ('translation','rotation','scale3d')]
            assert ctrl.set_bone_track_keys(bone,*tracks,False),bone
    finally:
        ctrl.close_bracket(False)
    assert lib.save_loaded_asset(atlas,False)

opts.should_retarget = True
samples = {}
for i,m in moves.items():
    for low in (False,True):
        points = []
        for t in range(m.startup,m.startup+m.active+1):
            p = sample(atlas,2*(start_frame(i,low)+t))
            v = A.get_socket_pose(p,m.socket,cs).translation
            assert v.length() > 1
            points.append([round(x,3) for x in (v.x,v.y,v.z)])
        samples[m.name+('Low' if low else '')] = points
(folder/'strike_paths.json').write_text(json.dumps(samples,indent=1)+'\n')
