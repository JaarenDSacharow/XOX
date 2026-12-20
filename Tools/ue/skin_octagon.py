"""Rebuild the two RigGym materials in UE. Lock both materials and meshes first.

The original FBXs have one section each and no authored UVs. Coordinates below
are centimetres from the mesh pivot, for the axis-aligned 30 ft RigGym cage.
"""
import unreal as u

D = "/Game/Arena/Dev"
lib = u.EditorAssetLibrary
mel = u.MaterialEditingLibrary

COMMON = """
float3 p = WorldPos - Pivot;
float2 a = abs(p.xy);
float diag = (a.x+a.y)*0.70710678;
float r = max(max(a.x,a.y),diag);
float t = (diag >= max(a.x,a.y)) ? abs(a.x-a.y)*0.70710678 : min(a.x,a.y);
float3 ink = float3(.012,.015,.047);
float3 navy = float3(.045,.057,.129);
float3 paper = float3(.86,.91,1);
float3 coral = float3(1,.048,.145);
float3 ice = float3(.023,.66,.89);
float3 team = p.x>0 ? coral : ice;
"""

CANVAS = COMMON + """
// Canvas and a two-step shadow at the foot of the cage.
float3 c = r>405 ? float3(.42,.48,.65) : float3(.655,.704,.815);
float2 q = float2(-p.x,p.y);
float d = length(q);
float dotDist = length(frac(q/5)-.5);
if (dotDist < .33*saturate((r-285)/103)) c *= .78;
if (abs(d-176)<1.15 || abs(d-185)<.6) c = float3(.39,.46,.62);
// Broken arcs and registration ticks around centre.
if (abs(d-181)<2.3 && abs(q.y)>158) c=ink;
if (abs(d-181)<4 && abs(q.x)<21) c=coral;
if (abs(q.x)<1 && abs(abs(q.y)-181)<13) c=ink;
if (abs(q.y)<2 && abs(abs(q.x)-181)<11) c=ink;
// Screen-print speed lines.
float2 b = float2(q.x-.22*q.y,q.y);
float2 s = b*sign(b.x);
float k = s.y+30;
if (s.x>70 && s.x<210-abs(k)*3 && abs(k)<9) c=coral;
if (s.x>70 && s.x<187-abs(k-18)*4 && abs(k-18)<4) c=ink;
if (s.x>70 && s.x<164-abs(k-30)*3 && abs(k-30)<2) c=ink;
// Original slanted XOX lettering. Cut corners on the O echo the cage.
float2 g = abs(b);
float xd = max(abs(abs(g.x-87)-.78*g.y)-16,g.y-49);
float od = max(max(g.x-39,g.y-49), (g.x+g.y-72)*.707);
float hole = max(max(g.x-16,g.y-27), (g.x+g.y-36)*.707);
float logo = min(xd,max(od,-hole));
if (logo<6) c=paper;
if (logo<2) c=ink;
if (od<-2 && hole>2) c=coral;
if (od<-2 && hole>2 && b.y<-32) c=float3(.64,.013,.088);
if (hole<-3) c=paper;
if (abs(b.y+69)<4 && g.x<72 && frac((b.x+72)/9)<.67) c=ink;
// Start bars and the eight repeating apron panels.
if (abs(a.x-242)<5 && a.y<51) c=ink;
if (abs(a.x-242)<3 && a.y<49) c=team;
if (abs(r-350)<1.3 || abs(r-359)<.65) c=navy;
if (r>368) c=ink;
if (r>372 && r<424) c=navy;
if (r>375 && r<422 && t>r*.4142-57+(r-375)*.55) c=team;
if (r>375 && r<422 && abs(t-(r*.4142-64+(r-375)*.55))<2) c=paper;
if (abs(r-399)<8 && t<71 && frac((t-.72*(r-399))/22)<.48) c=t<18?paper:float3(.22,.26,.41);
if (r>430 && r<437) c=team;
if (r>441 && r<443) c=paper;
if (r>457.3) {
    c = r<475 ? ink : navy;
    if (abs(r-478)<1 || abs(r-527)<1) c=float3(.16,.19,.32);
    if (t<85 && abs(r-502)<12) {
        float2 v=float2(t,r-502);
        if (abs(abs(v.x-31)-abs(v.y))<4) c=paper;
        if (abs(max(v.x,abs(v.y))-9)<3) c=team;
    }
    if (r>534) c=ink;
}
return c;
"""

PANELS = COMMON + """
float postDist = length(float2(r-457.2,t-189.38));
bool panel = abs(r-454.914)<.12 && p.z<174.99 && postDist>6.7;
"""
MASK = PANELS + """
float2 wire = abs(frac(float2(t+p.z,t-p.z)/10.0)-.5)*10;
return (!panel || p.z<11 || p.z>169 || min(wire.x,wire.y)<.51) ? 1.0 : 0.0;
"""
CAGE = PANELS + """
float z=p.z;
if (panel) {
    if (z<11 || z>169) return ink;
    return frac((t+z)/10)>.45 ? navy : ink;
}
if (postDist<7.1) {
    float3 pad = team * (r<454 ? .57 : (r>460 ? 1.0 : .82));
    if (z<17 || z>174 || abs(z-32)<3 || abs(z-158)<3) return ink;
    if (abs(z-39)<1.6 || abs(z-151)<1.6) return paper;
    float2 v=float2(t-189.38,abs(z-95));
    if (v.y<10 && abs(max(abs(v.x)*1.55,v.y)-7)<2) return paper;
    if (abs(v.y-24)<9 && abs(abs(v.y-24)-abs(v.x)*1.45)<2.5) return paper;
    return pad;
}
float3 rail = z>182.8 ? float3(.105,.13,.24) : ink;
if (t>131 && t<171) rail=team;
if (abs(t-125)<2 || abs(t-117)<2) rail=paper;
if (z>180 && z<181.5 && t<101) rail=navy*3;
return rail;
"""


def build(name, color, mask=None):
    path = f"{D}/{name}"
    if lib.does_asset_exist(path):
        mat = lib.load_asset(path)
        mel.delete_all_material_expressions(mat)
    else:
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(
            name, D, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    if mask:
        mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    sources = {
        "WorldPos": mel.create_material_expression(mat, u.MaterialExpressionWorldPosition, -900, 0),
        "Pivot": mel.create_material_expression(mat, u.MaterialExpressionActorPositionWS, -900, 250),
    }

    def connect(code, prop, kind, y):
        node = mel.create_material_expression(mat, u.MaterialExpressionCustom, -450, y)
        inputs = []
        for key in sources:
            data = u.CustomInput()
            data.set_editor_property("input_name", key)
            inputs.append(data)
        node.set_editor_property("inputs", inputs)
        node.set_editor_property("code", code)
        node.set_editor_property("output_type", kind)
        for key, source in sources.items():
            assert mel.connect_material_expressions(source, "", node, key)
        assert mel.connect_material_property(node, "", prop)

    connect(color, u.MaterialProperty.MP_EMISSIVE_COLOR, u.CustomMaterialOutputType.CMOT_FLOAT3, 0)
    if mask:
        connect(mask, u.MaterialProperty.MP_OPACITY_MASK, u.CustomMaterialOutputType.CMOT_FLOAT1, 350)
    mel.recompile_material(mat)
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError(path)
    return mat


for part, material in [("Floor", build("M_XOX_Canvas", CANVAS)),
                       ("Fence", build("M_XOX_Cage", CAGE, MASK))]:
    mesh = lib.load_asset(f"{D}/SM_Octagon_{part}")
    mesh.set_material(0, material)
    if not lib.save_loaded_asset(mesh, False):
        raise RuntimeError(part)
