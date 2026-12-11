"""Wrist bend + finger spread, source (Mixamo) vs retargeted (Fighter), for one clip.

  env XOX_CLIP (default LeadJab). Report: Tools/ue/out/hands_<clip>.json
Wrist bend = angle between forearm and hand (wrist -> middle knuckle), relative to the skeleton's reference pose.
Finger spread = angle between the index and pinky proximal phalanges.
"""
import json
import math
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CLIP = os.environ.get("XOX_CLIP", "LeadJab")
eal = unreal.EditorAssetLibrary
SRC = eal.load_asset(f"/Game/Characters/_Shared/Mixamo/A_Mixamo_{CLIP}")
TGT = eal.load_asset(f"/Game/Characters/_Shared/Anims/Mocap/A_Mocap_{CLIP}")
SRC_MESH = eal.load_asset("/Game/Characters/_Shared/Mixamo/SK_MixamoSource")
TGT_MESH = eal.load_asset("/Game/Characters/_Shared/SK_FighterRef_F")


def names(mesh):
    ref = unreal.AnimPoseExtensions.get_reference_pose(mesh.skeleton)
    return [str(b) for b in unreal.AnimPoseExtensions.get_bone_names(ref)]


sn = names(SRC_MESH)
find = lambda key: next(b for b in sn if b.split(":")[-1] == key)
S = {s: {"fore": find(f"{S_}ForeArm"), "hand": find(f"{S_}Hand"), "mid": find(f"{S_}HandMiddle1"),
         "idx1": find(f"{S_}HandIndex1"), "idx2": find(f"{S_}HandIndex2"),
         "pk1": find(f"{S_}HandPinky1"), "pk2": find(f"{S_}HandPinky2")} for s, S_ in (("l", "Left"), ("r", "Right"))}
T = {s: {"fore": f"lowerarm_{s}", "hand": f"hand_{s}", "mid": f"middle_01_{s}", "idx1": f"index_01_{s}",
         "idx2": f"index_02_{s}", "pk1": f"pinky_01_{s}", "pk2": f"pinky_02_{s}"} for s in "lr"}


def ang(a, b):
    la, lb = a.length(), b.length()
    if la < 1e-6 or lb < 1e-6:
        return 0.0
    return math.degrees(math.acos(max(-1.0, min(1.0, a.dot(b) / (la * lb)))))


def measure(pose, M):
    g = lambda b: unreal.AnimPoseExtensions.get_bone_pose(pose, b, unreal.AnimPoseSpaces.WORLD).translation
    out = {}
    for s, m in M.items():
        fore, hand, mid = g(m["fore"]), g(m["hand"]), g(m["mid"])
        out[f"wrist_{s}"] = ang(hand - fore, mid - hand)
        out[f"spread_{s}"] = ang(g(m["idx2"]) - g(m["idx1"]), g(m["pk2"]) - g(m["pk1"]))
    return out


def series(anim, mesh, M):
    o = unreal.AnimPoseEvaluationOptions()
    o.should_retarget = False
    o.optional_skeletal_mesh = mesh
    ref = measure(unreal.AnimPoseExtensions.get_reference_pose(mesh.skeleton), M)
    L = unreal.AnimationLibrary.get_sequence_length(anim)
    n = unreal.AnimationLibrary.get_num_frames(anim)
    rows = [measure(unreal.AnimPoseExtensions.get_anim_pose_at_time(anim, L * i / n, o), M) for i in range(n)]
    return ref, rows


rep = {}
for tag, anim, mesh, M in (("source", SRC, SRC_MESH, S), ("target", TGT, TGT_MESH, T)):
    ref, rows = series(anim, mesh, M)
    rep[tag] = {"ref": {k: round(v, 1) for k, v in ref.items()},
                "mean": {k: round(sum(r[k] for r in rows) / len(rows), 1) for k in ref},
                "max": {k: round(max(r[k] for r in rows), 1) for k in ref},
                "frames": [{k: round(v, 1) for k, v in r.items()} for r in rows[::10]]}
json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", f"hands_{CLIP}.json"), "w"), indent=1)
