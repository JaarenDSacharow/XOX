; ABP_C001_Outfit (task 6.6 S6): the street outfit's AnimBP, applied over MCP (AnimBlueprintDslToolset.Write), then
; compiled and saved. BP_C001_Fighter's Outfit component runs it (no leader pose): copy the parent Mesh's pose, then
; swing the hood with AnimDynamics.
; - Bones (Tools/blender/outfit_to_bind.py): hood_01..03 under spine_05, ONE orientation for the chain (AnimDynamics
;   takes a chained body's joint frame as identity to its parent: a bent rest chain is pulled straight). hood_01 (the
;   4 cm at the neck) is not simulated: it follows the spine (simulated, it stood up at the nape in the clinch).
; - Every body definition must name its BoundBone: unnamed ones are dropped and rebuilt with defaults at init.
; - Axes in UE: -Y along the bone (down), +Z out of the back, +X to her left. TwistAxis Y; X swing: negative = out of
;   the back (-35..2), Z sideways (+-8), Y twist (+-3).
; - Spring target: the first body's is its own bone frame (0,1,0); a chained body's is in SIM space (spine_05): the
;   hood's rest Y there (0.9968, 0.0794, -0.0003), read from the mesh's reference pose. Re-read it after a hood rebuild.
; - Simulated in spine_05's space (BoneRelative), SimSpaceAngularAlpha 0.6: her turns throw the hood, her hunch does
;   not fold it.
(animgraph `AnimGraph`
  (bind Copy (`CopyPoseFromMesh` :`bUseAttachedParent` true :`bCopyCurves` true))
  (bind ToCS (`LocalToComponentSpace` :`LocalPose` Copy))
  (bind Hood (`AnimDynamics` :`ComponentPose` ToCS :`bChain` true :`BoundBone` (struct :`BoneName` "hood_02") :`ChainEnd` (struct :`BoneName` "hood_03") :`SimulationSpace` BoneRelative :`RelativeSpaceBone` (struct :`BoneName` "spine_05") :`SimSpaceSettings` (struct :`SimSpaceAngularAlpha` 0.6 :`MaxAngularVelocity` 15.0 :`MaxAngularAcceleration` 300.0) :`GravityScale` 0.6 :`bAngularSpring` true :`AngularSpringConstant` 800.0 :`ComponentLinearAccScale` (struct :`X` 0.5 :`Y` 0.5 :`Z` 0.5) :`ComponentLinearVelScale` (struct :`X` 0.5 :`Y` 0.5 :`Z` 0.5) :`bOverrideAngularBias` true :`AngularBiasOverride` 0.6 :`NumSolverIterationsPreUpdate` 6 :`NumSolverIterationsPostUpdate` 2 :`bOverrideAngularDamping` true :`AngularDampingOverride` 0.85 :`PhysicsBodyDefinitions` [(struct :`BoundBone` (struct :`BoneName` "hood_02") :`BoxExtents` (struct :`X` 12.0 :`Y` 7.6 :`Z` 1.0) :`LocalJointOffset` (struct :`X` 0.0 :`Y` -3.8 :`Z` 0.0) :`ConstraintSetup` (struct :`AngularConstraintType` Angular :`TwistAxis` AxisY :`AngularLimitsMin` (struct :`X` -35.0 :`Y` -3.0 :`Z` -8.0) :`AngularLimitsMax` (struct :`X` 2.0 :`Y` 3.0 :`Z` 8.0) :`AngularTargetAxis` AxisY :`AngularTarget` (struct :`X` 0.0 :`Y` 1.0 :`Z` 0.0))) (struct :`BoundBone` (struct :`BoneName` "hood_03") :`BoxExtents` (struct :`X` 12.0 :`Y` 7.3 :`Z` 1.0) :`LocalJointOffset` (struct :`X` 0.0 :`Y` -3.65 :`Z` 0.0) :`ConstraintSetup` (struct :`AngularConstraintType` Angular :`TwistAxis` AxisY :`AngularLimitsMin` (struct :`X` -35.0 :`Y` -3.0 :`Z` -8.0) :`AngularLimitsMax` (struct :`X` 2.0 :`Y` 3.0 :`Z` 8.0) :`AngularTargetAxis` AxisY :`AngularTarget` (struct :`X` 0.9968 :`Y` 0.0794 :`Z` -0.0003)))]))
  (bind ToLS (`ComponentToLocalSpace` :`ComponentPose` Hood))
  (bind Root_0 (`Root` :`Result` ToLS)))
