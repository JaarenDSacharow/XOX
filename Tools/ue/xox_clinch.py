"""Shared clinch helpers: body facing of a clip at a time, and facing-aligned two-fighter placement.

Body facing = perpendicular to the hip line (thigh_r -> thigh_l) in the clip's component space. The Fighter mesh faces
+Y, so a facing of 90 deg means "unrotated". Clips that pivot during the move (Meshy's clinch entry turns ~50 deg) need
the actor yawed so the *body* - not the actor - faces the opponent at the moment the fighters meet (the orientation
half of motion warping).
"""
import math

import unreal


def _opts(mesh):
    o = unreal.AnimPoseEvaluationOptions()
    o.should_retarget = False
    o.optional_skeletal_mesh = mesh
    return o


def bone_cs(anim, t, mesh, bone):
    p = unreal.AnimPoseExtensions.get_anim_pose_at_time(anim, t, _opts(mesh))
    return unreal.AnimPoseExtensions.get_bone_pose(p, bone, unreal.AnimPoseSpaces.WORLD).translation


def body_facing_deg(anim, t, mesh):
    """Horizontal angle (deg, atan2 in XY) the body faces at time t, in component space."""
    hx = bone_cs(anim, t, mesh, "thigh_l") - bone_cs(anim, t, mesh, "thigh_r")
    return math.degrees(math.atan2(hx.y, hx.x)) + 90.0


def rot_xy(v, yaw_deg):
    c, s = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    return unreal.Vector(v.x * c - v.y * s, v.x * s + v.y * c, v.z)


def pair_placement(att, t_att, dfd, t_dfd, mesh, base, gap_cm, att_scale=1.0, dfd_scale=1.0):
    """Actor (location, yaw) for attacker and defender so that at t_att / t_dfd their bodies face each other along +Y
    with pelvises gap_cm apart horizontally. Returns ((att_loc, att_yaw), (dfd_loc, dfd_yaw))."""
    a_yaw = 90.0 - body_facing_deg(att, t_att, mesh)
    d_yaw = -90.0 - body_facing_deg(dfd, t_dfd, mesh)
    pa = rot_xy(bone_cs(att, t_att, mesh, "pelvis") * att_scale, a_yaw)
    pd = rot_xy(bone_cs(dfd, t_dfd, mesh, "pelvis") * dfd_scale, d_yaw)
    att_loc = unreal.Vector(base.x - pa.x, base.y - pa.y, base.z)            # attacker pelvis lands on `base`
    dfd_loc = unreal.Vector(base.x - pd.x, base.y + gap_cm - pd.y, base.z)   # defender pelvis gap_cm ahead (+Y)
    return (att_loc, a_yaw), (dfd_loc, d_yaw)
