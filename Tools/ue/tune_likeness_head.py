"""Re-import a likeness head texture and set the head material instance tints (hair colour tuning).

Env: XOX_TUNE_NAMES (comma list, e.g. SM_C001_Fight_LikenessRef,SM_C001_Street_LikenessRef)
     XOX_TUNE_SLOT (material slot index of the head, default 1)
     XOX_TUNE_SHADE (r,g,b ShadeTint), XOX_TUNE_BASE (r,g,b BaseTint), XOX_TUNE_INK (0-1), XOX_TUNE_TEXMAX (px)
Texture source: ArtSource/Characters/C001_Rin/01_Blockout/meshy/work/T_<name>_<slot>.png
"""
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DEST = "/Game/Characters/C001/Reference"
WORK = os.path.join(ROOT, "ArtSource", "Characters", "C001_Rin", "01_Blockout", "meshy", "work")
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
slot = int(os.environ.get("XOX_TUNE_SLOT", "1"))


def col(env, default):
    v = [float(x) for x in os.environ.get(env, default).split(",")]
    return unreal.LinearColor(v[0], v[1], v[2], 1)


for name in os.environ["XOX_TUNE_NAMES"].split(","):
    tname = f"T_{name}_{slot}"
    it = unreal.AssetImportTask()
    it.filename = os.path.join(WORK, f"{tname}.png")
    it.destination_path, it.destination_name = DEST, tname
    it.automated = it.replace_existing = it.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([it])
    tex = eal.load_asset(f"{DEST}/{tname}")
    tex.set_editor_property("max_texture_size", int(os.environ.get("XOX_TUNE_TEXMAX", "2048")))
    # likeness reference: keep full-res mips resident (streaming left screenshots sampling blurry low mips)
    tex.set_editor_property("never_stream", os.environ.get("XOX_TUNE_NOSTREAM", "1") == "1")
    eal.save_asset(tex.get_path_name(), only_if_is_dirty=False)
    mi = eal.load_asset(f"{DEST}/MI_{name}_{slot}")
    mel.set_material_instance_texture_parameter_value(mi, "BaseColorTex", tex)
    mel.set_material_instance_texture_parameter_value(mi, "ShadeColorTex", tex)
    mel.set_material_instance_vector_parameter_value(mi, "ShadeTint", col("XOX_TUNE_SHADE", "0.70,0.58,0.62"))
    mel.set_material_instance_vector_parameter_value(mi, "BaseTint", col("XOX_TUNE_BASE", "1,1,1"))
    mel.set_material_instance_scalar_parameter_value(mi, "InkCrush", float(os.environ.get("XOX_TUNE_INK", "0")))
    eal.save_asset(mi.get_path_name(), only_if_is_dirty=False)
    unreal.log(f"[XOX] tuned {name}")
