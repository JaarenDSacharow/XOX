"""Bake the C001 corrective-shape driver curves into the test / mocap clips (morph targets are driven by same-named
curves; a live Pose Driver in a post-process AnimBP can replace this later).

  UnrealEditor-Cmd.exe Game/XOX.uproject -run=pythonscript -script=Tools/ue/bake_corrective_curves.py
Per frame, in component space:
  CS_ArmUp_L/R   : how far the upper arm is raised above its bind elevation, 1.0 at the ROM's arms_up pose, times (1 - CS_ArmFwd)
  CS_HeadTurn_L/R: head yaw relative to spine_05 (sign -> side), 1.0 at the ROM's neck_turn
  CS_HeadDown/Up : head pitch relative to spine_05, 1.0 at the ROM's neck_down / neck_up
  CS_HeadTilt_L/R: head roll relative to spine_05, 1.0 at the ROM's neck_tilt
  CS_KneeBend_L/R: knee bend (thigh / shin angle) above bind, 1.0 at the ROM guard's bend (~30 deg) and beyond
Report: Tools/ue/out/corrective_curves.json
"""
import json
import math
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
eal = unreal.EditorAssetLibrary
AL = unreal.AnimationLibrary
MESH = eal.load_asset("/Game/Characters/C001/SK_C001_Body_Fight")
ROM = eal.load_asset("/Game/Characters/_Shared/Anims/Test/A_Fighter_ROM")
CLIPS = [ROM] + [eal.load_asset(a) for a in eal.list_assets("/Game/Characters/_Shared/Anims/Mocap", recursive=False)
                 if eal.find_asset_data(a).asset_class_path.asset_name == "AnimSequence"]
o = unreal.AnimPoseEvaluationOptions()
o.should_retarget = False
o.optional_skeletal_mesh = MESH
WS = unreal.AnimPoseSpaces.WORLD
FPS = 30.0


def pose(anim, t):
    return unreal.AnimPoseExtensions.get_anim_pose_at_time(anim, t, o)


def bp(p, b):
    return unreal.AnimPoseExtensions.get_bone_pose(p, b, WS)


def v3(v):
    return [v.x, v.y, v.z]


def norm(a):
    n = math.sqrt(sum(x * x for x in a)) or 1.0
    return [x / n for x in a]


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def arm_elev(p, s):
    d = norm([a - b for a, b in zip(v3(bp(p, f"lowerarm_{s}").translation), v3(bp(p, f"upperarm_{s}").translation))])
    return math.degrees(math.asin(max(-1.0, min(1.0, d[2]))))


ref = unreal.AnimPoseExtensions.get_reference_pose(MESH.skeleton)
SQ0, HQ0 = bp(ref, "spine_05").rotation, bp(ref, "head").rotation
A_F = HQ0.unrotate_vector(unreal.Vector(0, 1, 0))      # head-local axes that point forward (+Y) / up (+Z) at bind
A_U = HQ0.unrotate_vector(unreal.Vector(0, 0, 1))


def angles(p):
    """Head yaw / pitch / roll relative to the chest (the chest's own rotation since bind is removed)."""
    sq, hq = bp(p, "spine_05").rotation, bp(p, "head").rotation
    f = SQ0.rotate_vector(sq.unrotate_vector(hq.rotate_vector(A_F)))
    u = SQ0.rotate_vector(sq.unrotate_vector(hq.rotate_vector(A_U)))
    yaw = math.degrees(math.atan2(f.x, f.y))
    pitch = math.degrees(math.asin(max(-1.0, min(1.0, f.z))))
    roll = math.degrees(math.atan2(u.x, u.z))
    return [yaw, pitch, roll]


PQ0 = bp(ref, "pelvis").rotation


def seg_dir(p, a, b, frame_bone, frame_q0):
    """Direction a->b in the frame of frame_bone, with that bone's own rotation since bind removed."""
    d = unreal.Vector(*[x - y for x, y in zip(v3(bp(p, b).translation), v3(bp(p, a).translation))])
    d = frame_q0.rotate_vector(bp(p, frame_bone).rotation.unrotate_vector(d))
    n_ = math.sqrt(d.x * d.x + d.y * d.y + d.z * d.z) or 1.0
    return [d.x / n_, d.y / n_, d.z / n_]


def arm_fwd(p, s):          # forward (+Y) share of the upper arm's direction, chest-relative
    return seg_dir(p, f"upperarm_{s}", f"lowerarm_{s}", "spine_05", SQ0)[1]


def leg_elev(p, s):         # thigh elevation (degrees above straight down), pelvis-relative
    return math.degrees(math.asin(max(-1.0, min(1.0, seg_dir(p, f"thigh_{s}", f"calf_{s}", "pelvis", PQ0)[2])))) + 90.0


def knee_flex(p, s):        # knee bend: angle between the thigh and the shin (degrees)
    a = norm([x - y for x, y in zip(v3(bp(p, f"calf_{s}").translation), v3(bp(p, f"thigh_{s}").translation))])
    b = norm([x - y for x, y in zip(v3(bp(p, f"foot_{s}").translation), v3(bp(p, f"calf_{s}").translation))])
    return math.degrees(math.acos(max(-1.0, min(1.0, dot(a, b)))))


e0 = {s: arm_elev(ref, s) for s in "lr"}
rom = {k: pose(ROM, t) for k, t in (("arms_up", 2.0), ("turn", 260 / FPS), ("down", 280 / FPS), ("up", 300 / FPS),
                                     ("tilt", 320 / FPS))}
e1 = {s: arm_elev(rom["arms_up"], s) for s in "lr"}
y_rom = angles(rom["turn"])[0]
p_down, p_up = angles(rom["down"])[1], angles(rom["up"])[1]
r_tilt = angles(rom["tilt"])[2]
rom_fwd, rom_kick = pose(ROM, 2.6), pose(ROM, 5.3)
K0 = {s: knee_flex(ref, s) for s in "lr"}
K1 = knee_flex(pose(ROM, 20 / FPS), "l")           # the ROM guard (knees ~30 deg): CS_KneeBend's pose; full beyond it
F0 = {s: arm_fwd(ref, s) for s in "lr"}
F1 = {s: arm_fwd(rom_fwd, s) for s in "lr"}
G0 = {s: leg_elev(ref, s) for s in "lr"}
G1 = leg_elev(rom_kick, "r")                       # the ROM kicks with the right leg; the left shape mirrors it
DEADF, DEADG = 0.25, 20.0
DEAD = 15.0                                        # degrees of arm raise before the shoulder corrective starts
rep = {"bind_arm_elev": e0, "rom_arms_up_elev": e1, "rom_yaw": y_rom, "rom_pitch_down": p_down, "rom_pitch_up": p_up,
       "rom_roll": r_tilt, "arm_fwd_bind": F0, "arm_fwd_rom": F1, "leg_elev_bind": G0,
       "leg_elev_rom_kick": G1, "knee_flex_bind": K0, "knee_flex_rom_guard": K1, "clips": {}}


def clamp01(x):
    return max(0.0, min(1.0, x))


NAMES = ["CS_ArmUp_L", "CS_ArmUp_R", "CS_HeadTurn_L", "CS_HeadTurn_R", "CS_HeadDown", "CS_HeadUp", "CS_HeadTilt_L",
         "CS_HeadTilt_R", "CS_ArmFwd_L", "CS_ArmFwd_R", "CS_LegUp_L", "CS_LegUp_R", "CS_KneeBend_L", "CS_KneeBend_R"]
for anim in CLIPS:
    L = AL.get_sequence_length(anim)
    n = max(2, int(L * FPS) + 1)
    times = [min(L, i / FPS) for i in range(n)]
    vals = {k: [] for k in NAMES}
    for t in times:
        p = pose(anim, t)
        for s, S in (("l", "L"), ("r", "R")):
            span = max(e1[s] - e0[s] - DEAD, 1.0)
            fwd = clamp01((arm_fwd(p, s) - F0[s] - DEADF) / max(F1[s] - F0[s] - DEADF, 0.05))
            # gated: a horizontal arm already reads ~0.34 raise, which stacked the two shoulder shapes with the arm
            # forward (ROM round 6). The raise shape only acts while the arm is not forward.
            vals[f"CS_ArmUp_{S}"].append(clamp01((arm_elev(p, s) - e0[s] - DEAD) / span) * (1.0 - fwd))
            vals[f"CS_ArmFwd_{S}"].append(fwd)
        # leg raise, gated by the other leg (ROM round 7): the shapes are built from a one-leg kick; in a squat both
        # thighs come up, both shapes fired and stacked at the crotch midline into a fin hanging under the seat
        leg = {s: clamp01((leg_elev(p, s) - G0[s] - DEADG) / max(G1 - G0["r"] - DEADG, 1.0)) for s in "lr"}
        for s, S, o_ in (("l", "L", "r"), ("r", "R", "l")):
            vals[f"CS_LegUp_{S}"].append(leg[s] * (1.0 - leg[o_]))
        for s, S in (("l", "L"), ("r", "R")):
            vals[f"CS_KneeBend_{S}"].append(clamp01((knee_flex(p, s) - K0[s]) / max(K1 - K0["l"], 1.0)))
        yaw, pitch, roll = angles(p)
        same = (yaw * y_rom) > 0
        vals["CS_HeadTurn_L"].append(clamp01(abs(yaw) / max(abs(y_rom), 1)) if same else 0.0)
        vals["CS_HeadTurn_R"].append(0.0 if same else clamp01(abs(yaw) / max(abs(y_rom), 1)))
        vals["CS_HeadDown"].append(clamp01(pitch / p_down) if p_down and pitch * p_down > 0 else 0.0)
        vals["CS_HeadUp"].append(clamp01(pitch / p_up) if p_up and pitch * p_up > 0 else 0.0)
        same_r = (roll * r_tilt) > 0
        vals["CS_HeadTilt_L"].append(clamp01(abs(roll) / max(abs(r_tilt), 1)) if same_r else 0.0)
        vals["CS_HeadTilt_R"].append(0.0 if same_r else clamp01(abs(roll) / max(abs(r_tilt), 1)))
    for k in NAMES:
        if AL.does_curve_exist(anim, k, unreal.RawCurveTrackTypes.RCT_FLOAT):
            AL.remove_curve(anim, k, False)
        AL.add_curve(anim, k, unreal.RawCurveTrackTypes.RCT_FLOAT, False)
        AL.add_float_curve_keys(anim, k, times, vals[k])
    if not eal.save_asset(anim.get_path_name(), only_if_is_dirty=False):
        unreal.log_error(f"[XOX] could not save {anim.get_path_name()} (locked / read-only?)")
    rep["clips"][anim.get_name()] = {k: round(max(v), 2) for k, v in vals.items()}
# the skeleton must flag each curve as a morph-target curve, or the AnimInstance never applies it to the morphs
sk = MESH.skeleton
rep["skeleton_meta_before"] = {k: (k in [str(x) for x in sk.get_curve_meta_data_names()]) and bool(sk.get_curve_meta_data_morph_target(k))
                               for k in NAMES}
for k in NAMES:
    if k not in [str(x) for x in sk.get_curve_meta_data_names()]:
        sk.add_curve_meta_data(k)
    sk.set_curve_meta_data_morph_target(k, True)
rep["skeleton_meta_after"] = {k: bool(sk.get_curve_meta_data_morph_target(k)) for k in NAMES}
if not eal.save_asset(sk.get_path_name(), only_if_is_dirty=False):
    unreal.log_error(f"[XOX] could not save {sk.get_path_name()} (locked / read-only?)")
json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", "corrective_curves.json"), "w"), indent=1, default=str)
unreal.log("[XOX] corrective curves baked: " + json.dumps(rep["clips"].get("A_Fighter_ROM", {})))
