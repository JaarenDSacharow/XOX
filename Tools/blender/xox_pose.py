"""Shared posing helpers for keyframed test clips on the Fighter Skeleton (Blender).

All rotations are about WORLD axes derived from the rig (FWD / LEFT / UP), applied parent -> child, with
signs derived from the intended motion (sgn), so clips don't depend on UE bone-local axes.
"""
import math

import bpy
from mathutils import Matrix, Vector


class Rig:
    def __init__(self, arm):
        self.arm = arm
        B = arm.data.bones
        self.UP = Vector((0, 0, 1))
        left = B["upperarm_l"].head_local - B["upperarm_r"].head_local
        left.z = 0
        self.LEFT = left.normalized()
        self.FWD = Vector((0, 1 if (B["ball_l"].head_local - B["foot_l"].head_local).y > 0 else -1, 0))
        self.F = self.sgn(self.LEFT, -self.UP, self.FWD)      # limb down -> forward (flexion)
        self.LEAN = self.sgn(self.LEFT, self.UP, self.FWD)    # spine up -> lean forward
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
        self.root_offset = Vector((0, 0, 0))

    @staticmethod
    def sgn(axis, a, b):
        return 1 if axis.dot(a.cross(b)) > 0 else -1

    def SW(self, s):  # about UP: sideways arm of side s (+1 left / -1 right) -> forward
        return self.sgn(self.UP, self.LEFT * s, self.FWD)

    def YAW_TO(self, s):  # about UP: rotate torso so the side-s shoulder comes forward
        return self.sgn(self.UP, self.LEFT * s, self.FWD)

    # ---- pose ops ----
    def rest(self):
        for pb in self.arm.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
        self.root_offset = Vector((0, 0, 0))
        self.arm.location = (0, 0, 0)
        bpy.context.view_layer.update()

    def rot(self, bone, axis, deg):
        pb = self.arm.pose.bones[bone]
        h = pb.head.copy()
        R = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-h)
        pb.matrix = R @ pb.matrix
        bpy.context.view_layer.update()

    def move(self, bone, vec):
        pb = self.arm.pose.bones[bone]
        pb.matrix = Matrix.Translation(vec) @ pb.matrix
        bpy.context.view_layer.update()

    def root(self, vec):
        """Root motion: the armature OBJECT is the `root` bone in the FBX/UE skeleton."""
        self.root_offset = Vector(vec)
        self.arm.location = self.root_offset
        bpy.context.view_layer.update()

    # ---- queries (world space, cm) ----
    def p(self, b):
        return self.arm.matrix_world @ self.arm.pose.bones[b].head

    def tail(self, b):
        return self.arm.matrix_world @ self.arm.pose.bones[b].tail

    # ---- building blocks ----
    def side(self, s):
        return "l" if s > 0 else "r"

    def guard(self, crouch=5):
        """Orthodox guard: hands by the chin, elbows tucked, soft knees."""
        L, F, FWD = self.LEFT, self.F, self.FWD
        self.move("pelvis", Vector((0, 0, -crouch)))
        for s in (1, -1):
            t = self.side(s)
            self.rot(f"thigh_{t}", L, F * 15)
            self.rot(f"calf_{t}", L, -F * 30)
            self.rot(f"foot_{t}", L, F * 15)
            self.rot(f"upperarm_{t}", FWD, s * -35)
            self.rot(f"upperarm_{t}", L, F * 40)
            self.rot(f"lowerarm_{t}", L, F * 120)
        self.rot("spine_03", L, self.LEAN * 8)

    def punch(self, s, amount=1.0):
        """Straight punch with the side-s arm from guard: shoulder flexes to horizontal, elbow extends,
        torso turns the punching shoulder forward."""
        t, L, F = self.side(s), self.LEFT, self.F
        for b in ("spine_01", "spine_02", "spine_03"):
            self.rot(b, self.UP, self.YAW_TO(s) * 12 * amount)
        self.rot(f"upperarm_{t}", L, F * 50 * amount)
        self.rot(f"lowerarm_{t}", L, -F * 110 * amount)

    # ---- keyframing ----
    def key(self, frame):
        for pb in self.arm.pose.bones:
            pb.keyframe_insert("rotation_quaternion", frame=frame)
            pb.keyframe_insert("location", frame=frame)
        self.arm.keyframe_insert("location", frame=frame)


def export_clip(arm, path):
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE"}, add_leaf_bones=False,
                             primary_bone_axis="Y", secondary_bone_axis="X", use_armature_deform_only=False,
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", axis_forward="-Z",
                             axis_up="Y", bake_anim=True, bake_anim_use_all_bones=True,
                             bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
                             bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0)
