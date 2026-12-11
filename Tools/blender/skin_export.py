"""M5a: fit the Fighter Skeleton to C001's proportions, skin every part, export the game FBX (task 7.1).

  blender -b --python Tools/blender/skin_export.py -- <name>_A.blend <FighterSkeleton_Ref.blend> <out.fbx> [name]

Skeleton fit (per-mesh bone translations, design: shared SKEL_Fighter): bones are MOVED, never rotated, so every
Mannequin/Fighter animation keeps working; only joint positions follow Rin.
  * joints measured on the mesh = centroid of the vertex ring where the wrap rig's parent/child weights hand over:
    clavicle, upper arm, forearm, hand, finger knuckles (MCP / PIP / DIP), thigh, calf, foot
  * pelvis = Fighter pelvis moved with the hip-joint midpoint; spine and neck scaled between pelvis and head
  * other bones (twists, metacarpals, ball, IK, jaw) keep their offset from their parent, scaled by the parent
    segment's length ratio; IK bones copy their target bones; FACIAL_eye_* go to the eyeball centres
Skinning: automatic (heat) weights on the body for the deform bones (IK, root and eyes excluded), max 4 influences,
normalised. Hair -> head; upper teeth -> head; lower teeth + tongue -> FACIAL_jaw; eyeballs -> FACIAL_eye_l/r;
gloves + choker -> the body's weights (nearest face, interpolated).
Export: the reference skeleton's FBX settings (armature object `root`, no leaf bones, cm, -Z forward / Y up).
Writes <out>_skin.json and the skinned .blend next to the FBX's work folder.
"""
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, FREF, FBX = argv[0], argv[1], argv[2]
NAME = argv[3] if len(argv) > 3 else "C001_Fight"
rep = {}
bpy.ops.wm.open_mainfile(filepath=SRC)
sc = bpy.context.scene
body = bpy.data.objects[f"{NAME}_Body"]
hair = bpy.data.objects[f"{NAME}_Hair"]
gloves = bpy.data.objects[f"{NAME}_Gloves"]
choker = bpy.data.objects[f"{NAME}_Choker"]
helpers = {o.name: o for o in bpy.data.objects if o.name.startswith("helper-")}
for o in [o for o in bpy.data.objects if o.type == "ARMATURE"]:
    bpy.data.objects.remove(o)

# ---------- append the Fighter armature ----------
with bpy.data.libraries.load(FREF, link=False) as (src, dst):
    dst.objects = [n for n in src.objects if n == "root"]
arm = dst.objects[0]
sc.collection.objects.link(arm)
arm.matrix_world = Matrix.Identity(4)
ORIG = {b.name: (b.head_local.copy(), b.tail_local.copy(), b.matrix_local.copy()) for b in arm.data.bones}
PARENT = {b.name: (b.parent.name if b.parent else None) for b in arm.data.bones}
ORDER = [b.name for b in arm.data.bones]                           # parents before children

# ---------- joints on Rin (weight hand-over rings of the wrap rig's groups) ----------
me = body.data
P = np.array([tuple(v.co) for v in me.vertices])
gname = {g.index: g.name for g in body.vertex_groups}
W = {}
for v in me.vertices:
    for ge in v.groups:
        W.setdefault(gname[ge.group], np.zeros(len(P)))[v.index] = ge.weight


def ring(a, b):
    wa, wb = W.get(a), W.get(b)
    if wa is None or wb is None:
        return None
    m = (wa > 0.2) & (wb > 0.2)
    if m.sum() < 3:
        m = (wa + wb > 0.5) & (np.abs(wa - wb) < 0.5)
    return Vector(tuple(P[m].mean(axis=0))) if m.any() else None


spine = sorted([g for g in W if g.startswith("sp_")], key=lambda g: float((P * W[g][:, None]).sum(0)[2] / max(W[g].sum(), 1e-6)))
chest = next((g for g in reversed(spine) if "neck" not in g and "head" not in g), spine[-1])
neck_g = next((g for g in spine if "neck" in g), None)
head_g = next((g for g in spine if g.endswith("head")), spine[-1])
T = {}
for s in "lr":
    T[f"clavicle_{s}"] = ring(chest, f"clav_{s}")
    T[f"upperarm_{s}"] = ring(f"clav_{s}", f"uarm_{s}")
    T[f"lowerarm_{s}"] = ring(f"uarm_{s}", f"farm_{s}")
    T[f"hand_{s}"] = ring(f"farm_{s}", f"hand_{s}")
    T[f"thigh_{s}"] = ring(spine[0], f"thigh_{s}")
    T[f"calf_{s}"] = ring(f"thigh_{s}", f"calf_{s}")
    T[f"foot_{s}"] = ring(f"calf_{s}", f"foot_{s}")
    for n_, f in (("thumb", 1), ("index", 2), ("middle", 3), ("ring", 4), ("pinky", 5)):
        if n_ == "thumb":
            T[f"thumb_01_{s}"] = ring(f"hand_{s}", f"fing_{s}_1_1") or ring(f"fing_{s}_1_1", f"fing_{s}_1_2")
            T[f"thumb_02_{s}"] = ring(f"fing_{s}_1_1", f"fing_{s}_1_2")
            T[f"thumb_03_{s}"] = ring(f"fing_{s}_1_2", f"fing_{s}_1_3")
        else:
            T[f"{n_}_metacarpal_{s}"] = ring(f"hand_{s}", f"fing_{s}_{f}_1")
            T[f"{n_}_01_{s}"] = ring(f"fing_{s}_{f}_1", f"fing_{s}_{f}_2")
            T[f"{n_}_02_{s}"] = ring(f"fing_{s}_{f}_2", f"fing_{s}_{f}_3")
            T[f"{n_}_03_{s}"] = ring(f"fing_{s}_{f}_3", f"fing_{s}_{f}_4")
T = {k: v for k, v in T.items() if v is not None and k in ORIG}
head_t = ring(neck_g, head_g) if neck_g else None
hips_rin = (T["thigh_l"] + T["thigh_r"]) / 2
hips_f = (ORIG["thigh_l"][0] + ORIG["thigh_r"][0]) / 2
T["pelvis"] = ORIG["pelvis"][0] + (hips_rin - hips_f)
if head_t is not None:
    T["head"] = head_t
# spine + neck: scale the Fighter chain between pelvis and head
pf, hf = ORIG["pelvis"][0], ORIG["head"][0]
pr, hr = T["pelvis"], T.get("head", hf + (T["pelvis"] - pf))
for b in ("spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "neck_02"):
    if b in ORIG:
        t = (ORIG[b][0] - pf).dot(hf - pf) / max((hf - pf).length_squared, 1e-6)
        perp = (ORIG[b][0] - pf) - (hf - pf) * t
        k = (hr - pr).length / max((hf - pf).length, 1e-6)
        T[b] = pr + (hr - pr) * t + perp * k
for side, o in (("l", helpers.get("helper-l-eye")), ("r", helpers.get("helper-r-eye"))):
    if o and f"FACIAL_eye_{side}" in ORIG:
        vs = [o.matrix_world @ v.co for v in o.data.vertices]
        T[f"FACIAL_eye_{side}"] = sum(vs, Vector()) / len(vs)
rep["measured_joints"] = len(T)

# ---------- move (never rotate) the bones ----------
NEW, SCALE = {}, {}
CHILD_OF = {}
for b, p in PARENT.items():
    CHILD_OF.setdefault(p, []).append(b)


def seg_scale(b):
    """Length ratio of b's segment (head -> first measured child)."""
    for c in CHILD_OF.get(b, []):
        if c in T and b in NEW:
            o_ = (ORIG[c][0] - ORIG[b][0]).length
            if o_ > 1e-3:
                return (T[c] - NEW[b]).length / o_
    return SCALE.get(PARENT.get(b), 1.0)


for b in ORDER:
    p = PARENT[b]
    if b in T:
        NEW[b] = T[b]
    elif b.startswith("ik_"):
        tgt = {"ik_foot_l": "foot_l", "ik_foot_r": "foot_r", "ik_hand_l": "hand_l", "ik_hand_r": "hand_r",
               "ik_hand_gun": "hand_r"}.get(b)
        NEW[b] = NEW.get(tgt, ORIG[b][0]) if tgt else ORIG[b][0]
    elif p is None:
        NEW[b] = ORIG[b][0]
    else:
        NEW[b] = NEW[p] + (ORIG[b][0] - ORIG[p][0]) * SCALE.get(p, 1.0)
    SCALE[b] = seg_scale(b)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="EDIT")
for b in ORDER:
    eb = arm.data.edit_bones[b]
    h0, t0, m0 = ORIG[b]
    ln = (t0 - h0).length * SCALE[b]
    rot = m0.to_3x3().to_4x4()
    eb.matrix = Matrix.Translation(NEW[b]) @ rot
    eb.length = max(ln, 0.5)
bpy.ops.object.mode_set(mode="OBJECT")
rep["moved_cm"] = {b: round((NEW[b] - ORIG[b][0]).length, 1) for b in ("pelvis", "head", "hand_l", "foot_l", "upperarm_l")}
rot_err = max((arm.data.bones[b].matrix_local.to_3x3() - ORIG[b][2].to_3x3()).median_scale if False else
              float(np.abs(np.array(arm.data.bones[b].matrix_local.to_3x3()) - np.array(ORIG[b][2].to_3x3())).max())
              for b in ORDER)
rep["max_bone_rotation_change"] = round(rot_err, 6)

# ---------- skinning ----------
for g in list(body.vertex_groups):
    body.vertex_groups.remove(g)
nondeform = [b.name for b in arm.data.bones if b.name.startswith("ik_") or b.name.startswith("FACIAL_eye")]
for b in arm.data.bones:
    b.use_deform = b.name not in nondeform
bpy.ops.object.select_all(action="DESELECT")
body.select_set(True)
arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
rep["body_groups_after_auto"] = len(body.vertex_groups)
for n in ("FACIAL_eye_l", "FACIAL_eye_r"):
    arm.data.bones[n].use_deform = True
for b in arm.data.bones:
    if b.name.startswith("ik_"):
        b.use_deform = False


def rigid(o, bone):
    for g in list(o.vertex_groups):
        o.vertex_groups.remove(g)
    vg = o.vertex_groups.new(name=bone)
    vg.add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
    o.parent = arm
    o.matrix_parent_inverse = arm.matrix_world.inverted()
    m = o.modifiers.get("Armature") or o.modifiers.new("Armature", "ARMATURE")
    m.object = arm


rigid(hair, "head")
rigid(helpers["helper-upper-teeth"], "head")
rigid(helpers["helper-lower-teeth"], "FACIAL_jaw")
rigid(helpers["helper-tongue"], "FACIAL_jaw")
rigid(helpers["helper-l-eye"], "FACIAL_eye_l")
rigid(helpers["helper-r-eye"], "FACIAL_eye_r")
for o in (gloves, choker):
    for g in list(o.vertex_groups):
        o.vertex_groups.remove(g)
    for g in body.vertex_groups:
        o.vertex_groups.new(name=g.name)
    dt = o.modifiers.new("wt", "DATA_TRANSFER")
    dt.object = body
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src = "ALL"
    dt.layers_vgroup_select_dst = "NAME"
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier="wt")
    o.parent = arm
    o.matrix_parent_inverse = arm.matrix_world.inverted()
    m = o.modifiers.new("Armature", "ARMATURE")
    m.object = arm
# influence limit + normalise
for o in (body, gloves, choker):
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_clean(group_select_mode="ALL", limit=0.01)
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")
unweighted = sum(1 for v in body.data.vertices if not v.groups)
rep["body_unweighted_vertices"] = unweighted
rep["max_influences"] = max(len(v.groups) for o in (body, gloves, choker) for v in o.data.vertices)

# ---------- ROM spot check: pose a few extremes and measure the worst edge stretch ----------
def edge_stretch(pose):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0, 0, 0)
    for b, e in pose.items():
        arm.pose.bones[b].rotation_euler = e
    bpy.ops.object.mode_set(mode="OBJECT")
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg).to_mesh()
    Q = np.array([tuple(v.co) for v in ev.vertices])
    body.evaluated_get(dg).to_mesh_clear()
    E = np.array([tuple(e.vertices) for e in me.edges])
    l0 = np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1)
    l1 = np.linalg.norm(Q[E[:, 0]] - Q[E[:, 1]], axis=1)
    r = l1 / np.maximum(l0, 1e-6)
    return {"max_stretch": round(float(r.max()), 2), "min_squash": round(float(r.min()), 2),
            "p99_stretch": round(float(np.percentile(r, 99)), 2)}


R = np.radians
rep["rom"] = {
    "arms_up": edge_stretch({"upperarm_l": (0, 0, R(-80)), "upperarm_r": (0, 0, R(80))}),
    "elbows_bent": edge_stretch({"lowerarm_l": (0, 0, R(-120)), "lowerarm_r": (0, 0, R(120))}),
    "high_kick": edge_stretch({"thigh_l": (R(-100), 0, 0)}),
    "knee_bent": edge_stretch({"calf_l": (R(130), 0, 0)}),
    "head_turn": edge_stretch({"neck_01": (0, R(40), 0), "head": (0, R(30), 0)}),
}
edge_stretch({})                                            # back to the bind pose

# ---------- export ----------
for o in (body, hair, gloves, choker, *helpers.values()):
    o.parent = arm
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
for o in (body, hair, gloves, choker, *helpers.values()):
    o.select_set(True)
os.makedirs(os.path.dirname(FBX), exist_ok=True)
bpy.ops.export_scene.fbx(filepath=FBX, use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False,
                         primary_bone_axis="Y", secondary_bone_axis="X", bake_anim=False, mesh_smooth_type="FACE",
                         use_armature_deform_only=False, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                         axis_forward="-Z", axis_up="Y", use_tspace=True)
rep["fbx"] = FBX
rep["triangles"] = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in (body, hair, gloves, choker, *helpers.values()))
work = os.path.join(os.path.dirname(SRC))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(work, f"{NAME}_skinned.blend"))
json.dump(rep, open(os.path.join(work, f"{NAME}_skin.json"), "w"), indent=1)
print("[XOX] skin:", json.dumps(rep))
