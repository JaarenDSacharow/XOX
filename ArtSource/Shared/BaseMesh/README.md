# Base topology: MakeHuman base mesh (CC0 1.0)

| | |
|---|---|
| File | `makehuman_base.obj` (unaltered copy of `makehuman/data/3dobjs/base.obj`) |
| Source | https://github.com/makehumancommunity/makehuman (master), fetched 2026-12-11 |
| License | **CC0 1.0 Universal.** From the file header: "This asset was explicitly released as CC0 in september 2020". `LICENSE-MakeHuman.md` section C lists "The base mesh and proxies" under CC0. No attribution is required. |
| Content | `body` group: 13,380 vertices / 13,378 faces (26,756 triangles), head with eye, mouth and eyelid loops, UVs. Helpers: eyes, teeth, tongue, lashes. Joint markers (`joint-*` groups) used to rig it for posing. Units are decimetres, Z up, facing −Y, arms in an A-pose. |

**Use:** the starting topology for game meshes built from approved likeness models (design D3, pilot route). `Tools/blender/wrap_base.py` scales it, poses it to the likeness model, and wraps it onto that surface.
