"""Engine-ready validator (spec engine-integration: Engine-ready validation gate; tasks 4.1, 4.2).

Env:
  XOX_VALIDATE_MESH       /Game/Characters/C001/SK_C001_Body_Fight
  XOX_EXPECTED_HEIGHT_CM  165
  XOX_FBX_CHECKS          path to the fbx_checks.py JSON for the export FBX (UV overlap, influences)
  XOX_REPORT_DIR          where <mesh>_validation.json/.md go (default ArtSource/Characters/<ID>*/validation)
  XOX_SIGNOFFS            optional path to <mesh>_signoffs.json (manual sign-offs)
Run:
  UnrealEditor-Cmd Game/XOX.uproject -run=pythonscript -script=Tools/ue/validate_character.py
"""
import datetime
import glob
import json
import os
import re
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
eal = unreal.EditorAssetLibrary
sms = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)

# ---- budgets (keep in sync with specs/character-pipeline/*) ----
TRI_BUDGET = 60000
MIN_LODS = 4
MAX_SLOTS = 6
MAX_INFLUENCES = 8
HEIGHT_TOL_CM = 1.0
TEX_HIGH_MB, TEX_LOW_MB = 128.0, 48.0
LOW_PRESET_MIP_DROP = 2       # Low scalability drops 2 mips on character textures (texture LOD bias)
NAME_RE = re.compile(r"^SK_C\d{3}_[A-Za-z0-9]+_[A-Za-z0-9]+$")
REQUIRED_SOCKETS = ["hit_fist_l", "hit_fist_r", "hit_foot_l", "hit_foot_r", "hit_knee_l", "hit_knee_r",
                    "hit_elbow_l", "hit_elbow_r", "hit_head", "grab_collar", "grab_waist", "grab_wrist_l",
                    "grab_wrist_r", "grab_neck", "fx_face", "cam_focus_head"]
ARKIT = ["eyeBlinkLeft", "eyeLookDownLeft", "eyeLookInLeft", "eyeLookOutLeft", "eyeLookUpLeft", "eyeSquintLeft",
         "eyeWideLeft", "eyeBlinkRight", "eyeLookDownRight", "eyeLookInRight", "eyeLookOutRight", "eyeLookUpRight",
         "eyeSquintRight", "eyeWideRight", "jawForward", "jawLeft", "jawRight", "jawOpen", "mouthClose",
         "mouthFunnel", "mouthPucker", "mouthLeft", "mouthRight", "mouthSmileLeft", "mouthSmileRight",
         "mouthFrownLeft", "mouthFrownRight", "mouthDimpleLeft", "mouthDimpleRight", "mouthStretchLeft",
         "mouthStretchRight", "mouthRollLower", "mouthRollUpper", "mouthShrugLower", "mouthShrugUpper",
         "mouthPressLeft", "mouthPressRight", "mouthLowerDownLeft", "mouthLowerDownRight", "mouthUpperUpLeft",
         "mouthUpperUpRight", "browDownLeft", "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight",
         "cheekPuff", "cheekSquintLeft", "cheekSquintRight", "noseSneerLeft", "noseSneerRight", "tongueOut"]
SIGNOFFS = ["rom", "closeup_fidelity", "director_likeness"]

MESH_PATH = os.environ["XOX_VALIDATE_MESH"]
EXPECTED_H = float(os.environ["XOX_EXPECTED_HEIGHT_CM"])
FBX_CHECKS = os.environ.get("XOX_FBX_CHECKS", "")
mesh = eal.load_asset(MESH_PATH)
mesh_name = MESH_PATH.rsplit("/", 1)[1]
cid = MESH_PATH.split("/")[3] if MESH_PATH.startswith("/Game/Characters/") else "unknown"
report_dir = os.environ.get("XOX_REPORT_DIR") or next(
    iter(glob.glob(os.path.join(ROOT, "ArtSource", "Characters", f"{cid}*"))), os.path.join(ROOT, "Tools", "ue", "out"))
if not os.environ.get("XOX_REPORT_DIR"):
    report_dir = os.path.join(report_dir, "validation")
os.makedirs(report_dir, exist_ok=True)

checks = []


def check(cid_, name, ok, measured, limit):
    checks.append({"id": cid_, "check": name, "pass": bool(ok), "measured": measured, "limit": limit})


# 1. scale
b = mesh.get_imported_bounds()
height = round(b.box_extent.z * 2, 2)
feet = round(b.origin.z - b.box_extent.z, 2)
check("scale", "Height vs reference package; feet on Z=0",
      abs(height - EXPECTED_H) <= HEIGHT_TOL_CM and abs(feet) <= 1.0,
      {"height_cm": height, "feet_z_cm": feet}, {"height_cm": f"{EXPECTED_H} ±{HEIGHT_TOL_CM}", "feet_z_cm": "±1"})

# 2-3. triangles, LODs
lods = sms.list_lo_ds(mesh)
check("lod0_triangles", "LOD0 triangle budget", lods[0].num_triangles <= TRI_BUDGET, lods[0].num_triangles, TRI_BUDGET)
check("lod_count", "LOD chain length", len(lods) >= MIN_LODS, len(lods), f">= {MIN_LODS}")

# 4. material slots + consistent slot order across LODs
slots = [str(s.name) for s in sms.list_material_slots(mesh)]
lod_orders = []
for li in range(len(lods)):
    order = [str(s.material_slot_name) for s in sms.list_sections(mesh, li)]
    lod_orders.append(order)
base = lod_orders[0]
consistent = all([s for s in o] == [s for s in base if s in o] for o in lod_orders[1:])
check("material_slots", "Material slots at LOD0 (and consistent order across LODs)",
      len(slots) <= MAX_SLOTS and consistent, {"count": len(slots), "slots": slots, "consistent_order": consistent},
      f"<= {MAX_SLOTS}, same order on every LOD")

# 5 + 7. FBX-side geometry checks
fx = None
if FBX_CHECKS and os.path.exists(FBX_CHECKS):
    fx = json.load(open(FBX_CHECKS))
if fx:
    m = list(fx["meshes"].values())
    overlap = {k: v for mm in m for k, v in (mm["uv0_overlap_pixels_per_material"] or {"none": -1}).items() if v != 0}
    check("uv0_overlap", "UV channel 0 non-overlapping (per material)", not any(mm["uv0_overlap"] for mm in m),
          {"overlapping_pixels_by_material_index": overlap}, "0 px at 1024² raster")
    mx = max(mm["max_influences"] for mm in m)
    over = sum(mm["vertices_over_influence_limit"] for mm in m)
    check("skin_influences", "Max bone influences per vertex", mx <= MAX_INFLUENCES,
          {"max": mx, "vertices_over": over}, f"<= {MAX_INFLUENCES}")
else:
    check("uv0_overlap", "UV channel 0 non-overlapping", False, "not run (no XOX_FBX_CHECKS report)", "run fbx_checks.py")
    check("skin_influences", "Max bone influences per vertex", False, "not run", "run fbx_checks.py")

# 6. naming
check("naming", "Asset name pattern SK_<C###>_<Part>_<Variant>", bool(NAME_RE.match(mesh_name)), mesh_name,
      NAME_RE.pattern)

# 8. ARKit morph targets
morphs = [str(n) for n in mesh.get_all_morph_target_names()]
missing_arkit = [n for n in ARKIT if n not in morphs]
check("arkit_curves", "52 ARKit morph targets present", not missing_arkit,
      {"present": 52 - len(missing_arkit), "missing": missing_arkit[:10] + (["…"] if len(missing_arkit) > 10 else [])},
      "52/52")

# 9. sockets
info = sms.get_mesh_info(mesh)
sock = [str(s) for s in info.socket_names]
missing_s = [s for s in REQUIRED_SOCKETS if s not in sock]
check("sockets", "Required combat sockets present", not missing_s,
      {"present": len(REQUIRED_SOCKETS) - len(missing_s), "missing": missing_s}, f"{len(REQUIRED_SOCKETS)}/{len(REQUIRED_SOCKETS)}")


# 10. texture memory (estimate from size, format and in-game max size)
def tex_bytes(t, mip_drop):
    w, h = t.blueprint_get_size_x(), t.blueprint_get_size_y()
    cap = t.get_editor_property("max_texture_size") or 0
    lod_bias = t.get_editor_property("lod_bias") or 0
    scale = 1
    while cap and max(w, h) // scale > cap:
        scale *= 2
    scale *= 2 ** (lod_bias + mip_drop)
    w, h = max(1, w // scale), max(1, h // scale)
    comp = t.get_editor_property("compression_settings")
    comp = getattr(comp, "name", str(comp))
    bpp = {"TC_DEFAULT": 1.0, "TC_NORMALMAP": 1.0, "TC_MASKS": 1.0, "TC_GRAYSCALE": 1.0, "TC_ALPHA": 1.0,
           "TC_BC7": 1.0, "TC_VECTOR_DISPLACEMENTMAP": 4.0, "TC_HDR": 8.0, "TC_EDITOR_ICON": 4.0}
    key = comp.split(".")[-1].split(":")[0].strip("<> ").upper()
    b = bpp.get(key, 1.0)
    if key == "TC_DEFAULT" and not t.get_editor_property("srgb"):
        b = 1.0
    if key == "TC_DEFAULT" and t.get_editor_property("compression_no_alpha"):
        b = 0.5
    return w * h * b * 4 / 3  # + mip chain


textures = {}
_ar = unreal.AssetRegistryHelpers.get_asset_registry()
_dep_opts = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True,
                                                   include_hard_package_references=True)


def _collect(pkg, seen):
    """Walk package dependencies (material -> instances/functions -> textures). Works without compiling."""
    if pkg in seen or pkg.startswith("/Engine") or pkg.startswith("/Script"):
        return
    seen.add(pkg)
    for a in _ar.get_assets_by_package_name(pkg):
        obj = a.get_asset()
        if isinstance(obj, unreal.Texture2D):
            textures[obj.get_path_name()] = obj
    for d in _ar.get_dependencies(pkg, _dep_opts) or []:
        _collect(str(d), seen)


_seen = set()
for s in sms.list_material_slots(mesh):
    mat_path = str(s.material).replace("/All/", "/").split(".")[0]
    if mat_path and mat_path.startswith("/Game"):
        _collect(mat_path, _seen)
hi = sum(tex_bytes(t, 0) for t in textures.values()) / 2 ** 20
lo = sum(tex_bytes(t, LOW_PRESET_MIP_DROP) for t in textures.values()) / 2 ** 20
check("texture_memory", "Resident texture memory (estimate) at High / Low", hi <= TEX_HIGH_MB and lo <= TEX_LOW_MB,
      {"high_mb": round(hi, 1), "low_mb": round(lo, 1), "textures": len(textures)},
      {"high_mb": TEX_HIGH_MB, "low_mb": TEX_LOW_MB})

# 11. hair = cards (no groom assets bound to / stored with this character)
ar = unreal.AssetRegistryHelpers.get_asset_registry()
grooms = []
for cls in ("GroomAsset", "GroomBindingAsset"):
    flt = unreal.ARFilter(class_paths=[unreal.TopLevelAssetPath("/Script/HairStrandsCore", cls)],
                          package_paths=[MESH_PATH.rsplit("/", 1)[0]], recursive_paths=True)
    grooms += [str(a.package_name) for a in ar.get_assets(flt)]
check("hair_cards", "Hair is cards (no groom assets with the character)", not grooms, {"groom_assets": grooms}, "none")

# ---- manual sign-offs (task 4.2) ----
signoff_path = os.environ.get("XOX_SIGNOFFS") or os.path.join(report_dir, f"{mesh_name}_signoffs.json")
signoffs = json.load(open(signoff_path)) if os.path.exists(signoff_path) else {}
manual = {k: signoffs.get(k) for k in SIGNOFFS}
auto_pass = all(c["pass"] for c in checks)
manual_pass = all(v and v.get("by") and v.get("date") for v in manual.values())
status = "Engine-Ready" if auto_pass and manual_pass else "In Progress"

rep = {"asset": MESH_PATH, "character_id": cid, "validated_at": datetime.datetime.now().isoformat(timespec="seconds"),
       "engine": unreal.SystemLibrary.get_engine_version(), "status": status,
       "automated_pass": auto_pass, "manual_signoffs": manual, "signoff_file": signoff_path, "checks": checks}
jp = os.path.join(report_dir, f"{mesh_name}_validation.json")
with open(jp, "w") as f:
    json.dump(rep, f, indent=1)
md = [f"# Validation: `{mesh_name}`", "", f"- Asset: `{MESH_PATH}`", f"- Validated: {rep['validated_at']} (UE {rep['engine']})",
      f"- **Status: {status}**  (automated {'PASS' if auto_pass else 'FAIL'}, manual sign-offs {'complete' if manual_pass else 'incomplete'})",
      "", "| Check | Result | Measured | Limit |", "|---|---|---|---|"]
for c in checks:
    md.append(f"| {c['check']} | {'✅' if c['pass'] else '❌'} | `{json.dumps(c['measured'])}` | `{json.dumps(c['limit'])}` |")
md += ["", "## Manual sign-offs", "", "| Sign-off | By | Date | Notes |", "|---|---|---|---|"]
for k, v in manual.items():
    v = v or {}
    md.append(f"| {k} | {v.get('by', '—')} | {v.get('date', '—')} | {v.get('notes', '')} |")
open(os.path.join(report_dir, f"{mesh_name}_validation.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
unreal.log(f"[XOX] validation {mesh_name}: {status} (auto {'PASS' if auto_pass else 'FAIL'}) -> {jp}")
