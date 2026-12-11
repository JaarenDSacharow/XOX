"""Mixamo clips -> Fighter Skeleton (task 5.2).

Imports ArtSource/Mixamo/SK_MixamoSource.fbx (built by Tools/blender/make_mixamo_source.py) and every other
*.fbx there as animations on its skeleton, builds IK_Mixamo + RTG_Mixamo_To_Fighter, batch-retargets to
/Game/Characters/_Shared/Anims/Mocap and checks each result by scanning its frames.
Report: Tools/ue/out/mixamo_report.json
"""
import glob
import json
import os
import re
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
# generic motion source (defaults = Mixamo): env XOX_MOTION_DIR, XOX_MOTION_KEY (asset suffix, e.g. Meshy)
KEY = os.environ.get("XOX_MOTION_KEY", "Mixamo")
SRC_DIR = os.environ.get("XOX_MOTION_DIR", os.path.join(ROOT, "ArtSource", "Mixamo"))
MX = f"/Game/Characters/_Shared/{KEY}"
RIGS = "/Game/Characters/_Shared/Rigs"
OUT_ANIMS = "/Game/Characters/_Shared/Anims/Mocap"
TGT_MESH = "/Game/Characters/_Shared/SK_FighterRef_F"
eal = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
rep = {"clips": {}}


def fbx_import(fbx, dest, name, skeleton=None, anim_only=False):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = fbx, dest, name
    t.automated = t.replace_existing = t.save = True
    o = unreal.FbxImportUI()
    o.import_materials = o.import_textures = o.create_physics_asset = False
    if anim_only:
        o.import_mesh = False
        o.import_animations = True
        o.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
        o.anim_sequence_import_data.set_editor_property("import_bone_tracks", True)
    else:
        o.import_mesh = o.import_as_skeletal = True
        o.import_animations = False
        o.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    if skeleton:
        o.skeleton = skeleton
    t.options = o
    tools.import_asset_tasks([t])
    return [str(p) for p in t.imported_object_paths]


# 1. source skeleton
src_mesh_path = f"{MX}/SK_{KEY}Source"
if not eal.does_asset_exist(src_mesh_path):
    fbx_import(os.path.join(SRC_DIR, f"SK_{KEY}Source.fbx"), MX, f"SK_{KEY}Source")
src_mesh = eal.load_asset(src_mesh_path)
src_skel = src_mesh.skeleton
rep["source_skeleton"] = src_skel.get_path_name()

# 2. clips
clips = {}
for f in sorted(glob.glob(os.path.join(SRC_DIR, "*.fbx"))):
    base = os.path.splitext(os.path.basename(f))[0]
    if base == f"SK_{KEY}Source":
        continue
    clean = re.sub(r"[^A-Za-z0-9]", "", base.replace(f"A_{KEY}_", "").title().replace("(1)", "B"))
    name = f"A_{KEY}_{clean}"
    paths = fbx_import(f, MX, name, skeleton=src_skel, anim_only=True)
    anim = next((eal.load_asset(p.split(".")[0]) for p in paths if isinstance(eal.load_asset(p.split(".")[0]), unreal.AnimSequence)), None)
    clips[name] = anim
    rep["clips"][name] = {"source_file": os.path.basename(f), "imported": anim is not None}

# 3. IK rig for the Mixamo source (Fighter IK rig already exists)
# Explicit retarget chains for skeletons UE's auto-characterisation doesn't know (same chain names as IK_Fighter,
# so EXACT mapping works). chain: (start, end, goal_or_None)
MANUAL_CHAINS = {
    "Meshy": {  # Meshy text-to-motion (SMPL-style names)
        "Spine": ("Spine1", "Spine3", None), "Neck": ("Neck", "Neck", None), "Head": ("Head", "Head", None),
        "LeftClavicle": ("L_Collar", "L_Collar", None), "RightClavicle": ("R_Collar", "R_Collar", None),
        "LeftArm": ("L_Shoulder", "L_Wrist", "LeftHandGoal"), "RightArm": ("R_Shoulder", "R_Wrist", "RightHandGoal"),
        "LeftLeg": ("L_Hip", "L_Ankle", "LeftFootGoal"), "RightLeg": ("R_Hip", "R_Ankle", "RightFootGoal"),
        "LeftFoot": ("L_Foot", "L_Foot", None), "RightFoot": ("R_Foot", "R_Foot", None),
        **{f"{s}{f}": (f"{p}_{f}1", f"{p}_{f}3", None) for s, p in (("Left", "L"), ("Right", "R"))
           for f in ("Thumb", "Index", "Middle", "Ring", "Pinky")},
    },
}


def ik_rig(path, mesh, root):
    if eal.does_asset_exist(path):
        rig = eal.load_asset(path)
    else:
        rig = tools.create_asset(path.rsplit("/", 1)[1], path.rsplit("/", 1)[0], unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    c = unreal.IKRigController.get_controller(rig)
    if not c.get_retarget_chains():
        c.set_skeletal_mesh(mesh)
        if KEY in MANUAL_CHAINS and mesh != eal.load_asset(TGT_MESH):
            for chain, (a, b, goal) in MANUAL_CHAINS[KEY].items():
                g = c.add_new_goal(goal, b) if goal else ""
                c.add_retarget_chain(chain, a, b, g if goal else "")
        else:
            c.apply_auto_generated_retarget_definition()
            c.apply_auto_fbik()
        c.set_retarget_root(root)
    eal.save_asset(path, only_if_is_dirty=False)
    return rig, [str(ch.chain_name) for ch in c.get_retarget_chains()]


_ref = unreal.AnimPoseExtensions.get_reference_pose(src_skel)
_names = [str(b) for b in unreal.AnimPoseExtensions.get_bone_names(_ref)]
hips = next((b for b in _names if b.split(":")[-1] in ("Hips", "Pelvis", "pelvis")), _names[0])  # UE strips namespaces
rep["source_bones_sample"] = _names[:6]
src_rig, src_chains = ik_rig(f"{RIGS}/IK_{KEY}", src_mesh, hips)
tgt_rig = eal.load_asset(f"{RIGS}/IK_Fighter")
rep["mixamo_chains"] = src_chains

# 4. retargeter
rtg_path = f"{RIGS}/RTG_{KEY}_To_Fighter"
if eal.does_asset_exist(rtg_path):
    rtg = eal.load_asset(rtg_path)
else:
    rtg = tools.create_asset(f"RTG_{KEY}_To_Fighter", RIGS, unreal.IKRetargeter, unreal.IKRetargetFactory())
rc = unreal.IKRetargeterController.get_controller(rtg)
S, T = unreal.RetargetSourceOrTarget.SOURCE, unreal.RetargetSourceOrTarget.TARGET
if rc.get_num_retarget_ops() == 0:
    rc.set_ik_rig(S, src_rig)
    rc.set_ik_rig(T, tgt_rig)
    rc.set_preview_mesh(S, src_mesh)
    rc.set_preview_mesh(T, eal.load_asset(TGT_MESH))
    rc.add_default_ops()
    rc.assign_ik_rig_to_all_ops(S, src_rig)
    rc.assign_ik_rig_to_all_ops(T, tgt_rig)
    rc.auto_map_chains(unreal.AutoMapChainType.EXACT if KEY in MANUAL_CHAINS else unreal.AutoMapChainType.FUZZY, True)
    # Mixamo T-pose vs Fighter A-pose: align target chains to the source's retarget pose
    try:
        rc.auto_align_all_bones(T)
    except Exception as e:
        rep["auto_align"] = f"failed: {e}"
    rc.add_retarget_op("/Script/IKRig.IKRetargetBlendToSourceOp")
# The Fighter has metacarpal chains the source lacks; EXACT/FUZZY mapping drives them from the source *finger*
# chains, applying every finger curl/spread twice (wrists fold back, fingers splay). Leave them on the ref pose.
unmapped = []
for tgt_chain, src_chain in rc.get_chain_map().items():
    if "Metacarpal" in str(tgt_chain) and str(src_chain) not in ("None", ""):
        try:
            rc.set_source_chain("None", tgt_chain)
        except TypeError:
            rc.set_source_chain("None", tgt_chain, "")
        unmapped.append(str(tgt_chain))
rep["unmapped_metacarpals"] = unmapped
bi = rc.get_index_of_op_by_name("Blend to Source")
boc = rc.get_op_controller(bi)
bs = boc.get_settings()
ch = list(bs.chains)
for c in ch:
    c.blend_to_source = 1.0 if str(c.target_chain_name) in ("LeftLeg", "RightLeg") else 0.0
bs.chains = ch
boc.set_settings(bs)
# root motion: Mixamo has no root bone -> generate root motion from the pelvis
ri = rc.get_index_of_op_by_name("Root Motion")
roc = rc.get_op_controller(ri)
rs = roc.get_settings()
gen = [m for m in dir(unreal.RootMotionSource) if m.isupper() and "PELVIS" in m]
if gen:
    rs.root_motion_source = getattr(unreal.RootMotionSource, gen[0])
rs.root_height_source = getattr(unreal.RootMotionHeightSource, [m for m in dir(unreal.RootMotionHeightSource) if m.isupper() and "SNAP" in m][0]) if any("SNAP" in m for m in dir(unreal.RootMotionHeightSource)) else rs.root_height_source
roc.set_settings(rs)
rep["root_motion"] = str(roc.get_settings().root_motion_source)
eal.save_asset(rtg_path, only_if_is_dirty=False)
rep["ops"] = [str(rc.get_op_name(i)) for i in range(rc.get_num_retarget_ops())]
rep["chain_map"] = {str(k): str(v) for k, v in rc.get_chain_map().items()}
rep["validation"] = str(rc.validate_retargeter())

# 5. batch retarget
if not eal.does_directory_exist(OUT_ANIMS):
    eal.make_directory(OUT_ANIMS)
assets = [unreal.EditorAssetLibrary.find_asset_data(a.get_path_name()) for a in clips.values() if a]
res = unreal.IKRetargetBatchOperation.duplicate_and_retarget(assets, src_mesh, eal.load_asset(TGT_MESH), rtg,
                                                              f"A_{KEY}_", "A_Mocap_", "", "", OUT_ANIMS, False, False, True)
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
out_paths = {str(a.asset_name): str(a.package_name) for a in res}
rep["retargeted"] = out_paths

# 6. checks: scan frames (skip the exact end time, which evaluates empty)
opts = unreal.AnimPoseEvaluationOptions()
opts.should_retarget = False
opts.optional_skeletal_mesh = eal.load_asset(TGT_MESH)


def track(anim, bones):
    L = unreal.AnimationLibrary.get_sequence_length(anim)
    n = unreal.AnimationLibrary.get_num_frames(anim)
    out = []
    for i in range(n):
        t = L * i / n
        p = unreal.AnimPoseExtensions.get_anim_pose_at_time(anim, t, opts)
        out.append({b: unreal.AnimPoseExtensions.get_bone_pose(p, b, unreal.AnimPoseSpaces.WORLD).translation for b in bones})
    return out


B = ["root", "pelvis", "head", "neck_01", "hand_l", "hand_r", "upperarm_l", "upperarm_r", "ball_l", "ball_r", "foot_l", "foot_r"]
for name, path in out_paths.items():
    a = eal.load_asset(path)
    tr = track(a, B)
    m = {
        "facing_plus_y": sum(f["ball_l"].y > f["foot_l"].y for f in tr) > len(tr) / 2,
        "max_lead_reach_cm": round(max(f["hand_l"].y - f["upperarm_l"].y for f in tr), 1),
        "max_rear_reach_cm": round(max(f["hand_r"].y - f["upperarm_r"].y for f in tr), 1),
        "max_foot_height_cm": round(max(max(f["ball_l"].z, f["ball_r"].z) for f in tr), 1),
        "root_dx_cm": round(tr[-1]["root"].x - tr[0]["root"].x, 1),
        "pelvis_dx_cm": round(tr[-1]["pelvis"].x - tr[0]["pelvis"].x, 1),
        "min_hand_z_minus_neck": round(min(min(f["hand_l"].z, f["hand_r"].z) - f["neck_01"].z for f in tr), 1),
        "pelvis_z_range": [round(min(f["pelvis"].z for f in tr), 1), round(max(f["pelvis"].z for f in tr), 1)],
        "frames": len(tr),
    }
    rep["clips"].setdefault(name.replace("A_Mocap_", f"A_{KEY}_"), {})["result"] = m

json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", f"{KEY.lower()}_report.json"), "w"), indent=1, default=str)
unreal.log("[XOX] mixamo done")
