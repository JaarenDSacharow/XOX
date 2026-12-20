"""Blender background generator for Ashland Night. All dimensions in cm."""
import random
from math import pi, cos, sin
from pathlib import Path
import bpy
from mathutils import Vector

root = Path(__file__).resolve().parents[2]
work = root / "Tools/ue/out/anim_previews/arena"
work.mkdir(exist_ok=True, parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.scale_length = .01
rng = random.Random(180)
pick, rand = rng.choice, rng.uniform
ink, metal, rim, brick = '100e19','322535','745258','4c252c'
red, pink, gold, lamp = 'ff2219','ff3671','ffad24','fff2ad'
verts, faces, paint = [], [], []
material = bpy.data.materials.new("Ashland")
font = bpy.data.fonts.load("C:/Windows/Fonts/impact.ttf")
side = 1


def face(points, color):
    faces.append(tuple(range(len(verts),len(verts)+len(points))))
    verts.extend((-side*x,-side*y,z) for x,y,z in points)
    paint.append(color)


def finish(name):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.materials.append(material)
    attr = mesh.color_attributes.new(name="Paint", type="BYTE_COLOR", domain="CORNER")
    uv = mesh.uv_layers.new(name="UVMap")
    colors = {k:tuple(n/255 for n in bytes.fromhex(k))+(1,) for k in set(paint)}
    for poly, k in zip(mesh.polygons, paint):
        for j,i in enumerate(poly.loop_indices):
            attr.data[i].color_srgb = colors[k]
            angle = 2*pi*j/poly.loop_total
            uv.data[i].uv = (.5+.49*cos(angle),.5+.49*sin(angle))
    obj = bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    verts.clear()
    faces.clear()
    paint.clear()


def box(x,y,z,w,d,h,col,top=None,shade=None):
    lo = [(x+i*w/2,y+j*d/2,z) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    hi = [(a,b,z+h) for a,b,_ in lo]
    face(hi,top or col)
    face(lo[::-1],shade or col)
    for i in range(4):
        j=(i+1)%4
        face([lo[i],lo[j],hi[j],hi[i]],(shade or col) if i%2 else col)


def rod(a,b,r,col,n=6,highlight=None):
    a,b = Vector(a),Vector(b)
    axis = (b-a).normalized()
    u = axis.cross(Vector((0,0,1)) if abs(axis.z)<.99 else Vector((1,0,0))).normalized()*r
    v = axis.cross(u)
    ring = [u*cos(i*2*pi/n)+v*sin(i*2*pi/n) for i in range(n)]
    for i,t in enumerate(ring):
        j=ring[i-1]
        face([a+j,a+t,b+t,b+j],highlight if highlight and i in (1,2) else col)
    face([a+t for t in ring],col)
    face([b+t for t in ring[::-1]],col)


def sign(text,x,y,z,w,h,col):
    curve=bpy.data.curves.new('Type','FONT')
    curve.body,curve.font,curve.resolution_u=text,font,4
    obj=bpy.data.objects.new('Type',curve)
    scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    mesh=obj.to_mesh()
    pts=[p.co for p in mesh.vertices]
    a,b=min(p.x for p in pts),max(p.x for p in pts)
    l,t=min(p.y for p in pts),max(p.y for p in pts)
    coords=[(x+w*((p.x-a)/(b-a)-.5),y,z+h*((p.y-l)/(t-l)-.5)) for p in pts]
    for poly in mesh.polygons:
        face([coords[i] for i in poly.vertices],col)
    obj.to_mesh_clear()
    bpy.data.objects.remove(obj,do_unlink=True)


def frame(x,y,z,w,h,col,r=3):
    for i in [-1,1]:
        box(x+i*w/2,y,z-h/2,r,3,h,col)
        box(x,y,z+i*h/2,w+r,3,r,col)


def shop(x,w,floors,title,accent):
    y=945
    roof=390+floors*294
    base=pick([brick,'39232d','272034','412b35','4e322f'])
    box(x,y+480,12,w,960,roof,base,metal,ink)
    for z in [346,roof-18,roof+8]:
        box(x,y-8,z,w+8,43,19,metal,rim,ink)
    for i in [-1,1]:
        box(x+i*(w/2-16),y-8,12,32,32,roof,metal,rim,ink)
    for i in range(int(w*.22)):
        box(x+rand(-w/2+22,w/2-22),943,rng.randrange(34,roof//11)*11,rand(8,27),2,8,
            pick(['35202a','2b1b28','5c3030']))
    for row in range(floors):
        z=446+294*row
        count=int(w/178)
        for i in range(count):
            k=x+w*((i+.5)/count-.5)
            box(k,931,z-12,112,23,190,ink)
            glass=pick(['171326','171326','151629','271d29','95401f','ffae43','5a2735'])
            box(k,918,z,88,4,162,glass)
            for t in [80,145]:
                box(k,911,z+t,93,6,7,ink)
            box(k,912,z,6,5,162,ink)
            box(k,910,z-15,125,39,11,metal,rim)
            if rng.random()<.26:
                box(k,889,z,81,58,46,metal,rim,ink)
                for j in range(4):
                    box(k,859,z+7+j*8,65,3,4,ink)
    if floors>=2:
        for row in range(floors):
            z=412+294*row
            box(x,840,z,367,143,11,ink,rim)
            for j in range(-9,10):
                box(x+j*20,770,z,3,4,94,ink)
            box(x,770,z+91,370,8,6,metal,rim)
            if row:
                for j in range(15):
                    box(x-145+j*20,813,z-290+j*20,24,80,5,metal)
                for dz in [0,74]:
                    rod((x-150,766,z-290+dz),(x+150,766,z+dz),4,ink)
    box(x,911,18,w-70,44,247,ink)
    if title in ('NIGHT OWL','LIQUOR','DELI'):
        for k in range(5):
            dx=x+(k-2)*(w-100)/5
            box(dx,885,56,(w-100)/5-8,4,183,pick(['f88929','ffbc40','94351f']))
            for j in range(5):
                box(dx,881,178+j*12,(w-100)/5-8,2,6,'903222')
            for j in range(4):
                box(dx,881,70+j*24,(w-100)/5-8,4,5,metal)
                for m in range(6):
                    box(dx+(m-2.5)*15,878,75+j*24,11,6,rand(8,20),pick([ink,brick,'a44723']))
        box(x,871,17,112,18,224,ink)
        box(x,860,60,92,4,157,'844128')
        frame(x-178,865,151,120,54,pink)
        sign('OPEN',x-178,861,151,98,35,lamp)
        box(x,827,244,w-22,202,24,accent,brick,ink)
        box(x,721,243,w-20,9,5,lamp)
    else:
        for i in range(22):
            box(x,882,22+i*11,w-103,14,9,metal,rim,ink)
        for i in [-1,1]:
            box(x+i*w*.32,862,15,21,19,245,ink)
        sign('NO PARKING',x,870,184,168,25,'b48665')
        for j in range(3):
            k=x+rand(-w*.34,w*.34)
            box(k,869,66,36,3,54,'ad8663')
            box(k,866,80,32,3,23,brick)
    box(x,870,267,w-54,57,80,ink,metal)
    frame(x,834,307,w-76,72,accent)
    sign(title,x,828,307,min(w-112,len(title)*46),52,accent)
    for k in [x-w*.42,x+w*.42]:
        rod((k,816,16),(k,816,109),8,metal,8,'ae592d')
    for i in range(3):
        box(x+rand(-w*.3,w*.3),1100,roof,91,102,rand(50,151),ink)


def streetlight(x):
    rod((x,666,12),(x,666,510),8,ink,10,rim)
    rod((x,666,12),(x,666,79),17,metal,10,rim)
    path=[(x,666,504),(x,662,537),(x,642,559),(x,611,571),(x,461,571)]
    for a,b in zip(path,path[1:]):
        rod(a,b,5,metal,8,'bc7551')
    box(x,429,554,47,109,21,ink,rim)
    box(x,426,547,43,98,9,lamp)
    box(x,646,285,59,8,85,ink)
    frame(x,640,327,54,80,'b46741')
    sign('P',x,636,328,24,47,'c58558')
    rod((x-23,634,304),(x+23,634,351),3,red)


def sedan(x,y):
    box(x,y,19,457,178,56,'261b2a','79403b',ink)
    box(x,y,67,440,179,15,'542739','9c4431',ink)
    for i in [-1,1]:
        face([(x-164,y+i*86,82),(x+140,y+i*86,82),(x+70,y+i*68,147),(x-109,y+i*68,147)],'181929')
        rod((x-24,y+i*86,82),(x-24,y+i*68,147),6,ink)
        for a,b in [(-164,-109),(140,70)]:
            rod((x+a,y+i*86,82),(x+b,y+i*68,147),5,metal)
        for j in [-1,1]:
            k=x+143*j
            rod((k,y+i*76,35),(k,y+i*96,35),36,ink,16)
            rod((k,y+i*96,35),(k,y+i*97,35),20,metal,12,rim)
            box(x+j*224,y+i*67,51,13,42,18,red if j<0 else gold)
    for a,b in [(-164,-109),(140,70)]:
        face([(x+a,y-86,82),(x+a,y+86,82),(x+b,y+68,147),(x+b,y-68,147)],metal)
    box(x-19,y,145,187,142,7,brick,rim)
    box(x,y,1,467,193,1,ink)


box(0,0,-12,16000,1260,12,'3b2c32')
for i in range(110):
    x=rand(-2900,2900)
    y=rand(-610,610)
    if abs(y)>400 or abs(x)>660:
        box(x,y,1,rand(4,29),rand(3,12),.35,pick([rim,ink,metal,'ae7754']))
finish("Pavement")
for side in [1,-1]:
    for i in range(-39,40):
        x=i*170
        box(x,809,0,168,357,14,metal,pick(['45353a','372e3c','302637']))
        box(x,643,0,169,25,15,'6e4743','975443')
    for x,w,h,title,col in [(-1600,930,3,'MOTOR INN',red),(-762,740,2,'LIQUOR',gold),
                             (90,760,1,'ASHLAND AUTO',red),(880,810,3,'NIGHT OWL',gold),
                             (1760,940,2,'PAWN',pink),(2710,950,3,'LAUNDRY',lamp),
                             (-2550,940,2,'DELI',red)]:
        reverse={'LIQUOR':'DELI','NIGHT OWL':'LIQUOR','ASHLAND AUTO':'WEST END TIRES',
                 'MOTOR INN':'STORAGE','PAWN':'CASH LOANS','LAUNDRY':'BAIL BONDS','DELI':'MARKET'}
        shop(x,w,h,title if side==1 else reverse[title],col)
        finish(f"Block_{side}_{x}")
    x=-1074 if side==1 else 1640
    box(x,729,350,133,75,533,brick,metal)
    frame(x,686,617,125,522,red,7)
    for j,char in enumerate("MOTEL" if side==1 else "LOANS"):
        sign(char,x,679,803-j*94,65,72,pink)
    box(x,679,281,202,33,65,ink)
    sign('VACANCY' if side==1 else '24 HOURS',x,658,313,177,38,gold)
    # Cast iron water tank, service poles and sagging overhead wiring.
    for i in [-1,1]:
        rod((i*80+103,1060,674),(i*80+103,1060,866),8,ink)
        rod((i*80+103,1060,674),(-i*80+103,1060,866),5,ink)
    rod((103,1060,849),(103,1060,1090),119,metal,18,brick)
    for z in [856,957,1073]:
        rod((103,1060,z),(103,1060,z+10),123,ink,18)
    for i in range(16):
        face([(103+137*cos(j*pi/8),1060+137*sin(j*pi/8),1091) for j in [i,i+1]]+[(103,1060,1170)],ink)
    for x in [-1880,-260,1360,2980]:
        rod((x,726,12),(x,726,832),14,ink,9,brick)
        box(x,724,780,23,267,13,ink)
        for k in range(4):
            y=620+k*64
            box(x,y,792,15,16,23,metal)
            def wire(t):
                return (x+t*1620,y,805-(118+k*32)*4*t*(1-t))
            for j in range(16):
                rod(wire(j/16),wire((j+1)/16),2,ink,4)
    for x in [-1850,-403,445,1740,2860]:
        streetlight(x)
    for x in [-949,1366,-2270,2350]:
        sedan(x,508)
    for x in [-290,322,1594]:
        box(x,768,26,181,100,112,'213238','615049',ink)
        box(x,768,139,193,111,13,ink,metal)
        for j in range(6):
            box(x-76+30*j,715,35,6,8,92,metal)
        box(x,710,90,54,4,25,'be7b36')
        for i in [-1,1]:
            rod((x+70*i,726,24),(x+70*i,737,24),11,ink)
    finish(f"Street_{side}")
    for i in range(55):
        x,y=rand(-7200,7200),rand(2000,5850)
        w,h=rand(330,950),rand(620,3350)
        box(x,y+375,0,w,750,h,pick(['24182c','201a30','16132a']),ink,ink)
        if i%3==0:
            rod((x,y+40,h),(x,y+40,h+180),7,ink)
            box(x,y+40,h+180,16,16,17,red)
        for j in range(int(h/121)):
            for k in range(int(w/98)):
                if rng.random()<.29:
                    box(x-w/2+58+98*k,y-5,121*j,53,8,57,pick(['753131','673445','e85124','ff942a','533453']))
    for i in [-1,1]:
        box(i*5100,1300,0,1500,1540,1290,metal,ink,brick)
    finish(f"Skyline_{side}")
    # The avenue continues past two suspended junction lights to a distant block.
    for x in [1960,3560]:
        rod((x,-935,703),(x,0,540),3,ink)
        rod((x,0,540),(x,935,703),3,ink)
        for y in [-214,214]:
            box(x,y,419,56,50,161,ink,metal)
            for i in range(3):
                z=450+i*51
                rod((x-31,y,z),(x-35,y,z),19,red if i==2 else '382122',12)
                rod((x+31,y,z),(x+35,y,z),19,red if i==2 else '382122',12)
    for i in range(18):
        x,y=rand(5800,7500),rand(-3700,3700)
        h=rand(560,2510)
        box(x+255,y,0,510,600,h,'302439',ink,'23192e')
        for j in range(int(h/102)):
            for k in range(6):
                if rng.random()<.46:
                    box(x-3,y-245+k*98,102*j+20,5,58,57,pick(['ff7f2b','ec4225','622c3e','bf6849']))
    for i in range(8):
        x=3400+268*i
        for y in [-598,598]:
            rod((x,y,0),(x,y,380),6,ink)
            box(x,y,380,50,43,31,gold if i%3 else red)
    finish(f"Junction_{side}")

box(0,0,-130,17000,16000,6200,'361831')
finish("Sky")
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        area.spaces.active.shading.color_type='VERTEX'
        area.spaces.active.region_3d.view_distance=2600
        area.spaces.active.clip_end=30000
bpy.ops.wm.save_as_mainfile(filepath=str(work/'Ashland.blend'))
bpy.ops.export_scene.fbx(filepath=str(root/'ArtSource/Arena/Dev/SM_XOX_Ashland.fbx'),
                         object_types={'MESH'},colors_type='LINEAR',mesh_smooth_type='FACE',
                         apply_unit_scale=True,axis_forward='-Z',axis_up='Y')
