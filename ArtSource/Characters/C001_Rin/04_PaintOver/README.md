# Fixing Rin's colours: how to paint over her

This folder is the only place you need. You don't need Blender, Unreal or any 3D knowledge.

Each file here is a Photoshop file (`.psd`) with a **flat-coloured picture of Rin** in it. You paint your fix on
top of that picture, the way you would correct a drawing, and save. A script then carries your paint onto the
3D model's textures. If the model is ever rebuilt, your paint is kept and put back on.

Any program that opens layered PSDs works: Photoshop, Krita, Clip Studio Paint, Affinity Photo, Photopea.

## The files

| File | What you see | Use it for |
|---|---|---|
| `C001_Fight_Face_front.psd` | Her face straight on, **without the hair**, big | lashes, brows, lips, nose, cheeks, skin under the bangs |
| `C001_Fight_Head_front.psd` | Head, hair, neck and choker from the front | hair strands, choker, front of the neck |
| `C001_Fight_Head_left.psd` | The same from her left side | ears, side of the neck, hair near the ear |
| `C001_Fight_Head_right.psd` | The same from her right side | ears, side of the neck, hair near the ear |
| `C001_Fight_Head_back.psd` | The same from behind | back of the hair, back of the neck |
| `C001_Fight_Body_front.psd` | Whole body from the front | collarbones, chest, arms, legs, gloves |
| `C001_Fight_Body_back.psd` | Whole body from behind | back, backs of the arms and legs |
| `C001_Fight_Body_left.psd` / `_right.psd` | Whole body from the side | sides of the body and legs |
| `C001_Fight_Body_UV.psd`, `C001_Fight_Face_UV.psd` | The texture itself, cut flat like a sewing pattern | rarely: only if Claude asks you to |

"Left" and "right" are always **Rin's** left and right. In the front views her left is on your right.

## Layers in every file

From top to bottom:

- **GUIDE - outlines**: thin dark lines around her shapes. They are only there to help you see. They are never painted onto her.
- **GUIDE - striped**: grey stripes on surfaces that turn away from you (the sides of the neck in a front view, for
  example). Paint on stripes barely reaches the model. Open the view that looks straight at that spot instead.
- **GUIDE - blue line** (face file only): where the hair hangs over the face in the game. Skin inside the blue line
  is hidden by the bangs, so you only need to fix it there if it shows through.
- **PAINT**: **paint here.** It starts empty.
- **GUIDE - picture of Rin**: how she looks now. It is locked. Don't unlock it or paint on it.

You may add as many layers as you like (for example "lash fix", "neck clean-up"). **Everything on a layer whose
name does not start with GUIDE counts as paint**: normal layers, layer masks, opacity and blend modes (Multiply,
Overlay and so on) all work. Hide a layer and it doesn't count.

## How to paint

1. Open the view that looks most **straight at** the problem.
2. On the PAINT layer, paint the colour it should be. Pick colours from the picture with the eyedropper so the skin matches.
3. Paint only where something is wrong. Empty (transparent) areas leave the model as it is.
4. **Opaque paint replaces the colour; half-transparent paint mixes with it.** To erase a mistake, erase your paint.
   Don't paint "skin colour" over a big area just to clean it.
5. Keep the canvas size. Don't crop, resize, flip or move the picture: your paint is matched to it pixel for pixel.
6. Save as `.psd` with the **same file name**, keeping the layers. Don't flatten the file.

### How fine you can go

The model's textures are coarser than these pictures, so very fine strokes come out as a row of dots. Here is how
many picture pixels one texture dot covers:

| File | One texture dot is about | Thinnest line that still looks smooth |
|---|---|---|
| Face_front: eyes, nose, mouth, cheeks | 5 px | 8–10 px (thinner still shows, but steps like pixel art) |
| Head files: face and neck | 2 px | 4 px |
| Head files: hair | 3–4 px | 6–8 px |
| Body files | 1 px | 2 px |
- Plain cel colours with clean edges work best. Soft airbrush shading fights the game's own light and shadow. Leave
  out highlights and shadows: the game adds them.

### Where two views overlap

The same spot may appear in two files (a cheek in the face file and in the head file). If you paint it in both,
the model takes more from the view that looks straighter at it. Fix each spot in **one** file.

## What's already on the list

From the first model review:

1. **Choker**: light streaks on the black band → `Head_front`, `Head_left`, `Head_right` (paint it solid black).
2. **Neck**: dark smudges on the sides of the neck, under the hair → `Head_left` and `Head_right` (paint skin colour).
3. **Hair near the ears**: a few strands came out skin-coloured → `Head_left`, `Head_right` (paint hair colour).
4. Anything else you see on the face → `Face_front`.

Not yours to fix (Claude handles these, they are not colour problems):

- the lash line smearing when she closes her eyes;
- lumpy shapes, such as the shoulders;
- bruises, blush and sweat, which are drawn by the game.

## When you're done

Give the saved `.psd` files back to the director, or save them into this folder if you work on the shared copy.
Claude puts the paint on the model and shows you before/after pictures of each view.
If a stroke ended up in the wrong place, you'll see it there.

You don't need to use git. If you do work in the repository, `git lfs lock` the file before you edit it.

Please don't edit, rename or delete:

- `paintover_kit.json` (a record of how the pictures were made);
- anything outside this folder (the textures elsewhere are rebuilt by scripts and your changes would be lost).

---
*For Claude / the pipeline:* `python Tools/paintover.py kit` builds or refreshes these files (after a re-bake or mesh
change; the paint is kept and the old file is backed up). `python Tools/paintover.py apply` writes
`02_GameMesh/work/textures_painted/`, and `Tools/ue/setup_c001.py` imports those in place of the raw bakes.
It refuses to import if a PSD or a bake changed since the last apply. The geometry data comes from
`Tools/blender/make_paintover_kit.py`.
