"""Find the most seamless loop window in a clip (task: clinch hold loop).

  env XOX_ANIM (asset path), XOX_LOOP_MIN/MAX (s, default 0.5/1.3), XOX_LOOP_GATE (python expr on per-frame metrics,
  default: both hands >= 35 cm in front of the head). Report: Tools/ue/out/loop_<name>.json
Seam cost = mean pelvis-relative position difference of 30 key bones between window start and end
           + 0.5 x velocity mismatch (cm/frame) + root travel inside the window x 0.2.
"""
import json
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PATH = os.environ.get("XOX_ANIM", "/Game/Characters/_Shared/Anims/Mocap/A_Mocap_ClinchAttack")
LMIN, LMAX = float(os.environ.get("XOX_LOOP_MIN", 0.5)), float(os.environ.get("XOX_LOOP_MAX", 1.3))
eal = unreal.EditorAssetLibrary
anim = eal.load_asset(PATH)
mesh = eal.load_asset("/Game/Characters/_Shared/SK_FighterRef_F")
o = unreal.AnimPoseEvaluationOptions()
o.should_retarget = False
o.optional_skeletal_mesh = mesh
L = unreal.AnimationLibrary.get_sequence_length(anim)
FPS = 30
n = int(L * FPS)
KEY = ["pelvis", "spine_03", "spine_05", "neck_01", "head", "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
       "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r", "thigh_l", "calf_l", "foot_l", "ball_l",
       "thigh_r", "calf_r", "foot_r", "ball_r", "middle_01_l", "middle_01_r", "index_01_l", "index_01_r",
       "thumb_01_l", "thumb_01_r", "pinky_01_l", "pinky_01_r", "neck_02"]
frames = []
for i in range(n):
    p = unreal.AnimPoseExtensions.get_anim_pose_at_time(anim, i / FPS, o)
    g = {b: unreal.AnimPoseExtensions.get_bone_pose(p, b, unreal.AnimPoseSpaces.WORLD).translation for b in KEY + ["root"]}
    pel = g["pelvis"]
    rel = {b: g[b] - pel for b in KEY}
    fwd = lambda b: (g[b] - g["head"]).y      # fighters face +Y
    frames.append({"rel": rel, "root": g["root"], "pelvis": pel,
                   "m": {"hand_l_fwd": fwd("hand_l"), "hand_r_fwd": fwd("hand_r"),
                         "hand_l_up": (g["hand_l"] - g["head"]).z, "hand_r_up": (g["hand_r"] - g["head"]).z}})
gate = os.environ.get("XOX_LOOP_GATE", "m['hand_l_fwd'] >= 35 and m['hand_r_fwd'] >= 35")
ok = [eval(gate, {}, {"m": f["m"]}) for f in frames]


def diff(a, b):
    return sum((a["rel"][k] - b["rel"][k]).length() for k in KEY) / len(KEY)


best = []
for a in range(1, n - 1):
    for b in range(a + int(LMIN * FPS), min(n - 1, a + int(LMAX * FPS)) + 1):
        if not all(ok[a:b + 1]):
            continue
        seam = diff(frames[a], frames[b])
        vel = sum(((frames[a + 1]["rel"][k] - frames[a]["rel"][k]) - (frames[b + 1]["rel"][k] - frames[b]["rel"][k])).length()
                  for k in KEY) / len(KEY)
        travel = (frames[b]["root"] - frames[a]["root"]).length()
        best.append((seam + 0.5 * vel + 0.2 * travel, a, b, seam, vel, travel))
best.sort()
rep = {"anim": PATH, "length_s": round(L, 3), "gate": gate, "frames_passing_gate": sum(ok),
       "per_frame": [{"t": round(i / FPS, 2), **{k: round(v, 1) for k, v in f["m"].items()}} for i, f in enumerate(frames)][::3],
       "top": [{"start_s": round(a / FPS, 3), "end_s": round(b / FPS, 3), "cost": round(c, 2), "seam_cm": round(s, 2),
                "vel_mismatch_cm_per_frame": round(v, 2), "root_travel_cm": round(t, 1)} for c, a, b, s, v, t in best[:8]]}
name = PATH.rsplit("/", 1)[1]
json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", f"loop_{name}.json"), "w"), indent=1)
