"""Drill-only paired poses. Solve Rin's arms against the RigGym grip markers.
Both actors face each other 66 cm apart. Each local +Y points at the partner.
"""
import math
import unreal as u

lib = u.EditorAssetLibrary
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
driver, = u.GameplayStatics.get_all_actors_with_tag(world,'FootworkDriver')
mesh = driver.get_editor_property('RedFighter').mesh
A = u.AnimPoseExtensions
V = u.Vector
opts = u.AnimPoseEvaluationOptions()
opts.optional_skeletal_mesh = mesh.skeletal_mesh_asset
names = [str(mesh.get_bone_name(i)) for i in range(mesh.get_num_bones())]
parent = {n:str(mesh.get_parent_bone(n)) for n in names}


def sample(name):
    clip = lib.load_asset('/Game/Characters/_Shared/Anims/Mocap/A_Mocap_'+name)
    opts.should_retarget = False
    raw = A.get_anim_pose_at_time(clip,0.,opts)
    opts.should_retarget = True
    pose = A.get_anim_pose_at_time(clip,0.,opts)
    return ({b:A.get_bone_pose(raw,b) for b in names},
            {b:A.get_bone_pose(pose,b) for b in names})


def swing(a,b):
    a,b = a.normal(),b.normal()
    v = a.cross(b)
    return u.Quat(v.x,v.y,v.z,1+a.dot(b)).normalized()


def fk(locals_):
    w = {}
    for b in names:
        w[b] = locals_[b]*w[parent[b]] if parent[b] in w else locals_[b]
    return w


class Pose:
    def __init__(self,attack,center,tilt):
        self.raw,self.locals = sample('ClinchAttack_Held' if attack else 'ClinchDefend')
        w = fk(self.locals)
        self.rotate('pelvis',u.Rotator(roll=-tilt).quaternion()*w['pelvis'].rotation)
        shift = center-w['pelvis'].translation
        for d in (self.raw,self.locals):
            d['root'].translation = d['root'].translation + shift

    def rotate(self,b,absolute):
        local = fk(self.locals)[parent[b]].rotation.inversed()*absolute
        self.raw[b].rotation = self.locals[b].rotation = local

    def pos(self,b):
        return fk(self.locals)[b].translation

    def grip(self):
        sock = mesh.skeletal_mesh_asset.find_socket('grab_neck')
        return fk(self.locals)[str(sock.get_editor_property('bone_name'))].transform_location(sock.get_editor_property('relative_location'))

    def limb(self,side,goal,pole,leg=False):
        # Two-link IK with a pole fixing the anatomical bend direction.
        chain = ('thigh','calf','foot') if leg else ('upperarm','lowerarm','hand')
        a,b,c = (s+'_'+side for s in chain)
        w = fk(self.locals)
        p,q,r = (w[n].translation for n in (a,b,c))
        l,h = (q-p).length(),(r-q).length()
        direction = (goal-p).normal()
        length = min(l+h-.03,max(abs(l-h)+.03,(goal-p).length()))
        x = (l*l+length*length-h*h)/(2*length)
        bend = (pole-direction*direction.dot(pole)).normal()
        joint = p+direction*x+bend*math.sqrt(max(0,l*l-x*x))
        self.rotate(a,swing(q-p,joint-p)*w[a].rotation)
        self.rotate(b,swing(r-q,p+direction*length-joint)*w[b].rotation)
        if leg:
            self.rotate(c,w[c].rotation)
        return (goal-self.pos(c)).length()


def partner(v,own,other):
    return V(-v.x*other,66-v.y*other,v.z*other)/own


def hold(a,d):
    # Tall fighters lower their base, short fighters rise into the tie.
    def build(att,scale):
        tall = scale>1.1
        return Pose(att,V(-7/scale,10/scale,56 if tall else 77),-13 if tall else -10)
    top,base = build(True,a),build(False,d)
    errors = []
    for sign,side in [(1,'l'),(-1,'r')]:
        goal = partner(base.grip()+V(4*sign,0,0),a,d)
        errors.append(top.limb(side,goal,V(sign*2,0,-1)))
        base.limb(side,partner(top.pos('upperarm_'+('r' if sign==1 else 'l')),d,a),V(sign,0,-3))
        for p in (top,base):
            p.limb(side,V(22*sign,6+sign*14,14),V(sign*.55,1,0),True)
    return top,base,errors


def ground(attack,action=0):
    deep = attack and action in (1,3)
    p = Pose(attack,V(0,20,39) if deep else V(0,14,43) if attack else V(0,23,12),
             -60 if deep else -32 if attack else 88)
    if not attack and action==3:
        p.rotate('spine_02',u.Rotator(roll=28).quaternion()*fk(p.locals)['spine_02'].rotation)
    if attack:
        p.rotate('neck_01',u.Rotator(roll=19).quaternion()*fk(p.locals)['neck_01'].rotation)
    for sign,side in [(1,'l'),(-1,'r')]:
        if attack:
            p.limb(side,V(sign*23,-24,10),V(sign*.15,1,-1),True)
            foot = 'foot_'+side
            p.rotate(foot,u.Rotator(roll=119).quaternion()*fk(p.locals)[foot].rotation)
            goal = V(sign*23,66,17)
            if action==1:
                goal = V(sign*6,81,33)
            if action==2 and sign==1:
                goal = V(21,30,93)
            if action==3 and sign==1:
                goal = V(0,82,23)
            p.limb(side,goal,V(sign,0,.65))
        else:
            p.limb(side,V(sign*12,72,39),V(sign,0,1),True)
            goal = V(sign*15,8,60)
            if sign==1 and action==2:
                goal = V(26,-18,28)
            if sign==1 and action==3:
                goal = V(1,37,64)
            p.limb(side,goal,V(sign*2,0,-1))
    return p


def mix(a,b,t):
    frame = {}
    for n,x in a.items():
        y = b[n]
        tr = u.Transform()
        tr.rotation = x.rotation.slerp_quat(y.rotation,t)
        tr.translation = x.translation*(1-t)+y.translation*t
        tr.scale3d = x.scale3d
        frame[n] = tr
    return frame


def transition(src,dst,t,offset):
    # Guide the ankles around the partner instead of interpolating through the floor.
    frame = mix(src,dst,t)
    if t==0 or t==1 or offset not in (160,176,240,256):
        return frame
    p = Pose.__new__(Pose)
    p.raw = frame
    p.locals = mix(src,dst,t)
    for n in names[1:]:
        p.locals[n].translation = ref[n].translation
    for sign,side in [(1,'l'),(-1,'r')]:
        foot = 'foot_'+side
        original = fk(p.locals)[foot].rotation
        arc = math.sin(math.pi*t)
        stand = V(sign*22,6+sign*14,14)
        kneel = V(sign*23,-24,10)
        closed = V(sign*12,72,39)
        if offset==160:
            goal = stand*(1-t)+kneel*t+V(5*sign,0,7)*arc
            pole = V(sign*(.55-.4*t),1,-t)
        else:
            back = 1-t if offset==256 else t
            start = stand if offset==176 else kneel
            goal = start*(1-back)+closed*back+V(35*sign,-7,9)*arc
            pole = V(sign*(.4+back),1-back,back if offset==176 else 2*back-1)
        p.limb(side,goal,pole,True)
        p.rotate(foot,original)
    return p.raw


ref = sample('ClinchAttack_Held')[1]
idle = sample('FightingIdle')[0]
frames = []
results = []
for ah,dh in [(165,165),(160,205),(205,160),(160,160),(205,205)]:
    top,base,err = hold(ah/165,dh/165)
    results.append([ah,dh,err])
    for p,height in [(top,ah),(base,dh)]:
        for t in range(13):
            frame = mix(idle,p.raw,t/12)
            if height==205 and 0<t<12:
                root = frame['root']
                root.translation = root.translation+V(0,0,2.2*math.sin(math.pi*t/12))
            frames.append(frame)
        frames.extend([p.raw]*3)
# 160/176 guard, 192 lock, 208/224 top strike, 240/256 roll, 272/288 bottom strike.
a,b = ground(True).raw,ground(False).raw
for src,dst in [(frames[12],a),(frames[28],b),(a,ground(True,1).raw),
                (a,ground(True,2).raw),(ground(True,2).raw,ground(True,3).raw),(a,b),(b,a),
                (b,ground(False,2).raw),(ground(False,2).raw,ground(False,3).raw)]:
    frames.extend([transition(src,dst,t/15,len(frames)) for t in range(16)])
frames.extend([b]*2)
path = '/Game/Combat/A_DrillGrapple'
if lib.does_asset_exist(path):
    atlas = lib.load_asset(path)
else:
    factory = u.AnimSequenceFactory()
    factory.target_skeleton = driver.get_editor_property('GuardLoop').get_editor_property('skeleton')
    atlas = u.AssetToolsHelpers.get_asset_tools().create_asset('A_DrillGrapple','/Game/Combat',u.AnimSequence,factory)
atlas.set_editor_property('allow_frame_stripping',False)
ctrl = atlas.get_editor_property('controller')
ctrl.open_bracket('Paired grapple poses',False)
try:
    ctrl.remove_all_bone_tracks(False)
    ctrl.set_frame_rate(u.FrameRate(30,1),False)
    ctrl.set_number_of_frames(u.FrameNumber(len(frames)-1),False)
    for bone in names:
        ctrl.add_bone_track(bone,False)
        tracks = [[getattr(frame[bone],k) for frame in frames] for k in ('translation','rotation','scale3d')]
        assert ctrl.set_bone_track_keys(bone,*tracks,False),bone
finally:
    ctrl.close_bracket(False)
assert lib.save_loaded_asset(atlas,False)
