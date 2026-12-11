# Meshy text-to-motion clips (clinch)

| Clip | Meshy task | Prompt (summary) | Cost |
|---|---|---|---|
| `A_Fighter_ClinchAttack.fbx` | `01a26251-c411-7449-b2a5-34908c2d4a3c` | orthodox guard → step in → collar tie, pull head down | 10 credits |
| `A_Fighter_ClinchDefend.fbx` | `01a26251-cd60-7229-96cf-2b451e3999da` | caught in a collar tie: posture breaks, hands to biceps | 10 credits |

**Pipeline:**
1. Meshy prime returns an FBX on a 52-bone SMPL-style skeleton (`Pelvis`, `L_Hip`, `Spine1`–`3`, …). The raw files are in `work/` (git-ignored).
2. UE's IK auto-characterisation doesn't know this naming, and its direct import mis-reads Meshy's armature transform, so retargeting happens in Blender: `Tools/blender/retarget_world.py <raw.fbx> FighterSkeleton_Ref.blend meshy <out.fbx>`.
3. That retarget first swings each Fighter bone onto its source bone's rest direction (Meshy rests in a T-pose, the Fighter in an A-pose with bent elbows; without this the arms cross through the body and twist behind the back), then does world-space rotation transfer, scales pelvis travel by the height ratio, moves horizontal travel onto the root as root motion, and plants the lower foot every frame.
4. The output is imported onto `SKEL_Fighter` with `Tools/ue/import_animation.py` → `/Game/Characters/_Shared/Anims/Mocap/A_Mocap_Clinch{Attack,Defend}`.

**Notes:**
- Before the grapple station's hand IK, the attacker's hands sit 12–51 cm from the opponent's neck grip; the IK closes that gap (≤ 0.81 cm in all four test pairings).
- The defender's clip shuffles about 1 m sideways; the station ignores that travel.
