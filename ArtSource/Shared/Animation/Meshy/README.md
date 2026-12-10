# Meshy text-to-motion clips (clinch)

| Clip | Meshy task | Prompt (summary) | Cost |
|---|---|---|---|
| `A_Fighter_ClinchAttack.fbx` | `01a26251-c411-7449-b2a5-34908c2d4a3c` | orthodox guard → step in → collar tie, pull head down | 10 credits |
| `A_Fighter_ClinchDefend.fbx` | `01a26251-cd60-7229-96cf-2b451e3999da` | caught in a collar tie: posture breaks, hands to biceps | 10 credits |

**Pipeline:**
1. Meshy prime returns an FBX on a 52-bone SMPL-style skeleton (`Pelvis`, `L_Hip`, `Spine1`–`3`, …). The raw files are in `work/` (git-ignored).
2. UE's IK auto-characterisation doesn't know this naming, and its direct import mis-reads Meshy's armature transform, so retargeting happens in Blender: `Tools/blender/retarget_world.py <raw.fbx> FighterSkeleton_Ref.blend meshy <out.fbx>`.
3. That retarget does world-space rotation transfer with rest-pose offsets, scales pelvis travel by the height ratio, moves horizontal travel onto the root as root motion, and plants the lower foot every frame.
4. The output is imported onto `SKEL_Fighter` with `Tools/ue/import_animation.py` → `/Game/Characters/_Shared/Anims/Mocap/A_Mocap_Clinch{Attack,Defend}`.

**Notes:**
- The attacker ducks into the clinch; its hands end about 25 cm below the opponent's neck height. The grapple station's hand IK closes that gap.
- The defender's clip shuffles about 1 m sideways; the station ignores that travel.
