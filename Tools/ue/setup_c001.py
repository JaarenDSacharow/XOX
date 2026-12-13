"""M5b: C001 game mesh in UE: textures, cel material instances, outline, LODs (tasks 6.5, 6.7, 8.1).

Run after Tools/ue/import_character.py has imported SK_C001_Body_Fight:
  UnrealEditor-Cmd.exe Game/XOX.uproject -run=pythonscript -script=Tools/ue/setup_c001.py -AllowCommandletRendering
Env: XOX_TEX_DIR (default ArtSource/Characters/C001_Rin/02_GameMesh/work/textures)
* Paint-over: when 04_PaintOver has PSDs, a *_BC from work/textures_painted (Tools/paintover.py apply) replaces the
  raw bake; the import stops if a PSD or a bake changed since that apply.
* Textures -> /Game/Characters/C001/Textures: *_BC sRGB colour; *_ILM and *_Face_Shadow linear (sRGB off).
  Face + Eyes textures never stream (VN close-ups, design D10).
* MI_C001_Fight_<Slot> (parent M_XOX_Cel): BaseColor/ShadeColor = BC, ILM on, BaseTint white, the approved ShadeTint;
  Face: face shadow map (UV1) on + InkCrush + damage/emotion masks (*_Face_Damage, *_Face_FX: linear, BC7);
  Face + Body: sweat sheen; Hair: two-sided, the approved hair shade tint.
* Mesh: slots matched by name, outline overlay material, LOD0-3 generated (UE skeletal mesh reduction).
Report: Tools/ue/out/setup_c001.json
"""
import glob
import json
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TEX_DIR = os.environ.get("XOX_TEX_DIR", os.path.join(ROOT, "ArtSource", "Characters", "C001_Rin", "02_GameMesh", "work", "textures"))
MESH = "/Game/Characters/C001/SK_C001_Body_Fight"
TDEST = "/Game/Characters/C001/Textures"
MDEST = "/Game/Characters/C001/Materials"
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
sms = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()
rep = {"textures": {}, "materials": {}}

# ---------- textures ----------
# the artist's paint-over (ArtSource/Characters/C001_Rin/04_PaintOver, applied by Tools/paintover.py) replaces the raw
# BaseColor bakes; refuse to import when the bake or a PSD changed after the last 'paintover.py apply'
PO_DIR = os.path.join(ROOT, "ArtSource", "Characters", "C001_Rin", "04_PaintOver")
PAINTED = os.path.join(os.path.dirname(TEX_DIR), "textures_painted")
APPLIED = os.path.join(os.path.dirname(TEX_DIR), "paintover", "C001_Fight_applied.json")


def _sha1(path):
    import hashlib
    h = hashlib.sha1()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


psds = sorted(glob.glob(os.path.join(PO_DIR, "*.psd")))
rep["paintover"] = {"psds": len(psds), "painted": []}
if psds:
    if not os.path.exists(APPLIED):
        raise RuntimeError(f"paint-over PSDs exist but were never applied: run python Tools/paintover.py apply")
    ap = json.load(open(APPLIED))
    stale = [os.path.basename(p) for p in psds if ap["psd"].get(os.path.basename(p)) != _sha1(p)]
    stale += [n for n, h in ap["bake"].items() if not os.path.exists(os.path.join(TEX_DIR, n)) or
              _sha1(os.path.join(TEX_DIR, n)) != h]
    if stale:
        raise RuntimeError(f"paint-over is stale ({', '.join(stale)} changed): run python Tools/paintover.py apply")
tasks = []
for f in sorted(glob.glob(os.path.join(TEX_DIR, "T_C001_Fight_*.png"))):
    pf = os.path.join(PAINTED, os.path.basename(f))
    if psds and os.path.exists(pf):
        f = pf
        rep["paintover"]["painted"].append(os.path.basename(f))
    t = unreal.AssetImportTask()
    t.filename = f
    t.destination_path = TDEST
    t.automated = t.replace_existing = t.save = True
    tasks.append(t)
tools.import_asset_tasks(tasks)
TEX = {}
for t in tasks:
    name = os.path.splitext(os.path.basename(t.filename))[0]
    tex = eal.load_asset(f"{TDEST}/{name}")
    linear = name.endswith(("_ILM", "_Shadow", "_Damage", "_FX"))
    tex.set_editor_property("srgb", not linear)
    if name.endswith(("_Damage", "_FX")):
        # growth fields are thresholded in the material: BC7 keeps the gradients smooth (DXT1's 5-6 bit endpoints
        # make the shape edges wobble)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)
    elif linear:
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    if "_Face_" in name or "_Eyes_" in name:
        tex.set_editor_property("never_stream", True)
    eal.save_asset(tex.get_path_name())
    TEX[name] = tex
    rep["textures"][name] = {"srgb": not linear, "size": [tex.blueprint_get_size_x(), tex.blueprint_get_size_y()]}

# ---------- material instances ----------
cel = eal.load_asset("/Game/Characters/_Shared/Materials/M_XOX_Cel")
if not eal.does_directory_exist(MDEST):
    eal.make_directory(MDEST)
SHADE = {"Hair": (0.86, 0.80, 0.82)}
MIS = {}
for slot in ("Body", "Face", "Hair", "Gear", "Eyes"):
    path = f"{MDEST}/MI_C001_Fight_{slot}"
    mi = eal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(
        f"MI_C001_Fight_{slot}", MDEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, cel)
    bc = TEX.get(f"T_C001_Fight_{slot}_BC")
    ilm = TEX.get(f"T_C001_Fight_{slot}_ILM")
    if bc:
        mel.set_material_instance_texture_parameter_value(mi, "BaseColorTex", bc)
        mel.set_material_instance_texture_parameter_value(mi, "ShadeColorTex", bc)
    if ilm:
        mel.set_material_instance_texture_parameter_value(mi, "ILMTex", ilm)
        mel.set_material_instance_scalar_parameter_value(mi, "UseILMTex", 1.0)
    mel.set_material_instance_vector_parameter_value(mi, "BaseTint", unreal.LinearColor(1, 1, 1, 1))
    sh = SHADE.get(slot, (0.70, 0.58, 0.62))
    mel.set_material_instance_vector_parameter_value(mi, "ShadeTint", unreal.LinearColor(sh[0], sh[1], sh[2], 1))
    mel.set_material_instance_scalar_parameter_value(mi, "RimWidth", 0.12)
    if slot == "Face":
        mel.set_material_instance_texture_parameter_value(mi, "FaceShadowTex", TEX["T_C001_Fight_Face_Shadow"])
        mel.set_material_instance_scalar_parameter_value(mi, "UseFaceShadow", 1.0)
        mel.set_material_instance_scalar_parameter_value(mi, "InkCrush", 1.0)
        # fight damage + emotion masks (task 7.4; Tools/blender/make_damage_masks.py); amounts are Custom Primitive
        # Data on the mesh component: 0 bruise, 1 cut, 2 redness, 3 blush, 4 sweat
        for pname, tname in (("DamageMaskTex", "T_C001_Fight_Face_Damage"), ("FaceFXTex", "T_C001_Fight_Face_FX")):
            if tname in TEX:
                mel.set_material_instance_texture_parameter_value(mi, pname, TEX[tname])
        dj = os.path.join(os.path.dirname(TEX_DIR), "C001_Fight_damage.json")
        if os.path.exists(dj):
            sk = json.load(open(dj))["skin_ref_linear"]
            mel.set_material_instance_vector_parameter_value(mi, "SkinRef", unreal.LinearColor(sk[0], sk[1], sk[2], 1))
    if slot in ("Face", "Body"):
        mel.set_material_instance_scalar_parameter_value(mi, "SweatSheen", 1.0)
    if slot == "Hair":
        ov = mi.get_editor_property("base_property_overrides")
        ov.set_editor_property("override_two_sided", True)
        ov.set_editor_property("two_sided", True)
        mi.set_editor_property("base_property_overrides", ov)
        # warm highlight (the sheet's lighter-chestnut band); the master's neutral grey read as a grey patch on the
        # crown in the 1080p close-up (2026-12-13)
        mel.set_material_instance_vector_parameter_value(mi, "SpecColor", unreal.LinearColor(0.30, 0.15, 0.09, 1))
    mel.update_material_instance(mi)
    eal.save_asset(path)
    MIS[slot] = mi
    rep["materials"][slot] = path

# ---------- mesh: slots, outline, LODs ----------
mesh = eal.load_asset(MESH)
mats = mesh.get_editor_property("materials")
rep["mesh_slots"] = []
for i, sm in enumerate(mats):
    nm = str(sm.material_slot_name)
    slot = next((s for s in MIS if nm.endswith(s)), None)
    if slot:
        sm.material_interface = MIS[slot]
        mats[i] = sm
    rep["mesh_slots"].append({"slot": nm, "material": slot})
mesh.set_editor_property("materials", mats)
outline = eal.load_asset("/Game/Characters/_Shared/Materials/M_XOX_Outline")
try:
    sms.set_skeletal_mesh_overlay_material(mesh, outline) if hasattr(sms, "set_skeletal_mesh_overlay_material") else \
        mesh.set_editor_property("overlay_material", outline)
    rep["outline"] = True
except Exception as e:
    rep["outline"] = f"failed: {e}"
try:
    rep["lod_regenerate"] = bool(sms.regenerate_lod(mesh, 4, True, True))
except Exception as e:
    rep["lod_regenerate"] = f"failed: {e}"
lods = sms.list_lo_ds(mesh)
rep["lods"] = [{"lod": i, "triangles": l.num_triangles} for i, l in enumerate(lods)]
eal.save_asset(MESH)
json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", "setup_c001.json"), "w"), indent=1)
unreal.log("[XOX] setup c001: " + json.dumps({k: rep[k] for k in ("mesh_slots", "lods", "outline")}))
