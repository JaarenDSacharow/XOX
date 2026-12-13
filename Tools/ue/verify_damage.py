"""Task 7.4 runtime check: fight damage rises 0 -> 0.6 mid-play with no mesh swap and no hitch (spec facial-rig,
"Damage accumulates mid-bout").

Runs inside the open editor over MCP, RigGym open (place_c001.py staged Rin):
    import runpy; ns = runpy.run_path("C:/DEV/XOX/Tools/ue/verify_damage.py")
    await ns["run"](call_tool)
In PIE, a copy of Rin stands where C001_Rin does. A per-frame tick callback writes the damage amounts to her mesh
component's Custom Primitive Data (the way the combat system drives M_XOX_Cel: 0 bruise, 1 cut, 2 redness, 3 blush,
4 sweat) and records each frame's time:
  hold 0 (baseline) -> ramp 0 -> 0.6 over RAMP frames -> hold 0.6.
Checks: same skeletal mesh asset and the same material objects before and after (nothing swapped, no dynamic
material instances created); no ramp/hold frame slower than max(2 x baseline p95, baseline max + 8 ms).
That the bruising shows, in proportion, is measured on the close-up captures (Tools/check_damage_captures.py).
Report: Tools/ue/out/damage_check.json (pass flag, per-phase frame times).
"""
import asyncio
import json
import os

import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MESH = "/Game/Characters/C001/SK_C001_Body_Fight"
BASE, RAMP, HOLD = 90, 60, 90
TARGET = 0.6
eal = unreal.EditorAssetLibrary


async def run(call_tool, settle=1.5):
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    acts = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    staged = acts.get("C001_Rin")
    loc = staged.get_actor_location() if staged else unreal.Vector(0, 420, 0)
    rot = staged.get_actor_rotation() if staged else unreal.Rotator(0, 0, 180)
    rin = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, loc, rot)
    c = rin.skeletal_mesh_component
    c.set_skinned_asset_and_update(eal.load_asset(MESH))
    c.set_editor_property("visibility_based_anim_tick_option",
                          unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    rin.tags = ["XOX_DMG_RIN"]
    if staged:
        staged.set_actor_hidden_in_game(True)
    rep = {"frames": {"base": BASE, "ramp": RAMP, "hold": HOLD}, "target": TARGET}
    handle = None
    try:
        await call_tool("EditorToolset.EditorAppToolset.StartPIE")
        pw = None
        for _ in range(600):
            await asyncio.sleep(0.05)
            pw = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
            if pw:
                break
        if not pw:
            raise RuntimeError("PIE did not start")
        await asyncio.sleep(settle)
        lc = unreal.GameplayStatics.get_all_actors_with_tag(pw, "XOX_DMG_RIN")[0].skeletal_mesh_component
        mesh0 = lc.get_skinned_asset()
        mats0 = [m.get_path_name() if m else None for m in lc.get_materials()]
        dts, done = [], asyncio.get_event_loop().create_future()

        def tick(dt):
            i = len(dts)
            if i < BASE:
                a = 0.0
            elif i < BASE + RAMP:
                a = TARGET * (i - BASE + 1) / RAMP
            else:
                a = TARGET
            for k in (0, 1, 2):                       # bruise, cut, redness: the "face damage" the combat system raises
                lc.set_custom_primitive_data_float(k, a)
            dts.append(float(dt))
            if len(dts) >= BASE + RAMP + HOLD and not done.done():
                done.set_result(True)

        handle = unreal.register_slate_post_tick_callback(tick)
        for _ in range(2400):
            if done.done():
                break
            await asyncio.sleep(0.02)
        unreal.unregister_slate_post_tick_callback(handle)
        handle = None
        mesh1 = lc.get_skinned_asset()
        mats1 = [m.get_path_name() if m else None for m in lc.get_materials()]
        ms = [d * 1000 for d in dts]
        b, r, h = ms[:BASE], ms[BASE:BASE + RAMP], ms[BASE + RAMP:]
        p95 = sorted(b)[int(0.95 * (len(b) - 1))]
        limit = max(2 * p95, max(b) + 8.0)

        def stats(x):
            return {"n": len(x), "mean_ms": round(sum(x) / max(len(x), 1), 2), "max_ms": round(max(x), 2) if x else None}

        rep.update({
            "base": stats(b), "ramp": stats(r), "hold": stats(h), "hitch_limit_ms": round(limit, 2),
            "mesh_same": mesh0 == mesh1, "materials_same": mats0 == mats1,
            "dynamic_materials": [m for m in mats1 if m and "MaterialInstanceDynamic" in m],
            "materials": mats1,
            # the runtime values live in UPrimitiveComponent's CustomPrimitiveDataInternal, which Python cannot read
            # (custom_primitive_data is the designer default); that the shapes show is checked on the close-up
            # captures (Tools/check_damage_captures.py)
        })
        rep["no_hitch"] = max(r + h) <= limit
        rep["pass"] = bool(rep["no_hitch"] and rep["mesh_same"] and rep["materials_same"] and not rep["dynamic_materials"])
    finally:
        if handle is not None:
            unreal.unregister_slate_post_tick_callback(handle)
        try:
            await call_tool("EditorToolset.EditorAppToolset.StopPIE")
        except Exception:
            pass
        eas.destroy_actor(rin)
        if staged:
            staged.set_actor_hidden_in_game(False)
    os.makedirs(os.path.join(ROOT, "Tools", "ue", "out"), exist_ok=True)
    json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", "damage_check.json"), "w"), indent=1)
    unreal.log("[XOX] damage check: " + json.dumps({k: rep[k] for k in ("pass", "base", "ramp", "hold", "hitch_limit_ms")}))
    return rep
