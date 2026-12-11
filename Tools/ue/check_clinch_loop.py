"""Clinch attack hold loop: flag A_Mocap_ClinchAttack_HoldLoop as looping and check the seams.

Gameplay chains A_Mocap_ClinchAttack_Entry -> _HoldLoop (looping, for as long as the clinch lasts) -> _Release.
A_Mocap_ClinchAttack_Held bakes Entry + HoldLoop x4 + Release into one clip for previews/cinematics.
(Montage sections / segments are read-only from Python in UE 5.9, so no montage is authored here.)
Report: Tools/ue/out/clinch_loop.json
  * loop_seam_cm: mean/max bone jump from HoldLoop's last frame to its first (what a loop wrap shows)
  * hold_to_release_cm / entry_to_hold_cm: bone jump at the clip joins
"""
import json
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
D = "/Game/Characters/_Shared/Anims/Mocap"
eal = unreal.EditorAssetLibrary
mesh = eal.load_asset("/Game/Characters/_Shared/SK_FighterRef_F")
E, H, R = (eal.load_asset(f"{D}/A_Mocap_ClinchAttack_{p}") for p in ("Entry", "HoldLoop", "Release"))
rep = {"steps": []}

# looping flag on the hold clip (used by AnimBP sequence players / previews)
for prop in ("loop", "b_loop"):
    try:
        H.set_editor_property(prop, True)
        rep["steps"].append(f"HoldLoop.{prop}=True")
        break
    except Exception as e:
        rep["steps"].append(f"HoldLoop.{prop}: {e}")
eal.save_asset(H.get_path_name())

opts = unreal.AnimPoseEvaluationOptions()
opts.should_retarget = False
opts.optional_skeletal_mesh = mesh


def pose(anim, t):
    p = unreal.AnimPoseExtensions.get_anim_pose_at_time(anim, t, opts)
    root = unreal.AnimPoseExtensions.get_bone_pose(p, "root", unreal.AnimPoseSpaces.WORLD).translation
    return {str(b): unreal.AnimPoseExtensions.get_bone_pose(p, b, unreal.AnimPoseSpaces.WORLD).translation - root
            for b in unreal.AnimPoseExtensions.get_bone_names(p)}


def jump(p, q):
    d = [(p[b] - q[b]).length() for b in p]
    return {"mean": round(sum(d) / len(d), 2), "max": round(max(d), 2)}


L = lambda a: unreal.AnimationLibrary.get_sequence_length(a)
eps = 1.0 / 60
rep["lengths_s"] = {"entry": round(L(E), 3), "hold": round(L(H), 3), "release": round(L(R), 3)}
rep["loop_seam_cm"] = jump(pose(H, L(H) - eps), pose(H, 0.0))
rep["loop_step_typical_cm"] = jump(pose(H, L(H) / 2), pose(H, L(H) / 2 + 1.0 / 30))
rep["entry_to_hold_cm"] = jump(pose(E, L(E) - eps), pose(H, 0.0))
rep["hold_to_release_cm"] = jump(pose(H, L(H) - eps), pose(R, 0.0))

# baked preview clip: Entry + HoldLoop x4 + Release in one sequence
Hd = eal.load_asset(f"{D}/A_Mocap_ClinchAttack_Held")
rep["held_length_s"] = round(L(Hd), 3)
mx = 0.0
n = int(L(Hd) * 30)
prev = pose(Hd, 0.0)
for i in range(1, n):
    cur = pose(Hd, i / 30)
    mx = max(mx, jump(prev, cur)["max"])
    prev = cur
rep["held_max_bone_step_cm_per_frame"] = round(mx, 2)
am = f"{D}/AM_ClinchAttack"
if eal.does_asset_exist(am):
    eal.delete_asset(am)
json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", "clinch_loop.json"), "w"), indent=1)
