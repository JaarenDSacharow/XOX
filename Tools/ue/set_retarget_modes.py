"""SKEL_Fighter bone translation retargeting for mixed proportions (spec fighter-skeleton: shared skeleton).

Every fighter shares SKEL_Fighter but has its own bone positions (per-mesh ref pose). With the default (Animation)
mode a clip's bone translations - baked on the reference proportions - override the mesh's own, so a 165 cm fighter
gets the 180 cm reference's bone lengths (seen first as eyeballs floating above Rin's eyes).
Standard UE setup: root + IK bones = Animation, pelvis = AnimationScaled (height-scaled root motion / hip height),
every other bone = Skeleton (the mesh's own bone lengths).
  UnrealEditor-Cmd.exe Game/XOX.uproject -run=pythonscript -script=Tools/ue/set_retarget_modes.py
Report: Tools/ue/out/retarget_modes.json
"""
import json
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PATH = "/Game/Characters/_Shared/SKEL_Fighter"
sk = unreal.load_asset(PATH)
names = [str(n) for n in unreal.AnimPoseExtensions.get_bone_names(unreal.AnimPoseExtensions.get_reference_pose(sk))]
nodes = sk.get_editor_property("bone_tree")
M = unreal.BoneTranslationRetargetingMode


def expected(n):
    return M.ANIMATION if (n == "root" or n.startswith("ik_")) else (M.ANIMATION_SCALED if n == "pelvis" else M.SKELETON)


# UE Python can read but not write Skeleton.bone_tree (read-only, no API setter): this script VERIFIES the modes set
# in the Skeleton editor (right-click root > Recursively Set Translation Retargeting Skeleton; root + ik_* = Animation;
# pelvis = Animation Scaled) and reports any bone that differs.
counts, wrong = {}, {}
for i, n in enumerate(names):
    mode = nodes[i].get_editor_property("translation_retargeting_mode")
    counts[str(mode)] = counts.get(str(mode), 0) + 1
    ok_alt = n in ("ik_hand_l", "ik_hand_r") and mode == M.SKELETON   # hand IK targets under ik_hand_gun: either is fine
    if mode != expected(n) and not ok_alt:
        wrong[n] = {"is": str(mode), "expected": str(expected(n))}
check = {"pass": not wrong, "wrong": wrong}
json.dump({"counts": counts, **check}, open(os.path.join(ROOT, "Tools", "ue", "out", "retarget_modes.json"), "w"),
          indent=1)
unreal.log("[XOX] retarget modes: " + json.dumps({"counts": counts, **check}))
