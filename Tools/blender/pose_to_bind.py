"""M4c: pose the C001 game mesh from the Meshy T-pose to the Fighter Skeleton bind A-pose, textured preview.

  blender -b --python Tools/blender/pose_to_bind.py -- <name>_baked.blend <FighterSkeleton_Ref.blend> <out_dir> [name]

1. A fit rig in the current (T) pose: each joint = centroid of the vertex ring where the parent's and the child's
   weights hand over (the wrap rig's vertex groups), e.g. the elbow = ring between upper arm and forearm.
2. Aim clavicle / upper arm / forearm / hand and thigh / calf / foot along the Fighter Skeleton's bind directions
   (FighterSkeleton_Ref.blend, armature `root`), apply the pose to the body; gloves take the body's weights
   (nearest-face interpolated); hair, choker, eyes, teeth, tongue sit on the unmoved head.
3. Textured preview (front / 3-4 / close-up) using the baked BaseColor maps.
Writes <out_dir>/<name>_A.blend, <name>_A.json, renders <name>_A_*.png.
"""
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, FREF, OUT = argv[0], argv[1], argv[2]
NAME = argv[3] if len(argv) > 3 else "C001_Fight"
rep = {}

# ---------- Fighter bind directions ----------
bpy.ops.wm.open_mainfile(filepath=FREF)
fr = bpy.data.objects["root"]
FB = {b.name: (fr.matrix_world @ b.head_local, fr.matrix_world @ b.tail_local) for b in fr.data.bones}


def fdir(a, b):
    return (FB[b][0] - FB[a][0]).normalized()


DIRS = {}
for s in "lr":
    DIRS[f"clav_{s}"] = fdir(f"clavicle_{s}", f"upperarm_{s}")
    DIRS[f"uarm_{s}"] = fdir(f"upperarm_{s}", f"lowerarm_{s}")
    DIRS[f"farm_{s}"] = fdir(f"lowerarm_{s}", f"hand_{s}")
    DIRS[f"hand_{s}"] = fdir(f"hand_{s}", f"middle_01_{s}")
    DIRS[f"thigh_{s}"] = fdir(f"thigh_{s}", f"calf_{s}")
    DIRS[f"calf_{s}"] = fdir(f"calf_{s}", f"foot_{s}")
    DIRS[f"foot_{s}"] = fdir(f"foot_{s}", f"ball_{s}")
rep["fighter_upperarm_below_horizontal_deg"] = round(float(np.degrees(np.arcsin(-DIRS["uarm_l"].z))), 1)

bpy.ops.wm.open_mainfile(filepath=SRC)
sc = bpy.context.scene
for o in [o for o in bpy.data.objects if o.name.startswith(("TGT_", "SRC_"))]:
    bpy.data.objects.remove(o)
for o in [o for o in bpy.data.objects if o.type == "MESH" and (o.name == "body" or o.name.startswith("body."))]:
    bpy.data.objects.remove(o)                      # the 1:10 base mesh re-imported by fit_head for its joint markers
body = next(o for o in bpy.data.objects if o.name.endswith("_Base_T"))
me = body.data
P = np.array([tuple(v.co) for v in me.vertices])
# neck clean-up (between the choker and the collarbones; left crumpled by the head move): smoothing, no projection
_nb = [[] for _ in range(len(P))]
for e in me.edges:
    a_, b_ = e.vertices
    _nb[a_].append(b_)
    _nb[b_].append(a_)
neck_w = np.clip(1.0 - np.abs(P[:, 2] - 139.0) / 5.5, 0, 1) * np.clip(1.0 - (np.abs(P[:, 0]) - 7.0) / 3.0, 0, 1)
for _ in range(25):
    avg = np.array([P[n_].mean(axis=0) if n_ else P[i] for i, n_ in enumerate(_nb)])
    P = P + 0.5 * (avg - P) * neck_w[:, None]
for i, v in enumerate(me.vertices):
    v.co = Vector(tuple(P[i]))
me.update()
rep["neck_smoothed_verts"] = int((neck_w > 0.05).sum())
gname = {g.index: g.name for g in body.vertex_groups}
W = {}
for v in me.vertices:
    for ge in v.groups:
        W.setdefault(gname[ge.group], np.zeros(len(P)))[v.index] = ge.weight
for k in W:
    W[k] = W[k]


def ring(parent, child):
    a, b = W.get(parent), W.get(child)
    if a is None or b is None:
        return None
    m = (a > 0.2) & (b > 0.2)
    if m.sum() < 3:
        m = (a + b > 0.5) & (np.abs(a - b) < 0.5)
    return Vector(tuple(P[m].mean(axis=0))) if m.any() else None


def centroid(g):
    w = W.get(g)
    return Vector(tuple((P * w[:, None]).sum(axis=0) / max(w.sum(), 1e-6)))


# ---------- fit rig in the current pose ----------
spine_bones = sorted([g for g in W if g.startswith("sp_")], key=lambda g: centroid(g).z)
J = {}
for s in "lr":
    chest = next((g for g in reversed(spine_bones) if "neck" not in g and "head" not in g), spine_bones[-1])
    J[f"clav_{s}"] = ring(chest, f"clav_{s}") or centroid(f"clav_{s}")
    J[f"uarm_{s}"] = ring(f"clav_{s}", f"uarm_{s}")
    J[f"farm_{s}"] = ring(f"uarm_{s}", f"farm_{s}")
    J[f"hand_{s}"] = ring(f"farm_{s}", f"hand_{s}")
    fingers3 = [g for g in W if g.startswith(f"fing_{s}_3_")]
    J[f"hand_{s}_tip"] = ring(f"hand_{s}", f"fing_{s}_3_2") or centroid(fingers3[0])
    J[f"thigh_{s}"] = ring(spine_bones[0], f"thigh_{s}")
    J[f"calf_{s}"] = ring(f"thigh_{s}", f"calf_{s}")
    J[f"foot_{s}"] = ring(f"calf_{s}", f"foot_{s}")
    J[f"foot_{s}_tip"] = centroid(f"foot_{s}") + (centroid(f"foot_{s}") - J[f"foot_{s}"]) * 0.6
missing = [k for k, v in J.items() if v is None]
rep["missing_joints"] = missing
arm = bpy.data.armatures.new("FitRig")
rig = bpy.data.objects.new("FitRig", arm)
sc.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
eb = arm.edit_bones
root = eb.new("root_fit")
root.head, root.tail = Vector((0, 0, 0)), Vector((0, 0, 10))


def mk(name, h, t, parent):
    b = eb.new(name)
    b.head, b.tail = h, t
    b.parent = eb[parent]
    return name


for s in "lr":
    p = mk(f"clav_{s}", J[f"clav_{s}"], J[f"uarm_{s}"], "root_fit")
    p = mk(f"uarm_{s}", J[f"uarm_{s}"], J[f"farm_{s}"], p)
    p = mk(f"farm_{s}", J[f"farm_{s}"], J[f"hand_{s}"], p)
    mk(f"hand_{s}", J[f"hand_{s}"], J[f"hand_{s}_tip"], p)
    p = mk(f"thigh_{s}", J[f"thigh_{s}"], J[f"calf_{s}"], "root_fit")
    p = mk(f"calf_{s}", J[f"calf_{s}"], J[f"foot_{s}"], p)
    mk(f"foot_{s}", J[f"foot_{s}"], J[f"foot_{s}_tip"], p)
bpy.ops.object.mode_set(mode="OBJECT")
# vertex groups for the fit rig: fingers ride with the hand, everything else (spine/head) with the root
fit_w = {b.name: np.zeros(len(P)) for b in arm.bones}
for g, w in W.items():
    tgt = None
    for s in "lr":
        if g.startswith(f"fing_{s}_"):
            tgt = f"hand_{s}"
    if g in fit_w:
        tgt = g
    fit_w[tgt or "root_fit"] += w
tot = sum(fit_w.values())
tot[tot < 1e-6] = 1.0
for g, w in fit_w.items():
    vg = body.vertex_groups.get("FIT_" + g) or body.vertex_groups.new(name="FIT_" + g)
    for i in np.nonzero(w > 1e-4)[0]:
        vg.add([int(i)], float(w[i] / tot[i]), "REPLACE")
# rename so the armature modifier picks the FIT_ groups: temporary armature bone names with FIT_ prefix
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for b in arm.edit_bones:
    b.name = "FIT_" + b.name
bpy.ops.object.mode_set(mode="OBJECT")
mod = body.modifiers.new("fit", "ARMATURE")
mod.object = rig
mod.use_vertex_groups = True

# gloves follow the body hand weights
gloves = bpy.data.objects.get(f"{NAME}_Gloves")
if gloves:
    for g in body.vertex_groups:
        if g.name.startswith("FIT_") and not gloves.vertex_groups.get(g.name):
            gloves.vertex_groups.new(name=g.name)
    dt = gloves.modifiers.new("wt", "DATA_TRANSFER")
    dt.object = body
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src = "ALL"
    dt.layers_vgroup_select_dst = "NAME"
    bpy.context.view_layer.objects.active = gloves
    bpy.ops.object.modifier_apply(modifier="wt")
    gm = gloves.modifiers.new("fit", "ARMATURE")
    gm.object = rig

# ---------- aim to the Fighter bind directions ----------
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="POSE")
rep["aim_deg"] = {}
bpy.context.view_layer.update()
foot_rot = {s: rig.pose.bones[f"FIT_foot_{s}"].matrix.to_3x3().copy() for s in "lr"}   # soles stay flat
for chain in (("clav", "uarm", "farm", "hand"), ("thigh", "calf")):   # feet stay flat on the floor
    for s in "lr":
        for b in chain:
            pb = rig.pose.bones[f"FIT_{b}_{s}"]
            bpy.context.view_layer.update()
            m = pb.matrix.copy()
            cur = (m.to_3x3() @ Vector((0, 1, 0))).normalized()
            q = cur.rotation_difference(DIRS[f"{b}_{s}"])
            h = m.to_translation()
            pb.matrix = Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h) @ m
            rep["aim_deg"][f"{b}_{s}"] = round(float(np.degrees(q.angle)), 1)
for s in "lr":                                          # undo the tilt the calf aim gave the foot
    pb = rig.pose.bones[f"FIT_foot_{s}"]
    bpy.context.view_layer.update()
    h = pb.matrix.to_translation()
    pb.matrix = Matrix.Translation(h) @ foot_rot[s].to_4x4()
bpy.ops.object.mode_set(mode="OBJECT")
bpy.context.view_layer.update()
for o, mname in ((body, "fit"), (gloves, "fit")):
    if o:
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=mname)
# re-ground: the lowest foot vertex back on Z = 0 (the leg aims move the feet slightly)
low = min((body.matrix_world @ v.co).z for v in body.data.vertices)
for o in bpy.data.objects:
    if o.type == "MESH":
        for v in o.data.vertices:                   # in the vertices (later steps read local coordinates)
            v.co.z -= low
        o.data.update()
rep["reground_cm"] = round(-low, 2)
# the Meshy stance is slightly wide; straightened to the bind pose she stands taller than 165 cm: scale back
TARGET_H = float(os.environ.get("XOX_HEIGHT_CM", 165.0))
top = max((o.matrix_world @ v.co).z for o in bpy.data.objects if o.type == "MESH" for v in o.data.vertices)
k_h = TARGET_H / top
for o in bpy.data.objects:
    if o.type == "MESH":
        for v in o.data.vertices:
            v.co = v.co * k_h
        o.data.update()
rep["height_scale"] = round(k_h, 4)
for g in [g for g in body.vertex_groups if g.name.startswith("FIT_")]:
    body.vertex_groups.remove(g)
if gloves:
    for g in list(gloves.vertex_groups):
        gloves.vertex_groups.remove(g)
bpy.data.objects.remove(rig)
body.name = f"{NAME}_Body"
P2 = np.array([tuple(v.co) for v in me.vertices])
rep["max_vertex_move_cm"] = round(float(np.linalg.norm(P2 - P, axis=1).max()), 1)

# ---------- textured preview ----------
TEXD = os.path.join(OUT, "textures")
for m in bpy.data.materials:
    if not m.name.startswith(f"MI_{NAME}_"):
        continue
    slot = m.name.split("_")[-1]
    path = os.path.join(TEXD, f"T_{NAME}_{slot}_BC.png")
    if not os.path.exists(path):
        continue
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type == "TEX_IMAGE":
            nt.nodes.remove(n)
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(path, check_existing=True)
    nt.nodes.active = n
    bsdf = next((x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        nt.links.new(n.outputs["Color"], bsdf.inputs["Base Color"])
# choker: flat black (its bake picks up neck skin where the band stands off the Meshy surface)
gpath = os.path.join(TEXD, f"T_{NAME}_Gear_BC.png")
choker = bpy.data.objects.get(f"{NAME}_Choker")
if choker and os.path.exists(gpath):
    gimg = bpy.data.images.load(gpath, check_existing=True)
    gr = gimg.size[0]
    gp = np.array(gimg.pixels[:]).reshape(gr, gr, 4)
    uvd = choker.data.uv_layers[0].data
    for poly in choker.data.polygons:
        pts = np.array([tuple(uvd[li].uv) for li in poly.loop_indices]) * gr
        x0, y0 = np.floor(pts.min(axis=0)).astype(int) - 2
        x1, y1 = np.ceil(pts.max(axis=0)).astype(int) + 2
        gp[max(y0, 0):min(y1, gr), max(x0, 0):min(x1, gr), :3] = (0.035, 0.035, 0.04)
    gimg.pixels = gp.ravel()
    gimg.save()
    rep["choker_texture"] = "flat black"
for o in bpy.data.objects:                          # smooth shading (the game mesh ships with smooth normals)
    if o.type == "MESH":
        for poly in o.data.polygons:
            poly.use_smooth = True
sc.render.engine = "BLENDER_WORKBENCH"
shd = sc.display.shading
shd.light, shd.color_type, shd.show_cavity = "STUDIO", "TEXTURE", False
sc.view_settings.view_transform = "Standard"
for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_render = False
sc.render.resolution_x, sc.render.resolution_y = 900, 1100
cam = sc.camera
cam.data.type = "ORTHO"
for tag, loc, tgt, osc in (("front", (0, -500, 88), (0, 0, 88), 185), ("34", (330, -380, 92), (0, 0, 88), 185),
                           ("face", (0, -300, 150), (0, 0, 150), 26), ("face34", (180, -230, 151), (0, 0, 150), 28)):
    cam.data.ortho_scale = osc
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(OUT, f"{NAME}_A_{tag}.png")
    bpy.ops.render.render(write_still=True)
sc.unit_settings.scale_length = 0.01
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{NAME}_A.blend"))
json.dump(rep, open(os.path.join(OUT, f"{NAME}_A.json"), "w"), indent=1)
print("[XOX] pose:", json.dumps(rep))
