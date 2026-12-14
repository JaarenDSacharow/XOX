"""6.6 S3: the body variant worn under the street outfit: the fight body with the skin the outfit hides deleted.

  blender -b --python Tools/blender/make_body_variant.py -- <work>/C001_Fight_face.blend <work>/C001_Street_A.blend \
      <03_Export>/SK_C001_Body_Street.fbx [name]

Same skeleton, weights, morphs, UVs and material slots as SK_C001_Body_Fight; only faces are removed:
- a body face is COVERED when the hoodie or the pants has a copy of it (the garments are body copies: their
  `body_index` names the body vertex each garment vertex came from);
- faces lying wholly inside the pants count as covered too (the inner thighs, which the S1 copies missed);
- a covered face is deleted only when all its vertices are more than MARGIN cm (along the body surface) from any
  uncovered skin: openings (neck, cuffs, the open hoodie front, the waist) keep a band of skin, so a look into an
  opening never sees through the body;
- no lower leg is kept inside the pants (XOX_BODYCUT_LEG=0, the default since S5): kept shin skin poked through the
  baggy pants whenever the knee bent, and through the hem as specks; looking up the hem shows the closed shoe top;
- the feet below FOOT_CUT are deleted (the closed shoes hide them; the heel poked through the shoe).
Output: <out.fbx> (armature `root` + every mesh of the fight body file, as make_face_shapes exports it),
<work>/<name>_Body.blend, <name>_Body.json, renders <work>/<name>_Body_{front,back,side,low,cut_front,cut_back}.png.
"""
import heapq
import json
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:]
FACE, OUTFIT, FBX = argv[:3]
NAME = argv[3] if len(argv) > 3 else "C001_Street"
WORK = os.path.dirname(os.path.abspath(FACE))
MARGIN = float(os.environ.get("XOX_BODYCUT_MARGIN", 4.0))
FOOT_CUT = float(os.environ.get("XOX_BODYCUT_FOOT", 14.0))      # 14 (was 8): the heel showed behind the shoe
LEG_KEEP = float(os.environ.get("XOX_BODYCUT_LEG", 0.0))
PARTS = ["Hoodie", "Hood", "Pants", "Shoes"]
rep = {"margin_cm": MARGIN, "foot_cut_cm": FOOT_CUT, "leg_keep_cm": LEG_KEEP}

bpy.ops.wm.open_mainfile(filepath=FACE)
sc = bpy.context.scene
arm = bpy.data.objects["root"]
body = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("_Body"))
me = body.data
nV = len(me.vertices)
BA = np.array([tuple(body.matrix_world @ v.co) for v in me.vertices])
BF = [tuple(p.vertices) for p in me.polygons]
rep["body_before"] = {"verts": nV, "faces": len(BF), "tris": sum(len(f) - 2 for f in BF)}

# ---------- the outfit (bind pose) ----------
with bpy.data.libraries.load(OUTFIT) as (src, dst):
    dst.objects = [n for n in src.objects if n.endswith("_Outfit")]
out = dst.objects[0]
sc.collection.objects.link(out)
om = out.data
part_f = np.zeros(len(om.polygons), np.int32)
om.attributes["part"].data.foreach_get("value", part_f)
bidx = np.zeros(len(om.vertices), np.int32)
om.attributes["body_index"].data.foreach_get("value", bidx)
OA = np.array([tuple(out.matrix_world @ v.co) for v in om.vertices])

covered_keys = set()
for p, k in zip(om.polygons, part_f):
    if PARTS[k] in ("Hoodie", "Pants"):
        covered_keys.add(frozenset(int(bidx[v]) for v in p.vertices))
covered = np.array([frozenset(f) in covered_keys for f in BF])
# skin inside the pants that the S1 copies missed (the inner thighs: their rays went astray): a face whose vertices
# are all inside the pants (behind the nearest pants surface, within 6 cm) counts as covered too
pf_ = [p for p, k in zip(om.polygons, part_f) if PARTS[k] == "Pants"]
pv_ = sorted({v for p in pf_ for v in p.vertices})
rm_ = {v: i for i, v in enumerate(pv_)}
pbvh = BVHTree.FromPolygons([tuple(OA[v]) for v in pv_], [[rm_[v] for v in p.vertices] for p in pf_])
inside = np.zeros(nV, bool)
for i in range(nV):
    if BA[i, 2] > 80:
        continue
    loc, n, _, d = pbvh.find_nearest(Vector(BA[i]), 6.0)
    inside[i] = loc is not None and (Vector(BA[i]) - loc).dot(n) < -0.05
extra = np.array([all(inside[v] for v in f) for f in BF]) & ~covered
covered |= extra
rep["covered_inside_pants_extra"] = int(extra.sum())
rep["covered_faces"] = int(covered.sum())

# ---------- distance (along the body surface) from uncovered skin ----------
nbr = [dict() for _ in range(nV)]
for f in BF:
    for a, b in zip(f, f[1:] + f[:1]):
        d = float(np.linalg.norm(BA[a] - BA[b]))
        nbr[a][b] = nbr[b][a] = d
z = BA[:, 2]
src_v = np.zeros(nV, bool)
for f, c in zip(BF, covered):
    if not c:
        src_v[list(f)] = True
leg = (z >= FOOT_CUT) & (z < LEG_KEEP)
src_v &= ~(z < FOOT_CUT)          # skin inside the shoe is no opening
src_v |= leg
dist = np.full(nV, np.inf)
heap = [(0.0, i) for i in np.flatnonzero(src_v)]
dist[src_v] = 0.0
heapq.heapify(heap)
while heap:
    d, i = heapq.heappop(heap)
    if d > dist[i]:
        continue
    for j, w in nbr[i].items():
        nd = d + w
        if nd < dist[j]:
            dist[j] = nd
            heapq.heappush(heap, (nd, j))

# near the neck the collar stands off the body: looking down past it showed the cut edge, so the band there is wider
MARGIN_UP = float(os.environ.get("XOX_BODYCUT_MARGIN_UP", 9.0))
mv_ = MARGIN + (MARGIN_UP - MARGIN) * np.clip((z - 115.0) / 10.0, 0, 1)
rep["margin_up_cm"] = MARGIN_UP
kill = np.array([(c and all(dist[v] > mv_[v] for v in f)) or all(z[v] < FOOT_CUT for v in f)
                 for f, c in zip(BF, covered)])
rep["deleted_faces"] = int(kill.sum())
rep["deleted_under_garment"] = int((kill & covered).sum())
rep["deleted_feet"] = int((kill & ~covered).sum())

# skin kept near the shoe: does any of it stick out of the shoe (bind pose)?
shoe_f = [p for p, k in zip(om.polygons, part_f) if PARTS[k] == "Shoes"]
sv = sorted({v for p in shoe_f for v in p.vertices})
remap = {v: i for i, v in enumerate(sv)}
sbvh = BVHTree.FromPolygons([tuple(OA[v]) for v in sv], [[remap[v] for v in p.vertices] for p in shoe_f])
kept_v = np.zeros(nV, bool)
for f, k in zip(BF, kill):
    if not k:
        kept_v[list(f)] = True
poke = 0
for i in np.flatnonzero(kept_v & (z < 14)):
    loc, n, _, dd = sbvh.find_nearest(Vector(BA[i]))
    if loc is not None and (Vector(BA[i]) - loc).dot(n) > 0 and z[i] < 12:
        poke += 1
rep["kept_skin_outside_shoe_below_12cm"] = poke

bm = bmesh.new()
bm.from_mesh(me)
bm.faces.ensure_lookup_table()
bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.flatnonzero(kill)], context="FACES")
loose = [v for v in bm.verts if not v.link_faces]
bmesh.ops.delete(bm, geom=loose, context="VERTS")
bm.to_mesh(me)
bm.free()
me.update()
rep["body_after"] = {"verts": len(me.vertices), "faces": len(me.polygons),
                     "tris": sum(len(p.vertices) - 2 for p in me.polygons)}
rep["shape_keys"] = len(me.shape_keys.key_blocks) if me.shape_keys else 0
rep["materials"] = [m.name for m in me.materials]
rep["outfit_tris"] = sum(len(p.vertices) - 2 for p in om.polygons)
rep["lod0_tris_with_outfit"] = rep["body_after"]["tris"] + rep["outfit_tris"] + sum(
    sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects
    if o.type == "MESH" and o not in (body, out))

# ---------- renders ----------
sc.render.engine = "BLENDER_WORKBENCH"
shd = sc.display.shading
shd.light, shd.color_type, shd.show_cavity = "STUDIO", "TEXTURE", False
shd.show_backface_culling = False
sc.render.resolution_x, sc.render.resolution_y = 900, 1000
cam = bpy.data.objects.get("Cam") or bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
if cam.name not in sc.collection.objects:
    sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = "ORTHO"


def shoot(tag, loc, aim, scale, with_outfit):
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = (o == out and not with_outfit) or o.name.startswith("FaceCam")
    cam.data.ortho_scale = scale
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(WORK, f"{NAME}_Body_{tag}.png")
    bpy.ops.render.render(write_still=True)


shoot("cut_front", (0, -600, 85), (0, 0, 85), 180, False)
shoot("cut_back", (0, 600, 85), (0, 0, 85), 180, False)
shoot("cut_side", (600, 0, 85), (0, 0, 85), 180, False)
shoot("front", (0, -600, 85), (0, 0, 85), 180, True)
shoot("side", (600, 0, 85), (0, 0, 85), 180, True)
shoot("low", (260, -330, -40), (0, 0, 20), 70, True)        # up into the pants hems
shoot("neck", (150, -400, 175), (0, 0, 128), 60, True)       # down into the collar / open front

# ---------- export (the fight body's settings) ----------
bpy.data.objects.remove(out)
if bpy.data.objects.get("FaceCam"):
    bpy.data.objects.remove(bpy.data.objects["FaceCam"])
bpy.data.objects.remove(cam)
os.makedirs(os.path.dirname(os.path.abspath(FBX)), exist_ok=True)
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_render = False
        o.select_set(True)
bpy.ops.export_scene.fbx(filepath=FBX, use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False,
                         primary_bone_axis="Y", secondary_bone_axis="X", bake_anim=False, mesh_smooth_type="FACE",
                         use_armature_deform_only=False, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                         axis_forward="-Z", axis_up="Y", use_tspace=True, use_mesh_modifiers=False)
rep["fbx"] = FBX
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, f"{NAME}_Body.blend"))
json.dump(rep, open(os.path.join(WORK, f"{NAME}_Body.json"), "w"), indent=1)
print("[XOX] body variant:", json.dumps(rep))
