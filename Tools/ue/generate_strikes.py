"""Build symmetric Blueprint event source from the move table. No Python at runtime."""
import json
from pathlib import Path
from strike_moves import moves
from generate_defense import defense
from generate_simulation import simulation

folder = Path(__file__).parent
paths = json.loads((folder/'strike_paths.json').read_text())
out = folder/'work'
out.mkdir(exist_ok=True)


def emit(name, source):
    (out/(name+'.dsl')).write_text(source.strip()+'\n')


def select(value, options):
    return '(select int '+value+' '+ ' '.join(f':{i} {v}' for i,v in enumerate(options))+')'


def table(field):
    return select('Choice',[0]+[getattr(m,field) for m in moves.values()])


# Use an explicit region order for ties and keep the earlier time otherwise.
sweep = """(event `SweepZones`
 (params (FromPoint :type "Vector Structure") (ToPoint :type "Vector Structure") (Radius :type "Float (double-precision)") (AgainstWhite :type Boolean))
 (set `self.BestTime` 2.0)
 (set `self.BestRegion` 0)
"""
for i,r in enumerate('Head Torso Body Thigh_l Shin_l Thigh_r Shin_r'.split(),1):
    sweep += f"""
 (bind box{i} (select bool AgainstWhite :true (`self.White{r}Box`) :false (`self.Red{r}Box`)))
 (if (`KismetSystemLibrary.IsValid` box{i})
   (bind (_p{i} _n{i} _b{i} hit{i} found{i}) (`PrimitiveComponent.K2_SphereTraceComponent` :`self` box{i} :`TraceStart` FromPoint :`TraceEnd` ToPoint :`SphereRadius` Radius :`bTraceComplex` false :`bShowTrace` false :`bPersistentShowTrace` false))
   (bind time{i} (.Time (`GameplayStatics.BreakHitResult` hit{i})))
   (if (and found{i} (< time{i} (`self.BestTime`)))
     (set `self.BestTime` time{i})
     (set `self.BestRegion` {i})))
"""
emit('zones',sweep+')')

def paired(name, body):
    import re
    def expand(side,other):
        text = body.replace('@',side).replace('~',other).replace('IS_RED',str(side=='Red').lower())
        text = re.sub(r'\$([a-zA-Z_]+)',r'(`self.\1`)',text)
        text = re.sub(r'!([A-Z][a-zA-Z_]+)',r'`self.\1`',text)
        return text
    emit(name,expand('Red','White')+'\n'+expand('White','Red'))


defense(paired)
simulation(paired)

emit('cue',"""(event `RequestCall`
 (if (>= (`self.FightTick`) (`self.CallReady`))
   (set `self.CallReady` (+ (`self.FightTick`) 600))
   (set `self.CallCount` (+ (`self.CallCount`) 1))
   (if (and (not (`self.MuteCalls`)) (`KismetSystemLibrary.IsValid` (`self.CallClip`)))
     (`GameplayStatics.PlaySound2D` :`Sound` (`self.CallClip`) :`VolumeMultiplier` 0.7 :`PitchMultiplier` 1.12))
   (if (not (`self.HideCaption`))
     (`KismetSystemLibrary.PrintString` :`InString` "RIN   /   Ikuzo!" :`Duration` 0.85 :`Key` "Call"))))""")

paired('start',f"""
(event `@Guard`
 (!@ClearDefense)
 (set !@Move 0)
 (set !@Age 0)
 (set !@Chain 0)
 (set !@Pending 0)
 (set !@Scored false)
 (if (and (`KismetSystemLibrary.IsValid` $@Fighter) (`KismetSystemLibrary.IsValid` $GuardLoop))
   (`SkeletalMeshComponent.PlayAnimation` :`self` (`Character.Mesh` :`self` $@Fighter) :`NewAnimToPlay` $GuardLoop :`bLooping` true)))
(event `@Commit`
 (params (Choice :type Integer) (Body :type Boolean))
 (set !@Pending 0)
 (bind price {table('cost')})
 (if (and (> price 0) (and (>= $@Stamina (`KismetMathLibrary.Conv_IntToDouble` price)) (`KismetSystemLibrary.IsValid` $StrikeAtlas)))
   (set !@Move Choice)
   (set !@Commits (+ $@Commits 1))
   (set !@Low Body)
   (set !@Age 0)
   (set !@IdleTicks 0)
   (set !@Windup {table('startup')})
   (set !@Active {table('active')})
   (set !@Length {table('length')})
   (set !@Cost price)
   (set !@Strength (select bool (< $@Stamina 25.0) :true 0.8 :false 1.0))
   (set !@Stamina (- $@Stamina (`KismetMathLibrary.Conv_IntToDouble` price)))
   (set !@Power {table('damage')})
   (set !@Reach {table('reach')})
   (set !@Scored false)
   (bind mesh (`Character.Mesh` :`self` $@Fighter))
   (`SkeletalMeshComponent.PlayAnimation` :`self` mesh :`NewAnimToPlay` $StrikeAtlas :`bLooping` false)
   (`SkeletalMeshComponent.Stop` :`self` mesh)
   (if (and (== $@Chain 2) (or (== Choice 3) (== Choice 5))) (!RequestCall))))
""")

def either(expressions):
    items = list(expressions)
    result = items.pop()
    for expr in items:
        result = f'(or {expr} {result})'
    return result


links = either(f'(and (== $@Move {i}) (== Press {j}))' for i,m in moves.items() for j in m.links)
paired('queue',f"""
(event `@Press`
 (params (Press :type Integer) (Body :type Boolean))
 (if IS_RED (set !CapturedStrike (select bool Body :true (- 0 Press) :false Press)))
 (bind linked (and (> $@Chain 0) (and $@Scored {links})))
 (bind remaining (- $@Length $@Age))
 (bind valid (or (== $@Move 0) (and linked (<= remaining 12))))
 (if (and (and valid (== $Outcome 0)) (and (== $@Pending 0) (and (> Press 0) (<= Press 5))))
   (set !@Pending Press)
   (set !@PendingLow Body)
   (set !@Expires (+ $FightTick 6))))
(event `@BeginTick`
 (set !@Contact 0)
 (!@DefenseTick)
 (if (and (> $@Pending 0) (> $FightTick $@Expires))
   (set !@Pending 0))
 (if (and (> $@Pending 0) (or (== $@Move 0) (<= (- $@Length $@Age) 6)))
   (!@Commit $@Pending $@PendingLow))
 (if (> $@Move 0)
   (set !@Age (+ $@Age 1))
   (else
     (set !@IdleTicks (select bool $@DefenseBusy :true 0 :false (+ $@IdleTicks 1)))
     (if (> $@IdleTicks 60)
       (set !@Stamina (`KismetMathLibrary.FMin` 100.0 (+ $@Stamina 0.2)))))))
""")

# The pose at startup is the initial sweep endpoint. Subsequent endpoints
# are evaluated on simulation ticks, independent of the render thread.
body = """
(event `@Pose`
 (if (> $@Move 0)
   (bind mesh (`Character.Mesh` :`self` $@Fighter))
   (bind frame (+ (+ (* (- $@Move 1) 128) (select bool $@Low :true 64 :false 0)) $@Age))
   (`SkeletalMeshComponent.SetPosition` :`self` mesh :`InPos` (/ (`KismetMathLibrary.Conv_IntToDouble` frame) 30.0) :`bFireNotifies` false)
   (bind sampleIndex (- $@Age $@Windup))
   (if (and (not $@Scored) (and (> sampleIndex 0) (<= sampleIndex $@Active)))
     (bind distance (`Actor.GetDistanceTo` :`self` $@Fighter :`OtherActor` $~Fighter))
     (if (<= distance (`KismetMathLibrary.Conv_IntToDouble` $@Reach))
       (bind transform (`SceneComponent.K2_GetComponentToWorld` :`self` mesh))
"""
for i,m in moves.items():
    def points(low,tail):
        values = paths[m.name+('Low' if low else '')]
        values = values[1:] if tail else values[:-1]
        return select('(- sampleIndex 1)',['(`KismetMathLibrary.MakeVector` '+' '.join(map(str,p))+')' for p in values])
    body += f"""
       (if (== $@Move {i})
         (bind prev{i} (select bool $@Low :true {points(True,False)} :false {points(False,False)}))
         (bind next{i} (select bool $@Low :true {points(True,True)} :false {points(False,True)}))
         (!SweepZones (`KismetMathLibrary.TransformLocation` transform prev{i}) (`KismetMathLibrary.TransformLocation` transform next{i}) {10.0 if i<4 else 12.0} IS_RED)
         (set !@Contact $BestRegion))
"""
paired('pose',body+"))))")

paired('finish',"""
(event `@Score`
 (if (> $@Contact 0)
   (set !@Hits (+ $@Hits 1))
   (set !@Scored true)
   (set !@LastTick $FightTick)
   (set !@LastMove $@Move)
   (set !@Region $@Contact)
   (set !@Damage (+ $@Damage $@Power))
   (set !@NetDamage (+ $@NetDamage $@Dealt))
   (set !@Chain (select bool $@Blocked :true 0 :false (+ $@Chain 1)))
   (if $@Counter (set !@Counters (+ $@Counters 1)))
   (bind outcome (select bool $@Blocked :true "~   /   BLOCK   +" :false (select bool $@Counter :true "@   /   COUNTER   +" :false "@   /   Hit   +")))
   (`KismetSystemLibrary.PrintString` :`InString` (`KismetStringLibrary.Concat_StrStr` outcome (`KismetStringLibrary.Conv_DoubleToString` $@Dealt)) :`Duration` 0.55 :`Key` "@Hit")))
(event `@Recover`
 (if (>= $@SlipAge 24) (!@ClearDefense))
 (if (and (> $@Move 0) (>= $@Age $@Length)) (!@Guard)))
(event `@Reset`
 (!@Guard)
 (set !@GuardIntent 0)
 (set !@Stunned false)
 (set !@Paired false)
 (set !@Blocked false)
 (set !@Counter false)
 (set !@BreakUntil 0)
 (set !@Counters 0)
 (set !@Blocks 0)
 (set !@NetDamage 0.0)
 (set !@Dealt 0.0)
 (set !@Stamina 100.0)
 (set !@Commits 0)
 (set !@IdleTicks 0)
 (set !@Contact 0)
 (set !@Region 0)
 (set !@Hits 0)
 (set !@Damage 0)
 (set !@LastTick 0)
 (set !@LastMove 0))
""")

# Construction-script components are recreated on load. Bind after construction.
pilot = '/Game/Characters/C001/BP_C001_Fighter'
bind = f"""(event `@BindZones`
 (bind (fighter ok) (cast `{pilot}` $@Fighter :!pure true))
 (if ok
"""
for region in 'Head Torso Body Thigh_l Shin_l Thigh_r Shin_r'.split():
    bind += f'   (set !@{region}Box (`{pilot}.Hurt_{region}` :`self` fighter))\n'
paired('bind',bind+'))')
