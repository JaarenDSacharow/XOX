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
counts = {}
for i, n in enumerate(names):
    mode = M.ANIMATION if (n == "root" or n.startswith("ik_")) else (M.ANIMATION_SCALED if n == "pelvis" else M.SKELETON)
    node = nodes[i]
    node.set_editor_property("translation_retargeting_mode", mode)
    nodes[i] = node
    counts[str(mode)] = counts.get(str(mode), 0) + 1
sk.set_editor_property("bone_tree", nodes)
unreal.EditorAssetLibrary.save_asset(PATH, only_if_is_dirty=False)
check = {names[i]: str(sk.get_editor_property("bone_tree")[i].get_editor_property("translation_retargeting_mode"))
         for i in range(len(names)) if names[i] in ("root", "pelvis", "spine_01", "FACIAL_eye_l", "ik_foot_l")}
json.dump({"counts": counts, "sample": check}, open(os.path.join(ROOT, "Tools", "ue", "out", "retarget_modes.json"), "w"),
          indent=1)
unreal.log("[XOX] retarget modes: " + json.dumps(counts))
