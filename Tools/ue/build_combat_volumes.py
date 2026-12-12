"""Hurt and hit volumes for a fighter, sized to its mesh (task 8.3, spec engine-integration "Combat hurtboxes and hitboxes").

Run inside the open editor (MCP execute_python / runpy) with:
  XOX_MESH      /Game/Characters/C001/SK_C001_Body_Fight
  XOX_BP        /Game/Characters/C001/BP_C001_Fighter      (created; an existing one is replaced)
  XOX_DRY=1     measure and report only, build nothing
  XOX_RECREATE=1  make the Blueprint anew (default: update an existing one in place, keeping its construction script)
Writes Tools/ue/out/combat_volumes_<mesh>.json.

Hurt volumes (object channel Hurtbox = ECC_GameTraceChannel1, overlap Hitbox only), attached to bones:
  Hurt_Head (capsule, head), Hurt_Torso (box, spine_04), Hurt_Body (box, spine_02: the liver/body zone),
  Hurt_Thigh_l/r (capsule, thigh), Hurt_Shin_l/r (capsule, calf).
Hit volumes (object channel Hitbox = ECC_GameTraceChannel2, overlap Hurtbox only), spheres on the combat sockets:
  hit_fist_l/r, hit_foot_l/r, hit_knee_l/r, hit_elbow_l/r, hit_head.
Each is sized from the mesh's own vertices around its bone, in the reference pose: a vertex belongs to the bone
segment it is nearest to. Hit volumes are query-only overlaps and are meant to be enabled by the attack (gameplay).

How the Blueprint is made: Python cannot set the bone a Blueprint component attaches to, so a temporary Character
is placed in the open level, the volumes are added to it and attached to bones / sockets, and the Blueprint toolset's
CreateFromActor turns it into the Blueprint (attachments kept). The temporary actor is then destroyed.
"""
import json
import math
import os

import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MESH_PATH = os.environ.get("XOX_MESH", "/Game/Characters/C001/SK_C001_Body_Fight")
BP_PATH = os.environ.get("XOX_BP", "/Game/Characters/C001/BP_C001_Fighter")
DRY = os.environ.get("XOX_DRY", "0") == "1"
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
HURT, HIT = "XOX_Hurtbox", "XOX_Hitbox"          # collision profiles in Config/DefaultEngine.ini (custom channels)
if os.environ.get("XOX_MAP"):
    unreal.EditorLoadingAndSavingUtils.load_map(os.environ["XOX_MAP"])
UPDATE = unreal.EditorAssetLibrary.does_asset_exist(BP_PATH) and os.environ.get("XOX_RECREATE", "0") != "1"
rep = {"mesh": MESH_PATH, "blueprint": BP_PATH, "hurt": {}, "hit": {}}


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


def norm(a):
    return math.sqrt(dot(a, a))


def unit(a):
    n = norm(a)
    return mul(a, 1.0 / n) if n > 1e-9 else (0.0, 0.0, 1.0)


def pct(vals, p):
    s = sorted(vals)
    if not s:
        return 0.0
    k = min(len(s) - 1, max(0, int(round(p / 100.0 * (len(s) - 1)))))
    return s[k]


# ---------- a temporary Character with the mesh, at the origin ----------
mesh_asset = eal.load_asset(MESH_PATH)
actor = eas.spawn_actor_from_class(unreal.Character, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
cap = actor.get_component_by_class(unreal.CapsuleComponent)
skm = actor.get_component_by_class(unreal.SkeletalMeshComponent)
skm.set_editor_property("skeletal_mesh_asset", mesh_asset)
bounds = mesh_asset.get_bounds()
height = bounds.box_extent.z * 2.0
half_h = height / 2.0
cap.set_capsule_size(max(22.0, bounds.box_extent.x * 0.55), half_h)
skm.set_editor_property("relative_location", unreal.Vector(0, 0, -half_h))
skm.set_editor_property("relative_rotation", unreal.Rotator(0, 0, -90))       # mannequin convention: mesh faces +X
skm.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
mw = skm.get_world_transform()


def bw(name):
    return V(skm.get_socket_location(name))


# ---------- the mesh's vertices in world space (reference pose) ----------
dm = unreal.DynamicMesh()
res = unreal.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(
    mesh_asset, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
dm = res[0] if isinstance(res, tuple) else dm
q = unreal.GeometryScript_MeshQueries.get_all_vertex_positions(dm, False)
vl = next(x for x in (q if isinstance(q, tuple) else (q,)) if isinstance(x, unreal.GeometryScriptVectorList))
raw = list(vl.convert_vector_list_to_array())
P = [V(mw.transform_location(p)) for p in raw]
rep["vertices"] = len(P)
rep["height_cm"] = round(height, 1)

# ---------- segments: every vertex goes to the bone segment it is nearest to ----------
top = max(p[2] for p in P)
seg = {}
for s in ("l", "r"):
    seg[f"thigh_{s}"] = (bw(f"thigh_{s}"), bw(f"calf_{s}"))
    seg[f"calf_{s}"] = (bw(f"calf_{s}"), bw(f"foot_{s}"))
    seg[f"foot_{s}"] = (bw(f"foot_{s}"), bw(f"ball_{s}"))
    seg[f"clav_{s}"] = (bw(f"clavicle_{s}"), bw(f"upperarm_{s}"))
    seg[f"upperarm_{s}"] = (bw(f"upperarm_{s}"), bw(f"lowerarm_{s}"))
    seg[f"lowerarm_{s}"] = (bw(f"lowerarm_{s}"), bw(f"hand_{s}"))
    seg[f"hand_{s}"] = (bw(f"hand_{s}"), bw(f"middle_01_{s}"))
    seg[f"fingers_{s}"] = (bw(f"middle_01_{s}"), bw(f"middle_03_{s}"))
seg["body_a"] = (bw("pelvis"), bw("spine_01"))
seg["body_b"] = (bw("spine_01"), bw("spine_03"))
seg["chest_a"] = (bw("spine_03"), bw("spine_05"))
seg["chest_b"] = (bw("spine_05"), bw("neck_01"))
seg["neck"] = (bw("neck_01"), bw("head"))
head_b = bw("head")
seg["head"] = (head_b, (head_b[0], head_b[1], top))


def seg_dist(p, a, b):
    ab = sub(b, a)
    t = max(0.0, min(1.0, dot(sub(p, a), ab) / max(dot(ab, ab), 1e-9)))
    return norm(sub(p, add(a, mul(ab, t)))), t


names = list(seg)
owner = {n: [] for n in names}
for p in P:
    best, bn = 1e9, None
    for n in names:
        d, _t = seg_dist(p, *seg[n])
        if d < best:
            best, bn = d, n
    owner[bn].append(p)
rep["segment_vertices"] = {n: len(v) for n, v in owner.items()}


def capsule_fit(pts, a, b, r_pct=85):
    """Capsule along a->b covering pts: centre on the axis shifted to the points' mean offset."""
    ax = unit(sub(b, a))
    ts = [dot(sub(p, a), ax) for p in pts]
    perp = [sub(sub(p, a), mul(ax, t)) for p, t in zip(pts, ts)]
    off = mul(tuple(sum(c) for c in zip(*perp)), 1.0 / len(perp))
    rr = [norm(sub(v, off)) for v in perp]
    r = pct(rr, r_pct)
    t0, t1 = pct(ts, 2), pct(ts, 98)
    centre = add(add(a, mul(ax, (t0 + t1) / 2.0)), off)
    half = max((t1 - t0) / 2.0, r)
    return {"centre": centre, "axis": ax, "radius": r, "half_height": half}


def box_fit(pts):
    lo = tuple(pct([p[i] for p in pts], 3) for i in range(3))
    hi = tuple(pct([p[i] for p in pts], 97) for i in range(3))
    return {"centre": mul(add(lo, hi), 0.5), "extent": mul(sub(hi, lo), 0.5)}


hurt = {
    # the face and chin sit nearer the neck segment than the skull's: take everything above mid-neck
    "Hurt_Head": ("capsule", "head", capsule_fit(owner["head"] + [p for p in owner["neck"] if p[2] > bw("neck_02")[2]],
                                                 (head_b[0], head_b[1], bw("neck_02")[2]), seg["head"][1], 85)),
    "Hurt_Torso": ("box", "spine_04", box_fit(owner["chest_a"] + owner["chest_b"])),
    "Hurt_Body": ("box", "spine_02", box_fit(owner["body_b"] + [p for p in owner["body_a"] if p[2] > bw("pelvis")[2]])),
}
for s in ("l", "r"):
    hurt[f"Hurt_Thigh_{s}"] = ("capsule", f"thigh_{s}", capsule_fit(owner[f"thigh_{s}"], *seg[f"thigh_{s}"]))
    hurt[f"Hurt_Shin_{s}"] = ("capsule", f"calf_{s}", capsule_fit(owner[f"calf_{s}"], *seg[f"calf_{s}"]))


hit = {}
for s in ("l", "r"):
    hand = owner[f"hand_{s}"] + owner[f"fingers_{s}"]
    a, b = seg[f"lowerarm_{s}"]
    ax = unit(sub(b, a))
    widths = [norm(sub(sub(x, b), mul(ax, dot(sub(x, b), ax)))) for x in hand]
    hit[f"hit_fist_{s}"] = max(4.0, pct(widths, 75))
    fa, fb = seg[f"foot_{s}"]
    fx = unit(sub(fb, fa))
    fw = [norm(sub(sub(x, fa), mul(fx, dot(sub(x, fa), fx)))) for x in owner[f"foot_{s}"]]
    hit[f"hit_foot_{s}"] = max(4.0, pct(fw, 60))
    kn = bw(f"calf_{s}")
    kr = [norm(sub(sub(x, kn), mul(unit(sub(seg[f"calf_{s}"][1], kn)), dot(sub(x, kn), unit(sub(seg[f"calf_{s}"][1], kn))))))
          for x in owner[f"calf_{s}"] + owner[f"thigh_{s}"] if norm(sub(x, kn)) < 8.0]
    hit[f"hit_knee_{s}"] = max(4.0, pct(kr, 50))
    el = bw(f"lowerarm_{s}")
    er = [norm(sub(x, el)) for x in owner[f"upperarm_{s}"] + owner[f"lowerarm_{s}"] if norm(sub(x, el)) < 7.0]
    hit[f"hit_elbow_{s}"] = max(3.5, pct(er, 50))
hit["hit_head"] = hurt["Hurt_Head"][2]["radius"] * 0.8

for n, (kind, bone, f) in hurt.items():
    rep["hurt"][n] = {"shape": kind, "bone": bone, **{k: ([round(x, 2) for x in v] if isinstance(v, tuple) else round(v, 2))
                                                       for k, v in f.items()}}
for n, r in hit.items():
    rep["hit"][n] = {"socket": n, "radius": round(r, 2), "socket_found": mesh_asset.find_socket(n) is not None}

# ---------- build ----------
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
lib = unreal.SubobjectDataBlueprintFunctionLibrary


def add_comp(cls, name):
    hs = sds.k2_gather_subobject_data_for_instance(actor)
    mesh_h = next(h for h in hs if lib.get_object(lib.get_data(h)) == skm)
    nh, fail = sds.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=mesh_h, new_class=cls))
    sds.rename_subobject(nh, unreal.Text(name))
    return lib.get_object(lib.get_data(nh))


def collide(c, profile, color):
    c.set_collision_profile_name(profile)
    c.set_editor_property("generate_overlap_events", True)
    got = str(c.get_collision_profile_name())
    if got != profile:
        raise RuntimeError(f"collision profile {profile} not loaded (got {got}): run in an editor started after the ini change")
    c.set_editor_property("shape_color", color)
    c.set_hidden_in_game(True)


rules = unreal.AttachmentRule.KEEP_WORLD
if not DRY:
    for n, (kind, bone, f) in hurt.items():
        if kind == "capsule":
            c = add_comp(unreal.CapsuleComponent, n)
            c.set_capsule_size(f["radius"], f["half_height"])
            rot = unreal.MathLibrary.make_rot_from_z(unreal.Vector(*f["axis"]))
        else:
            c = add_comp(unreal.BoxComponent, n)
            c.set_box_extent(unreal.Vector(*f["extent"]))
            rot = unreal.Rotator(0, 0, 0)
        c.set_world_location_and_rotation(unreal.Vector(*f["centre"]), rot, False, False)
        c.attach_to_component(skm, bone, rules, rules, rules, False)
        if not UPDATE:
            collide(c, HURT, unreal.Color(255, 210, 0, 255))
    for n, r in hit.items():
        c = add_comp(unreal.SphereComponent, "Hit_" + n[4:])
        c.set_sphere_radius(r)
        c.attach_to_component(skm, n, unreal.AttachmentRule.SNAP_TO_TARGET, unreal.AttachmentRule.SNAP_TO_TARGET,
                              unreal.AttachmentRule.KEEP_WORLD, False)
        if not UPDATE:
            collide(c, HIT, unreal.Color(255, 40, 40, 255))
    if UPDATE:
        # existing Blueprint: copy sizes and bone-relative transforms onto its component templates, keeping the
        # Blueprint, its collision settings and its construction script (which attaches each volume to its bone)
        bp = eal.load_asset(BP_PATH)
        tmpl = {}
        for h in sds.k2_gather_subobject_data_for_blueprint(bp):
            d = lib.get_data(h)
            tmpl[str(lib.get_variable_name(d))] = lib.get_object(d)
        for c in actor.get_components_by_class(unreal.ShapeComponent):
            n = c.get_name()
            t = tmpl.get(n)
            if t is None or not n.startswith(("Hurt_", "Hit_")):
                continue
            for prop in ("relative_location", "relative_rotation", "relative_scale3d"):
                t.set_editor_property(prop, c.get_editor_property(prop))
            for prop in ("capsule_radius", "capsule_half_height", "sphere_radius", "box_extent"):
                try:
                    t.set_editor_property(prop, c.get_editor_property(prop))
                except Exception:
                    pass
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
        eal.save_loaded_asset(bp)
        rep["blueprint_updated"] = True
    else:
        # new Blueprint. CreateFromActor drops bone attachments: write the construction script afterwards with the
        # MCP BlueprintDslToolset.Write and Tools/ue/combat_volumes_ucs.dsl
        pkg, nm = BP_PATH.rsplit("/", 1)
        bp = unreal.BlueprintToolset.create_from_actor(pkg, nm, actor, False)
        eal.save_loaded_asset(bp)
        rep["blueprint_saved"] = bool(bp)
out = os.path.join(ROOT, "Tools", "ue", "out", f"combat_volumes_{MESH_PATH.rsplit('/', 1)[1]}.json")
json.dump(rep, open(out, "w"), indent=1)
eas.destroy_actor(actor)
unreal.log_warning("XOXCV " + json.dumps({k: rep[k] for k in ("vertices", "height_cm")}) + " -> " + out)
if os.environ.get("XOX_QUIT") == "1":
    unreal.SystemLibrary.quit_editor()
