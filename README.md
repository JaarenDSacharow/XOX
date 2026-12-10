# XOX

A 3D MMA-style fighter combined with a visual novel. Each chapter ends in a bout between that chapter's protagonist and antagonist.

## Pinned versions

| Tool | Version | Notes |
|---|---|---|
| **Unreal Engine** | **5.9.0** (CL 61469031) | `Game/XOX.uproject`, `EngineAssociation: 5.9`. Upgrade only between milestones, after the RigGym re-validates (design D1 risks) |
| Blender | 5.3.1 | Baseline DCC. Portable install at `%LOCALAPPDATA%\Programs\blender-5.3.1-windows-x64` |
| Git + Git LFS | Git for Windows + LFS 3.x | Binary assets are LFS-tracked and lockable (`.gitattributes`) |

## Layout

```
ArtSource/            DCC sources (versioned with LFS)
  Characters/<C###_Name>/00_Reference … 06_Export
  Shared/FighterSkeleton/   Fighter Skeleton source (.blend) + reference FBX
Game/                 Unreal project (Content mounts as /Game)
  Content/Characters/_Shared/   SKEL_Fighter, SK_FighterRef_F, Rigs/ (IK rigs, retargeter), Anims/Test
  Content/Characters/Mannequins/ Epic template mannequins (reference + animation source)
  Content/Maps/Dev/RigGym
Tools/ue/             Headless UE Python scripts (setup, skeleton import, retargeter, import profile)
Tools/blender/        Headless Blender scripts (Fighter Skeleton build)
docs/pipeline/        Pipeline standards (intake, skeleton, toolchain, validation)
docs/hiring/          Role briefs
openspec/             Specs and change proposals
```

## Running pipeline scripts headless

```bash
UE="C:/Users/<you>/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
"$UE" "C:/DEV/XOX/Game/XOX.uproject" -run=pythonscript -script="C:/DEV/XOX/Tools/ue/<script>.py" -unattended -nosplash -nopause -stdout
```

Scripts write their reports to `Tools/ue/out/`. See `docs/pipeline/toolchain.md`.
