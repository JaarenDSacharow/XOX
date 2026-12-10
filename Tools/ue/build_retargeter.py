"""Task 3.3: IK Rigs (Mannequin source, Fighter target) + IK Retargeter, then retarget test clips and
measure foot sliding (spec engine-integration: Retarget profile, <= 2 cm).

UnrealEditor-Cmd.exe Game/XOX.uproject -run=pythonscript -script="Tools/ue/build_retargeter.py" [-- <target_mesh_path>]
Report: Tools/ue/out/retarget_report.json
"""
import json
import os
import sys
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "Tools", "ue", "out")
SHARED = "/Game/Characters/_Shared"
RIGS = f"{SHARED}/Rigs"
eal = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()

SRC_MESH = "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"
TGT_MESH = os.environ.get("XOX_TARGET_MESH", f"{SHARED}/SK_FighterRef_F")
CLIPS = [
    "/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle",
    "/Game/Characters/Mannequins/Anims/Unarmed/Jog/MF_Unarmed_Jog_Fwd",
    "/Game/Characters/Mannequins/Anims/Unarmed/Walk/MF_Unarmed_Walk_Left",
    "/Game/Characters/Mannequins/Anims/Unarmed/Walk/MF_Unarmed_Walk_Right",
    "/Game/Characters/Mannequins/Anims/Unarmed/Attack/MM_Attack_01",
]
report = {"source_mesh": SRC_MESH, "target_mesh": TGT_MESH}
if not eal.does_directory_exist(RIGS):
    eal.make_directory(RIGS)


def get_or_create(path, cls, factory):
    if eal.does_asset_exist(path):
        return eal.load_asset(path), False
    pkg, name = path.rsplit("/", 1)
    return tools.create_asset(name, pkg, cls, factory), True


def build_ik_rig(path, mesh_path):
    rig, created = get_or_create(path, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    c = unreal.IKRigController.get_controller(rig)
    if created or not c.get_retarget_chains():
        c.set_skeletal_mesh(eal.load_asset(mesh_path))
        c.apply_auto_generated_retarget_definition()
        c.apply_auto_fbik()
        c.set_retarget_root("pelvis")
    eal.save_asset(path, only_if_is_dirty=False)
    chains = [str(ch.chain_name) for ch in c.get_retarget_chains()]
    return rig, chains


src_rig, src_chains = build_ik_rig(f"{RIGS}/IK_Mannequin", SRC_MESH)
tgt_rig, tgt_chains = build_ik_rig(f"{RIGS}/IK_Fighter", TGT_MESH)
report["source_chains"] = src_chains
report["target_chains"] = tgt_chains

rtg_path = f"{RIGS}/RTG_Mannequin_To_Fighter"
rtg, created = get_or_create(rtg_path, unreal.IKRetargeter, unreal.IKRetargetFactory())
rc = unreal.IKRetargeterController.get_controller(rtg)
S, T = unreal.RetargetSourceOrTarget.SOURCE, unreal.RetargetSourceOrTarget.TARGET
if created or rc.get_num_retarget_ops() == 0:
    rc.set_ik_rig(S, src_rig)
    rc.set_ik_rig(T, tgt_rig)
    rc.set_preview_mesh(S, eal.load_asset(SRC_MESH))
    rc.set_preview_mesh(T, eal.load_asset(TGT_MESH))
    rc.add_default_ops()
    rc.assign_ik_rig_to_all_ops(S, src_rig)
    rc.assign_ik_rig_to_all_ops(T, tgt_rig)
    rc.auto_map_chains(unreal.AutoMapChainType.FUZZY, True)

# Plant leg IK goals on the source feet (default stack leaves feet FK-only -> sliding).
# Legs only: arms stay FK so strikes keep the target's own reach (spec: reach differs by fighter).
if rc.get_index_of_op_by_name("Blend to Source") < 0:
    rc.add_retarget_op("/Script/IKRig.IKRetargetBlendToSourceOp")
bi = rc.get_index_of_op_by_name("Blend to Source")
boc = rc.get_op_controller(bi)
bs = boc.get_settings()
chains = list(bs.chains)
for ch in chains:
    is_leg = str(ch.target_chain_name) in ("LeftLeg", "RightLeg")
    ch.blend_to_source = 1.0 if is_leg else 0.0
bs.chains = chains
boc.set_settings(bs)
report["blend_to_source"] = {str(c.target_chain_name): c.blend_to_source for c in boc.get_settings().chains}
eal.save_asset(rtg_path, only_if_is_dirty=False)
report["ops"] = [str(rc.get_op_name(i)) for i in range(rc.get_num_retarget_ops())]
report["chain_map"] = {str(k): str(v) for k, v in rc.get_chain_map().items()}
try:
    vr = rc.validate_retargeter()
    report["validation"] = str(vr)
except Exception as e:
    report["validation"] = f"n/a: {e}"

# ---------- retarget test clips ----------
test_dir = f"{SHARED}/Anims/Test"
assets = [unreal.EditorAssetLibrary.find_asset_data(p) for p in CLIPS]
tag = TGT_MESH.rsplit("/", 1)[1]
results = unreal.IKRetargetBatchOperation.duplicate_and_retarget(
    assets, eal.load_asset(SRC_MESH), eal.load_asset(TGT_MESH), rtg,
    "", "", "", f"_{tag}", test_dir, False, False, True)
out_paths = [str(a.package_name) for a in results]
report["retargeted"] = out_paths
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)


# ---------- foot-slide measurement ----------
def foot_track(anim, bone):
    opts = unreal.AnimPoseEvaluationOptions()
    opts.should_retarget = False  # evaluate the clip's own data on its own skeleton
    n = anim.get_editor_property("number_of_sampled_frames") if False else None
    length = unreal.AnimationLibrary.get_sequence_length(anim)
    frames = unreal.AnimationLibrary.get_num_frames(anim)
    pts = []
    for i in range(frames + 1):
        t = min(length, length * i / max(frames, 1))
        pose = unreal.AnimPoseExtensions.get_anim_pose_at_time(anim, t, opts)
        w = unreal.AnimPoseExtensions.get_bone_pose(pose, bone, unreal.AnimPoseSpaces.WORLD)
        r = unreal.AnimPoseExtensions.get_bone_pose(pose, "root", unreal.AnimPoseSpaces.WORLD)
        pts.append((t, w.translation, r.translation))
    return pts


def slide_cm(src_pts, tgt_pts):
    """Max horizontal drift of the target foot, relative to the ground, during source contact phases."""
    def vel(pts, i):
        dt = pts[i + 1][0] - pts[i][0]
        if dt <= 0:
            return (0.0, 0.0)
        d = pts[i + 1][1] - pts[i][1]
        return (d.x / dt, d.y / dt)

    def median_v(pts, mask):
        vs = [vel(pts, i) for i in range(len(pts) - 1) if mask[i]]
        if not vs:
            return None
        return (sorted(v[0] for v in vs)[len(vs) // 2], sorted(v[1] for v in vs)[len(vs) // 2])

    # 1. Planted frames are defined on the SOURCE: ankle low AND moving with the ground (in-place clips move
    #    the ground under the feet at a constant velocity; root-motion clips have ~0).
    zmin = min(p[1].z for p in src_pts)
    low = [p[1].z < zmin + 3.0 for p in src_pts]
    gs = median_v(src_pts, low)
    if gs is None:
        return 0.0
    contact = [False] * len(src_pts)
    for i in range(len(src_pts) - 1):
        v = vel(src_pts, i)
        contact[i] = low[i] and ((v[0] - gs[0]) ** 2 + (v[1] - gs[1]) ** 2) ** 0.5 < 20.0
    # 2. Target ground velocity over the same frames; deviation from it while planted is sliding.
    g = median_v(tgt_pts, contact)
    if g is None:
        return 0.0
    gx, gy = g
    worst, seg_start = 0.0, None
    for i, c in enumerate(contact):
        if c and seg_start is None:
            seg_start = i
        if seg_start is not None:
            t0, p0 = tgt_pts[seg_start][0], tgt_pts[seg_start][1]
            t, p = tgt_pts[i][0], tgt_pts[i][1]
            ex, ey = p0.x + gx * (t - t0), p0.y + gy * (t - t0)
            worst = max(worst, ((p.x - ex) ** 2 + (p.y - ey) ** 2) ** 0.5)
        if not c:
            seg_start = None
    return worst


measure = {}
for src_path, tgt_path in zip(CLIPS, out_paths):
    src = eal.load_asset(src_path)
    tgt = eal.load_asset(tgt_path)
    m = {}
    for foot in ("foot_l", "foot_r"):
        try:
            s_pts = foot_track(src, foot)
            t_pts = foot_track(tgt, foot)
            m[foot] = {"target_slide_cm": round(slide_cm(s_pts, t_pts), 2),
                       "source_slide_cm": round(slide_cm(s_pts, s_pts), 2)}
        except Exception as e:
            m[foot] = f"error: {e}"
    measure[tgt_path] = m
report["foot_slide"] = measure

with open(os.path.join(OUT, f"retarget_report_{tag}.json"), "w") as f:
    json.dump(report, f, indent=1)
unreal.log("[XOX] retarget done")
