"""Check a fighter's Physics Asset in Play-In-Editor (task 8.2): knockout ragdoll and the head-only hit reaction.

Runs inside the open editor over MCP, with RigGym open in the editor:
    import runpy; ns = runpy.run_path("C:/DEV/XOX/Tools/ue/verify_physics.py")
    await ns["run"](call_tool)                # env XOX_MESH (default C001)
Writes Tools/ue/out/physics_check_<mesh>.json and stills to Tools/ue/out/anim_previews/physics_<mesh>/.

Knockout: the fighter plays the fight idle, is switched to full ragdoll with a push to the chest (a knockout punch) and
settles for 4 s. Measured on every frame sample: penetration between bodies that are not parent and child (capsule
against capsule, > 1 cm counts) and each joint's rotation from the reference pose against its limits (+5 deg).
Hit reaction: two fighters play the same idle side by side; on one, only the bodies from neck_01 down the chain (neck,
head) simulate, blended in at 0.6, and take a jab-sized impulse on the head. Measured: how far its head leaves the
animated twin's (should move) while its hands and pelvis stay with the twin's (should not).
"""
import asyncio
import json
import math
import os

import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MESH_PATH = os.environ.get("XOX_MESH", "/Game/Characters/C001/SK_C001_Body_Fight")
IDLE = "/Game/Characters/_Shared/Anims/Mocap/A_Mocap_FightingIdle"
KO_AT = unreal.Vector(-130, 230, 0)
NAME = MESH_PATH.rsplit("/", 1)[1]
OUT = os.path.join(ROOT, "Tools", "ue", "out")
SHOTS = os.path.join(OUT, "anim_previews", f"physics_{NAME}")
T = "PhysicsToolsets.PhysicsAssetToolset."


def qv(q):
    return (q.x, q.y, q.z, q.w)


def qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def qinv(a):
    return (-a[0], -a[1], -a[2], a[3])


def seg_seg(p1, q1, p2, q2):
    """Closest distance between segments p1q1 and p2q2."""
    def sub(a, b):
        return [a[i] - b[i] for i in range(3)]

    def dot(a, b):
        return sum(a[i] * b[i] for i in range(3))
    d1, d2, r = sub(q1, p1), sub(q2, p2), sub(p1, p2)
    a, e, f = dot(d1, d1), dot(d2, d2), dot(d2, r)
    if a <= 1e-9 and e <= 1e-9:
        return math.sqrt(dot(r, r))
    if a <= 1e-9:
        s, t = 0.0, max(0.0, min(1.0, f / e))
    else:
        c = dot(d1, r)
        if e <= 1e-9:
            t, s = 0.0, max(0.0, min(1.0, -c / a))
        else:
            b = dot(d1, d2)
            den = a * e - b * b
            s = max(0.0, min(1.0, (b * f - c * e) / den)) if den > 1e-9 else 0.0
            t = (b * s + f) / e
            if t < 0:
                t, s = 0.0, max(0.0, min(1.0, -c / a))
            elif t > 1:
                t, s = 1.0, max(0.0, min(1.0, (b - c) / a))
    c1 = [p1[i] + d1[i] * s for i in range(3)]
    c2 = [p2[i] + d2[i] * t for i in range(3)]
    return math.sqrt(dot(sub(c1, c2), sub(c1, c2)))


async def run(call_tool):
    import runpy
    bp = runpy.run_path(os.path.join(os.path.dirname(__file__), "build_physics_asset.py"))
    PARENT, LIMITS = bp["PARENT"], bp["LIMITS"]
    phys = json.load(open(os.path.join(OUT, f"physics_{NAME}.json")))
    if phys.get("variant") == "full":                     # every chain bone a body; hinges one-way (0..range)
        PARENT = {ch: c["parent"] for ch, c in phys["constraints"].items()}
        LIMITS = bp["FULL_LIMITS"]
    elif phys.get("variant") == "engine-generated":
        PARENT = {ch: c["parent"] for ch, c in phys["constraints"].items()}
        LIMITS = bp["AUTO_LIMITS"]
        for ch, c in phys["constraints"].items():
            if "uses" in c:
                c["bend_sign"] = 1.0
                c["symmetric"] = True
    pa_ref = {"refPath": phys["physics_asset"]}
    caps = {}
    for b in ["pelvis"] + list(PARENT):
        sh = (await call_tool(T + "GetBodyShapes", physicsAsset=pa_ref, boneName=b))[0]
        caps[b] = sh
    os.makedirs(SHOTS, exist_ok=True)
    mesh = unreal.EditorAssetLibrary.load_asset(MESH_PATH)
    idle = unreal.EditorAssetLibrary.load_asset(IDLE)
    rep = {"mesh": MESH_PATH, "knockout": {}, "hit_reaction": {}}

    # Python spawns only into the editor level, and PIE copies that level: place tagged actors first, find the copies
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    placed = []

    def place(tag, loc, anim):
        a = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, loc, unreal.Rotator(0, 0, 0))
        a.tags = [tag]
        c = a.skeletal_mesh_component
        c.set_mobility(unreal.ComponentMobility.MOVABLE)
        c.set_skinned_asset_and_update(mesh)
        if anim:
            c.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
            pd = unreal.SingleAnimationPlayData()
            pd.set_editor_property("anim_to_play", idle)
            pd.set_editor_property("saved_looping", True)
            pd.set_editor_property("saved_playing", True)
            c.set_editor_property("animation_data", pd)
        placed.append(a)
        return a

    place("XOXP_REF", unreal.Vector(0, 2000, 300), False)
    place("XOXP_KO", KO_AT, os.environ.get("XOX_KO_FROM_REF") != "1")   # clear floor: RigGym's ROM mannequin stands at the origin
    place("XOXP_HIT", unreal.Vector(-60, -260, 0), True)
    place("XOXP_TWIN", unreal.Vector(60, -260, 0), True)
    capl = KO_AT + unreal.Vector(160, 230, 120)
    capa = eas.spawn_actor_from_class(unreal.SceneCapture2D, capl,
                                      unreal.MathLibrary.find_look_at_rotation(capl, KO_AT + unreal.Vector(-60, 0, 40)))
    capa.tags = ["XOXP_CAP"]
    placed.append(capa)
    try:
        return await _run_pie(call_tool, rep, PARENT, LIMITS, phys, caps)
    finally:
        try:
            await call_tool("EditorToolset.EditorAppToolset.StopPIE")
        except Exception:
            pass
        for a in placed:
            eas.destroy_actor(a)


async def _run_pie(call_tool, rep, PARENT, LIMITS, phys, caps):
    await call_tool("EditorToolset.EditorAppToolset.StartPIE")
    world = None
    for _ in range(600):
        await asyncio.sleep(0.05)
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if world:
            break
    if not world:
        raise RuntimeError("PIE did not start")
    await asyncio.sleep(1.0)

    def find(tag):
        a = unreal.GameplayStatics.get_all_actors_with_tag(world, tag)[0]
        return a, (a.skeletal_mesh_component if isinstance(a, unreal.SkeletalMeshActor) else a)

    def capsule_world(c, b):
        sh = caps[b]
        tr = c.get_socket_transform(b, unreal.RelativeTransformSpace.RTS_WORLD)
        ctr = tr.transform_location(unreal.Vector(sh["center"]["x"], sh["center"]["y"], sh["center"]["z"]))
        rot = unreal.Rotator(roll=sh["rotation"]["roll"], pitch=sh["rotation"]["pitch"], yaw=sh["rotation"]["yaw"])
        ax = tr.transform_direction(rot.get_up_vector())
        h = sh["length"] / 2.0
        p = ctr - ax * h
        q = ctr + ax * h
        return (p.x, p.y, p.z), (q.x, q.y, q.z), sh["radius"]

    ref_actor, ref_c = find("XOXP_REF")                                   # reference pose, out of the way

    def rel_rot(c, child):
        par = PARENT[child]
        qc = qv(c.get_socket_transform(child, unreal.RelativeTransformSpace.RTS_WORLD).rotation)
        qp = qv(c.get_socket_transform(par, unreal.RelativeTransformSpace.RTS_WORLD).rotation)
        return qmul(qinv(qp), qc)

    ref_rel = {ch: rel_rot(ref_c, ch) for ch in PARENT}
    bodies = ["pelvis"] + list(PARENT)
    adjacent = {(ch, p) for ch, p in PARENT.items()} | {(p, ch) for ch, p in PARENT.items()}

    # full variant: chain neighbours up to two joints apart never collide (by design); other pairs count only the
    # overlap beyond what they already have in the reference pose (thighs touch at rest)
    for a, b in phys.get("collision_off_near", []):
        adjacent |= {(a, b), (b, a)}

    def raw_pen(cw, a, b):
        pa_, qa, ra = cw[a]
        pb_, qb, rb = cw[b]
        return ra + rb - seg_seg(pa_, qa, pb_, qb)

    ref_cw = {b: capsule_world(ref_c, b) for b in bodies}
    base_pen = {(a, b): max(raw_pen(ref_cw, a, b), 0.0) for i, a in enumerate(bodies) for b in bodies[i + 1:]}

    # anatomical bend of knees and elbows, sign-safe (no frame conventions): in the parent bone's own frame, a knee is
    # flexed when the shin points behind the thigh, an elbow when the forearm points in front of the upper arm;
    # 0 = straight, negative = hyperextended
    TIP = {"lowerarm_l": "hand_l", "lowerarm_r": "hand_r", "calf_l": "foot_l", "calf_r": "foot_r"}
    hinges = [ch for ch in PARENT if LIMITS[ch][0] == "hinge"]

    def _unit(v):
        n = v.length() or 1.0
        return v * (1.0 / n)

    def raw_bend(c, ch, fwd_local):
        par = PARENT[ch]
        tp = c.get_socket_transform(par, unreal.RelativeTransformSpace.RTS_WORLD)
        up = _unit(c.get_socket_location(ch) - c.get_socket_location(par))
        lo = _unit(c.get_socket_location(TIP[ch]) - c.get_socket_location(ch))
        flex = tp.transform_direction(fwd_local) * (1.0 if ch.startswith("lowerarm") else -1.0)
        return math.degrees(math.atan2(lo.dot(flex), lo.dot(up)))

    fwd = {ch: ref_c.get_socket_transform(PARENT[ch], unreal.RelativeTransformSpace.RTS_WORLD).inverse_transform_direction(
        unreal.Vector(0, 1, 0)) for ch in hinges}
    bend0 = {ch: raw_bend(ref_c, ch, fwd[ch]) for ch in hinges}
    rep["hinge_bind_bend"] = {ch: round(b, 1) for ch, b in bend0.items()}

    def hinge_bends(c):
        """Anatomical bend: 0 = straight, positive = flexed, negative = hyperextended (the bind pose's elbows are
        already ~40 deg bent)."""
        return {ch: raw_bend(c, ch, fwd[ch]) for ch in hinges}

    def measure(c):
        worst_pen, pens = 0.0, []
        cw = {b: capsule_world(c, b) for b in bodies}
        for i, a in enumerate(bodies):
            for b in bodies[i + 1:]:
                if (a, b) in adjacent:
                    continue
                pen = raw_pen(cw, a, b) - base_pen[(a, b)]
                if pen > 1.0:
                    pens.append((a, b, round(pen, 1)))
                worst_pen = max(worst_pen, pen)
        over = []
        bends = hinge_bends(c)
        for ch in PARENT:
            d = qmul(qinv(ref_rel[ch]), rel_rot(c, ch))      # rotation from the bind pose, in the joint (child) frame
            if d[3] < 0:
                d = tuple(-x for x in d)
            tn = math.sqrt(d[0] ** 2 + d[3] ** 2) or 1.0
            qt = (d[0] / tn, 0.0, 0.0, d[3] / tn)                # twist about X; swing = d * twist^-1 (UE: swing * twist)
            qs = qmul(d, qinv(qt))
            twist = abs(math.degrees(2 * math.atan2(qt[0], qt[3])))
            s1 = abs(math.degrees(2 * math.atan2(qs[2], qs[3])))  # swing 1 turns about Z
            s2 = abs(math.degrees(2 * math.atan2(qs[1], qs[3])))  # swing 2 turns about Y
            lim = LIMITS[ch]
            if lim[0] == "hinge":
                bend = bends[ch]
                if bend < -5 or bend > lim[1] + 5 or twist > 10:
                    over.append((ch, "bend", round(bend, 1), "twist", round(twist, 1)))
            elif s1 > lim[0] + 5 or s2 > lim[1] + 5 or twist > lim[2] + 5:   # Chaos limits each swing axis on its own
                over.append((ch, "swing1/2", [round(s1, 1), round(s2, 1)], "twist", round(twist, 1)))
        return worst_pen, pens, over

    # ---------- knockout ----------
    ko, ko_c = find("XOXP_KO")
    cap, _ = find("XOXP_CAP")
    rt = unreal.RenderingLibrary.create_render_target2d(world, 1280, 720, unreal.TextureRenderTargetFormat.RTF_RGBA8)
    cc = cap.capture_component2d
    cc.set_editor_property("texture_target", rt)
    cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    ours = set(unreal.GameplayStatics.get_all_actors_with_tag(world, t)[0].get_name()
               for t in ("XOXP_KO", "XOXP_HIT", "XOXP_TWIN"))
    for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.SkeletalMeshActor):
        if a.get_name() not in ours:
            cc.hide_actor_components(a, True)

    def shot(name):
        cc.capture_scene()
        unreal.RenderingLibrary.export_render_target(world, rt, SHOTS, name + ".png")

    await asyncio.sleep(1.0)
    shot("ko_0_guard")
    ko_c.set_collision_profile_name("Ragdoll")
    ko_c.set_all_bodies_simulate_physics(True)
    ko_c.set_simulate_physics(True)
    ko_c.wake_all_rigid_bodies()
    if os.environ.get("XOX_HINGE_TEST") == "1":            # try to hyperextend: hands backwards, feet forwards
        for sd in ("l", "r"):
            ko_c.add_impulse(unreal.Vector(0, -400, 0), f"hand_{sd}", True)
            ko_c.add_impulse(unreal.Vector(0, 400, 0), f"foot_{sd}", True)
    elif os.environ.get("XOX_KO_FROM_REF") != "1":
        ko_c.add_impulse(unreal.Vector(-350, 0, 60), "spine_04", True)   # ~3.5 m/s backwards: a knockout punch
    samples, prev = [], 0.0
    for t in (0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0):
        await asyncio.sleep(t - prev)
        prev = t
        wp, pens, over = measure(ko_c)
        for ch, b in hinge_bends(ko_c).items():
            rep.setdefault("hinge_min_bend", {})[ch] = round(min(rep.get("hinge_min_bend", {}).get(ch, 999), b), 1)
            rep.setdefault("hinge_max_bend", {})[ch] = round(max(rep.get("hinge_max_bend", {}).get(ch, -999), b), 1)
        samples.append({"t": t, "worst_penetration_cm": round(wp, 1), "penetrations": pens, "over_limit": over,
                        "pelvis_z": round(ko_c.get_socket_location("pelvis").z, 1)})
        if t in (0.5, 1.0, 4.0):
            pel = ko_c.get_socket_location("pelvis")
            for nm, off in (("side", unreal.Vector(0, 170, 90)), ("top", unreal.Vector(40, 40, 230))):
                cl = pel + off
                cap.set_actor_location(cl, False, False)
                cap.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(cl, pel), False)
                shot(f"ko_{t}_{nm}")
            cap.set_actor_location(KO_AT + unreal.Vector(160, 230, 120), False, False)
    worst = {}
    for smp in samples:
        for o in smp["over_limit"]:
            worst[o[0]] = max(worst.get(o[0], 0), max(abs(x) for x in (o[2] if isinstance(o[2], list) else [o[2]])))
    rep["knockout"] = {"samples": samples, "worst_over_by_joint": worst,
                       "max_penetration_cm": max(s["worst_penetration_cm"] for s in samples),
                       "any_over_limit": any(s["over_limit"] for s in samples)}

    # ---------- head-only hit reaction ----------
    hit, hit_c = find("XOXP_HIT")
    twin, twin_c = find("XOXP_TWIN")
    _wp, _pens, twin_over = measure(twin_c)               # control: pure animation, no physics
    rep["control_animated_over_limit"] = twin_over
    await asyncio.sleep(0.5)
    hit_c.set_collision_profile_name("Ragdoll")
    hit_c.set_all_bodies_below_simulate_physics("neck_01", True, True)
    hit_c.set_all_bodies_below_physics_blend_weight("neck_01", 0.6, False, True)
    hit_c.add_impulse(unreal.Vector(0, 900, 150), "head", True)       # a jab to the face, mass-independent
    track = []

    def rel(c, a, b):
        return (c.get_socket_location(b) - c.get_socket_location(a))

    for i in range(12):
        await asyncio.sleep(0.05)
        dh = (rel(hit_c, "pelvis", "head") - rel(twin_c, "pelvis", "head")).length()
        dhand = max((rel(hit_c, "pelvis", f"hand_{s}") - rel(twin_c, "pelvis", f"hand_{s}")).length() for s in "lr")
        dpel = ((hit_c.get_socket_location("pelvis") - hit.get_actor_location()) -
                (twin_c.get_socket_location("pelvis") - twin.get_actor_location())).length()
        track.append({"t": round(0.05 * (i + 1), 2), "head_off_cm": round(dh, 1), "hands_off_cm": round(dhand, 1),
                      "pelvis_off_cm": round(dpel, 1)})
        if i == 3:
            cap.set_actor_location(unreal.Vector(320, -120, 160), False, False)
            cap.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(unreal.Vector(320, -120, 160),
                                                                           unreal.Vector(0, -260, 120)), False)
            shot("hit_peak")
    hit_c.set_all_bodies_below_physics_blend_weight("neck_01", 0.0, False, True)
    hit_c.set_all_bodies_below_simulate_physics("neck_01", False, True)
    rep["hit_reaction"] = {"track": track, "max_head_off_cm": max(x["head_off_cm"] for x in track),
                           "max_hands_off_cm": max(x["hands_off_cm"] for x in track),
                           "max_pelvis_off_cm": max(x["pelvis_off_cm"] for x in track)}
    json.dump(rep, open(os.path.join(OUT, f"physics_check_{NAME}.json"), "w"), indent=1)
    return {"ko_max_pen": rep["knockout"]["max_penetration_cm"], "ko_over": rep["knockout"]["any_over_limit"],
            "ko_worst": rep["knockout"]["worst_over_by_joint"], "hinge_min_bend": rep.get("hinge_min_bend"), "hinge_max_bend": rep.get("hinge_max_bend"), "hinge_bind_bend": rep.get("hinge_bind_bend"), "ko_samples": [(x["t"], x["over_limit"]) for x in rep["knockout"]["samples"][:3]], "control": rep["control_animated_over_limit"],
            "ko_last": samples[-1], "hit": {k: v for k, v in rep["hit_reaction"].items() if k != "track"}}
