"""Corrective shapes (morph targets) for the C001 shoulders and neck, then the game FBX export (task 7.1 follow-up).

  blender -b --python Tools/blender/make_correctives.py -- <name>_skinned.blend <A_Fighter_ROM.fbx> <out.fbx> [name]

For each problem pose of the ROM (both arms raised; head turned, down, up, tilted) the skinned body is posed with the
ROM's local bone rotations, a Corrective Smooth (rest = the bind shape) is evaluated over the problem region (it removes
the linear-blend pinch at the top of the shoulder and the bulge at the bottom of the joint, and the neck stretch), and
the difference is mapped back to bind space through each vertex's blended skinning rotation:
    delta_bind = R_v^-1 (smoothed_posed - skinned_posed)
Shape keys: CS_ArmUp_L / CS_ArmUp_R, CS_HeadTurn_L / _R, CS_HeadDown, CS_HeadUp, CS_HeadTilt_L / _R
(left/right made from one side by the mesh's mirror symmetry). UE drives them with same-named curves
(Tools/ue/bake_corrective_curves.py). Writes the FBX with the shapes and <name>_correctives.json.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, ROM, FBX = argv[0], argv[1], argv[2]
NAME = argv[3] if len(argv) > 3 else "C001_Fight"
CS_ITERS = int(os.environ.get("XOX_CORR_ITERS", 25))
bpy.ops.wm.open_mainfile(filepath=SRC)
sc = bpy.context.scene
arm = bpy.data.objects["root"]
body = bpy.data.objects[f"{NAME}_Body"]
me = body.data
rep = {"shapes": {}}

# ROM source (same bone rest orientations as the Fighter skeleton: local rotations copy 1:1)
before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=ROM, automatic_bone_orientation=False, ignore_leaf_bones=False)
src = next(o for o in bpy.data.objects if o not in before and o.type == "ARMATURE")
for o in [o for o in bpy.data.objects if o not in before and o is not src]:
    bpy.data.objects.remove(o)
f0 = int(src.animation_data.action.frame_range[0])
for pb in arm.pose.bones:
    pb.rotation_mode = "QUATERNION"

P0 = np.array([tuple(v.co) for v in me.vertices])                   # bind shape
gname = {g.index: g.name for g in body.vertex_groups}
WV = [[(gname[ge.group], ge.weight) for ge in v.groups] for v in me.vertices]
# mirror map (x -> -x) for left/right shapes
kd = KDTree(len(P0))
for i, p in enumerate(P0):
    kd.insert(p, i)
kd.balance()
MIRROR = np.array([kd.find((-p[0], p[1], p[2]))[1] for p in P0])


def pose_at(t):
    sc.frame_set(f0 + int(round(t * 30)))
    for pb in arm.pose.bones:
        sp = src.pose.bones.get(pb.name)
        pb.rotation_quaternion = (1, 0, 0, 0) if sp is None else (
            sp.rotation_quaternion if sp.rotation_mode == "QUATERNION" else sp.rotation_euler.to_quaternion())
        pb.location = (0, 0, 0)
    bpy.context.view_layer.update()


def evaluated(with_cs, iters=None):
    m = None
    if with_cs:
        m = body.modifiers.new("corr_cs", "CORRECTIVE_SMOOTH")
        m.rest_source = "ORCO"
        m.smooth_type = "LENGTH_WEIGHTED"
        m.iterations = iters or CS_ITERS
        m.factor = 1.0
        m.use_pin_boundary = False
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg).to_mesh()
    Q = np.array([tuple(v.co) for v in ev.vertices])
    body.evaluated_get(dg).to_mesh_clear()
    if m:
        body.modifiers.remove(m)
    return Q


def skin_rot():
    """Per-vertex blended skinning rotation (3x3) of the current pose."""
    dm = {pb.name: np.array(pb.matrix @ pb.bone.matrix_local.inverted())[:3, :3] for pb in arm.pose.bones}
    R = np.zeros((len(P0), 3, 3))
    for i, ws in enumerate(WV):
        tot = 0.0
        for n_, w in ws:
            if n_ in dm:
                R[i] += w * dm[n_]
                tot += w
        R[i] = R[i] / tot if tot > 1e-6 else np.eye(3)
    return R


def bone_head(n_):
    return np.array(tuple(arm.data.bones[n_].head_local))


def region(center, radius, extra=None):
    d = np.linalg.norm(P0 - center, axis=1)
    w = np.clip(1.0 - d / radius, 0, 1)
    w = w * w * (3 - 2 * w)
    return w if extra is None else w * extra


if body.data.shape_keys is None:
    body.shape_key_add(name="Basis", from_mix=False)


def add_shape(name, delta):
    kb = body.shape_key_add(name=name, from_mix=False)
    for i, v in enumerate(kb.data):
        v.co = Vector(tuple(P0[i] + delta[i]))
    mags = np.linalg.norm(delta, axis=1)
    rep["shapes"][name] = {"verts_moved": int((mags > 0.01).sum()), "max_cm": round(float(mags.max()), 2)}


def mirrored(delta):
    out = np.zeros_like(delta)
    out[MIRROR] = delta * np.array([-1.0, 1.0, 1.0])
    return out


def corrective(t, mask, iters=None):
    pose_at(t)
    sk = evaluated(False)
    cs = evaluated(True, iters)
    R = skin_rot()
    dp = (cs - sk) * mask[:, None]
    return np.einsum("nij,nj->ni", np.linalg.inv(R), dp)


neck_lo, head_hi = bone_head("spine_05")[2], bone_head("head")[2] + 4.0
# neck region: a smooth radial falloff around the neck axis (neck_01 -> head), so the shoulder tops / trapezius stay
# out of the head shapes (a hard |x| cut-off put 7 cm deltas on the shoulder tops and spiked them on head turns)
_a, _b = bone_head("neck_01"), bone_head("head")
_ax = (_b - _a) / np.linalg.norm(_b - _a)
_t = (P0 - _a) @ _ax
_rad = np.linalg.norm(P0 - (_a + _t[:, None] * _ax), axis=1)
R_IN, R_OUT = float(os.environ.get("XOX_CORR_NECK_RIN", 6.5)), float(os.environ.get("XOX_CORR_NECK_ROUT", 10.0))
_r = np.clip((R_OUT - _rad) / (R_OUT - R_IN), 0, 1)
neck_band = np.clip((P0[:, 2] - (neck_lo - 2)) / 4.0, 0, 1) * np.clip(((head_hi) - P0[:, 2]) / 4.0, 0, 1) * \
    _r * _r * (3 - 2 * _r)
TIMES = {"arms_fwd": 2.6, "leg_up_r": 5.3, "arms_up": 2.0, "neck_turn": 260 / 30, "neck_down": 280 / 30, "neck_up": 300 / 30, "neck_tilt": 320 / 30}
# shoulders: both arms are raised in the ROM's arms_up pose; build the left shape and mirror it for the right
# shoulder region: the joint, the armpit and the side of the chest (the 'fin' that sticks out with the arms raised)
SH_R = float(os.environ.get("XOX_CORR_SHOULDER_RADIUS", 20.0))
axilla = bone_head("upperarm_l") + np.array([-3.0, 0.0, -8.0])
sh_l = np.maximum(region(bone_head("upperarm_l"), SH_R), region(axilla, SH_R)) * (P0[:, 0] > 0.5)
# ROM round 7: zero by default, as CS_ArmFwd below: on the re-solved shoulder the smoothed target made a fin at the front
# of the armpit; the skinning alone is clean. XOX_CORR_SHOULDER_ITERS > 0 brings it back.
_up_it = int(os.environ.get("XOX_CORR_SHOULDER_ITERS", 0))
d = corrective(TIMES["arms_up"], sh_l, iters=_up_it) if _up_it > 0 else np.zeros_like(P0)
add_shape("CS_ArmUp_L", d)
add_shape("CS_ArmUp_R", mirrored(d))
# arms forward / crossed (ROM 2.6 s; also the squat's reach): the same shoulder region, its own shape
# not below the armpit: there the smooth pushed the sides of the top out into fins
_z0 = bone_head("upperarm_l")[2]
fwd_l = sh_l * np.clip((P0[:, 2] - (_z0 - 10.0)) / 5.0, 0, 1)
# ROM round 7: on the re-solved (unfolded) shoulder the smoothed target cut a shelf into the shoulder top and added
# folds at any strength (10-120 iterations); the skinning alone is cleaner. An all-zero shape is dropped on
# import (UE then has 8 morphs); its baked curve drives nothing. XOX_CORR_FWD_ITERS > 0 brings it back.
_fwd_it = int(os.environ.get("XOX_CORR_FWD_ITERS", 0))
d = corrective(TIMES["arms_fwd"], fwd_l, iters=_fwd_it) if _fwd_it > 0 else np.zeros_like(P0)
add_shape("CS_ArmFwd_L", d)
add_shape("CS_ArmFwd_R", mirrored(d))
# leg raise (ROM kick, right leg at 5.3 s): inner thigh + crotch of the raised leg; mirrored for the left
LEG_R = float(os.environ.get("XOX_CORR_LEG_RADIUS", 18.0))
crotch = np.array([0.0, (bone_head("thigh_l")[1] + bone_head("thigh_r")[1]) / 2, bone_head("thigh_r")[2] - 12.0])
leg_r = np.maximum(region(bone_head("thigh_r") + np.array([2.0, 0.0, -8.0]), LEG_R), region(crotch, 12.0)) *     (P0[:, 0] < 3.0) * (P0[:, 2] > bone_head("thigh_r")[2] - 35.0)
d = corrective(TIMES["leg_up_r"], leg_r, iters=int(os.environ.get("XOX_CORR_LEG_ITERS", 150)))
add_shape("CS_LegUp_R", d)
add_shape("CS_LegUp_L", mirrored(d))
# knee bend (ROM review round 8): a bent knee with linear-blend skinning collapses the front of the thigh just above the
# kneecap into a dent (director: the jab stance). Built on the left knee only (vertices weighted to the left leg), from
# the ROM pose XOX_CORR_KNEE_T (guard 0.67 s: ~30 deg, the fighting-stance bend), mirrored for the right.
KNEE_R = float(os.environ.get("XOX_CORR_KNEE_RADIUS", 13.0))
left_leg = np.array([sum(w for n_, w in ws if n_.startswith(("thigh", "calf")) and n_.endswith("_l")) for ws in WV])
_kx = bone_head("calf_l")[0]
# not the inner side: there the knees touch, and the smoothed shape pushed the two into each other
knee_l = region(bone_head("calf_l"), KNEE_R) * (left_leg > 0.5) * np.clip((P0[:, 0] - (_kx - 3.0)) / 3.0, 0, 1)
# round 9: the director saw the dent worse with this shape; the knee is smoothed in the bind mesh instead
# (skin_export.py XOX_KNEE_SMOOTH) and the shape is zero by default (XOX_CORR_KNEE_ITERS > 0 brings it back)
_kn_it = int(os.environ.get("XOX_CORR_KNEE_ITERS", 0))
d = corrective(float(os.environ.get("XOX_CORR_KNEE_T", 0.67)), knee_l, iters=_kn_it) if _kn_it > 0 else np.zeros_like(P0)
add_shape("CS_KneeBend_L", d)
add_shape("CS_KneeBend_R", mirrored(d))
# neck: the ROM turns / tilts to one side; mirror for the other
side_turn = "L"
d = corrective(TIMES["neck_turn"], neck_band)
add_shape(f"CS_HeadTurn_{side_turn}", d)
add_shape(f"CS_HeadTurn_{'R' if side_turn == 'L' else 'L'}", mirrored(d))
add_shape("CS_HeadDown", corrective(TIMES["neck_down"], neck_band))
add_shape("CS_HeadUp", corrective(TIMES["neck_up"], neck_band))
d = corrective(TIMES["neck_tilt"], neck_band)
add_shape("CS_HeadTilt_L", d)
add_shape("CS_HeadTilt_R", mirrored(d))
# the ROM's turn / tilt directions, for the UE driver sign (head forward / up vectors in the chest frame)
for k in ("neck_turn", "neck_tilt"):
    pose_at(TIMES[k])
    hm = arm.pose.bones["head"].matrix
    rep[f"{k}_head_axes"] = {"y": [round(x, 3) for x in hm.to_3x3().col[1]], "x": [round(x, 3) for x in hm.to_3x3().col[0]]}
for pb in arm.pose.bones:
    pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update()
bpy.data.objects.remove(src)
for kb in body.data.shape_keys.key_blocks:
    kb.value = 0.0

# export (the same settings as skin_export.py)
objs = [o for o in bpy.data.objects if o.type == "MESH"]
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
for o in objs:
    o.select_set(True)
bpy.ops.export_scene.fbx(filepath=FBX, use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False,
                         primary_bone_axis="Y", secondary_bone_axis="X", bake_anim=False, mesh_smooth_type="FACE",
                         use_armature_deform_only=False, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                         axis_forward="-Z", axis_up="Y", use_tspace=True, use_mesh_modifiers=False)
rep["fbx"] = FBX
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.dirname(SRC), f"{NAME}_corrected.blend"))
json.dump(rep, open(os.path.join(os.path.dirname(SRC), f"{NAME}_correctives.json"), "w"), indent=1)
print("[XOX] correctives:", json.dumps(rep))
