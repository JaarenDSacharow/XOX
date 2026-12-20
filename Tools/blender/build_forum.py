"""Blender background script. Build the Forum in cm around the RigGym origin.

Run from repo root with --factory-startup --background --python Tools/blender/build_forum.py.
The local blend holds editable sections. Export combines them into two material slots.
"""
from math import cos, sin, pi, tan
from pathlib import Path
import bpy
from mathutils import Vector

root = Path(__file__).resolve().parents[2]
out = root / "ArtSource/Arena/Dev"
work = root / "Tools/ue/out/anim_previews/arena"
work.mkdir(exist_ok=True, parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.scale_length = .01
black, steel, wall, edge = "090e21", "2e3956", "141c34", "667697"
white, red, blue = "ebfaff", "ff2759", "13ccfa"
half = tan(pi / 8)
verts, faces, colors, screens = [], [], [], []
shell = bpy.data.materials.new("Forum")
board = bpy.data.materials.new("Board")


def section(name):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(shell)
    mesh.materials.append(board)
    attr = mesh.color_attributes.new(name="Paint", type="BYTE_COLOR", domain="CORNER")
    uv = mesh.uv_layers.new(name="UVMap")
    cache = {col: tuple(v / 255 for v in bytes.fromhex(col)) + (1,) for col in set(colors)}
    for poly, col in zip(mesh.polygons, colors):
        for i in poly.loop_indices:
            attr.data[i].color_srgb = cache[col]
    for idx in screens:
        poly = mesh.polygons[idx]
        poly.material_index = 1
        for i, point in zip(poly.loop_indices, [(.84,.06),(.16,.06),(.16,.99),(.84,.99)]):
            uv.data[i].uv = point
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    for buf in (verts, faces, colors, screens):
        buf.clear()


def face(points, col):
    faces.append(tuple(range(len(verts),len(verts)+len(points))))
    verts.extend((c*x-s*y, s*x+c*y, z) for x,y,z in points)
    colors.append(col)


def box(x,y,z,w,d,h,col,top=None,side=None):
    # Flat bands of light on the top and sides give the seats a cel silhouette.
    a,b,l,r = x-w/2,x+w/2,y-d/2,y+d/2
    base = [(a,l,z),(b,l,z),(b,r,z),(a,r,z)]
    lid = [(i,j,z+h) for i,j,_ in base]
    face(lid,top or col)
    face(base[::-1],black)
    for i in range(4):
        j=(i+1)%4
        face([base[i],base[j],lid[j],lid[i]], (side or col) if i%2 else col)


def band(y,z,h,col):
    x = y*half
    face([(-x,y,z),(x,y,z),(x,y,z+h),(-x,y,z+h)],col)


def strip(y,end,z,col):
    a,b=y*half,end*half
    face([(-a,y,z),(a,y,z),(b,end,z),(-b,end,z)],col)


def beam(start,end,size,col):
    a,b=Vector(start),Vector(end)
    axis=(b-a).normalized()
    u=axis.cross(Vector((0,0,1)) if abs(axis.z)<.95 else Vector((1,0,0))).normalized()*size/2
    v=axis.cross(u)
    corners=[-u-v,u-v,u+v,-u+v]
    for i,j in zip(corners,corners[1:]+corners[:1]):
        face([a+i,a+j,b+j,b+i],col)


def seat(x,y,z,vip):
    shade,seat_color,rim = (("08224b","15538d","268dcd") if vip
                            else ("430e2c","9c163b","e43254"))
    if not vip and row > 7:
        shade,seat_color,rim = "340e2a","761335","be2448"
    if not vip and row < 3:
        seat_color = "b72343"
    face([(x+i,y+j,z+.45) for i,j in [(-24,-25),(23,-25),(24,28),(-24,28)]],black)
    box(x,y,z,9,10,40,black)
    box(x,y,z+37,43,41,7,shade,seat_color,black)
    # Chamfered back with a light-catching lip.
    profile=[(-21,41),(21,41),(21,73),(16,79),(-16,79),(-21,73)]
    front=[(x+i,y+14+(j-41)*.15,z+j) for i,j in profile]
    back=[(i,k+5,j) for i,k,j in front]
    face(front,seat_color)
    face(back[::-1],shade)
    for i in range(1,6):
        j=(i+1)%6
        face([front[i],back[i],back[j],front[j]],rim if 2<=i<=4 else black)


for sector in range(8):
    c,s=cos(sector*pi/4),sin(sector*pi/4)
    team=red if sector in (1,2,3,4) else blue
    # Apron extension, stepped illuminated plinth and floor markings.
    strip(0,2076,-110,wall)
    for y,z,h,col in [(539.4,-40,25,black),(539.4,-45,5,white),(539.4,-72,27,steel),
                      (539.4,-79,7,team),(539.4,-93,14,black),(555,-110,17,black)]:
        band(y,z,h,col)
    strip(539.4,555,-93,steel)
    for y,w,col in [(585,3,steel),(674,2,edge),(1020,3,steel),(1082,3,team)]:
        strip(y,y+w,-109,col)
    for x in range(-245,246,35):
        box(x,605,-109,20,4,1,steel)
    if sector%2:
        for i in range(5):
            box(0,555+i*29,-110,118,30,80-i*16,black,steel)
            box(0,569+i*29,-33-i*16,115,2,3,edge)
    else:
        for row in range(4):
            for i in range(11):
                seat((i-5)*52,727+row*78,-109,True)
    section(f"Floor_{sector}")

    # Two banks per sector, with a centre stair and sloping handrails.
    for row in range(12):
        y,z=1140+row*78,-76+row*39
        # Leave an opening in the riser for the two half-height stair treads.
        for sign in [-1,1]:
            x=sign*y*half
            a=sign*63
            face([(a,y,z-39),(x,y,z-39),(x,y,z),(a,y,z)],steel)
            face([(a,y,z),(x,y,z),(sign*(y+78)*half,y+78,z),(a,y+78,z)],wall)
        for i in range(int((y*half-81)/52)):
            for sign in [-1,1]:
                seat(sign*(104+i*52),y+40,z,False)

        for offset in [0,39]:
            box(0,y+offset+19.5,z+offset/2-39,126,39,19.5,steel,steel)
            for x in [-54,54]:
                box(x,y+offset-1,z+offset/2-23,14,3,4,white)
        for x in [-69,69]:
            if row%2==0:
                box(x,y+3,z,4,4,88,edge)
        # Fascia along outer edges of each bank.
        for sign in [-1,1]:
            x=sign*(y*half-9)
            beam((x,y,z+16),(x+sign*78*half,y+78,z+55),7,steel)
    for x in [-69,69]:
        beam((x,1140,12),(x,2076,480),5,edge)
    section(f"Grandstand_{sector}")

    band(2076,-110,1550,black)
    for x in range(-840,841,60):
        box(x,2060,390,14,26,902,wall,steel,steel)
    for z,h,col in [(450,14,steel),(480,8,team),(500,74,wall),(581,4,edge),
                    (745,12,steel),(1040,20,steel),(1290,10,edge)]:
        band(2032,z,h,col)
    for x in range(-780,781,60):
        for k in range(3):
            beam((x+k*13,2028,518),(x+k*13+23,2028,555),7,team if x%240 else white)
    # Overhead truss, inward-facing lamps and radial roof beams.
    for y,z in [(1950,840),(1100,1100)]:
        width=2*y*half
        for h in [0,94]:
            band(y,z+h,9,edge)
            band(y-50,z+h,9,steel)
        for i in range(12):
            x=width*(i/12-.5)
            beam((x,y,z),(x+width/12,y,z+94),6,steel)
            beam((x,y,z+94),(x+width/12,y,z),6,edge)
        for i in [-1,0,1]:
            for j in range(-2,3):
                x=i*width*.31+j*31
                box(x,y-29,z-39,27,40,35,steel)
                box(x,y-50,z-33,21,2,21,white)
                box(x,y-30,z-40,21,22,2,white)
    strip(0,2076,1380,black)
    beam((240*half,240,1260),(2020*half,2020,1260),26,steel)
    section(f"Roof_{sector}")

    # Suspended octagonal video board. Four portraits alternate with XOX faces.
    band(277,650,241,black)
    for z,h,col in [(653,6,team),(669,4,white),(864,5,team),(882,6,edge)]:
        band(278,z,h,col)
    strip(0,277,650,wall)
    strip(230,249,649,white)
    strip(183,195,649,team)
    if sector%2==0:
        screens.append(len(faces))
        face([(-109,279,680),(109,279,680),(109,279,857),(-109,279,857)],white)
    else:
        for x in [-63,63]:
            for sign in [-1,1]:
                beam((x-26*sign,280,736),(x+26*sign,280,800),14,white)
        for x in [-20,20]:
            box(x,280,736,12,4,64,team)
        for z in [736,788]:
            box(0,280,z,40,4,12,team)
    beam((104,260,890),(104,260,1380),7,steel)
    section(f"Display_{sector}")

bpy.ops.wm.save_as_mainfile(filepath=str(work/"Forum.blend"))
bpy.ops.export_scene.fbx(filepath=str(out/"SM_XOX_Forum.fbx"),object_types={"MESH"},
                         apply_unit_scale=True,axis_forward="-Z",axis_up="Y",
                         colors_type="LINEAR",mesh_smooth_type="FACE")
