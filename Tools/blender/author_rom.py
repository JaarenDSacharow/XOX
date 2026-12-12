"""Author the standard ROM (range-of-motion) test clip on the Fighter Skeleton (task 3.4).

Poses are built from rotations about WORLD axes (FWD/LEFT/UP derived from the rig), applied parent→child,
so the script doesn't depend on UE bone-local axes. Every key pose is then checked against expectations
(e.g. hands above the head when arms are raised), so a sign error fails loudly instead of shipping.

  blender -b --factory-startup --python Tools/blender/author_rom.py -- <FighterSkeleton_Ref.blend> <out_dir>
Writes <out_dir>/A_Fighter_ROM.fbx (armature + bake), <out_dir>/A_Fighter_ROM.blend, rom_checks.json,
and preview renders rom_<pose>.png of the reference mesh in each key pose.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
REF, OUT = argv[0], argv[1]
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=REF)
arm = bpy.data.objects["root"]
mesh = next(o for o in bpy.data.objects if o.type == "MESH")
sc = bpy.context.scene
sc.render.fps = 30
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="POSE")
for pb in arm.pose.bones:
    pb.rotation_mode = "QUATERNION"

B = arm.data.bones
UP = Vector((0, 0, 1))
LEFT = (B["upperarm_l"].head_local - B["upperarm_r"].head_local).normalized()
LEFT.z = 0
LEFT.normalize()
FWD = Vector((0, 1 if (B["ball_l"].head_local - B["foot_l"].head_local).y > 0 else -1, 0))  # toes point forward


def rest():
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


def rot(bone, axis, deg):
    """Rotate a pose bone about a world axis through its head (armature space == world here)."""
    pb = arm.pose.bones[bone]
    h = pb.head.copy()
    R = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-h)
    pb.matrix = R @ pb.matrix
    bpy.context.view_layer.update()


def clav_follow(t, fwd_deg, up_deg):
    """Shoulder-blade follow (scapulohumeral rhythm, ROM review round 6): real arm raises and reaches move the clavicle
    too (the mocap does, 54-76 deg), and a frozen clavicle leaves the back of the shoulder behind. The clavicle swings
    the shoulder joint forward (protraction, about UP) and up (elevation), then the upper arm's world rotation is put
    back, so the arm points exactly where the pose put it; only the joint travels with the shoulder blade."""
    ua, cl = arm.pose.bones[f"upperarm_{t}"], arm.pose.bones[f"clavicle_{t}"]
    old = ua.matrix.to_3x3().to_4x4()
    v = ua.head - cl.head
    vh = Vector((v.x, v.y, 0)).normalized()
    if fwd_deg:
        rot(f"clavicle_{t}", UP, sgn(UP, vh, FWD) * fwd_deg)
    if up_deg:
        v = ua.head - cl.head
        ax = v.cross(UP).normalized()                  # rotating v about v x UP lifts it toward UP
        rot(f"clavicle_{t}", ax, up_deg)
    ua.matrix = Matrix.Translation(ua.head) @ old
    bpy.context.view_layer.update()


def move(bone, vec):
    pb = arm.pose.bones[bone]
    pb.matrix = Matrix.Translation(vec) @ pb.matrix
    bpy.context.view_layer.update()


def side(s):  # +1 = left, -1 = right
    return "l" if s > 0 else "r"


# ---------------- pose library ----------------
def sgn(axis, a, b):
    """+1 if rotating vector a toward b about axis is a positive (right-handed) rotation."""
    return 1 if axis.dot(a.cross(b)) > 0 else -1


F = sgn(LEFT, -UP, FWD)       # about LEFT: limb pointing down -> swings forward (hip/shoulder flexion, elbow flexion)
LEAN = sgn(LEFT, UP, FWD)     # about LEFT: spine pointing up -> leans forward


def SW(s):                    # about UP: a left (+1) / right (-1) arm pointing sideways -> swings forward
    return sgn(UP, LEFT * s, FWD)


def p_bind():
    rest()


def p_guard():  # orthodox guard: hands up by the chin, elbows tucked, knees soft
    rest()
    move("pelvis", Vector((0, 0, -5)))
    for s in (1, -1):
        t = side(s)
        rot(f"thigh_{t}", LEFT, F * 15)
        rot(f"calf_{t}", LEFT, -F * 30)
        rot(f"foot_{t}", LEFT, F * 15)
        rot(f"upperarm_{t}", FWD, s * -35)      # adduct towards the body (positive = raise, verified by arms_up)
        rot(f"upperarm_{t}", LEFT, F * 40)      # elbow forward
        rot(f"lowerarm_{t}", LEFT, F * 120)     # fold forearm up to the chin
        clav_follow(t, 10, 5)
    rot("spine_03", LEFT, LEAN * 8)


def p_arms_up():
    rest()
    for s in (1, -1):
        rot(f"upperarm_{side(s)}", FWD, s * 125)
        clav_follow(side(s), 0, 20)


def p_arms_fwd():
    rest()
    for s in (1, -1):
        t = side(s)
        rot(f"upperarm_{t}", FWD, s * 50)       # A-pose -> horizontal
        rot(f"upperarm_{t}", UP, SW(s) * 90)    # swing forward
        clav_follow(t, 20, 10)


def p_squat():
    rest()
    move("pelvis", Vector((0, 0, -38)))
    move("pelvis", FWD * -10)
    for s in (1, -1):
        t = side(s)
        rot(f"thigh_{t}", LEFT, F * 100)
        rot(f"calf_{t}", LEFT, -F * 115)
        rot(f"foot_{t}", LEFT, F * 15)
        rot(f"upperarm_{t}", FWD, s * 50)
        rot(f"upperarm_{t}", UP, SW(s) * 80)
        clav_follow(t, 18, 8)
    rot("spine_01", LEFT, LEAN * 25)


def p_high_kick():  # right leg front kick to head height
    rest()
    rot("thigh_r", LEFT, F * 115)
    rot("spine_01", LEFT, -LEAN * 10)
    for s in (1, -1):
        rot(f"upperarm_{side(s)}", FWD, s * -35)


def p_twist(deg):
    def f():
        rest()
        for b in ("spine_01", "spine_02", "spine_03", "spine_04", "spine_05"):
            rot(b, UP, deg / 5)
    return f


def p_neck(axis, deg):
    def f():
        rest()
        for b in ("neck_01", "neck_02", "head"):
            rot(b, axis, deg / 3)
    return f


KEYS = [
    ("bind", p_bind), ("guard", p_guard), ("bind2", p_bind), ("arms_up", p_arms_up), ("arms_fwd", p_arms_fwd),
    ("bind3", p_bind), ("squat", p_squat), ("bind4", p_bind), ("high_kick", p_high_kick), ("bind5", p_bind),
    ("twist_l", p_twist(60)), ("twist_r", p_twist(-60)), ("bind6", p_bind),
    ("neck_turn", p_neck(UP, 70)), ("neck_down", p_neck(LEFT, -LEAN * -40)), ("neck_up", p_neck(LEFT, -LEAN * 40)),
    ("neck_tilt", p_neck(FWD, 35)), ("bind7", p_bind),
]
STEP = 20  # frames between keys


def wpos(b):
    return arm.matrix_world @ arm.pose.bones[b].head


def wtail(b):
    return arm.matrix_world @ arm.pose.bones[b].tail


CHECKS = {
    "guard": lambda: wpos("hand_l").z > wpos("neck_01").z - 25 and (wpos("hand_l") - wpos("neck_01")).dot(FWD) > 5,
    "arms_up": lambda: wpos("hand_l").z > wtail("head").z - 5 and wpos("hand_r").z > wtail("head").z - 5,
    "arms_fwd": lambda: (wpos("hand_l") - wpos("upperarm_l")).dot(FWD) > 35 and abs(wpos("hand_l").z - wpos("upperarm_l").z) < 15,
    "squat": lambda: wpos("pelvis").z < 70 and wpos("calf_l").dot(FWD) > wpos("thigh_l").dot(FWD),
    "high_kick": lambda: wpos("ball_r").z > 120 and (wpos("ball_r") - wpos("pelvis")).dot(FWD) > 40,
    "twist_l": lambda: (wpos("upperarm_l") - wpos("upperarm_r")).dot(FWD) < -15,
    "twist_r": lambda: (wpos("upperarm_l") - wpos("upperarm_r")).dot(FWD) > 15,
    "neck_turn": lambda: abs((wtail("head") - wpos("head")).normalized().dot(LEFT)) > 0.2 or abs((wpos("FACIAL_eye_l") - wpos("head")).normalized().dot(LEFT)) > 0.3,
    "neck_down": lambda: (wpos("FACIAL_eye_l") - wpos("head")).z < (eye_rest - head_rest).z - 3,
    "neck_up": lambda: (wpos("FACIAL_eye_l") - wpos("head")).z > (eye_rest - head_rest).z + 3,
    "neck_tilt": lambda: abs(wpos("FACIAL_eye_l").z - wpos("FACIAL_eye_r").z) > 2,
}
rest()
eye_rest, head_rest = wpos("FACIAL_eye_l"), wpos("head")

act = bpy.data.actions.new("A_Fighter_ROM")
arm.animation_data_create()
arm.animation_data.action = act
results = {}
for i, (name, fn) in enumerate(KEYS):
    fn()
    frame = i * STEP
    for pb in arm.pose.bones:
        pb.keyframe_insert("rotation_quaternion", frame=frame)
        pb.keyframe_insert("location", frame=frame)
    if name in CHECKS:
        results[name] = bool(CHECKS[name]())
sc.frame_start, sc.frame_end = 0, (len(KEYS) - 1) * STEP

# ---------------- previews of key poses on the reference mesh ----------------
bpy.ops.object.mode_set(mode="OBJECT")
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"
sc.render.resolution_x, sc.render.resolution_y = 500, 600
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
cam.data.type = "ORTHO"
cam.data.ortho_scale = 230
sc.collection.objects.link(cam)
sc.camera = cam
cam.location = FWD * 500 + LEFT * 300 + Vector((0, 0, 95))
cam.rotation_euler = (-(FWD * 500 + LEFT * 300)).to_track_quat("-Z", "Y").to_euler()
arm.hide_render = True
for i, (name, _) in enumerate(KEYS):
    if name.startswith("bind") and name != "bind":
        continue
    sc.frame_set(i * STEP)
    sc.render.filepath = os.path.join(OUT, f"rom_{name}.png")
    bpy.ops.render.render(write_still=True)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "A_Fighter_ROM.blend"))
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "A_Fighter_ROM.fbx"), use_selection=True,
                         object_types={"ARMATURE"}, add_leaf_bones=False, primary_bone_axis="Y",
                         secondary_bone_axis="X", use_armature_deform_only=False, apply_unit_scale=True,
                         apply_scale_options="FBX_SCALE_NONE", axis_forward="-Z", axis_up="Y",
                         bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
                         bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True,
                         bake_anim_simplify_factor=0.0)
rep = {"frames": sc.frame_end + 1, "fps": 30, "keys": [k for k, _ in KEYS], "checks": results,
       "all_pass": all(results.values())}
json.dump(rep, open(os.path.join(OUT, "rom_checks.json"), "w"), indent=1)
print("[XOX] rom:", json.dumps(rep))
