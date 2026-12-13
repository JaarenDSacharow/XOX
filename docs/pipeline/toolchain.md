# Toolchain & Export Profile

## Required tools

| Tool | Version | Get it | Used for |
|---|---|---|---|
| Unreal Engine | **5.9.0** | Epic Games Launcher | Engine, validation, retargeting |
| Blender | **5.3.1** | blender.org (or an official mirror; verify SHA-256 against `blender-5.3.1.sha256`) | Retopo, UVs, rigging, skinning, FBX export |
| Git + Git LFS | Git for Windows (LFS included) | git-scm.com | Version control. Run `git lfs install` once per machine |
| Sculpting | ZBrush or Blender | | High-poly sculpt |
| Texturing | Any painter (Substance 3D Painter optional) | | Cel texture set: BaseColor / ShadeColor / ILM (design D10) |
| Rhubarb Lip Sync | **1.14.0** (MIT) | github.com/DanielSWolf/rhubarb-lip-sync releases, Windows zip; unzip to `%LOCALAPPDATA%\Programs\Rhubarb-Lip-Sync-1.14.0-Windows` | Automatic lip-sync from voice WAVs, offline (English recognizer); output baked into clips by `Tools/ue/bake_lipsync.py` |
| ffmpeg | any recent | winget `Gyan.FFmpeg` | Preview MP4s (`Tools/encode_clips.py`, lip-sync renders with audio) |
| Meshy (optional) | meshy-cli 0.4.0 (`npm exec --package=meshy-cli@0.4.0 -- meshy`) | meshy.ai account | **Blockout only** (design D3). Output never ships |

## Blender scene setup (every character file)
- Scene → Units: Metric, **Unit Scale 0.01**, Length Centimetres. 1 BU = 1 cm.
- Character faces **−Y** in Blender (exports as +Y in UE), feet on Z = 0.
- All object scales = 1 (apply transforms before export).
- Armature object named **`root`**. Bones exactly as `docs/pipeline/skeleton.md`. Start from `ArtSource/Shared/FighterSkeleton/FighterSkeleton_Ref.blend`.

## FBX export profile (Blender → UE)

| Setting | Value |
|---|---|
| Selected objects | armature + meshes only |
| Object types | Armature, Mesh |
| Apply Unit Scale | **on** |
| Apply Scalings | **FBX Units Scale** (`FBX_SCALE_NONE`) |
| Forward / Up | −Z / Y (defaults) |
| Primary / Secondary bone axis | Y / X |
| Add Leaf Bones | **off** |
| Only Deform Bones | off (IK and utility bones must export) |
| Smoothing | Face |
| Bake Animation | off for meshes; on for animation clips |

Scripted equivalent: the `export_scene.fbx(...)` call in `Tools/blender/build_fighter_skeleton.py`.

## UE import profile
Always import characters with `Tools/ue/import_character.py` (shared `SKEL_Fighter`, morph targets on, normals and tangents imported, no materials, textures or physics asset, destination `/Game/Characters/<C###>/`). It reports whether any new Skeleton asset was created. It must create none.

## Smoke test for a new machine
1. Clone the repo and run `git lfs pull`.
2. Open `Game/XOX.uproject` in UE 5.9. It should open to `RigGym` with no errors in the Output Log.
3. In Blender (scene set up as above), add a cube scaled to 100 × 100 × 100 cm, export with the profile above, and import it into UE. Its bounds must read 100 cm.
4. Run `Tools/ue/import_character.py` on `ArtSource/Shared/FighterSkeleton/SK_FighterRef_F.fbx`. The report must say `"pass": true`.

## Known benign warnings
- Interchange: *"Imported skeleton has some invalid bind poses … rebind using the time zero pose"* on Blender FBX. The unweighted facial bones have no bind-pose entries. UE rebinds to the rest pose, which is identical, so the result is unaffected.
