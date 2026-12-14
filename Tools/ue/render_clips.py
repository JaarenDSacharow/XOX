"""Render animation preview videos from RigGym (frames -> Tools/ue/out/anim_previews/<clip>/NNNN.png).

Run in the full editor (needs rendering + ticking):
  UnrealEditor.exe Game/XOX.uproject -ExecCmds="py C:/DEV/XOX/Tools/ue/render_clips.py" -nosplash
  "-ini:EditorPerProjectUserSettings:[/Script/UnrealEd.EditorPerformanceSettings]:bThrottleCPUWhenNotForeground=False"
then: python Tools/encode_clips.py   (sRGB encode, label, ffmpeg -> Tools/ue/out/anim_previews/<clip>.mp4)
Optional XOX_CLIPS=name,name to render a subset. Each job: one or two fighters on the SK_FighterRef_F cel mesh,
a 3/4 camera framed on the motion's extent; other skeletal actors in the level are hidden from the capture.
"""
import json
import math
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xox_clinch import pair_placement  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "Tools", "ue", "out", "anim_previews")
FPS = 30
W, H = 1280, 720
HFOV = 40.0
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
MESH = eal.load_asset(os.environ.get("XOX_MESH", "/Game/Characters/_Shared/SK_FighterRef_F"))
PREFIX = os.environ.get("XOX_PREFIX", "")                  # e.g. "C001_" when rendering a character mesh
M = "/Game/Characters/_Shared/Anims/Mocap/"
T = "/Game/Characters/_Shared/Anims/Test/"
JOBS = [(n, [(M + "A_Mocap_" + n, 0, 0)]) for n in
        ("FightingIdle", "LeadJab", "CrossPunch", "RoundhouseKick", "RoundhouseKickB",
         "LongLeftSideStep", "LongRightSideStep", "ClinchAttack", "ClinchDefend")]
JOBS.append(("Fighter_ROM", [(T + "A_Fighter_ROM", 0, 0)]))
# both clinch clips together: defender placed opposite, facing the attacker (raw animation, no hand IK)
# both clinch clips together, bodies turned to face each other at the hold (1.8 s) and placed 50 cm apart (pelvis to
# pelvis) - the same facing alignment the grapple station applies; raw animation, no hand IK
JOBS.append(("ClinchPair", [(M + "A_Mocap_ClinchAttack", 0, 0), (M + "A_Mocap_ClinchDefend", 90, 180)],
             {"t_att": 1.8, "t_dfd": 1.8, "gap": 50}))
if os.environ.get("XOX_CLIPS"):
    keep = os.environ["XOX_CLIPS"].split(",")
    JOBS = [j for j in JOBS if j[0] in keep]

os.makedirs(OUT, exist_ok=True)
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Dev/RigGym")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
# hide the other fighters, labels and the (opaque dev) cage fence from the preview camera
# show only the octagon floor + the preview fighters (hide other fighters, likeness refs, labels, the opaque fence)
others = [a for a in eas.get_all_level_actors()
          if isinstance(a, (unreal.SkeletalMeshActor, unreal.TextRenderActor, unreal.StaticMeshActor))
          and a.get_actor_label() != "Octagon_Floor"]
opts = unreal.AnimPoseEvaluationOptions()
opts.should_retarget = False
opts.optional_skeletal_mesh = MESH
STAGE = unreal.Vector(0, 0, 0)
SEQ = "/Game/_Temp/LS_AnimPreview"            # transient; deleted when rendering ends


def extent(clip, xf, length):
    """World-space min/max of all bones over the clip (sampled at 10 Hz)."""
    lo = [1e9] * 3
    hi = [-1e9] * 3
    n = max(2, int(length * 10))
    for k in range(n + 1):
        p = unreal.AnimPoseExtensions.get_anim_pose_at_time(clip, length * k / n, opts)
        for b in unreal.AnimPoseExtensions.get_bone_names(p):
            v = (unreal.AnimPoseExtensions.get_bone_pose(p, b, unreal.AnimPoseSpaces.WORLD) * xf).translation
            for i, c in enumerate((v.x, v.y, v.z)):
                lo[i] = min(lo[i], c)
                hi[i] = max(hi[i], c)
    return lo, hi


state = {"job": -1, "frame": 0, "phase": 0, "actors": [], "cap": None, "rt": None, "n": 0, "wait": 600,
         "handle": None, "manifest": {}}


ACTOR_BP = None
if os.environ.get("XOX_ACTOR_BP"):                          # e.g. /Game/Characters/C001/BP_C001_Fighter
    ACTOR_BP = unreal.EditorAssetLibrary.load_blueprint_class(os.environ["XOX_ACTOR_BP"])
SHOW_VOLUMES = os.environ.get("XOX_SHOW_VOLUMES", "0") == "1"   # draw hurt / hit volumes (task 8.3 debug check)
STREET = os.environ.get("XOX_STREET", "0") == "1"          # fighter Blueprint wears the street outfit (task 6.6)


def show_volumes(actor):
    """Wireframe stand-in actors for the actor's hurt / hit shape components (captures don't draw collision),
    attached to them so they follow the animation. Returned so the job can destroy them."""
    wire = eal.load_asset("/Engine/EngineDebugMaterials/WireframeMaterial")
    made = []
    for s in [s for s in actor.get_components_by_class(unreal.ShapeComponent) if s.get_name().startswith(("Hurt_", "Hit_"))]:
        if isinstance(s, unreal.SphereComponent):
            mesh, k = "Sphere", s.get_unscaled_sphere_radius() / 50.0
            scale = unreal.Vector(k, k, k)
        elif isinstance(s, unreal.CapsuleComponent):
            r, hh = s.get_unscaled_capsule_radius(), s.get_unscaled_capsule_half_height()
            mesh, scale = "Cylinder", unreal.Vector(r / 50.0, r / 50.0, hh / 50.0)
        else:
            e = s.get_unscaled_box_extent()
            mesh, scale = "Cube", unreal.Vector(e.x / 50.0, e.y / 50.0, e.z / 50.0)
        p = eas.spawn_actor_from_class(unreal.StaticMeshActor, s.get_world_location(), s.get_world_rotation())
        sm = p.static_mesh_component
        sm.set_mobility(unreal.ComponentMobility.MOVABLE)
        sm.set_static_mesh(eal.load_asset(f"/Engine/BasicShapes/{mesh}"))
        sm.set_material(0, wire)
        sm.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        sm.set_cast_shadow(False)
        p.set_actor_scale3d(scale)
        p.attach_to_component(s, "", unreal.AttachmentRule.SNAP_TO_TARGET, unreal.AttachmentRule.SNAP_TO_TARGET,
                              unreal.AttachmentRule.KEEP_WORLD, False)
        made.append(p)
    return made


def start_job(i):
    name, fighters = JOBS[i][0], JOBS[i][1]
    align = JOBS[i][2] if len(JOBS[i]) > 2 else None
    if align:
        (al, ay), (dl, dy_) = pair_placement(eal.load_asset(fighters[0][0]), align["t_att"], eal.load_asset(fighters[1][0]),
                                             align["t_dfd"], MESH, STAGE, align["gap"])
        placed = [(al, ay), (dl, dy_)]
    acts, length = [], 0.0
    lo, hi = [1e9] * 3, [-1e9] * 3
    for fi, (path, dy, yaw) in enumerate(fighters):
        clip = eal.load_asset(path)
        loc, yw = placed[fi] if align else (STAGE + unreal.Vector(0, dy, 0), yaw)
        if ACTOR_BP:                                       # a fighter Blueprint (Character: capsule-centred, mesh yaw -90)
            a = eas.spawn_actor_from_class(ACTOR_BP, loc + unreal.Vector(0, 0, MESH.get_bounds().box_extent.z),
                                           unreal.Rotator(roll=0, pitch=0, yaw=yw + 90))
            if STREET:
                a.set_editor_property("StreetOutfit", True)
                a.call_method("ApplyOutfit")              # construction ran before the flag was set
                # the outfit runs its own AnimBP (copy pose + hood physics, 6.6 S6), which never evaluates under
                # Sequencer in the editor world (it would stay in the bind pose): follow the body by leader pose here,
                # hood at rest. Hood motion: Tools/ue/render_pie.py (Simulate).
                for oc in a.get_components_by_class(unreal.SkeletalMeshComponent):
                    if oc.get_name().startswith("Outfit"):
                        oc.set_leader_pose_component(a.get_editor_property("mesh"))
            c = a.get_editor_property("mesh")              # the body (the outfit is a second skeletal mesh component)
            if SHOW_VOLUMES:
                state.setdefault("extra", []).extend(show_volumes(a))
        else:
            a = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, loc, unreal.Rotator(roll=0, pitch=0, yaw=yw))
            c = a.skeletal_mesh_component
            c.set_skinned_asset_and_update(MESH)
        L = clip.get_play_length()
        length = max(length, L)
        l2, h2 = extent(clip, c.get_world_transform() if ACTOR_BP else a.get_actor_transform(), L)
        lo = [min(x, y) for x, y in zip(lo, l2)]
        hi = [max(x, y) for x, y in zip(hi, h2)]
        acts.append((a, c, L, clip))
    # Sequencer drives the pose (Python-driven anim instances don't evaluate on editor-world actors)
    if eal.does_asset_exist(SEQ):
        eal.delete_asset(SEQ)
    ls = unreal.AssetToolsHelpers.get_asset_tools().create_asset(SEQ.rsplit("/", 1)[1], SEQ.rsplit("/", 1)[0],
                                                                  unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    ls.set_display_rate(unreal.FrameRate(FPS, 1))
    ls.set_playback_start(0)
    ls.set_playback_end(int(round(length * FPS)) + 1)
    for a, c, L, clip in acts:
        # a fighter Blueprint: bind the body component only. An actor binding's animation track drives EVERY skeletal
        # mesh of the actor, which would take the street outfit off its own AnimBP (copy pose + hood physics).
        bnd = ls.add_possessable(c) if ACTOR_BP else ls.add_possessable(a)
        trk = bnd.add_track(unreal.MovieSceneSkeletalAnimationTrack)
        sec = trk.add_section()
        prm = sec.get_editor_property("params")
        prm.set_editor_property("animation", clip)
        sec.set_editor_property("params", prm)
        sec.set_range(0, int(round(L * FPS)) + 1)
    unreal.LevelSequenceEditorBlueprintLibrary.open_level_sequence(ls)
    centre = unreal.Vector((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2)
    size = max(hi[0] - lo[0], hi[1] - lo[1], 1.0)
    size = max(size, (hi[2] - lo[2]) * W / H)            # fit height in the 16:9 frame
    dist = 0.5 * size * 1.3 / math.tan(math.radians(HFOV / 2)) + 30
    cd = [float(x) for x in os.environ.get("XOX_CAM_DIR", "0.75,1.0,0.18").split(",")]   # e.g. front: 0,1,0.12
    d = unreal.Vector(cd[0], cd[1], cd[2])                # fighters face +Y: default camera front-right, slightly above
    d = d * (1.0 / d.length())
    cam_loc = centre + d * dist
    rot = unreal.MathLibrary.find_look_at_rotation(cam_loc, centre)
    rt = unreal.RenderingLibrary.create_render_target2d(world, W, H, unreal.TextureRenderTargetFormat.RTF_RGBA8)
    cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, cam_loc, rot)
    cc = cap.capture_component2d
    cc.set_editor_property("texture_target", rt)
    cc.set_editor_property("fov_angle", HFOV)
    cc.set_editor_property("capture_every_frame", False)
    cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    for o in others:
        cc.hide_actor_components(o, True)
    name = PREFIX + name
    os.makedirs(os.path.join(OUT, name), exist_ok=True)
    state.update(actors=acts, cap=cap, rt=rt, frame=0, n=int(round(length * FPS)) + 1, phase=0)
    state["manifest"][name] = {"frames": state["n"], "seconds": round(length, 2),
                               "clips": [p.rsplit("/", 1)[1] for p, _, _ in fighters]}
    unreal.log(f"[XOX] render {name}: {state['n']} frames, centre {centre}, dist {dist:.0f}, extent {lo} {hi}")


def end_job():
    unreal.LevelSequenceEditorBlueprintLibrary.close_level_sequence()
    for x in state.pop("extra", []):
        eas.destroy_actor(x)
    for a, _, _, _ in state["actors"]:
        eas.destroy_actor(a)
    eas.destroy_actor(state["cap"])


def tick(dt):
    try:
        _tick()
    except Exception as e:                                 # never leave a headless editor spinning on errors
        unreal.log_error(f"[XOX] render failed: {type(e).__name__}: {e}")
        unreal.unregister_slate_post_tick_callback(state["handle"])
        unreal.SystemLibrary.quit_editor()


def _tick():
    if state["wait"] > 0:                                  # shader / DDC warm-up
        state["wait"] -= 1
        return
    if state["job"] < 0 or state["frame"] >= state["n"]:
        if state["job"] >= 0:
            end_job()
        state["job"] += 1
        if state["job"] >= len(JOBS):
            json.dump(state["manifest"], open(os.path.join(OUT, "manifest.json"), "w"), indent=1)
            if eal.does_asset_exist(SEQ):
                eal.delete_asset(SEQ)
            if eal.does_directory_exist("/Game/_Temp"):
                eal.delete_directory("/Game/_Temp")
            unreal.unregister_slate_post_tick_callback(state["handle"])
            unreal.SystemLibrary.quit_editor()
            return
        start_job(state["job"])
        state["wait"] = 30                                 # let the new actors stream/compile
        return
    t = state["frame"] / FPS
    if state["phase"] == 0:                                # pose this tick, capture after the pose has evaluated
        lsl = unreal.LevelSequenceEditorBlueprintLibrary
        lsl.set_current_time(state["frame"])
        lsl.refresh_current_level_sequence()                # force evaluation even when the editor is throttled
        state["phase"] = 1
        return
    if state["phase"] in (1, 2):                           # two settle ticks
        state["phase"] += 1
        return
    if state["frame"] % 15 == 0:
        c0 = state["actors"][0][1]
        unreal.log(f"[XOX] f{state['frame']} hand_r {c0.get_socket_location('hand_r')}")
    state["cap"].capture_component2d.capture_scene()
    name = PREFIX + JOBS[state["job"]][0]
    unreal.RenderingLibrary.export_render_target(world, state["rt"], os.path.join(OUT, name), f"{state['frame']:04d}.png")
    state["frame"] += 1
    state["phase"] = 0


state["handle"] = unreal.register_slate_post_tick_callback(tick)
