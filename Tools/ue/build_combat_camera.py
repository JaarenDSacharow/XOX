"""Run prepare, apply camera.dsl, reactions.dsl and footwork.dsl, then place in FootworkDrill."""
from pathlib import Path
import unreal as u

folder = Path(__file__).resolve().parent
lib = u.EditorAssetLibrary
mel = u.MaterialEditingLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
assert world.get_name() == 'FootworkDrill' and not levels.is_in_play_in_editor()
bp = u.BlueprintEditorLibrary
asset = lib.load_asset('/Game/Combat/BP_Footwork')
base = '/Game/Combat/'


def save(obj):
    if not lib.save_loaded_asset(obj, False):
        raise RuntimeError(obj.get_name())


def material(name):
    if lib.does_asset_exist(base+name):
        mat = lib.load_asset(base+name)
        mel.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name,base,u.Material,u.MaterialFactoryNew())
    mat.set_editor_property('two_sided', True)
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED)
    mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
    return mat


def output(mat, code, sources, mask=False):
    y = 750 if mask else 0
    node = mel.create_material_expression(mat,u.MaterialExpressionCustom,-400,y)
    pins = []
    for name in sources:
        pin = u.CustomInput()
        pin.set_editor_property('input_name',name)
        pins.append(pin)
    node.set_editor_property('inputs',pins)
    node.set_editor_property('code',code)
    kind = u.CustomMaterialOutputType
    node.set_editor_property('output_type',kind.CMOT_FLOAT1 if mask else kind.CMOT_FLOAT3)
    for i,(key,cls) in enumerate(sources.items()):
        tex = cls if isinstance(cls,u.Texture2D) else None
        src = mel.create_material_expression(mat,u.MaterialExpressionTextureObject if tex else cls,-920,y+i*176)
        if tex:
            src.set_editor_property('texture',tex)
        if cls == u.MaterialExpressionScalarParameter:
            src.set_editor_property('parameter_name',key)
            src.set_editor_property('use_custom_primitive_data',True)
            src.set_editor_property('primitive_data_index',0)
        if not mel.connect_material_expressions(src,'',node,key):
            raise RuntimeError(key)
    prop = u.MaterialProperty
    if not mel.connect_material_property(node,'',prop.MP_OPACITY_MASK if mask else prop.MP_EMISSIVE_COLOR):
        raise RuntimeError(code)


def sight():
    mat = material('M_TrainingSight')
    output(mat,(folder/'training_club.ush').read_text(),{
        'WorldPos':u.MaterialExpressionWorldPosition,'Paint':u.MaterialExpressionVertexColor,
        'Normal':u.MaterialExpressionVertexNormalWS,'View':u.MaterialExpressionCameraVectorWS})
    output(mat, """
// Keep the canvas and everything beyond the action. Dissolve only the near side.
if (WorldPos.z < 1 || Cutoff < 1) return 1;
float keep = saturate((Depth-Cutoff+10)/20);
float noise = frac(52.982*frac(dot(floor(UV.xy*float2(1920,1080)),float2(.06711,.005837))));
return step(noise,keep);
""",{'WorldPos':u.MaterialExpressionWorldPosition,'Depth':u.MaterialExpressionPixelDepth,
     'UV':u.MaterialExpressionScreenPosition,'Cutoff':u.MaterialExpressionScalarParameter},True)
    mel.recompile_material(mat)
    save(mat)


def prepare():
    types = {'GymSurface':bp.get_object_reference_type(u.StaticMeshComponent)}
    types['PortraitPanel'] = bp.get_object_reference_type(u.StaticMeshComponent)
    for key in ('ReducedMotion','DisablePortraits'):
        types[key] = bp.get_basic_type_by_name('bool')
    for key in ('PortraitUntil','NextPortrait','PortraitSide'):
        types[key] = bp.get_basic_type_by_name('double')
    for name in ('LensSide','FocusPoint'):
        types[name] = bp.get_struct_type(u.Vector.static_struct())
    for name in ('BoomLength','Retraction'):
        types[name] = bp.get_basic_type_by_name('double')
    types['GroundView'] = bp.get_basic_type_by_name('bool')
    for name, kind in types.items():
        if name not in map(str,bp.list_member_variable_names(asset)):
            if not bp.add_member_variable(asset,name,kind):
                raise RuntimeError(name)
        bp.set_blueprint_variable_instance_editable(asset,name,True)
    bp.compile_blueprint(asset)
    save(asset)
    sight()
    portraits()


def load_eye(name, expression):
    if lib.does_asset_exist(base+name) and not globals().get('reimport',False):
        return lib.load_asset(base+name)
    task = u.AssetImportTask()
    task.filename = str(folder/'out'/'captures'/('closeup_Expr_'+expression+'.png'))
    task.destination_path = base.rstrip('/')
    task.destination_name = name
    task.automated = task.save = task.replace_existing = True
    tools.import_asset_tasks([task])
    tex = lib.load_asset(base+name)
    if not tex:
        raise RuntimeError(name)
    return tex


def portraits():
    mat = material('M_Reaction')
    shared = {'UV':u.MaterialExpressionScreenPosition, 'Pulse':u.MaterialExpressionScalarParameter}
    geometry = """
float2 uv=UV.xy;
float t=saturate(abs(Pulse));
float show=saturate(min(t*6,(1-t)*9+.08));
float x=min(uv.x,1-uv.x)+.27*(1-show);
float y=uv.y-.78+x*.22;
float border=min(.077-abs(y),.247-x-y*.21);
"""
    output(mat,geometry+"return (abs(Pulse)>.001 && border>=0)?1:0;",shared,True)
    output(mat,geometry+"""
bool lead=(uv.x<.5)==(Pulse>0);
float3 ink=float3(.009,.005,.023);
float3 hue=lead?float3(1,.027,.11):float3(.035,.68,1);
float2 eye=float2(.495+(x-.122)*.67,.39+(uv.y-.753)*.67);
float3 face=lead?Texture2DSample(FocusTex,FocusTexSampler,eye).rgb:Texture2DSample(HitTex,HitTexSampler,eye).rgb;
float l=dot(face,float3(.3,.58,.12));
float3 color=lerp(ink,hue*.35+float3(.86,.75,.65),smoothstep(.015,.68,l));
color=lerp(color,face,.42);
float streak=frac(y*93+x*3);
if (x<.083 && streak<.38-x*4) color=lerp(color,hue,.66);
if (border<.015) color=ink;
if (border<.009) color=hue;
if (border<.003) color=1.4;
return color;
""",dict(shared,FocusTex=load_eye('T_RinFocus','Angry'),HitTex=load_eye('T_RinImpact','Surprised')))
    mel.recompile_material(mat)
    save(mat)


def place():
    bp.compile_blueprint(asset)
    if asset.get_editor_property("status") != u.BlueprintStatus.BS_UP_TO_DATE:
        raise RuntimeError("Compile failed")
    save(asset)
    by_name = {a.get_actor_label():a for a in actors.get_all_level_actors()}
    driver = by_name['FootworkDriver']
    cam = driver.get_editor_property('DrillCamera')
    cam.camera_component.set_editor_property("field_of_view",80.0)
    comp = by_name['TrainingClub_Block'].static_mesh_component
    comp.set_material(0,lib.load_asset(base+'M_TrainingSight'))
    driver.set_editor_property('GymSurface',comp)
    driver.set_editor_property('LensSide',u.Vector(0,-1,0))
    driver.set_editor_property('FocusPoint',u.Vector(0,0,85))
    driver.set_editor_property('BoomLength',293.)
    panel=by_name.get('ImpactPortraits')
    if not panel:
        panel=actors.spawn_actor_from_class(u.StaticMeshActor,u.Vector(),u.Rotator())
        panel.set_actor_label('ImpactPortraits')
        panel.tags=['Footwork','ImpactPortraits']
    plane=panel.static_mesh_component
    plane.set_mobility(u.ComponentMobility.MOVABLE)
    plane.set_static_mesh(lib.load_asset('/Engine/BasicShapes/Plane'))
    plane.set_material(0,lib.load_asset(base+'M_Reaction'))
    plane.set_editor_property('use_default_collision',False)
    plane.set_collision_profile_name("NoCollision")
    plane.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    plane.set_cast_shadow(False)
    plane.set_visibility(False)
    rule=u.AttachmentRule.KEEP_RELATIVE
    if panel.get_attach_parent_actor()!=cam and not panel.attach_to_actor(cam,'None',rule,rule,rule,False):
        raise RuntimeError('Portrait attachment failed')
    panel.set_actor_relative_location(u.Vector(24,0,0),False,True)
    panel.set_actor_relative_rotation(u.Rotator(pitch=90),False,True)
    panel.set_actor_scale3d(u.Vector(.5,.5,.5))
    driver.set_editor_property('PortraitPanel',plane)
    if not levels.save_current_level():
        raise RuntimeError('Save failed')


if stage == 'prepare':
    prepare()
elif stage == 'place':
    place()
