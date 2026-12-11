"""Two-fighter grapple station in RigGym + in-engine alignment check (task 5.3).

For each pairing (attacker cm, defender cm) in (160,205), (205,160), (160,160), (205,205):
  * attacker / defender = SK_FighterRef_F scaled to height, facing each other, playing A_Mocap_ClinchAttack (end) and
    A_Mocap_ClinchDefend (upright guard) paused at fixed times (shown in the level)
  * warp: attacker root slides along its facing so the defender's neck sits at ~85% arm reach, never closer than
    chest contact (motion-warping step)
  * IK: the attacker's ControlRigComponent runs CR_XOX_ClinchIK; its bones are fed the animated pose, hand targets
    are set to the defender's grab_neck (+-4 cm), ik_alpha = 1; hand errors are read back from the rig
Report: Tools/ue/out/grapple_station.json (spec: each hand within 3 cm).
"""
import json
import math
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xox_clinch import body_facing_deg  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
MESH = eal.load_asset("/Game/Characters/_Shared/SK_FighterRef_F")
A_CLIP = eal.load_asset("/Game/Characters/_Shared/Anims/Mocap/A_Mocap_ClinchAttack")
D_CLIP = eal.load_asset("/Game/Characters/_Shared/Anims/Mocap/A_Mocap_ClinchDefend")
RIG = eal.load_asset("/Game/Characters/_Shared/Rigs/CR_XOX_ClinchIK")
REF_H = 180.17
T_A, T_D = 1.80, 0.30   # attacker: collar-tie hold (Meshy v2 take); defender: upright guard
MAX_TIPTOE_CM = 9.0      # bounded heel raise (full relevé for a 160 cm fighter is ~8-10 cm)
TAG = "XOX_Grapple"
REF = ("ref", MESH, REF_H)
CHAR = os.environ.get("XOX_GRAPPLE_CHAR")              # e.g. /Game/Characters/C001/SK_C001_Body_Fight (task 8.4)
CHAR_H = float(os.environ.get("XOX_GRAPPLE_CHAR_H", 165))
if CHAR:
    C = (CHAR.rsplit("/", 1)[1].split("_")[1], eal.load_asset(CHAR), CHAR_H)   # e.g. ("C001", mesh, 165): native size
    PAIRS = [((C, CHAR_H), (REF, 160)), ((C, CHAR_H), (REF, 205)), ((REF, 160), (C, CHAR_H)), ((REF, 205), (C, CHAR_H))]
else:
    PAIRS = [((REF, a_), (REF, d_)) for a_, d_ in ((160, 205), (205, 160), (160, 160), (205, 205))]
rep = {"pairs": {}, "notes": []}

world = unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Dev/RigGym")
for a in eas.get_all_level_actors():
    if TAG in [str(t) for t in a.tags]:
        eas.destroy_actor(a)

def _opts(mesh):
    o = unreal.AnimPoseEvaluationOptions()
    o.should_retarget = False
    o.optional_skeletal_mesh = mesh
    return o


def pose_world(clip, t, xf, mesh=MESH):
    """World transforms of every bone for clip at time t on an actor with transform xf (mesh: its own bone lengths)."""
    p = unreal.AnimPoseExtensions.get_anim_pose_at_time(clip, t, _opts(mesh))
    out = {}
    for b in unreal.AnimPoseExtensions.get_bone_names(p):
        cs = unreal.AnimPoseExtensions.get_bone_pose(p, b, unreal.AnimPoseSpaces.WORLD)
        out[str(b)] = cs * xf
    return out


_ns = MESH.find_socket("grab_neck")
neck_bone = str(_ns.get_editor_property("bone_name"))
neck_rel = MESH.find_socket("grab_neck").get_editor_property("relative_location")


def spawn_fighter(label, loc, yaw, scale, clip, t, mesh=MESH):
    a = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, loc, unreal.Rotator(roll=0, pitch=0, yaw=yaw))
    a.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    c = a.skeletal_mesh_component
    c.set_editor_property("skeletal_mesh_asset", mesh)
    c.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    pd = unreal.SingleAnimationPlayData()
    pd.set_editor_property("anim_to_play", clip)
    pd.set_editor_property("saved_position", t)
    pd.set_editor_property("saved_playing", False)
    c.set_editor_property("animation_data", pd)
    a.tags = [TAG]
    a.set_actor_label(label)
    # the clip's root motion moves the body away from the actor: shift the actor back so the body stands at `loc`
    pw = pose_world(clip, t, a.get_actor_transform(), mesh)
    off = pw["pelvis"].translation - a.get_actor_location()
    a.set_actor_location(a.get_actor_location() - unreal.Vector(off.x, off.y, 0), False, False)
    return a


def add_control_rig(actor):
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    handles = sds.k2_gather_subobject_data_for_instance(actor)
    params = unreal.AddNewSubobjectParams(parent_handle=handles[0], new_class=unreal.ControlRigComponent,
                                          blueprint_context=None)
    handle, fail = sds.add_new_subobject(params)
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    comp = lib.get_object(lib.get_data(handle))
    import warnings
    if hasattr(comp, "set_control_rig_class"):
        comp.set_control_rig_class(RIG.generated_class())
    else:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            comp.set_editor_property("control_rig_class", RIG.generated_class())
    comp.add_mapped_complete_skeletal_mesh(actor.skeletal_mesh_component, unreal.ControlRigComponentMapDirection.OUTPUT)
    return comp


WS = unreal.ControlRigComponentSpace.WORLD_SPACE
for i, ((A_, ah), (D_, dh)) in enumerate(PAIRS):
    (alab, amesh, anat), (dlab, dmesh, dnat) = A_, D_
    sa, sd = ah / anat, dh / dnat
    base = unreal.Vector(-600 + i * 400, -900, 0)
    spacing = 110 * (sa + sd) / 2        # start apart; the warp closes the distance
    # orientation warp: yaw each actor so the *body* faces the opponent (+Y / -Y) at the sampled time
    a_yaw = 90.0 - body_facing_deg(A_CLIP, T_A, amesh)
    d_yaw = -90.0 - body_facing_deg(D_CLIP, T_D, dmesh)
    key = f"{alab}{ah:g}_vs_{dlab}{dh:g}"
    att = spawn_fighter(f"Grapple_{key}_Attacker", base, a_yaw, sa, A_CLIP, T_A, amesh)
    dfd = spawn_fighter(f"Grapple_{key}_Defender", base + unreal.Vector(0, spacing, 0), d_yaw, sd, D_CLIP, T_D, dmesh)
    # defender grab_neck target (+-4 cm lateral, scaled)
    dpose = pose_world(D_CLIP, T_D, dfd.get_actor_transform(), dmesh)
    nb = dpose[neck_bone]
    neck_w = nb.transform_location(neck_rel)
    d_right = unreal.Vector(1, 0, 0)          # bodies face +Y / -Y after the orientation warp: lateral axis is X
    targets = {"l": neck_w - d_right * (4 * sd), "r": neck_w + d_right * (4 * sd)}
    # warp: attacker forward so the targets sit at ~85% reach, not closer than chest contact
    apose = pose_world(A_CLIP, T_A, att.get_actor_transform(), amesh)
    fwd = unreal.Vector(0, 1, 0)               # attacker body faces +Y at T_A after the orientation warp
    sh = (apose["upperarm_l"].translation + apose["upperarm_r"].translation) * 0.5
    reach = ((apose["lowerarm_l"].translation - apose["upperarm_l"].translation).length()
             + (apose["hand_l"].translation - apose["lowerarm_l"].translation).length())
    mid = (targets["l"] + targets["r"]) * 0.5
    rel = mid - sh
    horiz = rel.dot(fwd)
    vert = math.sqrt(max(0.0, rel.length() ** 2 - horiz ** 2))
    want = 0.85 * reach
    warp = horiz - math.sqrt(max(0.0, want ** 2 - vert ** 2))
    chest_gap = (dpose["spine_05"].translation - apose["spine_05"].translation).dot(fwd)
    min_sep = 0.11 * (ah + dh) / 2
    clamped = warp > chest_gap - min_sep
    warp = min(warp, chest_gap - min_sep)
    att.set_actor_location(att.get_actor_location() + fwd * warp, False, False)
    apose = pose_world(A_CLIP, T_A, att.get_actor_transform(), amesh)
    # tiptoe: if the neck is still beyond arm reach after the warp, rise (bounded) so the IK can close it
    sh = (apose["upperarm_l"].translation + apose["upperarm_r"].translation) * 0.5
    short = max((targets[s] - sh).length() for s in "lr") - 0.97 * (reach + 0.08 * reach)   # + clavicle slack
    tiptoe = max(0.0, min(MAX_TIPTOE_CM, short))
    if tiptoe > 0:
        att.set_actor_location(att.get_actor_location() + unreal.Vector(0, 0, tiptoe), False, False)
        apose = pose_world(A_CLIP, T_A, att.get_actor_transform(), amesh)
    res = {"yaw_warp_deg": {"attacker": round(a_yaw, 1), "defender": round(d_yaw - 180, 1)}, "warp_cm": round(warp, 1), "warp_clamped_by_body_contact": clamped, "arm_reach_cm": round(reach, 1),
           "tiptoe_cm": round(tiptoe, 1)}
    tl = lambda v: [round(v.x, 1), round(v.y, 1), round(v.z, 1)]
    res["_dbg"] = {"att_loc": tl(att.get_actor_location()), "dfd_loc": tl(dfd.get_actor_location()), "fwd": tl(fwd),
                   "att_pelvis": tl(apose["pelvis"].translation), "dfd_pelvis": tl(dpose["pelvis"].translation),
                   "att_sp5": tl(apose["spine_05"].translation), "dfd_sp5": tl(dpose["spine_05"].translation),
                   "chest_gap": round(chest_gap, 1), "min_sep": round(min_sep, 1), "horiz": round(horiz, 1),
                   "neck": tl(neck_w)}
    try:
        crc = add_control_rig(att)
        # use the fed-in animated pose as the IK input (by default the component resets to the reference pose)
        props = {}
        for prop in ("reset_transform_before_tick", "reset_initials_before_setup"):
            try:
                crc.set_editor_property(prop, False)
                props[prop] = False
            except Exception as e:
                props[prop] = f"n/a ({e})"
        res["crc_props"] = props
        crc.update(0.0)                       # initialise the rig once before feeding the pose

        def solve(pose):
            for b, xf in pose.items():
                crc.set_bone_transform(b, xf, WS, 1.0, False)
            for s_ in "lr":
                crc.set_control_transform(f"ctrl_hand_{s_}", unreal.Transform(location=targets[s_]), WS)
            crc.set_control_float("ik_alpha", 1.0)
            crc.update(0.0)
            return {s_: round((crc.get_bone_transform(f"hand_{s_}", WS).translation - targets[s_]).length(), 2) for s_ in "lr"}

        err = solve(apose)
        for _ in range(10):                   # measured tiptoe: rise by the residual, bounded by MAX_TIPTOE_CM
            worst = max(err.values())
            if worst <= 3.0 or tiptoe >= MAX_TIPTOE_CM:
                break
            dz = min(max(worst - 2.0, 0.5), MAX_TIPTOE_CM - tiptoe)
            tiptoe += dz
            att.set_actor_location(att.get_actor_location() + unreal.Vector(0, 0, dz), False, False)
            apose = pose_world(A_CLIP, T_A, att.get_actor_transform(), amesh)
            err = solve(apose)
        res["tiptoe_cm"] = round(tiptoe, 1)
        res["hand_error_cm"] = err
        res["pre_ik_error_cm"] = {s: round((apose[f"hand_{s}"].translation - targets[s]).length(), 1) for s in "lr"}
        res["pass"] = max(err.values()) <= 3.0
        # plausibility: how far did IK move the body (it may drag pelvis/spine to reach)
        solved = {b: crc.get_bone_transform(b, WS).translation for b in apose}
        res["ik_body_shift_cm"] = {b: round((solved[b] - apose[b].translation).length(), 1)
                                   for b in ("pelvis", "spine_03", "spine_05", "head", "upperarm_l", "upperarm_r")}
        tl = lambda v: [round(v.x, 1), round(v.y, 1), round(v.z, 1)]
        res["_skeleton"] = {"attacker": {b: tl(v) for b, v in solved.items()},
                            "attacker_input": {b: tl(x.translation) for b, x in apose.items()},
                            "defender": {b: tl(x.translation) for b, x in dpose.items()},
                            "targets": {k: tl(v) for k, v in targets.items()}}
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
    rep["pairs"][key] = res

unreal.EditorLoadingAndSavingUtils.save_map(world, "/Game/Maps/Dev/RigGym")
json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", f"grapple_station{'_' + C[0] if CHAR else ''}.json"), "w"), indent=1)
unreal.log("[XOX] grapple station: " + json.dumps(rep))
