"""Run prepare before writing generated events. Run place after the camera builder."""
from pathlib import Path
import unreal as u

folder = Path(__file__).parent
lib, bp = u.EditorAssetLibrary, u.BlueprintEditorLibrary
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
assert world.get_name() == 'FootworkDrill' and not levels.is_in_play_in_editor()
asset = lib.load_asset('/Game/Combat/BP_Footwork')
regions = 'Head Torso Body Thigh_l Shin_l Thigh_r Shin_r'.split()
sides = ['Red','White']
voice = '/Game/Combat/S_IkuzoTemp'
if globals().get('stage','prepare') == 'prepare':
    if not lib.does_asset_exist(voice):
        task = u.AssetImportTask()
        task.filename = str(folder/'out/anim_previews/S_IkuzoTemp.wav')
        task.destination_path = '/Game/Combat'
        task.automated = task.save = True
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        assert lib.does_asset_exist(voice)
    types = {'GrappleAtlas':u.AnimSequence,'StrikeAtlas':u.AnimSequence,'CoverAtlas':u.AnimSequence,'GuardLoop':u.AnimSequence,'CallClip':u.SoundBase,
             'TickCredit':'double','FightTick':'int','CallReady':'int','CallCount':'int',
             'MuteCalls':'bool','HideCaption':'bool','BestTime':'double','BestRegion':'int'}
    types.update({'Held'+k:'bool' for k in 'JIKLMOPVBQT'})
    types.update({'HeldPractice':'bool','PracticeGuard':'int','Outcome':'int','Stops':'int'})
    for key in ('PairPhase PairAge PairSerial PairID RedAction WhiteAction Lead Initiative Progress '
                'RedLag WhiteLag HoldSlot PreviousPractice PairStrikeZone').split():
        types[key]='int'
    for key in 'Denied HeldGrab PairHandled CanAlign'.split():
        types[key]='bool'
    for side in sides:
        types.update({side+r+'Box':u.PrimitiveComponent for r in regions})
        for k in 'Move Age Windup Active Length Cost Power Reach Pending Expires Chain Region Hits Damage StunLeft MajorCount IdleTicks Contact LastTick LastMove Commits GuardIntent Cover CoverAge BreakUntil SlipDir SlipRequest SlipAge Blocks Counters'.split():
            types[side+k]='int'
        for k in 'NetDamage Dealt Stamina Strength HeadHP BodyHP LeftHP RightHP'.split():
            types[side+k]='double'
        for k in 'Low PendingLow Scored Blocked Counter DefenseBusy Stunned Paired Major Fallen'.split():
            types[side+k]='bool'
    types.update({key:'int' for key in (
        'PartnerMode RecordCount ReplayIndex CapturedStrike HeldMode ReactionTicks BotSeed '
        'BotState LastDecision SeenTick Decisions BotRoll BotAttack BotGuard BotSlip BotGrab').split()})
    types.update({key:'double' for key in ('WhiteForward','WhiteCircle')})
    existing = set(map(str,bp.list_member_variable_names(asset)))
    for key in ('RecordedAxes','RecordedEdges','VisibleFight','VisibleSelf'):
        if key not in existing:
            vector = bp.get_struct_type(u.Vector.static_struct())
            assert bp.add_member_variable(asset,key,bp.get_array_type(vector)),key
    for name,kind in types.items():
        if name not in existing:
            pin = bp.get_basic_type_by_name(kind) if isinstance(kind,str) else bp.get_object_reference_type(kind)
            assert bp.add_member_variable(asset,name,pin),name
        elif name.endswith('Stamina'):
            bp.change_member_variable_type(asset,name,bp.get_basic_type_by_name('double'))
        if not isinstance(kind,str):
            bp.set_blueprint_variable_instance_editable(asset,name,True)
    bp.compile_blueprint(asset)
else:
    bp.compile_blueprint(asset)
    dr, = u.GameplayStatics.get_all_actors_with_tag(world,'FootworkDriver')
    dr.set_editor_property('GrappleAtlas',lib.load_asset('/Game/Combat/A_DrillGrapple'))
    dr.set_editor_property('CoverAtlas',lib.load_asset('/Game/Combat/A_DrillDefense'))
    dr.set_editor_property('StrikeAtlas',lib.load_asset('/Game/Combat/A_DrillStrikes'))
    dr.set_editor_property('CallClip',lib.load_asset(voice))
    dr.set_editor_property('GuardLoop',lib.load_asset('/Game/Characters/_Shared/Anims/Mocap/A_Mocap_FightingIdle'))
    for side in sides:
        # BeginPlay resolves newly constructed components on each fighter.
        for r in regions:
            dr.set_editor_property(side+r+'Box',None)
    assert levels.save_current_level()
assert lib.save_loaded_asset(asset,False)
