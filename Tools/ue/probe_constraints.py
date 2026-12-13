"""Task 8.2 diagnostic: the constraints the game actually runs with, against what the Physics Asset holds.

Runs inside the open editor over MCP, RigGym open:
    import runpy; ns = runpy.run_path("C:/DEV/XOX/Tools/ue/probe_constraints.py")
    await ns["run"](call_tool)                  # env XOX_MESH (default C001)
Writes Tools/ue/out/probe_constraints_<mesh>.json.

1. Saved: the asset's ConstraintSetup array by index (PhysicsAssetEditorSubsystem): bones, motions, limits, offsets.
2. Live: in PIE, a fighter in the bind pose switched to ragdoll; every constraint instance of its component
   (SkeletalMeshComponent.get_constraints + ConstraintInstanceBlueprintLibrary): attached bodies, limits, soft limits,
   projection, collision. Then, over 0.3 s of free fall, each joint's gap (the child bone's origin against where its
   parent's frame puts it: a working joint holds it at ~0) and its rotation away from the bind pose.
"""
import asyncio
import json
import math
import os

import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MESH_PATH = os.environ.get("XOX_MESH", "/Game/Characters/C001/SK_C001_Body_Fight")
NAME = MESH_PATH.rsplit("/", 1)[1]
AT = unreal.Vector(*[float(x) for x in os.environ.get("XOX_PROBE_AT", "-130,230,120").split(",")])
CIL = unreal.ConstraintInstanceBlueprintLibrary


def qv(q):
    return (q.x, q.y, q.z, q.w)


def qinv(a):
    return (-a[0], -a[1], -a[2], a[3])


def qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def _e(x):
    return str(x).split(".")[-1].split(":")[0].strip("<> ")


def saved():
    unreal.load_module("PhysicsAssetEditor")
    ss = unreal.get_editor_subsystem(unreal.PhysicsAssetEditorSubsystem)
    pa = unreal.EditorAssetLibrary.load_asset(MESH_PATH + "_PhysicsAsset")
    out = {}
    for i in range(ss.get_constraint_count(pa)):
        b1, b2 = ss.get_constraint_bone_names(pa, i)
        off = ss.get_constraint_angular_rotation_offset(pa, i)
        out[str(b1)] = {"index": i, "parent": str(b2),
                        "limits": [round(x, 1) for x in ss.get_constraint_angular_limits(pa, i)],
                        "motions": [_e(m) for m in ss.get_constraint_angular_motion(pa, i)],
                        "offset_pitch_yaw": [round(off.pitch, 1), round(off.yaw, 1)],
                        "collision_disabled": ss.is_constraint_collision_disabled(pa, i)}
    return out


def _vals(t):
    return list(t[1:]) if isinstance(t, tuple) else [t]


def live_instance(acc):
    names = _vals(CIL.get_attached_body_names(acc))
    lim = _vals(CIL.get_angular_limits(acc))
    sw = _vals(CIL.get_angular_soft_swing_limit_params(acc))
    tw = _vals(CIL.get_angular_soft_twist_limit_params(acc))
    pr = _vals(CIL.get_projection_params(acc))
    return {"parent_body": str(names[0]), "child_body": str(names[1]),
            "motions": [_e(lim[0]), _e(lim[2]), _e(lim[4])],
            "limits": [round(lim[1], 1), round(lim[3], 1), round(lim[5], 1)],
            "soft_swing": bool(sw[0]), "soft_twist": bool(tw[0]), "projection": bool(pr[0]),
            "disable_collision": CIL.get_disable_collsion(acc)}


async def run(call_tool):
    rep = {"mesh": MESH_PATH, "saved": saved()}
    mesh = unreal.EditorAssetLibrary.load_asset(MESH_PATH)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    a = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, AT, unreal.Rotator(0, 0, 0))
    a.tags = ["XOXP_PROBE"]
    c = a.skeletal_mesh_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_skinned_asset_and_update(mesh)
    try:
        await call_tool("EditorToolset.EditorAppToolset.StartPIE")
        world = None
        for _ in range(600):
            await asyncio.sleep(0.05)
            world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
            if world:
                break
        if not world:
            raise RuntimeError("PIE did not start")
        await asyncio.sleep(0.5)
        lc = unreal.GameplayStatics.get_all_actors_with_tag(world, "XOXP_PROBE")[0].skeletal_mesh_component
        pa_live = lc.get_physics_asset() if hasattr(lc, "get_physics_asset") else None
        rep["live_physics_asset"] = pa_live.get_path_name() if pa_live else None
        lc.set_collision_profile_name("Ragdoll")
        bones = [unreal.Name(b) for b in ["pelvis"] + list(rep["saved"])]
        if os.environ.get("XOX_PROBE_NOCOLL") == "1":       # experiment: no self-collision at all
            rep["nocoll"] = unreal.PhysicsControlBPLibrary.disable_collision_between_body_arrays(lc, bones, lc, bones)
        if os.environ.get("XOX_PROBE_LOCK") == "1":         # experiment: every joint locked
            L = unreal.AngularConstraintMotion.ACM_LOCKED
            for acc in lc.get_constraints(True):
                CIL.set_angular_limits(acc, L, 0.0, L, 0.0, L, 0.0)
            rep["locked"] = True
        if os.environ.get("XOX_PROBE_NOPROJ") == "1":       # experiment: projection off
            for acc in lc.get_constraints(True):
                CIL.set_projection_params(acc, False, 0.0, 0.0)
        if os.environ.get("XOX_PROBE_NOMASSCOND") == "1":   # experiment: mass conditioning off
            for acc in lc.get_constraints(True):
                CIL.set_mass_conditioning_enabled(acc, False)
        rep["mass_kg"] = {str(b): round(lc.get_bone_mass(b, True), 2) for b in bones}
        if os.environ.get("XOX_PROBE_NOGRAV") == "1":       # experiment: no gravity
            lc.set_enable_gravity(False)
        lc.set_all_bodies_simulate_physics(True)
        lc.set_simulate_physics(True)
        lc.wake_all_rigid_bodies()
        cons = lc.get_constraints(True)
        rep["live_count"] = len(cons)
        rep["live"] = {}
        for acc in cons:
            li = live_instance(acc)
            rep["live"].setdefault(li["child_body"], []).append(li)
        # joint gap and rotation over the first 0.3 s
        sv = rep["saved"]
        ref = {b: lc.get_socket_transform(b, unreal.RelativeTransformSpace.RTS_WORLD) for b in
               set(sv) | {s["parent"] for s in sv.values()}}
        rel0 = {ch: ref[s["parent"]].inverse_transform_location(ref[ch].translation) for ch, s in sv.items()}
        track = []
        for t in (0.05, 0.1, 0.2, 0.3):
            await asyncio.sleep(0.05 if t == 0.05 else (0.05 if t == 0.1 else 0.1))
            row = {"t": t, "pelvis_z": round(lc.get_socket_location("pelvis").z, 1)}
            for ch, s in sv.items():
                if ch == "pelvis_z":
                    continue
                tp = lc.get_socket_transform(s["parent"], unreal.RelativeTransformSpace.RTS_WORLD)
                tc = lc.get_socket_transform(ch, unreal.RelativeTransformSpace.RTS_WORLD)
                gap = (tp.transform_location(rel0[ch]) - tc.translation).length()
                q0 = qmul(qinv(qv(ref[s["parent"]].rotation)), qv(ref[ch].rotation))
                q1 = qmul(qinv(qv(tp.rotation)), qv(tc.rotation))
                d = qmul(qinv(q0), q1)
                ang = math.degrees(2 * math.acos(min(1.0, abs(d[3]))))
                row[ch] = [round(gap, 1), round(ang, 1)]
            track.append(row)
        rep["track"] = track
    finally:
        try:
            await call_tool("EditorToolset.EditorAppToolset.StopPIE")
        except Exception:
            pass
        eas.destroy_actor(a)
    json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", f"probe_constraints_{NAME}{os.environ.get('XOX_PROBE_TAG', '')}.json"), "w"), indent=1)
    return rep
