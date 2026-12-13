"""Physics Asset for a fighter: ragdoll on knockout + physical hit reactions (task 8.2, spec engine-integration
"Physics asset for ragdoll and hit reactions").

Runs inside the open editor over MCP (it drives the PhysicsAssetToolset tools with call_tool); build_all() runs every step:
    import runpy; ns = runpy.run_path("C:/DEV/XOX/Tools/ue/build_physics_asset.py")
    await ns["build_all"](call_tool)        # env XOX_MESH (default C001)
Writes Tools/ue/out/physics_<mesh>.json.

Lean on purpose (minimum spec GTX 1050 Ti): 17 capsule bodies - pelvis, spine_02, spine_04, neck_01, head, and per side
upperarm, lowerarm, hand, thigh, calf, foot - sized from the mesh's own vertices (a vertex belongs to the bone segment it
is nearest to). Torso capsules lie across the body. Every other auto-generated body is removed.
Joints get anatomical limits (half-angles: swing 1, swing 2, twist). Knees and elbows are hinges: the axis they bend
about is found from the bone frames (knee: the leg's side axis; elbow: perpendicular to the arm and forward), the other
swing is locked, and the bend axis is limited (the limit range is centred on the bend by finish_hinges()).
"""
import json
import math
import os

import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MESH_PATH = os.environ.get("XOX_MESH", "/Game/Characters/C001/SK_C001_Body_Fight")
T = "PhysicsToolsets.PhysicsAssetToolset."
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

PARENT = {"spine_02": "pelvis", "spine_04": "spine_02", "neck_01": "spine_04", "head": "neck_01"}
for _s in ("l", "r"):
    PARENT.update({f"upperarm_{_s}": "spine_04", f"lowerarm_{_s}": f"upperarm_{_s}", f"hand_{_s}": f"lowerarm_{_s}",
                   f"thigh_{_s}": "pelvis", f"calf_{_s}": f"thigh_{_s}", f"foot_{_s}": f"calf_{_s}"})
KEEP = ["pelvis"] + list(PARENT)
# (swing 1, swing 2, twist) half-angles in degrees; "hinge" = one-way joint, value = full bend range
LIMITS = {"spine_02": (25, 25, 15), "spine_04": (25, 25, 15), "neck_01": (30, 30, 30), "head": (35, 35, 40)}
for _s in ("l", "r"):
    LIMITS.update({f"upperarm_{_s}": (80, 80, 50), f"lowerarm_{_s}": ("hinge", 145), f"hand_{_s}": (45, 35, 20),
                   f"thigh_{_s}": (60, 45, 30), f"calf_{_s}": ("hinge", 140), f"foot_{_s}": (35, 20, 10)})


def V(v):
    return (v.x, v.y, v.z)


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def mul(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a):
    return math.sqrt(dot(a, a))


def unit(a):
    n = norm(a)
    return mul(a, 1.0 / n) if n > 1e-9 else (0.0, 0.0, 1.0)


def pct(vals, p):
    s = sorted(vals)
    return s[min(len(s) - 1, max(0, int(round(p / 100.0 * (len(s) - 1)))))] if s else 0.0


def measure():
    """World-space (= mesh-space: actor at the origin, unrotated) capsules for every kept body."""
    mesh = eal.load_asset(MESH_PATH)
    actor = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    skm = actor.skeletal_mesh_component
    skm.set_skinned_asset_and_update(mesh)
    bt = {}

    def bw(n):
        return V(skm.get_socket_location(n))

    for b in KEEP + ["spine_01", "spine_03", "spine_05", "neck_02", "ball_l", "ball_r", "middle_03_l", "middle_03_r",
                     "clavicle_l", "clavicle_r"]:
        bt[b] = skm.get_socket_transform(b, unreal.RelativeTransformSpace.RTS_WORLD)
    dm = unreal.DynamicMesh()
    r = unreal.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(
        mesh, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
    dm = r[0] if isinstance(r, tuple) else dm
    q = unreal.GeometryScript_MeshQueries.get_all_vertex_positions(dm, False)
    vl = next(x for x in (q if isinstance(q, tuple) else (q,)) if isinstance(x, unreal.GeometryScriptVectorList))
    mw = skm.get_world_transform()
    P = [V(mw.transform_location(p)) for p in vl.convert_vector_list_to_array()]
    top = max(p[2] for p in P)
    seg = {"body_a": (bw("pelvis"), bw("spine_01")), "body_b": (bw("spine_01"), bw("spine_03")),
           "chest_a": (bw("spine_03"), bw("spine_05")), "chest_b": (bw("spine_05"), bw("neck_01")),
           "neck": (bw("neck_01"), bw("head")), "head": (bw("head"), (bw("head")[0], bw("head")[1], top))}
    for s in ("l", "r"):
        seg.update({f"clav_{s}": (bw(f"clavicle_{s}"), bw(f"upperarm_{s}")),
                    f"upperarm_{s}": (bw(f"upperarm_{s}"), bw(f"lowerarm_{s}")),
                    f"lowerarm_{s}": (bw(f"lowerarm_{s}"), bw(f"hand_{s}")),
                    f"hand_{s}": (bw(f"hand_{s}"), bw(f"middle_03_{s}")),
                    f"thigh_{s}": (bw(f"thigh_{s}"), bw(f"calf_{s}")),
                    f"calf_{s}": (bw(f"calf_{s}"), bw(f"foot_{s}")),
                    f"foot_{s}": (bw(f"foot_{s}"), bw(f"ball_{s}"))})
    owner = {n: [] for n in seg}
    for p in P:
        best, bn = 1e9, None
        for n, (a, b) in seg.items():
            ab = sub(b, a)
            t = max(0.0, min(1.0, dot(sub(p, a), ab) / max(dot(ab, ab), 1e-9)))
            d = norm(sub(p, add(a, mul(ab, t))))
            if d < best:
                best, bn = d, n
        owner[bn].append(p)

    def along(pts, a, b, r_pct=65, shrink=0.9, extend=False):
        ax = unit(sub(b, a))
        ts = [dot(sub(p, a), ax) for p in pts]
        perp = [sub(sub(p, a), mul(ax, t)) for p, t in zip(pts, ts)]
        off = mul(tuple(sum(c) for c in zip(*perp)), 1.0 / len(perp))
        rad = pct([norm(sub(v, off)) for v in perp], r_pct)
        t0, t1 = (pct(ts, 2), pct(ts, 98)) if extend else (max(pct(ts, 2), 0.0), min(pct(ts, 98), norm(sub(b, a))))
        mid = (t0 + t1) / 2.0
        length = max((t1 - t0) * shrink - 2 * rad, 0.0)
        return {"centre": add(add(a, mul(ax, mid)), off), "axis": ax, "radius": rad, "length": length}

    def across(pts):
        """A capsule lying across the body (side to side: world X; the mesh faces +Y)."""
        lo = [pct([p[i] for p in pts], 5) for i in range(3)]
        hi = [pct([p[i] for p in pts], 95) for i in range(3)]
        rad = 0.5 * (hi[1] - lo[1]) * 0.9
        return {"centre": tuple((l + h) / 2 for l, h in zip(lo, hi)), "axis": (1.0, 0.0, 0.0), "radius": rad,
                "length": max((hi[0] - lo[0]) * 0.9 - 2 * rad, 0.0)}

    # the pelvis spans the hips: every vertex between the hip joints and the lower spine (by segment, the hips and
    # buttocks belong to the thighs, which left a 17 cm ball of a pelvis that the thighs overpowered)
    hip_z0 = min(bw("thigh_l")[2], bw("thigh_r")[2]) - 4.0
    hip_x = abs(bw("thigh_l")[0]) + 9.0
    hips = [p for p in P if hip_z0 < p[2] < bw("spine_01")[2] and abs(p[0]) < hip_x]
    shapes = {"pelvis": across(hips), "spine_02": across(owner["body_b"]),
              "spine_04": across(owner["chest_a"] + owner["chest_b"]),
              "neck_01": along([p for p in owner["neck"] if p[2] < bw("neck_02")[2] + 2], *seg["neck"], r_pct=55),
              "head": along(owner["head"] + [p for p in owner["neck"] if p[2] > bw("neck_02")[2]],
                            (bw("head")[0], bw("head")[1], bw("neck_02")[2]), seg["head"][1], r_pct=75, shrink=1.0)}
    for s in ("l", "r"):
        shapes[f"upperarm_{s}"] = along(owner[f"upperarm_{s}"], *seg[f"upperarm_{s}"])
        shapes[f"lowerarm_{s}"] = along(owner[f"lowerarm_{s}"], *seg[f"lowerarm_{s}"])
        shapes[f"hand_{s}"] = along(owner[f"hand_{s}"], *seg[f"hand_{s}"], r_pct=55, shrink=1.0, extend=True)
        shapes[f"thigh_{s}"] = along(owner[f"thigh_{s}"], *seg[f"thigh_{s}"], r_pct=45)   # inner thighs touch
        shapes[f"calf_{s}"] = along(owner[f"calf_{s}"], *seg[f"calf_{s}"])
        shapes[f"foot_{s}"] = along(owner[f"foot_{s}"], *seg[f"foot_{s}"], r_pct=60, shrink=1.0, extend=True)
    # hinge axes in world: knee = the leg's side axis; elbow = perpendicular to the forearm and to forward (+Y)
    hinge = {}
    for s in ("l", "r"):
        knee = bw(f"calf_{s}")
        shin = unit(sub(bw(f"foot_{s}"), knee))
        hinge[f"calf_{s}"] = (unit(cross(shin, (0.0, 1.0, 0.0))), knee, bw(f"foot_{s}"), (0.0, -1.0, 0.0))
        el = bw(f"lowerarm_{s}")
        fa = unit(sub(bw(f"hand_{s}"), el))
        hinge[f"lowerarm_{s}"] = (unit(cross(fa, (0.0, 1.0, 0.0))), el, bw(f"hand_{s}"), (0.0, 1.0, 0.0))
    eas.destroy_actor(actor)
    return shapes, bt, hinge


def constraint_templates(pa, upto=5000):
    """Every PhysicsConstraintTemplate sub-object of the asset. Their numbers are not contiguous: a fresh build removes
    the auto-generated joints and adds new ones far up the numbering (a scan that stops at a gap misses them all)."""
    return [o for o in (unreal.find_object(pa, f"PhysicsConstraintTemplate_{i}") for i in range(upto)) if o]


def local_axis_of(tr, world_dir):
    d = tr.inverse_transform_direction(unreal.Vector(*world_dir))
    return (d.x, d.y, d.z)


async def build(call_tool):
    rep = {"mesh": MESH_PATH, "bodies": {}, "constraints": {}}
    pa_path = MESH_PATH + "_PhysicsAsset"
    if eal.does_asset_exist(pa_path):
        mesh = eal.load_asset(MESH_PATH)
        mesh.set_editor_property("physics_asset", None)
        eal.delete_asset(pa_path)
    res = await call_tool(T + "CreateFromMesh", meshPath=MESH_PATH, bAssignToMesh=True)
    pa = {"refPath": res["refPath"] if "refPath" in res else res}
    rep["physics_asset"] = pa["refPath"]
    names = await call_tool(T + "GetBodyNames", physicsAsset=pa)
    for n in names:
        if str(n) not in KEEP:
            await call_tool(T + "RemoveBody", physicsAsset=pa, boneName=str(n))
    have = [str(n) for n in await call_tool(T + "GetBodyNames", physicsAsset=pa)]
    for b in KEEP:                       # fresh empty bodies (auto shapes can be unnamed, so not removable by name)
        if b in have:
            await call_tool(T + "RemoveBody", physicsAsset=pa, boneName=b)
        await call_tool(T + "AddBody", physicsAsset=pa, boneName=b)
    shapes, bt, hinge = measure()
    for b in KEEP:
        f = shapes[b]
        tr = bt[b]
        c = tr.inverse_transform_location(unreal.Vector(*f["centre"]))
        rot = unreal.MathLibrary.make_rot_from_z(unreal.Vector(*local_axis_of(tr, f["axis"])))
        await call_tool(T + "SetCapsule", physicsAsset=pa, boneName=b, shapeName=f"{b}_capsule",
                        center={"x": c.x, "y": c.y, "z": c.z},
                        rotation={"pitch": rot.pitch, "yaw": rot.yaw, "roll": rot.roll},
                        radius=max(f["radius"], 1.0), length=f["length"])
        rep["bodies"][b] = {"radius": round(f["radius"], 2), "length": round(f["length"], 2),
                            "centre_world": [round(x, 1) for x in f["centre"]]}
    for cst in await call_tool(T + "GetConstraints", physicsAsset=pa):
        await call_tool(T + "RemoveConstraint", physicsAsset=pa, bone1Name=cst["bone1Name"], bone2Name=cst["bone2Name"])
    for child, parent in PARENT.items():
        await call_tool(T + "AddConstraint", physicsAsset=pa, bone1Name=child, bone2Name=parent)
        lim = LIMITS[child]
        if lim[0] == "hinge":
            ax, j, tip, flex_dir = hinge[child]
            la = local_axis_of(bt[child], ax)
            k = max(range(3), key=lambda i: abs(la[i]))        # 0 = X (twist), 1 = Y, 2 = Z
            info = {"bone1Name": child, "bone2Name": parent, "twistMotion": "Locked",
                    "swing1Motion": "Locked", "swing2Motion": "Locked"}
            # UE: swing 1 turns about the frame's Z, swing 2 about its Y
            key = "swing1" if k == 2 else "swing2"
            info[key + "Motion"] = "Limited"
            info[key + "LimitDegrees"] = lim[1] / 2.0
            # which way a positive turn about the local axis moves the tip: the bend should move it along flex_dir
            axw = bt[child].transform_direction(unreal.Vector(*[1.0 if i == k else 0.0 for i in range(3)]))
            lever = sub(tip, j)
            sign = 1.0 if dot(cross((axw.x, axw.y, axw.z), lever), flex_dir) > 0 else -1.0
            # the limit offset turns the other way on the mirrored right-side bones (found by the hyperextension test:
            # the right elbow and knee bent backwards with the left side's offset sign)
            off = -sign if child.endswith("_r") else sign
            rep["constraints"][child] = {"hinge_local_axis": "XYZ"[k], "axis_dot": round(la[k], 3), "uses": key,
                                         "bend_sign": sign, "offset_sign": off, "range": lim[1]}
        else:
            info = {"bone1Name": child, "bone2Name": parent, "swing1Motion": "Limited", "swing1LimitDegrees": lim[0],
                    "swing2Motion": "Limited", "swing2LimitDegrees": lim[1], "twistMotion": "Limited",
                    "twistLimitDegrees": lim[2]}
            rep["constraints"][child] = {"limits": lim}
        await call_tool(T + "SetConstraintLimits", physicsAsset=pa, info=info)
    eal.save_asset(pa["refPath"].split(".")[0])
    eal.save_asset(MESH_PATH)
    out = os.path.join(ROOT, "Tools", "ue", "out", f"physics_{MESH_PATH.rsplit('/', 1)[1]}.json")
    json.dump(rep, open(out, "w"), indent=1)
    return rep


async def finish_hinges(call_tool, rep=None):
    """One-way knees and elbows: the limit range (+-range/2 about the bend axis) is rotated by range/2 so it runs from
    straight to fully bent. The constraint templates are reached through the ObjectToolset (Python can't read them)."""
    O = "EditorToolset.ObjectToolset."
    if rep is None:
        rep = json.load(open(os.path.join(ROOT, "Tools", "ue", "out", f"physics_{MESH_PATH.rsplit('/', 1)[1]}.json")))
    pa = eal.load_asset(MESH_PATH + "_PhysicsAsset")
    done, misses, i = {}, 0, 0
    for o in constraint_templates(pa):
        ref = {"refPath": o.get_path_name()}
        got = json.loads(await call_tool(O + "GetProperties", instance=ref,
                                         properties=["defaultInstance.constraintBone1", "defaultInstance.constraintBone2"]))
        b1, b2 = str(got["defaultInstance.constraintBone1"]), str(got["defaultInstance.constraintBone2"])
        h = rep["constraints"].get(b1, {})
        if "uses" not in h or PARENT.get(b1) != b2:
            continue
        ang = h.get("offset_sign", h["bend_sign"]) * h["range"] / 2.0
        rot = {"pitch": ang if h["uses"] == "swing2" else 0.0, "yaw": ang if h["uses"] == "swing1" else 0.0, "roll": 0.0}
        await call_tool(O + "SetProperties", instance=ref, values=json.dumps({"defaultInstance.angularRotationOffset": rot}))
        done.setdefault(b1, []).append(o.get_name())
    eal.save_asset(MESH_PATH + "_PhysicsAsset")
    rep["hinge_offsets_set"] = done
    json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", f"physics_{MESH_PATH.rsplit('/', 1)[1]}.json"), "w"),
              indent=1)
    return done


async def fix_frames(call_tool):
    """Constraint frames from the reference pose. AddConstraint leaves both frames at identity, which pins the child's
    joint to the PARENT bone's origin (the knee at the hip...): a ragdoll that folds into a heap. Frame 1 = the child
    bone itself; frame 2 = the same point and axes in the parent bone's space."""
    O = "EditorToolset.ObjectToolset."
    mesh = eal.load_asset(MESH_PATH)
    actor = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    skm = actor.skeletal_mesh_component
    skm.set_skinned_asset_and_update(mesh)
    W = {b: skm.get_socket_transform(b, unreal.RelativeTransformSpace.RTS_WORLD) for b in KEEP}
    eas.destroy_actor(actor)
    pa = eal.load_asset(MESH_PATH + "_PhysicsAsset")

    def v(x):
        return {"x": x.x, "y": x.y, "z": x.z}

    done, misses, i = {}, 0, 0
    for o in constraint_templates(pa):
        ref = {"refPath": o.get_path_name()}
        got = json.loads(await call_tool(O + "GetProperties", instance=ref,
                                         properties=["defaultInstance.constraintBone1", "defaultInstance.constraintBone2"]))
        c, p = str(got["defaultInstance.constraintBone1"]), str(got["defaultInstance.constraintBone2"])
        if PARENT.get(c) != p:
            continue
        tc, tp = W[c], W[p]
        vals = {"defaultInstance.pos1": {"x": 0, "y": 0, "z": 0}, "defaultInstance.priAxis1": {"x": 1, "y": 0, "z": 0},
                "defaultInstance.secAxis1": {"x": 0, "y": 1, "z": 0},
                "defaultInstance.pos2": v(tp.inverse_transform_location(tc.translation)),
                "defaultInstance.priAxis2": v(tp.inverse_transform_direction(tc.transform_direction(unreal.Vector(1, 0, 0)))),
                "defaultInstance.secAxis2": v(tp.inverse_transform_direction(tc.transform_direction(unreal.Vector(0, 1, 0))))}
        await call_tool(O + "SetProperties", instance=ref, values=json.dumps(vals))
        done.setdefault(c, []).append(o.get_name())
    eal.save_asset(MESH_PATH + "_PhysicsAsset")
    return done


async def harden_limits(call_tool):
    """Hard limits: soft cone/twist limits let a falling body push joints 10-25 deg past their anatomical limit (and a
    knee folded backwards in the knockout test). Projection and mass conditioning keep light bodies (hands, feet) from
    being yanked through their joints."""
    O = "EditorToolset.ObjectToolset."
    pa = eal.load_asset(MESH_PATH + "_PhysicsAsset")
    done, misses, i = [], 0, 0
    for o in constraint_templates(pa):
        ref = {"refPath": o.get_path_name()}
        got = json.loads(await call_tool(O + "GetProperties", instance=ref,
                                         properties=["defaultInstance.constraintBone1", "defaultInstance.constraintBone2"]))
        if PARENT.get(str(got["defaultInstance.constraintBone1"])) != str(got["defaultInstance.constraintBone2"]):
            continue
        p = "defaultInstance.profileInstance."
        await call_tool(O + "SetProperties", instance=ref, values=json.dumps({
            p + "coneLimit.bSoftConstraint": False, p + "twistLimit.bSoftConstraint": False,
            p + "bEnableProjection": True, p + "bEnableMassConditioning": True,
            # parent and child bodies overlap at the joint: they must not collide (AddConstraint leaves this off), or
            # the solver fights the joint against the push-apart and the joint gives
            "defaultInstance.bDisableCollision": True}))
        done.append(str(got["defaultInstance.constraintBone1"]))
    eal.save_asset(MESH_PATH + "_PhysicsAsset")
    return done


async def harden_all(call_tool):
    """harden_limits for every constraint, whatever its bones (the engine-generated variant's joints skip bones, e.g.
    hand -> upperarm, so harden_limits' PARENT filter would miss them)."""
    O = "EditorToolset.ObjectToolset."
    pa = eal.load_asset(MESH_PATH + "_PhysicsAsset")
    p = "defaultInstance.profileInstance."
    done = []
    for o in constraint_templates(pa):
        await call_tool(O + "SetProperties", instance={"refPath": o.get_path_name()}, values=json.dumps({
            p + "coneLimit.bSoftConstraint": False, p + "twistLimit.bSoftConstraint": False,
            p + "bEnableProjection": True, p + "bEnableMassConditioning": True,
            "defaultInstance.bDisableCollision": True}))
        done.append(o.get_name())
    return done


async def read_limits(call_tool):
    """The limits as the constraint templates hold them (what is saved), keyed by child bone."""
    O = "EditorToolset.ObjectToolset."
    q = "defaultInstance.profileInstance."
    props = ["defaultInstance.constraintBone1", "defaultInstance.constraintBone2", "defaultInstance.bDisableCollision",
             q + "coneLimit.swing1Motion", q + "coneLimit.swing1LimitDegrees", q + "coneLimit.swing2Motion",
             q + "coneLimit.swing2LimitDegrees", q + "twistLimit.twistMotion", q + "twistLimit.twistLimitDegrees",
             q + "coneLimit.bSoftConstraint", q + "twistLimit.bSoftConstraint"]
    out = {}
    for o in constraint_templates(eal.load_asset(MESH_PATH + "_PhysicsAsset")):
        g = await call_tool(O + "GetProperties", instance={"refPath": o.get_path_name()}, properties=props)
        g = json.loads(g) if isinstance(g, str) else g
        out[g.pop("defaultInstance.constraintBone1")] = {k.split(".")[-1]: v for k, v in g.items()}
    return out


async def build_auto_all(call_tool):
    """Engine-generated variant, every step, then save and check the file on disk really changed (a read-only LFS
    file makes the save fail silently: lock it first)."""
    pa_file = os.path.join(ROOT, "Game", "Content", MESH_PATH[len("/Game/"):] + "_PhysicsAsset.uasset")
    if not os.access(pa_file, os.W_OK):
        raise RuntimeError(f"{pa_file} is read-only: git lfs lock it first")
    t0 = os.path.getmtime(pa_file)
    rep = await build_auto(call_tool)
    await harden_all(call_tool)
    await solver_settings(call_tool)
    eal.save_asset(MESH_PATH + "_PhysicsAsset", only_if_is_dirty=False)
    if os.path.getmtime(pa_file) <= t0:
        raise RuntimeError("the Physics Asset did not save to disk")
    rep["saved_limits"] = await read_limits(call_tool)
    return rep


async def apply_limits(call_tool):
    """(Re)apply the anatomical limits from LIMITS and the hinge axes recorded by build()."""
    rep = json.load(open(os.path.join(ROOT, "Tools", "ue", "out", f"physics_{MESH_PATH.rsplit('/', 1)[1]}.json")))
    pa = {"refPath": rep["physics_asset"]}
    for child, parent in PARENT.items():
        lim = LIMITS[child]
        if lim[0] == "hinge":
            key = rep["constraints"][child]["uses"]
            info = {"bone1Name": child, "bone2Name": parent, "twistMotion": "Locked", "swing1Motion": "Locked",
                    "swing2Motion": "Locked", key + "Motion": "Limited", key + "LimitDegrees": lim[1] / 2.0}
        else:
            info = {"bone1Name": child, "bone2Name": parent, "swing1Motion": "Limited", "swing1LimitDegrees": lim[0],
                    "swing2Motion": "Limited", "swing2LimitDegrees": lim[1], "twistMotion": "Limited",
                    "twistLimitDegrees": lim[2]}
        await call_tool(T + "SetConstraintLimits", physicsAsset=pa, info=info)
    eal.save_asset(MESH_PATH + "_PhysicsAsset")


async def solver_settings(call_tool):
    """Joint solver headroom; maxDepenetrationVelocity caps the push-out when bodies start overlapping (the guard
    tucks the gloves against the face and chest)."""
    await call_tool("EditorToolset.ObjectToolset.SetProperties",
                    instance={"refPath": eal.load_asset(MESH_PATH + "_PhysicsAsset").get_path_name()},
                    values=json.dumps({"solverSettings.maxDepenetrationVelocity": 50,
                                       "solverSettings.positionIterations": 8,
                                       "solverSettings.projectionIterations": 2}))
    eal.save_asset(MESH_PATH + "_PhysicsAsset")


async def build_all(call_tool):
    """The whole Physics Asset, every step, in order."""
    rep = await build(call_tool)
    await fix_frames(call_tool)
    await finish_hinges(call_tool, rep)
    await harden_limits(call_tool)
    await solver_settings(call_tool)
    return rep


# ---------- engine-generated variant (the hand-built joints above proved unreliable in the knockout test) ----------
CHAIN = ["pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "neck_02", "head"]
for _s in ("l", "r"):
    CHAIN += [f"clavicle_{_s}", f"upperarm_{_s}", f"lowerarm_{_s}", f"hand_{_s}", f"thigh_{_s}", f"calf_{_s}",
              f"foot_{_s}"]
AUTO_LIMITS = {"spine_01": (12, 12, 8), "spine_02": (12, 12, 8), "spine_03": (12, 12, 8), "spine_04": (12, 12, 8),
               "spine_05": (12, 12, 8), "neck_01": (20, 20, 20), "neck_02": (20, 20, 20), "head": (25, 25, 30)}
for _s in ("l", "r"):
    AUTO_LIMITS.update({f"clavicle_{_s}": (15, 15, 5), f"upperarm_{_s}": (75, 75, 45),
                        f"lowerarm_{_s}": ("hinge", 145), f"hand_{_s}": (45, 35, 15),
                        f"thigh_{_s}": (55, 40, 30), f"calf_{_s}": ("hinge", 140), f"foot_{_s}": (30, 20, 10)})


async def build_auto(call_tool):
    """Unreal's own generated Physics Asset, pruned to the main chain (every kept body keeps its engine-made joint to
    its skeletal parent), with anatomical limits. Hinges: the bend axis only (+-range/2), the rest locked."""
    pa_path = MESH_PATH + "_PhysicsAsset"
    if eal.does_asset_exist(pa_path):
        eal.load_asset(MESH_PATH).set_editor_property("physics_asset", None)
        eal.delete_asset(pa_path)
    res = await call_tool(T + "CreateFromMesh", meshPath=MESH_PATH, bAssignToMesh=True)
    pa = {"refPath": res["refPath"] if "refPath" in res else res}
    for n in await call_tool(T + "GetBodyNames", physicsAsset=pa):
        if str(n) not in CHAIN:
            await call_tool(T + "RemoveBody", physicsAsset=pa, boneName=str(n))
    cons = await call_tool(T + "GetConstraints", physicsAsset=pa)
    shapes, bt, hinge = measure()
    rep = {"physics_asset": pa["refPath"], "variant": "engine-generated", "constraints": {},
           "bodies": sorted(str(n) for n in await call_tool(T + "GetBodyNames", physicsAsset=pa))}
    for c in cons:
        child = c["bone1Name"]
        lim = AUTO_LIMITS.get(child)
        if lim is None:
            continue
        if lim[0] == "hinge":
            ax = hinge[child][0]
            la = local_axis_of(bt[child], ax)
            k = max(range(3), key=lambda i: abs(la[i]))
            key = "swing1" if k == 2 else "swing2"
            info = {"bone1Name": child, "bone2Name": c["bone2Name"], "twistMotion": "Locked", "swing1Motion": "Locked",
                    "swing2Motion": "Locked", key + "Motion": "Limited", key + "LimitDegrees": lim[1] / 2.0}
            rep["constraints"][child] = {"uses": key, "range": lim[1], "parent": c["bone2Name"]}
        else:
            info = {"bone1Name": child, "bone2Name": c["bone2Name"], "swing1Motion": "Limited",
                    "swing1LimitDegrees": lim[0], "swing2Motion": "Limited", "swing2LimitDegrees": lim[1],
                    "twistMotion": "Limited", "twistLimitDegrees": lim[2]}
            rep["constraints"][child] = {"limits": lim, "parent": c["bone2Name"]}
        await call_tool(T + "SetConstraintLimits", physicsAsset=pa, info=info)
    eal.save_asset(pa_path)
    eal.save_asset(MESH_PATH)
    json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", f"physics_{MESH_PATH.rsplit('/', 1)[1]}.json"), "w"),
              indent=1)
    return rep


# ---------- full-chain variant (2026-12-12, session 3) ----------
# The engine variant keeps only 14 bodies (no lowerarm, clavicle, neck, spine_02-04): its hand -> upperarm joint pivots
# where a straight arm's wrist would be, and one spine joint carries the whole back. Here every chain bone has a body
# and a joint to its skeletal parent, each with its own anatomical limit.
FULL_PARENT = {"spine_01": "pelvis", "spine_02": "spine_01", "spine_03": "spine_02", "spine_04": "spine_03",
               "spine_05": "spine_04", "neck_01": "spine_05", "neck_02": "neck_01", "head": "neck_02"}
for _s in ("l", "r"):
    FULL_PARENT.update({f"clavicle_{_s}": "spine_05", f"upperarm_{_s}": f"clavicle_{_s}",
                        f"lowerarm_{_s}": f"upperarm_{_s}", f"hand_{_s}": f"lowerarm_{_s}",
                        f"thigh_{_s}": "pelvis", f"calf_{_s}": f"thigh_{_s}", f"foot_{_s}": f"calf_{_s}"})
FULL_BODIES = ["pelvis"] + list(FULL_PARENT)
FULL_LIMITS = {"spine_01": (12, 12, 8), "spine_02": (12, 12, 8), "spine_03": (12, 12, 8), "spine_04": (12, 12, 8),
               "spine_05": (12, 12, 8), "neck_01": (22, 22, 25), "neck_02": (22, 22, 25), "head": (25, 25, 30)}
for _s in ("l", "r"):
    FULL_LIMITS.update({f"clavicle_{_s}": (15, 15, 5), f"upperarm_{_s}": (80, 80, 50),
                        f"lowerarm_{_s}": ("hinge", 145), f"hand_{_s}": (50, 35, 20),
                        f"thigh_{_s}": (60, 45, 30), f"calf_{_s}": ("hinge", 140), f"foot_{_s}": (30, 20, 10)})
# a chain bone's segment ends at its chain child (head: the crown, added in measure_full)
_END = {"pelvis": "spine_01", "spine_01": "spine_02", "spine_02": "spine_03", "spine_03": "spine_04",
        "spine_04": "spine_05", "spine_05": "neck_01", "neck_01": "neck_02", "neck_02": "head"}
for _s in ("l", "r"):
    _END.update({f"clavicle_{_s}": f"upperarm_{_s}", f"upperarm_{_s}": f"lowerarm_{_s}",
                 f"lowerarm_{_s}": f"hand_{_s}", f"hand_{_s}": f"middle_03_{_s}", f"thigh_{_s}": f"calf_{_s}",
                 f"calf_{_s}": f"foot_{_s}", f"foot_{_s}": f"ball_{_s}"})


def measure_full():
    """Capsules for every FULL_BODIES bone from the mesh's own vertices (a vertex belongs to the nearest bone segment),
    the bones' reference transforms, and the hinge axes (as measure())."""
    mesh = eal.load_asset(MESH_PATH)
    actor = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    skm = actor.skeletal_mesh_component
    skm.set_skinned_asset_and_update(mesh)

    def bw(n):
        return V(skm.get_socket_location(n))

    bt = {b: skm.get_socket_transform(b, unreal.RelativeTransformSpace.RTS_WORLD) for b in FULL_BODIES}
    dm = unreal.DynamicMesh()
    r = unreal.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(
        mesh, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
    dm = r[0] if isinstance(r, tuple) else dm
    q = unreal.GeometryScript_MeshQueries.get_all_vertex_positions(dm, False)
    vl = next(x for x in (q if isinstance(q, tuple) else (q,)) if isinstance(x, unreal.GeometryScriptVectorList))
    mw = skm.get_world_transform()
    P = [V(mw.transform_location(p)) for p in vl.convert_vector_list_to_array()]
    top = max(p[2] for p in P)
    seg = {b: (bw(b), bw(e)) for b, e in _END.items()}
    seg["head"] = (bw("head"), (bw("head")[0], bw("head")[1], top))
    owner = {n: [] for n in seg}
    for p in P:
        best, bn = 1e9, None
        for n, (a, b) in seg.items():
            ab = sub(b, a)
            t = max(0.0, min(1.0, dot(sub(p, a), ab) / max(dot(ab, ab), 1e-9)))
            d = norm(sub(p, add(a, mul(ab, t))))
            if d < best:
                best, bn = d, n
        owner[bn].append(p)

    def along(pts, a, b, r_pct=65, shrink=0.9, extend=False):
        ax = unit(sub(b, a))
        ts = [dot(sub(p, a), ax) for p in pts]
        perp = [sub(sub(p, a), mul(ax, t)) for p, t in zip(pts, ts)]
        off = mul(tuple(sum(c) for c in zip(*perp)), 1.0 / len(perp))
        rad = pct([norm(sub(v, off)) for v in perp], r_pct)
        t0, t1 = (pct(ts, 2), pct(ts, 98)) if extend else (max(pct(ts, 2), 0.0), min(pct(ts, 98), norm(sub(b, a))))
        mid = (t0 + t1) / 2.0
        length = max((t1 - t0) * shrink - 2 * rad, 0.0)
        return {"centre": add(add(a, mul(ax, mid)), off), "axis": ax, "radius": rad, "length": length}

    def across(pts, z0, z1):
        """A capsule lying across the body (side to side: world X; the mesh faces +Y), centred between heights z0, z1."""
        pts = [p for p in pts if z0 - 2 <= p[2] <= z1 + 2] or pts
        lo = [pct([p[i] for p in pts], 5) for i in range(3)]
        hi = [pct([p[i] for p in pts], 95) for i in range(3)]
        rad = 0.5 * (hi[1] - lo[1]) * 0.9         # the body's depth (slices overlap: they never collide, near pairs)
        ctr = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (z0 + z1) / 2)
        return {"centre": ctr, "axis": (1.0, 0.0, 0.0), "radius": rad, "length": max((hi[0] - lo[0]) * 0.9 - 2 * rad, 0.0)}

    hip_z0 = min(bw("thigh_l")[2], bw("thigh_r")[2]) - 4.0
    hip_x = abs(bw("thigh_l")[0]) + 9.0
    hips = [p for p in P if hip_z0 < p[2] < bw("spine_01")[2] and abs(p[0]) < hip_x]
    shapes = {"pelvis": across(hips, hip_z0, bw("spine_01")[2])}
    for b in ("spine_01", "spine_02", "spine_03", "spine_04", "spine_05"):
        z0, z1 = bw(b)[2], bw(_END[b])[2]
        # the chest slices hold the clavicle and armpit vertices too: keep the torso's width only (inside the shoulders)
        sh_x = min(abs(bw("upperarm_l")[0]), abs(bw("upperarm_r")[0]))
        shapes[b] = across([p for p in P if abs(p[0]) < sh_x], z0, z1)   # every vertex in the slice, not by owner
    shapes["neck_01"] = along(owner["neck_01"], *seg["neck_01"], r_pct=55, shrink=1.0)
    shapes["neck_02"] = along(owner["neck_02"], *seg["neck_02"], r_pct=55, shrink=1.0)
    shapes["head"] = along(owner["head"], (bw("head")[0], bw("head")[1], bw("neck_02")[2]), seg["head"][1],
                           r_pct=75, shrink=1.0)
    for s in ("l", "r"):
        # a slim capsule along the collarbone (by its vertices it came out a 7 cm ball that swallowed the neck's side)
        cl = along(owner[f"clavicle_{s}"], *seg[f"clavicle_{s}"], r_pct=40, shrink=1.0)
        cl_len = norm(sub(*seg[f"clavicle_{s}"]))
        cl["radius"] = min(cl["radius"], 4.5)
        cl["length"] = max(cl_len * 0.8 - 2 * cl["radius"], 0.0)
        shapes[f"clavicle_{s}"] = cl
        shapes[f"upperarm_{s}"] = along(owner[f"upperarm_{s}"], *seg[f"upperarm_{s}"])
        shapes[f"lowerarm_{s}"] = along(owner[f"lowerarm_{s}"], *seg[f"lowerarm_{s}"])
        shapes[f"hand_{s}"] = along(owner[f"hand_{s}"], *seg[f"hand_{s}"], r_pct=55, shrink=1.0, extend=True)
        shapes[f"thigh_{s}"] = along(owner[f"thigh_{s}"], *seg[f"thigh_{s}"], r_pct=45)   # inner thighs touch
        shapes[f"calf_{s}"] = along(owner[f"calf_{s}"], *seg[f"calf_{s}"])
        shapes[f"foot_{s}"] = along(owner[f"foot_{s}"], *seg[f"foot_{s}"], r_pct=60, shrink=1.0, extend=True)
    hinge = {}
    for s in ("l", "r"):
        knee = bw(f"calf_{s}")
        shin = unit(sub(bw(f"foot_{s}"), knee))
        hinge[f"calf_{s}"] = (unit(cross(shin, (0.0, 1.0, 0.0))), knee, bw(f"foot_{s}"), (0.0, -1.0, 0.0))
        el = bw(f"lowerarm_{s}")
        fa = unit(sub(bw(f"hand_{s}"), el))
        hinge[f"lowerarm_{s}"] = (unit(cross(fa, (0.0, 1.0, 0.0))), el, bw(f"hand_{s}"), (0.0, 1.0, 0.0))
    # how far each hinge is already bent at bind (A-pose elbows ~40 deg, knees ~6), in the bend's own plane: the lower
    # segment's angle from the upper one towards the flexion direction (the full 3D angle also counts the knees' inward
    # turn: 18 deg instead of 6, which put the knee's range 12 deg into hyperextension)
    for ch, (par, tip) in {f"{j}_{s}": (p_, t) for s in ("l", "r") for j, p_, t in
                           (("lowerarm", f"upperarm_{s}", f"hand_{s}"), ("calf", f"thigh_{s}", f"foot_{s}"))}.items():
        a, b = unit(sub(bw(ch), bw(par))), unit(sub(bw(tip), bw(ch)))
        hinge[ch] = hinge[ch] + (math.degrees(math.atan2(dot(b, hinge[ch][3]), dot(b, a))),)
    eas.destroy_actor(actor)
    return shapes, bt, hinge


def capsule_pen(a, b):
    """How deep two measured capsules (world) overlap, cm (negative = the gap between them)."""
    def ends(f):
        h = mul(f["axis"], f["length"] / 2.0)
        return sub(f["centre"], h), add(f["centre"], h)
    import runpy
    seg_seg = runpy.run_path(os.path.join(os.path.dirname(__file__), "verify_physics.py"))["seg_seg"]
    return a["radius"] + b["radius"] - seg_seg(*ends(a), *ends(b))


async def build_full(call_tool):
    """Every chain bone a body, every joint to its skeletal parent with its own limit; one-way knees and elbows (the
    hinge's limit range rotated by half so it runs from straight to fully bent); collision between bodies that are
    neither neighbours in the chain nor touching in the reference pose. Saves and checks the file changed."""
    pa_path = MESH_PATH + "_PhysicsAsset"
    pa_file = os.path.join(ROOT, "Game", "Content", MESH_PATH[len("/Game/"):] + "_PhysicsAsset.uasset")
    if os.path.exists(pa_file) and not os.access(pa_file, os.W_OK):
        raise RuntimeError(f"{pa_file} is read-only: git lfs lock it first")
    t0 = os.path.getmtime(pa_file) if os.path.exists(pa_file) else 0
    if eal.does_asset_exist(pa_path):
        eal.load_asset(MESH_PATH).set_editor_property("physics_asset", None)
        eal.delete_asset(pa_path)
    res = await call_tool(T + "CreateFromMesh", meshPath=MESH_PATH, bAssignToMesh=True)
    pa = {"refPath": res["refPath"] if "refPath" in res else res}
    for n in await call_tool(T + "GetBodyNames", physicsAsset=pa):       # everything goes; rebuilt from measurements
        await call_tool(T + "RemoveBody", physicsAsset=pa, boneName=str(n))
    shapes, bt, hinge = measure_full()
    rep = {"physics_asset": pa["refPath"], "variant": "full", "bodies": {}, "constraints": {}}
    for b in FULL_BODIES:
        await call_tool(T + "AddBody", physicsAsset=pa, boneName=b)
        f, tr = shapes[b], bt[b]
        c = tr.inverse_transform_location(unreal.Vector(*f["centre"]))
        rot = unreal.MathLibrary.make_rot_from_z(unreal.Vector(*local_axis_of(tr, f["axis"])))
        await call_tool(T + "SetCapsule", physicsAsset=pa, boneName=b, shapeName=f"{b}_capsule",
                        center={"x": c.x, "y": c.y, "z": c.z},
                        rotation={"pitch": rot.pitch, "yaw": rot.yaw, "roll": rot.roll},
                        radius=max(f["radius"], 1.0), length=f["length"])
        rep["bodies"][b] = {"radius": round(f["radius"], 2), "length": round(f["length"], 2),
                            "centre_world": [round(x, 1) for x in f["centre"]]}
    for cst in await call_tool(T + "GetConstraints", physicsAsset=pa):
        await call_tool(T + "RemoveConstraint", physicsAsset=pa, bone1Name=cst["bone1Name"], bone2Name=cst["bone2Name"])
    for child, parent in FULL_PARENT.items():
        await call_tool(T + "AddConstraint", physicsAsset=pa, bone1Name=child, bone2Name=parent)
        lim = FULL_LIMITS[child]
        if lim[0] == "hinge":
            ax, j, tip, flex_dir, bind_bend = hinge[child]
            la = local_axis_of(bt[child], ax)
            k = max(range(3), key=lambda i: abs(la[i]))
            key = "swing1" if k == 2 else "swing2"          # UE: swing 1 turns about the frame's Z, swing 2 about its Y
            info = {"bone1Name": child, "bone2Name": parent, "twistMotion": "Locked", "swing1Motion": "Locked",
                    "swing2Motion": "Locked", key + "Motion": "Limited", key + "LimitDegrees": lim[1] / 2.0}
            axw = bt[child].transform_direction(unreal.Vector(*[1.0 if i == k else 0.0 for i in range(3)]))
            sign = 1.0 if dot(cross((axw.x, axw.y, axw.z), sub(tip, j)), flex_dir) > 0 else -1.0
            # Chaos ignores angularRotationOffset (measured 2026-12-12: the range stayed +-range/2 about the bind pose),
            # so the parent frame itself is turned about the hinge axis: the range's centre (range/2 from straight)
            # sits centre_rel degrees of flexion away from the bind pose
            centre_rel = lim[1] / 2.0 - bind_bend
            rep["constraints"][child] = {"parent": parent, "uses": key, "range": lim[1], "hinge_local_axis": "XYZ"[k],
                                         "axis_dot": round(la[k], 3), "bend_sign": sign,
                                         "bind_bend": round(bind_bend, 1), "frame_turn": round(sign * centre_rel, 1)}
        else:
            info = {"bone1Name": child, "bone2Name": parent, "swing1Motion": "Limited", "swing1LimitDegrees": lim[0],
                    "swing2Motion": "Limited", "swing2LimitDegrees": lim[1], "twistMotion": "Limited",
                    "twistLimitDegrees": lim[2]}
            rep["constraints"][child] = {"parent": parent, "limits": lim}
        await call_tool(T + "SetConstraintLimits", physicsAsset=pa, info=info)
    # frames from the reference pose, hinge offsets, hard limits (all keyed by FULL_PARENT)
    O = "EditorToolset.ObjectToolset."
    pao = eal.load_asset(pa_path)
    p_ = "defaultInstance.profileInstance."
    seen = {}

    def v(x):
        return {"x": x.x, "y": x.y, "z": x.z}

    for o in constraint_templates(pao):
        ref = {"refPath": o.get_path_name()}
        got = json.loads(await call_tool(O + "GetProperties", instance=ref,
                                         properties=["defaultInstance.constraintBone1", "defaultInstance.constraintBone2"]))
        c, p = str(got["defaultInstance.constraintBone1"]), str(got["defaultInstance.constraintBone2"])
        if FULL_PARENT.get(c) != p:      # removed engine joints linger as sub-objects until the asset is reloaded
            continue
        tc, tp = bt[c], bt[p]
        vals = {"defaultInstance.pos1": {"x": 0, "y": 0, "z": 0}, "defaultInstance.priAxis1": {"x": 1, "y": 0, "z": 0},
                "defaultInstance.secAxis1": {"x": 0, "y": 1, "z": 0},
                "defaultInstance.pos2": v(tp.inverse_transform_location(tc.translation)),
                "defaultInstance.priAxis2": v(tp.inverse_transform_direction(tc.transform_direction(unreal.Vector(1, 0, 0)))),
                "defaultInstance.secAxis2": v(tp.inverse_transform_direction(tc.transform_direction(unreal.Vector(0, 1, 0)))),
                p_ + "coneLimit.bSoftConstraint": False, p_ + "twistLimit.bSoftConstraint": False,
                p_ + "bEnableProjection": True, p_ + "bEnableMassConditioning": True,
                "defaultInstance.bDisableCollision": True}
        h = rep["constraints"][c]
        vals["defaultInstance.angularRotationOffset"] = {"pitch": 0.0, "yaw": 0.0, "roll": 0.0}
        if "uses" in h:
            f = math.radians(h["frame_turn"])
            k = "XYZ".index(h["hinge_local_axis"])
            if k != 2:
                raise RuntimeError(f"{c}: hinge about local {h['hinge_local_axis']}, frame turn written for Z only")
            xa = unreal.Vector(math.cos(f), math.sin(f), 0.0)          # the child's X and Y turned about its Z
            ya = unreal.Vector(-math.sin(f), math.cos(f), 0.0)
            vals["defaultInstance.priAxis2"] = v(tp.inverse_transform_direction(tc.transform_direction(xa)))
            vals["defaultInstance.secAxis2"] = v(tp.inverse_transform_direction(tc.transform_direction(ya)))
        await call_tool(O + "SetProperties", instance=ref, values=json.dumps(vals))
        seen[c] = o.get_name()
    missing = sorted(set(FULL_PARENT) - set(seen))
    if missing:
        raise RuntimeError(f"no constraint template found for {missing}")
    # self-collision: off for chain neighbours up to two joints apart and for pairs touching in the reference pose
    def chain_dist(a, b):
        up = {}
        x, d = a, 0
        while x:
            up[x] = d
            x, d = FULL_PARENT.get(x), d + 1
        x, d = b, 0
        while x not in up:
            x, d = FULL_PARENT.get(x), d + 1
        return up[x] + d
    near, touching, on_pairs = [], [], []
    for i, a in enumerate(FULL_BODIES):
        for b in FULL_BODIES[i + 1:]:
            if chain_dist(a, b) <= 2:
                near.append((a, b))
            elif capsule_pen(shapes[a], shapes[b]) > -0.5:
                touching.append((a, b))
            else:
                on_pairs.append((a, b))
    rep["collision"] = await set_collision_pairs(pao, near + touching, on_pairs)
    rep["collision_off_near"], rep["collision_off_touching"] = near, touching
    await solver_settings(call_tool)
    eal.save_asset(pa_path, only_if_is_dirty=False)
    eal.save_asset(MESH_PATH, only_if_is_dirty=False)
    if os.path.getmtime(pa_file) <= t0:
        raise RuntimeError("the Physics Asset did not save to disk")
    rep["saved_limits"] = await read_limits(call_tool)
    json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", f"physics_{MESH_PATH.rsplit('/', 1)[1]}.json"), "w"),
              indent=1)
    return rep


async def set_collision_pairs(pao, off_pairs, on_pairs):
    """Body-pair collision (the asset's collision-disable table). CreateFromMesh disables EVERY pair by default, which is
    why the limbs passed through the torso in the knockout: set each pair explicitly, then read the table back."""
    sub_ = unreal.get_editor_subsystem(unreal.PhysicsAssetEditorSubsystem)
    if sub_ is None:                     # the module loads on demand (when a physics asset is first opened)
        unreal.load_module("PhysicsAssetEditor")
        sub_ = unreal.get_editor_subsystem(unreal.PhysicsAssetEditorSubsystem)
    idx ={b: sub_.find_body_index(pao, b) for b in FULL_BODIES}
    for a, b in off_pairs:
        sub_.set_collision_between(pao, idx[a], idx[b], False)
    for a, b in on_pairs:
        sub_.set_collision_between(pao, idx[a], idx[b], True)
    wrong = [(a, b) for a, b in on_pairs if not sub_.is_collision_enabled_between(pao, idx[a], idx[b])]
    wrong += [(a, b) for a, b in off_pairs if sub_.is_collision_enabled_between(pao, idx[a], idx[b])]
    if wrong:
        raise RuntimeError(f"collision table not as set: {wrong[:6]}")
    return {"on": len(on_pairs), "off": len(off_pairs)}
