# Role Brief: Technical Artist / Character Rigger

**Priority:** critical first hire. **Load:** full-time.
**Project:** XOX, a 3D MMA-style fighter (sidestep, strike, clinch, grapple in a small arena) combined with a visual novel. Unreal Engine 5, targeting PS4-generation hardware (GTX 1050 Ti / 2 GB VRAM minimum).

## What you own
You own the standards every character and every animation depends on.

| Spec | Your responsibility |
|---|---|
| `character-pipeline/fighter-skeleton` | The shared Mannequin-compatible Fighter Skeleton, twist and IK bones, combat sockets (`hit_*`, `grab_*`), skinning quality bar, ROM test |
| `character-pipeline/facial-rig` | ARKit-52 blendshape standard, VN expression presets, viseme mapping for auto lip-sync, eye and jaw bones |
| `character-pipeline/engine-integration` | Import profile, Physics Assets, hit/hurt volumes, IK Rig and Retargeter, RigGym level, the Python validator, perf and memory budgets |

## First 90 days
1. Build the Fighter Skeleton and the Mannequin retargeter (tasks 3.1–3.5).
2. Write the UE Python validator and import preset (tasks 4.1–4.4).
3. Build the RigGym level, including the two-fighter grapple station (tasks 5.1–5.4).
4. Rig and integrate the pilot character, **C001 Rin Kawamura** (tasks 7.x, 8.x).

## Must-have
- Shipped or portfolio-proven UE5 character setup: Skeleton/Skeletal Mesh, Control Rig, IK Rig/Retargeter, Physics Asset.
- Production skinning for extreme deformation (shoulders and hips in kicks and grappling).
- Blendshape/morph-target facial rigs, including the ARKit naming standard.
- Python, in UE editor scripting and in Blender or Maya.
- Performance-minded: budgets, LODs, profiling on low-end GPUs.

## Nice-to-have
- Fighting, sports or action games with paired or synced animations (Motion Warping, FBIK).
- Stylized/anime character rigging.
- Physical animation and hit-reaction setups.

## Portfolio ask
A rig demo reel showing a ROM pass, one paired interaction (any grab or throw), and a facial rig driving expressions.
