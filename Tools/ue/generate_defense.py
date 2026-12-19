"""Generate both fighters' defensive events through generate_strikes.py."""


def defense(paired):
    paired('cover',"""
(event `@SetCover`
 (params (Level :type Integer))
 (if (!= Level $@Cover)
   (set !@Cover Level)
   (set !@CoverAge 0)
   (if (and (`KismetSystemLibrary.IsValid` $@Fighter) (`KismetSystemLibrary.IsValid` $CoverAtlas))
     (bind mesh (`Character.Mesh` :`self` $@Fighter))
     (if (> Level 0)
       (`SkeletalMeshComponent.PlayAnimation` :`self` mesh :`NewAnimToPlay` $CoverAtlas :`bLooping` false)
       (`SkeletalMeshComponent.Stop` :`self` mesh)
       (`SkeletalMeshComponent.SetPosition` :`self` mesh :`InPos` (select bool (== Level 2) :true 0.1 :false 0.0) :`bFireNotifies` false)
       (else
         (`SkeletalMeshComponent.PlayAnimation` :`self` mesh :`NewAnimToPlay` $GuardLoop :`bLooping` true))))))
(event `@Lean`
 (params (Angle :type "Float (double-precision)"))
 (if (`KismetSystemLibrary.IsValid` $@Fighter)
   (`SceneComponent.K2_SetRelativeRotation` :`self` (`Character.Mesh` :`self` $@Fighter) :`NewRotation` (`KismetMathLibrary.MakeRotator` 0.0 Angle -90.0) :`bSweep` false :`bTeleport` true)))
(event `@ClearDefense`
 (!@SetCover 0)
 (if (!= $@SlipDir 0) (!@Lean 0.0))
 (set !@SlipDir 0)
 (set !@SlipAge 0)
 (set !@SlipRequest 0)
 (set !@DefenseBusy false))
(event `@Defend`
 (params (Level :type Integer) (Dodge :type Integer))
 (if (and (not $Suspended) (and (== $Outcome 0) (or (== $MatchPhase 0) (== $MatchPhase 2))))
 (set !@GuardIntent Level)
 (if (!= Dodge 0) (set !@SlipRequest Dodge))))
""")

    paired('defense',"""
(event `@DefenseTick`
 (bind forced (or (> $@Lag 0) (or $@Stunned $@Paired)))
 (if (or forced (> $@Move 0))
   (!@ClearDefense)
   (set !@DefenseBusy forced)
   (else
     (if (and (== $@SlipDir 0) (and (!= $@SlipRequest 0) (>= $@Stamina 6.0)))
       (set !@SlipDir $@SlipRequest)
       (set !@SlipAge 0)
       (set !@Stamina (- $@Stamina 6.0)))
     (set !@SlipRequest 0)
     (if (!= $@SlipDir 0)
       (!@SetCover 0)
       (set !@SlipAge (+ $@SlipAge 1))
       (bind tick (`KismetMathLibrary.Conv_IntToDouble` $@SlipAge))
       (bind scale (`KismetMathLibrary.FClamp` (`KismetMathLibrary.FMin` (/ tick 5.0) (/ (- 19.0 tick) 7.0)) 0.0 1.0))
       (!@Lean (* (* scale 13.0) (`KismetMathLibrary.Conv_IntToDouble` $@SlipDir)))
       (else
         (bind available (and (>= $FightTick $@BreakUntil) (> $@Stamina 0.0)))
         (!@SetCover (select bool available :true $@GuardIntent :false 0))
         (if (> $@Cover 0) (set !@CoverAge (`KismetMathLibrary.Min` 3 (+ $@CoverAge 1))))))
     (set !@DefenseBusy (or (> $@Cover 0) (!= $@SlipDir 0)))))
 (if $@DefenseBusy
   (set !@Pending 0)
   (set !@IdleTicks 0)))
(event `@Resolve`
 (if (> $@Contact 0)
   (bind level (select bool (== $@Contact 1) :true 1 :false 2))
   (set !@Blocked (and (>= $~CoverAge 3) (== $~Cover level)))
   (set !@Dealt (* (* $@Strength (`KismetMathLibrary.Conv_IntToDouble` $@Power)) (select bool $@Blocked :true 0.1 :false 1.0)))
   (bind recovery (and (> $~Move 0) (> $~Age (+ $~Windup $~Active))))
   (set !@Counter (and (not $@Blocked) (and recovery (not $~Scored))))
   (if $@Blocked
     (set !~Blocks (+ $~Blocks 1))
     (bind cost (`KismetMathLibrary.FCeil` (* 0.5 (`KismetMathLibrary.Conv_IntToDouble` $@Power))))
     (set !~Stamina (`KismetMathLibrary.FMax` 0.0 (- $~Stamina (`KismetMathLibrary.Conv_IntToDouble` cost))))
     (if (== $~Stamina 0.0)
       (!~SetCover 0)
       (set !~BreakUntil (+ $FightTick 31))
       (`KismetSystemLibrary.PrintString` :`InString` "~   /   GUARD BREAK" :`Duration` 0.9 :`Key` "~Break")))))
""")
