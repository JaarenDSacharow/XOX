"""Mirror per-fighter physiology and reaction events for BP_Footwork."""


# Joint order for SetAngularLimits is swing 1, twist, swing 2.
# Preserve the C001 hinge centers. Leave slack for transient Chaos overshoot.
def joint_calls(restore):
    joints = {f'spine_0{i}':(12,8,12) for i in range(1,6)}
    joints.update(neck_01=(22,25,22),neck_02=(22,25,22),head=(25,30,25))
    for side in ('l','r'):
        for part,angles in dict(clavicle=(15,5,15), upperarm=(80,50,80),
                               lowerarm=(72.5,0,0), hand=(50,20,35),
                               thigh=(60,30,45), calf=(70,0,0), foot=(30,10,20)).items():
            joints[part+'_'+side] = angles
    lines = []
    for bone,(a,t,b) in joints.items():
        if not restore:
            if not b:
                a -= 10 if bone.startswith('calf') else 5
            elif bone.startswith('foot'):
                a,t,b = 18,3,11
            elif bone.startswith('clavicle'):
                a,t,b = 9,3,9
            elif bone.startswith('neck'):
                a,t,b = 15,18,15
            else:
                a,t,b = a*.82,t*.8,b*.82
        lines.append(f'   (`SkeletalMeshComponent.SetAngularLimits` :`self` mesh :`InBoneName` "{bone}" '
                     f':`Swing1LimitAngle` {a:.2f} :`TwistLimitAngle` {t:.2f} :`Swing2LimitAngle` {b:.2f})')
    return '\n'.join(lines)


def simulation(paired):
    paired('physics',"""
(event `@EndReaction`
 (if (and $@Stunned (`KismetSystemLibrary.IsValid` $@Fighter))
   (bind mesh (`Character.Mesh` :`self` $@Fighter))
   (`SkeletalMeshComponent.SetAllBodiesBelowPhysicsBlendWeight` :`self` mesh :`InBoneName` "neck_01" :`PhysicsBlendWeight` 0.0 :`bSkipCustomPhysicsType` false :`bIncludeSelf` true)
   (`SkeletalMeshComponent.SetAllBodiesBelowSimulatePhysics` :`self` mesh :`InBoneName` "neck_01" :`bNewSimulate` false :`bIncludeSelf` true)
   (`PrimitiveComponent.SetCollisionProfileName` :`self` mesh :`InCollisionProfileName` "NoCollision"))
 (set !@Stunned false)
 (set !@StunLeft 0))
(event `@React`
 (!@Guard)
 (set !@MajorCount (+ $@MajorCount 1))
 (set !@StunLeft 24)
 (set !@Stunned true)
 (bind mesh (`Character.Mesh` :`self` $@Fighter))
 (`PrimitiveComponent.SetCollisionProfileName` :`self` mesh :`InCollisionProfileName` "Ragdoll")
 (`SkeletalMeshComponent.SetAllBodiesBelowSimulatePhysics` :`self` mesh :`InBoneName` "neck_01" :`bNewSimulate` true :`bIncludeSelf` true)
 (`SkeletalMeshComponent.SetAllBodiesBelowPhysicsBlendWeight` :`self` mesh :`InBoneName` "neck_01" :`PhysicsBlendWeight` 0.6 :`bSkipCustomPhysicsType` false :`bIncludeSelf` true)
 (bind push (+ (* (`Actor.GetActorForwardVector` :`self` $@Fighter) -900.0) (0 0 150)))
 (`PrimitiveComponent.AddImpulse` :`self` mesh :`Impulse` push :`BoneName` "head" :`bVelChange` true))
(event `@Fall`
 (set !@Fallen true)
 (bind mesh (`Character.Mesh` :`self` $@Fighter))
 (`PrimitiveComponent.SetCollisionEnabled` :`self` (`Character.CapsuleComponent` :`self` $@Fighter) :`NewType` "NoCollision")
 (`PrimitiveComponent.SetCollisionProfileName` :`self` mesh :`InCollisionProfileName` "Ragdoll")
 (`SkeletalMeshComponent.SetAllBodiesSimulatePhysics` :`self` mesh :`bNewSimulate` true)
 (`PrimitiveComponent.SetSimulatePhysics` :`self` mesh :`bSimulate` true)
 (`PrimitiveComponent.WakeAllRigidBodies` :`self` mesh)
""" + joint_calls(False) + """
 (bind push (+ (* (`Actor.GetActorForwardVector` :`self` $@Fighter) -350.0) (0 0 60)))
 (`PrimitiveComponent.AddImpulse` :`self` mesh :`Impulse` push :`BoneName` "spine_04" :`bVelChange` true)
 (bind drift (+ (* (`Actor.GetActorForwardVector` :`self` $@Fighter) -135.0) (0 0 30)))
 (`PrimitiveComponent.SetAllPhysicsLinearVelocity` :`self` mesh :`NewVel` drift :`bAddToCurrent` true))
(event `@Rise`
 (if (and $@Fallen (`KismetSystemLibrary.IsValid` $@Fighter))
   (bind mesh (`Character.Mesh` :`self` $@Fighter))
   (bind capsule (`Character.CapsuleComponent` :`self` $@Fighter))
   (`PrimitiveComponent.SetSimulatePhysics` :`self` mesh :`bSimulate` false)
   (`SkeletalMeshComponent.SetAllBodiesSimulatePhysics` :`self` mesh :`bNewSimulate` false)
""" + joint_calls(True) + """
   (`PrimitiveComponent.SetCollisionProfileName` :`self` mesh :`InCollisionProfileName` "NoCollision")
   (`SceneComponent.K2_AttachToComponent` :`self` mesh :`Parent` capsule :`LocationRule` "SnapToTarget" :`RotationRule` "SnapToTarget" :`ScaleRule` "KeepRelative" :`bWeldSimulatedBodies` false)
   (`SceneComponent.K2_SetRelativeLocation` :`self` mesh :`NewLocation` (0 0 -82.5) :`bSweep` false :`bTeleport` true)
   (!@Lean 0.0)
   (`PrimitiveComponent.SetCollisionEnabled` :`self` capsule :`NewType` "QueryAndPhysics"))
 (set !@Fallen false))
""")

    paired('condition',"""
(event `@FaceDamage`
 (if (`KismetSystemLibrary.IsValid` $@Fighter)
   (bind mesh (`Character.Mesh` :`self` $@Fighter))
   (bind trauma (/ (- 100.0 $@HeadHP) 100.0))
   (`PrimitiveComponent.SetCustomPrimitiveDataFloat` :`self` mesh :`DataIndex` 0 :`Value` trauma)
   (`PrimitiveComponent.SetCustomPrimitiveDataFloat` :`self` mesh :`DataIndex` 1 :`Value` (* trauma trauma))
   (`PrimitiveComponent.SetCustomPrimitiveDataFloat` :`self` mesh :`DataIndex` 2 :`Value` (`KismetMathLibrary.FMin` 1.0 (* trauma 1.5)))))
(event `@Fresh`
 (!@EndReaction)
 (!@Rise)
 (set !@Major false)
 (set !@MajorCount 0)
 (set !@HeadHP 100.0)
 (set !@BodyHP 100.0)
 (set !@LeftHP 100.0)
 (set !@RightHP 100.0)
 (!@FaceDamage))
(event `@StunTick`
 (if $@Stunned
   (set !@StunLeft (- $@StunLeft 1))
   (if (<= $@StunLeft 0) (!@EndReaction))))
(event `@Trauma`
 (params (Zone :type Integer) (Amount :type "Float (double-precision)") (Clean :type Boolean))
 (set !@Major false)
 (if (and (== $Outcome 0) (> Amount 0.0))
   (if (== Zone 1)
     (set !@HeadHP (`KismetMathLibrary.FMax` 0.0 (- $@HeadHP Amount)))
     (set !@Major (and Clean (>= Amount 18.0)))
     (!@FaceDamage))
   (if (or (== Zone 2) (== Zone 3))
     (set !@BodyHP (`KismetMathLibrary.FMax` 0.0 (- $@BodyHP Amount)))
     (set !@Stamina (`KismetMathLibrary.FMax` 0.0 (- $@Stamina Amount)))
     (if (and (== $@Stamina 0.0) (> $@Cover 0))
       (!@SetCover 0)
       (set !@BreakUntil (+ $FightTick 31))))
   (if (or (== Zone 4) (== Zone 5))
     (set !@LeftHP (`KismetMathLibrary.FMax` 0.0 (- $@LeftHP Amount))))
   (if (or (== Zone 6) (== Zone 7))
     (set !@RightHP (`KismetMathLibrary.FMax` 0.0 (- $@RightHP Amount))))))
""")
