"""Bake high and low covers on Rin's fighting idle. Only the arms change."""
import unreal as u

lib = u.EditorAssetLibrary
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
driver, = u.GameplayStatics.get_all_actors_with_tag(world,'FootworkDriver')
mesh = driver.get_editor_property('RedFighter').mesh
idle = driver.get_editor_property('GuardLoop')
opts = u.AnimPoseEvaluationOptions()
opts.optional_skeletal_mesh = mesh.skeletal_mesh_asset
A = u.AnimPoseExtensions
opts.should_retarget = False
raw = A.get_anim_pose_at_time(idle,0.,opts)
opts.should_retarget = True
pose = A.get_anim_pose_at_time(idle,0.,opts)
bones = [str(mesh.get_bone_name(i)) for i in range(mesh.get_num_bones())]


def component(bone):
    return A.get_bone_pose(pose,bone,u.AnimPoseSpaces.WORLD)


def swing(a,b):
    a,b = a.normal(),b.normal()
    v = a.cross(b)
    return u.Quat(v.x,v.y,v.z,1+a.dot(b)).normalized()


def cover(low):
    local = {b:A.get_bone_pose(raw,b) for b in bones}
    for side,sign in [('l',1),('r',-1)]:
        upper,lower = [part+'_'+side for part in ('upperarm','lowerarm')]
        shoulder = component(upper).translation
        elbow = component(lower).translation
        fist = A.get_socket_pose(pose,'hit_fist_'+side,u.AnimPoseSpaces.WORLD).translation
        # Keep elbow tucked and direct the wrapped knuckles towards the cheek or ribs.
        elbow_goal = u.Vector(sign*17,13 if low else 22,100 if low else 117)
        target = u.Vector(sign*10-3,23 if low else 18,117 if low else 155)
        q = swing(elbow-shoulder,elbow_goal-shoulder)
        parent = component(mesh.get_parent_bone(upper)).rotation
        local[upper].rotation = parent.inversed()*q*component(upper).rotation
        new_elbow = shoulder + q.rotate_vector(elbow-shoulder)
        r = swing(fist-elbow,target-new_elbow)
        local[lower].rotation = (q*component(upper).rotation).inversed()*r*component(lower).rotation
    return local


path = '/Game/Combat/A_DrillDefense'
if lib.does_asset_exist(path):
    atlas = lib.load_asset(path)
else:
    factory = u.AnimSequenceFactory()
    factory.target_skeleton = idle.get_editor_property('skeleton')
    atlas = u.AssetToolsHelpers.get_asset_tools().create_asset('A_DrillDefense','/Game/Combat',u.AnimSequence,factory)
frames = [cover(False)]*2+[cover(True)]*2
atlas.set_editor_property('allow_frame_stripping',False)
ctrl = atlas.get_editor_property('controller')
ctrl.open_bracket('Defensive poses',False)
try:
    ctrl.remove_all_bone_tracks(False)
    ctrl.set_frame_rate(u.FrameRate(30,1),False)
    ctrl.set_number_of_frames(u.FrameNumber(len(frames)-1),False)
    for bone in bones:
        ctrl.add_bone_track(bone,False)
        tracks = [[getattr(frame[bone],k) for frame in frames] for k in ('translation','rotation','scale3d')]
        assert ctrl.set_bone_track_keys(bone,*tracks,False),bone
finally:
    ctrl.close_bracket(False)
assert lib.save_loaded_asset(atlas,False)
