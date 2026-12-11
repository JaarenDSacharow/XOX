# Meshy text-to-motion clips (clinch)

| Clip | Meshy task | Prompt (summary) | Cost |
|---|---|---|---|
| `A_Fighter_ClinchAttack.fbx` | `01a26503-e8f2-7526-9b0c-23b4ff43446c` (v2; v1 `01a26251-c411-…` put the hands over its own head) | orthodox guard → step in → both hands forward at shoulder height cupping the neck at arm's length, elbows tucked → pull down | 10 credits (+10 for v1) |
| `A_Fighter_ClinchDefend.fbx` | `01a26251-cd60-7229-96cf-2b451e3999da` | caught in a collar tie: posture breaks, hands to biceps | 10 credits |

**Pipeline:**
1. Meshy prime returns an FBX on a 52-bone SMPL-style skeleton (`Pelvis`, `L_Hip`, `Spine1`–`3`, …). The raw files are in `work/` (git-ignored).
2. UE's IK auto-characterisation doesn't know this naming, and its direct import mis-reads Meshy's armature transform, so retargeting happens in Blender: `Tools/blender/retarget_world.py <raw.fbx> FighterSkeleton_Ref.blend meshy <out.fbx>`.
3. That retarget first swings each Fighter bone onto its source bone's rest direction (Meshy rests in a T-pose, the Fighter in an A-pose with bent elbows; without this the arms cross through the body and twist behind the back), then does world-space rotation transfer, scales pelvis travel by the height ratio, moves horizontal travel onto the root as root motion, and plants the lower foot every frame.
4. The output is imported onto `SKEL_Fighter` with `Tools/ue/import_animation.py` → `/Game/Characters/_Shared/Anims/Mocap/A_Mocap_Clinch{Attack,Defend}`.

**Notes:**
- v2 reaches forward at head height through 1–2 s (hands ~50 cm in front of the head) and returns to guard by ~3 s. The grapple station samples the hold at 1.8 s; its hand IK puts the hands on the defender's neck (≤ 1.29 cm in all four test pairings).
- The defender's clip shuffles about 1 m sideways; the station ignores that travel.
