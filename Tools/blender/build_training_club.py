"""Blender background generator for Training Club. All dimensions in cm."""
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
ink, metal, rim, dark = '151522','495060','a8acb0','272938'
red, gold, cream, lamp = 'b11b36','db9656','f2e6cc','fffced'
wall, grey, steel = 'aba79c','767982','626673'
verts, faces, paint = [], [], []
material = bpy.data.materials.new("TrainingClub")
font = bpy.data.fonts.load("C:/Windows/Fonts/impact.ttf")
turn = 0


def face(points, color):
    faces.append(tuple(range(len(verts),len(verts)+len(points))))
    c,s=cos(turn),sin(turn)
    verts.extend((-c*x+s*y,-s*x-c*y,z) for x,y,z in points)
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


def sign(text,x,y,z,w,h,col,flat=False):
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
    if flat:
        coords=[(i,y+k-z,z) for i,_,k in coords]
    for poly in mesh.polygons:
        face([coords[i] for i in poly.vertices],col)
    obj.to_mesh_clear()
    bpy.data.objects.remove(obj,do_unlink=True)


def frame(x,y,z,w,h,col,r=3):
    for i in [-1,1]:
        box(x+i*w/2,y,z-h/2,r,3,h,col)
        box(x,y,z+i*h/2,w+r,3,r,col)


def vertical(x,y,z,h,r,col,n=16):
    rod((x,y,z),(x,y,z+h),r,col,n)


def shadow(x,y,z,w,d,col):
    face([(x+w*cos(i*pi/12),y+d*sin(i*pi/12),z) for i in range(24)],col)


def logo(x,y,z,size,flat=False):
    # Slanted Xs flank a squared O.
    for side in [-1,1]:
        for slope in [-1,1]:
            points=[]
            for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]:
                u=x+size*(side*.94+.155*a+.35*slope*b+.09*b)
                v=size*.52*b
                points.append((u,y+v,z) if flat else (u,y,z+v))
            face(points,cream)
    sign('O',x,y,z,.75*size,1.04*size,red if flat else cream,flat)


# Raised square ring with canvas edging, corner steps and seam tape.
box(0,0,-48,688,688,47,ink,metal)
box(0,0,-2,690,690,2,'333342')
logo(0,4,.15,58,True)
sign('F I G H T   C L U B',0,-42,.16,123,12,cream,True)
for side in [-1,1]:
    box(112*side,0,.12,4,58,.08,red if side<0 else cream)
    for y in [-29,29]:
        box(116*side,y,.12,12,3,.08,red if side<0 else cream)
for k in range(4):
    turn=k*pi/2
    box(0,333,.1,662,1.5,.15,grey)
    box(0,345,-10,689,1,4,red)
    box(0,345,-43,688,1,2,rim)
    vertical(317,317,-46,205,8,ink)
    vertical(317,317,158,3,8.5,steel)
    pad=[ink,cream,red,ink][k]
    for h in [39,69,99,129]:
        for j in range(12):
            def p(i):
                return (-300+i*50,300,h-2.4*(1-((i-6)/6)**2))
            rod(p(j),p(j+1),2.15,gold,10,'facb86')
        for side in [-1,1]:
            rod((side*273,300,h),(side*317,317,h),3.8,ink,10)
            rod((side*263,300,h),(side*274,300,h),2.45,'885235',10)
        for pos in [-215,-82,82,215]:
            for j in [-2,0,2]:
                rod((pos+j-1,300,h-2.4*(1-(pos/300)**2)),
                    (pos+j,300,h-2.4*(1-(pos/300)**2)),2.35,'91512b',10)
    for pos in [-146,146]:
        box(pos,300,36,4,5,93,'6b412e')
    # Face the long pad toward the middle, with dark piping around its edge.
    turn-=pi/4
    box(0,418,22,34,22,126,ink)
    box(0,415,24,31,20,122,pad)
    for x in [-15,15]:
        vertical(x,407,24,122,2.2,pad)
    sign('XOX',0,403,128,23,9,cream if pad!=cream else ink)
    for z in [33,115,141]:
        box(0,404,z,30,1,1,grey if pad==cream else rim)
    turn=k*pi/2
    if k in (1,3):
        for i in range(3):
            box(197,360+i*30,-48,104,30,36-i*12,ink,steel)
            box(197,375+i*30,-15-i*12,103,2,3,gold)
    finish(f"Ring_{k}")
turn=0

# Enclosing shell and rubber tile paths. All four walls face into the room.
box(0,0,-58,1810,1730,10,'928e89')
box(0,0,326,1810,1730,16,'666370')
for k in range(4):
    turn=k*pi/2
    back=866 if k%2 else 815
    box(0,back+13,-48,1810,26,375,wall,grey)
    box(0,back-1,-48,1760,4,20,metal)
    box(0,back-1,280,1760,4,13,'7c1c32')
    box(0,back-1,301,1760,4,3,red)
    if k!=3:
        for row in range(14):
            z=row*24-29
            box(0,back-1,z,1750,1,1,'89867f')
            for j in range(-17,18):
                box(j*50+(row%2)*25,back-1,z,1,1,24,'939088')
    box(0,608,-48,1050,443,1,'373846')
    finish(f"Shell_{k}")
turn=0
for x in [-460,430]:
    box(x,533,-47,84,93,373,wall,wall,'888886')
    box(x,533,-47,88,97,15,metal)
    box(x,533,291,100,107,35,grey)
    for z in range(1,295,41):
        box(x,533,z,85,94,1.35,'807c78')
    shadow(x,530,-46,91,92,'292835')
for x in range(-810,850,180):
    box(x,0,324,2,1660,2,metal)
for y in range(-800,810,160):
    box(0,y,324,1740,2,2,metal)
for x in [-716,-345,0,345,716]:
    for y in [-655,-210,190,686]:
        vertical(x,y,319,7,17,metal)
        vertical(x,y,317,3,12,lamp)
for y in [-462,400]:
    rod((-861,y,267),(861,y,267),31,'92949f',24,'c7c8c3')
    for x in range(-825,846,62):
        rod((x,y,267),(x+3,y,267),32.5,steel,24)
        rod((x+3,y,267),(x+4,y,267),32.5,rim,24)
    for x in [-650,-350,130,650]:
        box(x,y,267,6,6,59,metal)
    rod((-860,y+63,275),(860,y+63,275),6,red)
for x in [-530,536]:
    for dx in [0,32]:
        rod((x+dx,-812,305),(x+dx,814,305),10,ink,12,steel)
finish("Exposed ducts and downlights")

# Bag bay. Hanging straps, body panels, stitched ends, brand patches.
box(0,805,-46,827,18,328,'91162e')
box(0,790,219,818,10,4,cream)
sign('X O X    /    B O X I N G    C L U B',0,787,246,567,31,cream)
box(0,652,246,817,24,19,ink,metal)
for x in [-336,-171,0,171,336]:
    box(x,652,262,10,10,64,metal)
    rod((x-53,652,260),(x,652,318),4,steel)
    vertical(x,652,209,38,3,ink)
    for a in range(4):
        rod((x,652,215),(x+24*cos(a*pi/2),652+24*sin(a*pi/2),166),2.3,ink)
    vertical(x,652,8,164,25,'b26c36',24)
    vertical(x,652,23,129,25.5,'d39052',24)
    for z in [6,157]:
        vertical(x,652,z,14,26,ink,24)
        vertical(x,652,z+4,1,26.5,cream,24)
    box(x,626,117,28,3,27,ink)
    sign('XOX',x,623,131,23,11,cream)
    for z in [46,68,90]:
        rod((x,626,z),(x,625,z),7,'a25733',16)
        rod((x,625,z),(x,624,z),4,'e6a763',16)
    shadow(x,652,-46.4,52,37,'252533')
finish("Heavy bags")

# City-facing windows on the right wall.
turn=3*pi/2
for i in range(8):
    x=-684+i*192
    box(x,859,-28,188,12,295,ink)
    box(x,850,-16,175,4,271,'1d2d44')
    for j in range(3):
        k=x-59+58*j
        height=rand(70,184)
        box(k,845,-14,59,3,height,'151c30')
        for r in range(1,int(height/19)):
            if pick([True,False]):
                box(k+pick([-14,0,14]),842,19*r-15,9,3,7,pick(['f2bb62','7488a2']))
    for k in [x-92,x+92]:
        box(k,836,-30,8,25,304,steel,rim)
    for z in [9,204]:
        box(x,836,z,187,17,6,metal)
    for j in range(2):
        rod((x-82+27*j,836,111),(x-12+27*j,836,197),2,'3d465b')
finish("City windows")

# Champions wall, weight bench, dumbbell rack, lockers and framed posters.
turn=pi/2
box(0,852,57,545,20,201,red)
logo(0,837,170,98)
sign('TRAINING   CLUB',0,836,96,236,22,cream)
for x in [-644,-512,-380,374,505,636]:
    frame(x,849,156,104,148,ink,8)
    box(x,852,84,99,6,144,cream)
    box(x,847,107,85,2,95,pick([red,metal,ink]))
    sign('BOUT',x,842,183,77,23,cream)
    sign('XOX',x,842,96,59,12,ink)
    for j in [-1,1]:
        rod((x+18*j,843,131),(x-18*j,843,161),5,gold)
for row in range(2):
    z=10+42*row
    box(0,723,z,354,40,7,metal,rim)
    for j in range(10):
        x=j*34-153
        rod((x,699,z+17),(x,747,z+17),3,rim)
        for y in [701,735]:
            rod((x,y,z+17),(x,y+11,z+17),12,ink,10,metal)
for x in [-151,151]:
    box(x,723,-47,11,41,108,metal)
for x in [-73,73]:
    box(x,572,-47,11,46,43,metal)
box(0,572,-4,183,51,12,ink,metal)
finish("Weights and posters")
turn=pi
for x in range(-702,714,54):
    col = red if abs(x)<167 else '535766'
    box(x,759,-47,52,101,214,col,grey,ink)
    for i in range(4):
        box(x,707,136+i*5,32,3,2,ink)
    box(x-15,705,49,5,5,26,rim)
for x in [-437,437]:
    box(x,587,-8,286,44,6,'985333',gold)
    for j in [-100,100]:
        box(x+j,587,-46,7,42,40,metal)
finish("Locker wall")
turn=0
for x in [-638,640]:
    box(x,799,45,244,24,157,ink)
    frame(x,782,124,237,148,steel)
    sign('ROUND',x,778,174,148,21,cream)
    sign('03:00',x,777,116,198,64,'ff3b32')
    for j in [-1,1]:
        box(x+j*96,778,174,11,3,11,red)
    box(x,781,66,180,3,3,red)
finish("Round clocks")
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        area.spaces.active.shading.color_type='VERTEX'
        area.spaces.active.region_3d.view_distance=1100
        area.spaces.active.clip_end=5000
bpy.ops.wm.save_as_mainfile(filepath=str(work/'TrainingClub.blend'))
bpy.ops.export_scene.fbx(filepath=str(root/'ArtSource/Arena/Dev/SM_XOX_TrainingClub.fbx'),
                         object_types={'MESH'},colors_type='LINEAR',mesh_smooth_type='FACE',
                         apply_unit_scale=True,axis_forward='-Z',axis_up='Y')
