"""Cel-shading master material, outline overlay material and lighting MPC (design D10; task 6.5 prep, 7.4 prep).

Creates in /Game/Characters/_Shared/Materials:
  MPC_XOX_Lighting      KeyLightDir (towards the light, world), KeyLightColor, Ambient
  M_XOX_Cel             Unlit custom lighting: stepped N.L biased by ILM.G between BaseColor and ShadeColor,
                        ILM.R specular, stepped rim, ILM.A inner lines, face shadow map (SDF) path,
                        damage + emotion masks (bruise / cut / redness, blush / sweat; task 7.4): growth fields in
                        UV1 thresholded by per-character amounts read from Custom Primitive Data:
                        0 BruiseAmount, 1 CutAmount, 2 RednessAmount, 3 BlushAmount, 4 SweatAmount;
                        garment lining (task 6.6): UseLining = 1 colours back faces LiningColor (two-sided MI)
  M_XOX_Outline         Inverted-hull overlay: two-sided masked, back faces only, pushed out along the normal,
                        width scaled by camera distance and vertex colour R
  MI_XOX_Cel_RefSkin / MI_XOX_Outline_Default  test instances; applied to SK_FighterRef_F (+ overlay)
Run with -AllowCommandletRendering so the materials compile.
"""
import json
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
D = "/Game/Characters/_Shared/Materials"
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
rep = {}


def fresh(name, cls, factory):
    """Reuse the asset if it exists (delete+recreate in one session fails) and clear material graphs."""
    path = f"{D}/{name}"
    if eal.does_asset_exist(path):
        a = eal.load_asset(path)
        if isinstance(a, unreal.Material):
            mel.delete_all_material_expressions(a)
        return a
    return tools.create_asset(name, D, cls, factory)


def cin(name):
    ci = unreal.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


# ---------------- MPC ----------------
mpc = fresh("MPC_XOX_Lighting", unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
vp = []
for n, v in (("KeyLightDir", unreal.LinearColor(-0.45, 0.55, 0.70, 0)),   # matches RigGym Light_Key (pitch -50, yaw -125)
             ("KeyLightColor", unreal.LinearColor(1.0, 0.97, 0.92, 1)),
             ("ShadowTint", unreal.LinearColor(1, 1, 1, 1))):
    p = unreal.CollectionVectorParameter()
    p.set_editor_property("parameter_name", n)
    p.set_editor_property("default_value", v)
    vp.append(p)
mpc.set_editor_property("vector_parameters", vp)
sp = unreal.CollectionScalarParameter()
sp.set_editor_property("parameter_name", "Ambient")
sp.set_editor_property("default_value", 0.12)
mpc.set_editor_property("scalar_parameters", [sp])
eal.save_asset(mpc.get_path_name(), only_if_is_dirty=False)

# ---------------- M_XOX_Cel ----------------
m = fresh("M_XOX_Cel", unreal.Material, unreal.MaterialFactoryNew())
m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
X = [-1800]  # column cursor


def node(cls, x, y, **props):
    n = mel.create_material_expression(m, cls, x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def tex_obj(name, default, y):
    return node(unreal.MaterialExpressionTextureObjectParameter, -1500, y, parameter_name=name,
                texture=eal.load_asset(default))


def scalar(name, val, y):
    return node(unreal.MaterialExpressionScalarParameter, -1500, y, parameter_name=name, default_value=val)


def vec(name, col, y):
    return node(unreal.MaterialExpressionVectorParameter, -1500, y, parameter_name=name, default_value=col)


def cpd(name, index, y):
    """Scalar read from the primitive's Custom Primitive Data[index] (set at runtime per component)."""
    n = scalar(name, 0.0, y)
    n.set_editor_property("use_custom_primitive_data", True)
    n.set_editor_property("primitive_data_index", index)
    return n


def mpcp(name, y):
    return node(unreal.MaterialExpressionCollectionParameter, -1500, y, collection=mpc, parameter_name=name)


WHITE = "/Engine/EngineResources/WhiteSquareTexture"
BLACK = "/Engine/EngineResources/Black"
inputs = {
    "UV": node(unreal.MaterialExpressionTextureCoordinate, -1500, -900),
    "FaceUV": node(unreal.MaterialExpressionTextureCoordinate, -1500, -860, coordinate_index=1),   # face shadow lookup (UV1)
    "N": node(unreal.MaterialExpressionVertexNormalWS, -1500, -820),
    "V": node(unreal.MaterialExpressionCameraVectorWS, -1500, -760),
    "L": mpcp("KeyLightDir", -700), "LightCol": mpcp("KeyLightColor", -640), "Ambient": mpcp("Ambient", -580),
    "BaseTex": tex_obj("BaseColorTex", WHITE, -500), "ShadeTex": tex_obj("ShadeColorTex", WHITE, -400),
    "ILMTex": tex_obj("ILMTex", WHITE, -300), "DmgTex": tex_obj("DamageMaskTex", BLACK, -200),
    "SDFTex": tex_obj("FaceShadowTex", WHITE, -100),
    "BaseTint": vec("BaseTint", unreal.LinearColor(0.80, 0.53, 0.42, 1), 0),
    "ShadeTint": vec("ShadeTint", unreal.LinearColor(0.62, 0.36, 0.30, 1), 60),
    "UseILM": scalar("UseILMTex", 0.0, 120), "Soft": scalar("ShadowSoftness", 0.02, 180),
    "SpecCol": vec("SpecColor", unreal.LinearColor(0.35, 0.35, 0.35, 1), 240),
    "RimWidth": scalar("RimWidth", 0.18, 300), "RimCol": vec("RimColor", unreal.LinearColor(0.25, 0.22, 0.22, 1), 360),
    "UseFace": scalar("UseFaceShadow", 0.0, 420),
    "HF": vec("HeadForward", unreal.LinearColor(0, 1, 0, 0), 480), "HR": vec("HeadRight", unreal.LinearColor(1, 0, 0, 0), 540),
    # damage + emotion amounts: per-character runtime values from Custom Primitive Data (CPD_* below), so two fighters
    # sharing these materials differ and a change costs no material instance, recompile or mesh swap (task 7.4)
    "Bruise": cpd("BruiseAmount", 0, 600), "Cut": cpd("CutAmount", 1, 660), "Red": cpd("RednessAmount", 2, 720),
    "Blush": cpd("BlushAmount", 3, 1140), "Sweat": cpd("SweatAmount", 4, 1200),
    "FXTex": tex_obj("FaceFXTex", BLACK, -150),
    "NL": None,   # local-space normal (filled below): the masks' facing gate
    "DmgFwd": vec("DamageForward", unreal.LinearColor(0, 1, 0, 0), 1260),   # the mesh's forward in component space
    "SkinRef": vec("SkinRef", unreal.LinearColor(0.95, 0.64, 0.52, 1), 1320),  # linear skin colour: tints are relative
    "BruiseCol": vec("BruiseColor", unreal.LinearColor(0.34, 0.17, 0.30, 1), 780),
    "BruiseCore": vec("BruiseCoreColor", unreal.LinearColor(0.21, 0.09, 0.21, 1), 1380),
    "CutCol": vec("CutColor", unreal.LinearColor(0.34, 0.013, 0.02, 1), 840),
    "RedCol": vec("RednessColor", unreal.LinearColor(0.85, 0.30, 0.23, 1), 900),
    "RedOpa": scalar("RednessOpacity", 0.45, 1440),
    "BlushCol": vec("BlushColor", unreal.LinearColor(0.91, 0.34, 0.34, 1), 1500),
    "BlushOpa": scalar("BlushOpacity", 0.55, 1560),
    "HatchCol": vec("BlushLineColor", unreal.LinearColor(0.69, 0.12, 0.15, 1), 1620),
    "SweatCol": vec("SweatColor", unreal.LinearColor(0.60, 0.83, 1.0, 1), 1680),
    "SweatLine": vec("SweatLineColor", unreal.LinearColor(0.10, 0.26, 0.60, 1), 1740),
    "SweatSheen": scalar("SweatSheen", 0.0, 1800),   # 1 on skin slots: sweat adds wet highlights
    "InkCrush": scalar("InkCrush", 0.0, 960),       # 0 = off; 1 = near-black texels (lashes, liner) crushed to black
    "InkLow": scalar("InkLow", 0.006, 1020),        # linear luminance: below = full ink
    "InkHigh": scalar("InkHigh", 0.045, 1080),      # linear luminance: above = untouched (sRGB ~0.24)
    # two-sided garments (task 6.6): with UseLining = 1 back faces show LiningColor, lit from the flipped normal
    "TSS": node(unreal.MaterialExpressionTwoSidedSign, -1500, 1860),
    "UseLining": scalar("UseLining", 0.0, 1920),
    "LiningColor": vec("LiningColor", unreal.LinearColor(0.36, 0.093, 0.13, 1), 1980),   # sRGB #A15666
}
HLSL = r"""
float3 n = normalize(N);
float3 l = normalize(L.xyz);
float3 v = normalize(V);
float4 baseS = Texture2DSample(BaseTex, BaseTexSampler, UV);
float3 base  = baseS.rgb * BaseTint.rgb;
float3 shade = Texture2DSample(ShadeTex, ShadeTexSampler, UV).rgb * ShadeTint.rgb;
float4 ilm   = lerp(float4(0, 0.5, 0, 1), Texture2DSample(ILMTex, ILMTexSampler, UV), UseILM);
// garment lining: back faces of a two-sided garment (UseLining) take the lining colour and the flipped normal
if (UseLining > 0.5 && TSS < 0) { base = LiningColor.rgb; shade = LiningColor.rgb * ShadeTint.rgb; n = -n; }
// ink crush: thin dark lines (lashes, liner) blur to grey at game resolution; pull near-black back to black
float lb = dot(baseS.rgb * BaseTint.rgb, float3(0.2126, 0.7152, 0.0722));
float inkf = lerp(1.0, saturate((lb - InkLow) / max(InkHigh - InkLow, 1e-4)), InkCrush);
base *= inkf;
shade *= inkf;
// damage + emotion masks (task 7.4), sampled in UV1 (the face's front projection). Each channel is a growth field:
// a flat, anti-aliased cel shape is drawn where field > 1 - amount, so shapes grow from their cores as the amount
// rises (bruise area is proportional to it). Damage textures: R bruise, G cut, B redness; FX: R blush, G blush
// lines, B sweat drops. Tints multiply relative to the skin colour, so painted lashes, brows and lines stay drawn.
// Gate: the projection also lands on the back of the head; only surfaces facing forward show the masks.
float4 dm = Texture2DSample(DmgTex, DmgTexSampler, FaceUV);
float4 fx = Texture2DSample(FXTex, FXTexSampler, FaceUV);
float gate = smoothstep(-0.45, -0.25, dot(normalize(NL), normalize(DmgFwd.xyz)));
// thresholds (A: the bruise's darker core); the 0.04 floor keeps compression noise in empty texels from drawing
float4 tD = max(1.0 - float4(Bruise, Cut, Red, Bruise * 0.35), 0.04);
float3 tF = max(1.0 - float3(Blush, Blush, Sweat), 0.04);
float4 wD = max(fwidth(dm.rgbr), 1e-4);
float3 wF = max(fwidth(fx.rgb), 1e-4);
float4 mD = saturate((dm.rgbr - tD) / wD + 0.5) * step(1e-3, float4(Bruise, Cut, Red, Bruise)) * gate;
float3 mF = saturate((fx.rgb - tF) / wF + 0.5) * step(1e-3, float3(Blush, Blush, Sweat)) * gate;
float3 inv = 1.0 / max(SkinRef.rgb, 1e-3);
float3 k = 1;
k = lerp(k, RedCol.rgb * inv, mD.b * RedOpa);
k = lerp(k, BlushCol.rgb * inv, mF.r * BlushOpa);
k = lerp(k, BruiseCol.rgb * inv, mD.r);
k = lerp(k, BruiseCore.rgb * inv, mD.a);
k = lerp(k, HatchCol.rgb * inv, mF.g);
k = lerp(k, CutCol.rgb * inv, mD.g);
base *= k;
shade *= k;
// sweat drops: flat fill with a ~2 px ink outline (pixel-width from the field's screen gradient)
float sIn = saturate((fx.b - tF.z) / wF.z - 2.0);
float3 sCol = lerp(SweatLine.rgb, SweatCol.rgb, sIn);
base  = lerp(base,  sCol,        mF.b);
shade = lerp(shade, sCol * 0.85, mF.b);
// body: stepped half-lambert, biased by ILM.G (0.5 = neutral)
float hl  = dot(n, l) * 0.5 + 0.5;
float th  = 1.0 - ilm.g;
float lit = smoothstep(th - Soft, th + Soft, hl);
// face: shadow threshold map (SDF), mirrored by light side
float3 lh = normalize(float3(l.xy, 0) + 1e-5);
float fwd = dot(normalize(HF.xyz), lh);
float rgt = dot(normalize(HR.xyz), lh);
float2 uvF = rgt > 0 ? FaceUV : float2(1 - FaceUV.x, FaceUV.y);   // UV1: front projection, symmetric about u = 0.5
float sdf = Texture2DSample(SDFTex, SDFTexSampler, uvF).r;
float ang = acos(clamp(fwd, -1, 1)) / 3.14159265;
float faceLit = step(ang, sdf);
lit = lerp(lit, faceLit, UseFace);
float3 col = lerp(shade, base, lit);
// specular (ILM.R mask, ILM.B size) and rim, both stepped
float3 h = normalize(l + v);
float spec = ilm.r * step(1.0 - 0.3 * max(ilm.b, 0.05), saturate(dot(n, h))) * lit;
float rim  = step(1.0 - RimWidth, 1.0 - saturate(dot(n, v))) * lit;
// sweat sheen: extra stepped wet highlights on skin slots (SweatSheen = 1)
float wet = SweatSheen * saturate(Sweat * 1.5) * step(0.965, saturate(dot(n, h))) * lit;
col += SpecCol.rgb * spec + RimCol.rgb * rim + wet * 0.35;
col *= ilm.a;                                  // inner lines
return col * LightCol.rgb + base * Ambient;
"""
cu = node(unreal.MaterialExpressionCustom, -600, 0, code=HLSL, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3,
          description="XOX Cel")
nl = node(unreal.MaterialExpressionTransform, -1300, 1260,
          transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
          transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
mel.connect_material_expressions(node(unreal.MaterialExpressionVertexNormalWS, -1500, 1250), "", nl, "")
inputs["NL"] = nl
cu.set_editor_property("inputs", [cin(k) for k in inputs])
for k, src in inputs.items():
    mel.connect_material_expressions(src, "", cu, k)
mel.connect_material_property(cu, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
try:
    mel.recompile_material(m)
    rep["M_XOX_Cel_compiled"] = True
except Exception as e:
    rep["M_XOX_Cel_compiled"] = f"no: {e}"
eal.save_asset(m.get_path_name(), only_if_is_dirty=False)

# ---------------- M_XOX_Outline ----------------
o = fresh("M_XOX_Outline", unreal.Material, unreal.MaterialFactoryNew())
o.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
o.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
o.set_editor_property("two_sided", True)
m_, mm = o, None


def onode(cls, x, y, **props):
    n = mel.create_material_expression(o, cls, x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


OL = r"""
// push along the normal; width in cm at 5 m, scaled by distance so apparent thickness stays even
float d = length(CamPos - WorldPos);
float w = Width * clamp(d / 500.0, 0.35, 2.5) * VertR;
return normalize(N) * w;
"""
ol = onode(unreal.MaterialExpressionCustom, -500, 200, code=OL, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
ol.set_editor_property("inputs", [cin(k) for k in ("N", "CamPos", "WorldPos", "Width", "VertR")])
mel.connect_material_expressions(onode(unreal.MaterialExpressionVertexNormalWS, -900, 100), "", ol, "N")
mel.connect_material_expressions(onode(unreal.MaterialExpressionCameraPositionWS, -900, 160), "", ol, "CamPos")
mel.connect_material_expressions(onode(unreal.MaterialExpressionWorldPosition, -900, 220), "", ol, "WorldPos")
mel.connect_material_expressions(onode(unreal.MaterialExpressionScalarParameter, -900, 280, parameter_name="OutlineWidth", default_value=0.35), "", ol, "Width")
vc = onode(unreal.MaterialExpressionVertexColor, -1100, 340)
ow = onode(unreal.MaterialExpressionScalarParameter, -1100, 420, parameter_name="UseVertexColorWidth", default_value=0.0)
lr = onode(unreal.MaterialExpressionLinearInterpolate, -900, 340)
mel.connect_material_expressions(onode(unreal.MaterialExpressionConstant, -1100, 300, r=1.0), "", lr, "A")
mel.connect_material_expressions(vc, "R", lr, "B")
mel.connect_material_expressions(ow, "", lr, "Alpha")
mel.connect_material_expressions(lr, "", ol, "VertR")
mel.connect_material_property(ol, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
mel.connect_material_property(onode(unreal.MaterialExpressionVectorParameter, -500, -100, parameter_name="OutlineColor",
                                    default_value=unreal.LinearColor(0.08, 0.05, 0.06, 1)), "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
# back faces only: TwoSidedSign is -1 on back faces
ts = onode(unreal.MaterialExpressionTwoSidedSign, -700, 0)
neg = onode(unreal.MaterialExpressionMultiply, -500, 0)
neg.set_editor_property("const_b", -1.0)
mel.connect_material_expressions(ts, "", neg, "A")
mel.connect_material_property(neg, "", unreal.MaterialProperty.MP_OPACITY_MASK)
try:
    mel.recompile_material(o)
    rep["M_XOX_Outline_compiled"] = True
except Exception as e:
    rep["M_XOX_Outline_compiled"] = f"no: {e}"
eal.save_asset(o.get_path_name(), only_if_is_dirty=False)

# ---------------- instances + apply to the reference mesh ----------------
def mi(name, parent):
    path = f"{D}/{name}"
    inst = eal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(
        name, D, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(inst, parent)
    eal.save_asset(path, only_if_is_dirty=False)
    return inst


cel_mi = mi("MI_XOX_Cel_RefSkin", m)
ol_mi = mi("MI_XOX_Outline_Default", o)
sms = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
ref = eal.load_asset("/Game/Characters/_Shared/SK_FighterRef_F")
for slot in sms.list_material_slots(ref):
    sms.set_material_slot_properties(ref, str(slot.name), {"MaterialInterface": f"/Script/Engine.MaterialInstanceConstant'{cel_mi.get_path_name()}'"})
sms.set_skeletal_mesh_overlay_material(ref, ol_mi)
eal.save_asset(ref.get_path_name(), only_if_is_dirty=False)
rep["ref_mesh_slots"] = [str(s.material) for s in sms.list_material_slots(ref)]
rep["ref_mesh_overlay"] = str(sms.get_skeletal_mesh_overlay_material(ref))
json.dump(rep, open(os.path.join(ROOT, "Tools", "ue", "out", "cel_materials.json"), "w"), indent=1)
unreal.log("[XOX] cel materials: " + json.dumps(rep))
