"""Original articulated courier and interchangeable clothing. Blender Z up, face -Y."""
from pathlib import Path

import json, sys, math
from io_scene_gltf2.io.exp import meshopt
from math import sin, cos, pi, tau
import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT/"work/map-geometry"))
from PIL import Image, ImageDraw, ImageFilter

OUT=ROOT/"outputs/v9-courier"
OUT.mkdir(exist_ok=True)
MODEL=ROOT/"apps/client/public/assets/models/v9/courier.glb"
bpy.ops.wm.read_factory_settings(use_empty=True)
meshopt.EXP_FILTER_BITS=24

# Hand-drawn surface atlas. Each tile follows a full circumference, front at u=.5.
N=512
atlas=Image.new("RGB",(4*N,4*N))
def tile(i,color):
    global im,d
    im=Image.new("RGB",(N,N),color)
    d=ImageDraw.Draw(im)
    return i

def finish(i):
    # Soft occlusion below hems and under the brim.
    shade=Image.new("L",(1,N))
    shade.putdata([int(255-26*(abs(y-250)/262)**3) for y in range(N)])
    atlas.paste(Image.composite(im,Image.new("RGB",im.size),shade.resize(im.size)),(i%4*N,i//4*N))

def oval(x,y,w,h,fill):
    d.ellipse((x-w,y-h,x+w,y+h),fill=fill)

def band(y,h,color):
    d.rectangle((0,y,511,y+h),color)

def stitch(y,c):
    for x in range(0,512,9):
        d.line((x,y,x+5,y),fill=c,width=2)

def leaf(x,y,c):
    d.ellipse((x-12,y-22,x-1,y-5),fill=c)
    d.ellipse((x+1,y-16,x+14,y-2),fill=c)
    d.line((x-4,y-12,x,y+6),fill=c,width=3)

def panda(x,y,r,squash=1):
    # Narrow details painted on the rounded backpack UV unwrap at a wider
    # screen-space aspect than badges on the shirt.
    w=r*squash
    for sign in (-1,1):
        oval(x+sign*w*.68,y-r*.67,w*.34,r*.36,"#29303a")
    oval(x,y,w,r*.89,"#fff6de")
    for sign in (-1,1):
        q=x+sign*w*.39
        oval(q,y-r*.02,w*.25,r*.31,"#303139")
        oval(q-1,y-r*.08,w*.075,r*.075,"white")
    oval(x,y+r*.17,w*.115,r*.075,"#403236")
    d.arc((x-w*.17,y+r*.13,x+w*.17,y+r*.39),10,170,fill="#514037",width=3)

def line(points,color,width):
    d.line(points,fill=color,width=width,joint="curve")
    for x,y in (points[0],points[-1]):
        oval(x,y,width*.46,width*.46,color)

def fade(x,y,w,h,color,softness):
    mask=Image.new('L',im.size)
    ImageDraw.Draw(mask).ellipse((x-w,y-h,x+w,y+h),fill=255)
    im.paste(color,(0,0,N,N),mask.filter(ImageFilter.GaussianBlur(softness)))

def draw_face(blink):
    # The front of the head occupies only the middle quarter of a wrapped
    # tile. Paint narrow ellipses here for round eyes on the actual cheeks.
    i=tile(15 if blink else 0,"#ffdbb9")
    fade(256,171,127,81,"#e79876",39)
    fade(256,458,137,22,"#f6b591",19)
    hair="#402625"
    band(0,175,hair)
    # Keep the rear hairline continuous across the wrapped UV seam.
    for x in (0,512):
        oval(x,227,123,187,hair)
    for sign in (-1,1):
        side=256+sign*158
        d.rounded_rectangle((side-94,0,side+94,406),radius=42,fill=hair)
        for j in range(7):
            x=256+sign*(81+21*j)
            oval(x,340,23,85+12*sin(j*4),hair)
            line([(x,200),(x-sign*7,302),(x+sign*3,377)],"#492d2a",4)
            line([(x-3,263),(x-6,290)],"#51332e",2)
        for j in range(3):
            x=256+sign*(58+j*6)
            oval(x,215+j*20,11,41+j*10,hair)
        x=256+sign*52
        fade(x,376,13,18,"#fc827e",6)
        fade(x,376,8,9,"#ff7375",4)
        for j in (-5,2,9):
            line([(x+j,373),(x+j-2,382)],"#e16462",2)
        oval(x-2,365,2,3,"#ffe3c6")
        x=256+sign*32
        # Short curved brow and a tiny lifted lash at the outer corner.
        line([(x-8*sign,254),(x-1*sign,249),(x+4*sign,250),(x+9*sign,255)],"#814338",5)
        if blink:
            line([(x+sign*j,326+.085*j*j) for j in range(-14,15)],hair,7)
        else:
            oval(x,318,17.5,48,"#592b29")
            oval(x,318,16,44,"#311e26")
            for j in range(21):
                oval(x,336+j*.57,14-j*.31,26-j*.69,(128+j*5,61+j*5,39+j*2))
            oval(x,313,12.5,34,"#2d1b21")
            line([(x-14,299),(x-11,282),(x-5,273),(x+4,273),(x+10,280),(x+15,297)],hair,4)
            line([(x+15*sign,301),(x+19*sign,296)],hair,3)
            oval(x-5.4,296,6.1,14.5,"#fffdf8")
            oval(x+7,321,3.15,6,"#fff6ec")
            oval(x-3,353,3,3,"#ffdba2")
    # A small open smile, tongue and a softly shaded button nose.
    fade(256,351,4,4,"#f29575",2)
    oval(255,349,1.5,2,"#fff4cb")
    oval(256,380,10,15,"#702f30")
    d.rectangle((245,362,267,372),fill="#ffdbb9")
    oval(256,388,6.5,5,"#fc8581")
    line([(246,372),(251,375),(260,375),(266,371)],"#632f2e",4)
    # Broken fringe, shaped to leave both eyebrows readable under the brim.
    for x,y,rx,ry in [(192,180,15,96),(207,169,14,75),(221,165,14,57),
                     (238,159,17,73),(255,155,12,55),(271,156,14,66),
                     (289,150,16,78),(304,168,12,70),(317,181,12,91)]:
        oval(x,y,rx+1,ry+5,"#d88f6f")
        oval(x,y,rx+1,ry,hair)
        d.arc((x-rx+2,y-ry,x+rx-1,y+ry-6),26,96,fill="#55312a",width=4)
    finish(i)

draw_face(False)
draw_face(True)
for i,color,edge in [(1,"#1d6866","#153d43"),(2,"#be6041","#6f3b3d"),(3,"#fff4dd","#463331")]:
    tile(i,color)
    if i==1:
        band(404,38,"#e9e2cb")
        for u in (16,460,75,399):
            d.rounded_rectangle((u,274,u+36,306),12,fill=edge)
        d.rounded_rectangle((235,272,277,385),12,fill="#f9edcd")
        leaf(256,343,"#286658")
    elif i==2:
        for x in range(0,513,85):
            d.line((x,0,x,512),fill="#a64d36",width=3)
        stitch(465,"#f2b88e")
        d.rounded_rectangle((234,252,278,365),18,fill="#ffefd1")
        leaf(256,326,"#b14e37")
    else:
        # Split the panda patches into tapered bean shapes. A seam,
        # knitted edge and the rear seedling badge wrap around the cap.
        for x in (126,386):
            d.line((x,0,x,424),fill="#e0cbb6",width=3)
        for sign in (-1,1):
            x=256+sign*31
            for j in range(10):
                oval(x+sign*j,240+6*j,14,44,"#29222a")
            oval(x,256,10,25,"#221c22")
            oval(x-3,243,4,10,"#fffbee")
            oval(x+3,271,2,4,"#feebce")
            fade(x+sign*17,362,10,17,"#ffa6a2",6)
        oval(256,315,7,12,"#36262a")
        oval(254,311,2,3,"#826859")
        line([(256,321),(256,339)],"#36262a",3)
        for x in (249,256):
            d.arc((x,322,x+7,345),0,180,fill="#36262a",width=3)
        for x in (0,512):
            d.rounded_rectangle((x-18,315,x+18,412),12,fill="#dc8a43")
            d.rounded_rectangle((x-16,319,x+16,408),10,fill="#f5b95d")
            leaf(x,380,"#335347")
        band(422,15,"#e5d1bf")
        stitch(437,"#bda48d")
    band(478,33,edge)
    finish(i)
for i,color,trim in [(4,"#df752e","#214846"),(5,"#6fa992","#174c43"),(6,"#fbefdb","#284762")]:
    tile(i,color)
    band(460,52,trim)
    stitch(452,"#fff3cd")
    if i==4:
        band(117,42,trim)
        band(133,12,"#ffdca1")
        d.rectangle((252,12,260,480),fill=trim)
        for x in (189,283):
            d.rounded_rectangle((x,254,x+40,381),8,fill="#b5562c")
            d.rounded_rectangle((x,262,x+40,377),8,fill="#d86e2c")
        leaf(296,212,"#fff5dc")
    if i==5:
        d.rounded_rectangle((205,290,307,434),18,fill="#4b8c77")
        d.rounded_rectangle((208,296,304,430),16,fill="#65a08b")
        for x in (241,271):
            d.line((x,22,x,192),fill="#efebd2",width=4)
            oval(x,192,4,9,trim)
        panda(256,246,22)
    if i==6:
        for j in range(110,428,54): band(j,22,"#396082")
        d.polygon([(201,0),(311,0),(256,150)],fill=trim)
        d.polygon([(237,37),(275,37),(257,143)],fill="#cb5d43")
    # Keep the centre zip and badges off both sleeve UV islands.
    for a in (0,407):
        d.rectangle((a,0,a+104,511),fill=color)
        for y in ([157,208] if i==4 else [174] if i==5 else [135,200,265,330]):
            d.rectangle((a,y,a+104,y+21),fill=trim)
        if i==4:
            d.rectangle((a,180,a+104,203),fill="#ffe8c0")
        d.rectangle((a,447,a+104,511),fill=trim)
        d.rectangle((a,436,a+104,443),fill="#e8d8b4")
    finish(i)
for i,c,edge in [(7,"#2d4054","#172734"),(8,"#b89269","#77553e"),(9,"#577994","#2e4e70")]:
    tile(i,c)
    for x in (113,383):
        d.line((x,0,x,512),fill=edge,width=5)
        if i==8:
            d.rounded_rectangle((x-46,138,x+46,360),8,fill=edge)
            d.rounded_rectangle((x-41,146,x+41,350),8,fill="#c29a72")
            d.rectangle((x-46,136,x+46,198),fill="#977050")
            oval(x,175,6,9,"#dbb28a")
    band(400,42,edge)
    band(442,70,"#faebca")
    band(455,12,"#dca073")
    stitch(464,"#d3c09a")
    finish(i)
for i,c,trim in [(10,"#e2913a","#303e40"),(11,"#e9d8b7","#77493a"),(12,"#527c6c","#243f40")]:
    tile(i,c)
    band(16,75,trim)
    band(462,50,trim)
    for x in (181,315): d.rectangle((x,0,x+16,512),fill=trim)
    if i==10:
        band(337,45,"#f7e9c8")
        band(347,10,"#efae4d")
        d.rounded_rectangle((205,101,307,308),14,fill="#ac5827")
        d.rounded_rectangle((207,104,305,297),14,fill="#ffe7bc")
        panda(256,221,47,.58)
        leaf(256,161,"#41745a")
        for x in (158,354):
            d.rounded_rectangle((x-9,201,x+9,288),6,fill="#4c342a")
            d.rounded_rectangle((x-7,206,x+7,255),6,fill="#f7bd72")
        stitch(410,"#ffe2b4")
    elif i==11:
        panda(256,261,66,.68)
    else:
        d.rounded_rectangle((209,227,303,430),12,fill=trim)
        d.rounded_rectangle((211,240,301,425),12,fill="#709982")
        d.rectangle((246,76,266,277),fill="#b16b44")
        oval(256,260,6,12,"#f3db9c")
    finish(i)
tile(13,"#f9edda")
band(370,44,"#234740")
band(425,87,"#d4b58f")
for x in (128,384):
    d.polygon([(x-50,112),(x+40,240),(x+64,157),(x+48,278),(x-64,191)],fill="#c46740")
for y in (100,163,226):
    d.rounded_rectangle((226,y,286,y+16),6,fill="#c2ad8c")
finish(13)
tile(14,"#27353b")
# Isolate the ear lining above the UV islands shared by gloves and straps.
# Both ears use the same centered lining with a solid rim and crown.
oval(256,143,43,77,"#373734")
oval(256,146,34,65,"#5a4844")
fade(256,159,24,45,"#88675d",8)
finish(14)
atlas.save(OUT/"courier.png",optimize=True)

material=bpy.data.materials.new("RongchengCourier")
tree=material.node_tree
tex=tree.nodes.new("ShaderNodeTexImage")
tex.image=bpy.data.images.load(str(OUT/"courier.png"))
shader=tree.nodes.get("Principled BSDF")
tree.links.new(tex.outputs["Color"],shader.inputs["Base Color"])
shader.inputs["Roughness"].default_value=.59
shader.inputs["Specular IOR Level"].default_value=.29

def joint(name,xyz,parent=None):
    obj=bpy.data.objects.new(name,None)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent=parent
    obj.location=Vector((xyz[0],-xyz[2],xyz[1]))-(origins[parent] if parent else Vector())
    origins[obj]=Vector((xyz[0],-xyz[2],xyz[1]))
    return obj

origins={}
stats={}
class Part:
    def __init__(self,name,parent):
        self.name,self.parent=name,parent
        self.verts,self.faces,self.coords=[],[],[]

    def section(self,mat,rings,n=10,shape=1,back=False,uv=None,cap=True,patch=None):
        # y, half width, half depth, z, x, optional v. Rounded superellipses
        # give packs a different cut from the sleeves and the cheeks.
        start=len(self.verts)
        signed=lambda q: math.copysign(abs(q)**shape,q)
        vs=[]
        for j,(y,w,b,z,x,*v) in enumerate(rings):
            vs.append(v[0] if v else 1-j/(len(rings)-1))
            for k in range(n):
                t=k*tau/n+(0 if back else pi)
                self.verts.append(Vector((x+signed(sin(t))*w,-z-signed(cos(t))*b,y))-origins[self.parent])
        def point(u,v):
            if uv: u,v=uv
            if patch:
                u=patch[0]+u*patch[2]
                v=patch[1]+v*patch[3]
            return ((mat%4+.008+.984*u)/4,1-(mat//4+.008+.984*v)/4)
        for j in range(len(rings)-1):
            for k in range(n):
                a=start+j*n+k
                b=start+j*n+(k+1)%n
                self.faces.append((a,b,b+n,a+n))
                self.coords.extend([point(k/n,vs[j]),point((k+1)/n,vs[j]),
                                    point((k+1)/n,vs[j+1]),point(k/n,vs[j+1])])
        if cap:
            for j in (0,len(rings)-1):
                if (j==0 and cap=="top") or (j!=0 and cap=="bottom"): continue
                cap_ring=[start+j*n+k for k in range(n)]
                self.faces.append(tuple(cap_ring if j else reversed(cap_ring)))
                self.coords.extend([point(.08,vs[j])]*n)

    def emit(self):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.verts,[],self.faces)
        mesh.materials.append(material)
        layer=mesh.uv_layers.new(name="CourierAtlas")
        layer.uv.foreach_set("vector",[v for uv in self.coords for v in uv])
        for p in mesh.polygons: p.use_smooth=len(p.vertices)==4
        mesh.update()
        obj=bpy.data.objects.new(self.name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent=self.parent
        stats[self.name]=len(mesh.loop_triangles)
        return obj

root=joint("courier",(0,0,0))
body=joint("chest",(0,.545,0),root)
head=joint("head",(0,.924,0),body)
# The jaw turns under the cheek in a short arc. The cranium, ear and
# hairline are shaped independently of the neck pivot and hand IK.
face=Part("cheeks",head)
face.section(0,[(.848,.068,.085,.036,0,.986),(.864,.132,.145,.039,0,.924),
                (.901,.198,.186,.041,0,.86),(.953,.229,.207,.038,0,.765),
                (1.025,.238,.218,.034,0,.62),(1.104,.231,.214,.024,0,.444),
                (1.173,.209,.202,.018,0,.277),(1.25,.133,.144,.009,0,.055)],20,.99,cap='bottom')
for s in (-1,1):
    face.section(0,[(.926,.013,.017,.027,s*.213),(.943,.024,.031,.026,s*.218),
                     (.979,.027,.036,.024,s*.218),(1.012,.01,.014,.018,s*.218)],
                 8,uv=(.447,.865),cap=False)
    # A tapered side lock in front of each ear.
    face.section(0,[(.96,.008,.01,.121,s*.198),(1.021,.022,.037,.119,s*.206),
                   (1.155,.034,.046,.117,s*.188)],7,uv=(.23,.42),cap=False)
face.emit()
for key,mat in [("jade",1),("maple",2),("panda",3)]:
    part=Part("hat_"+key,head)
    if key=="panda":
        part.section(mat,[(1.126,.224,.222,.016,0,1),(1.143,.245,.246,.016,0,.916),
                    (1.182,.25,.255,.015,0,.79),(1.278,.233,.234,.011,0,.455),
                    (1.341,.165,.166,.006,0,.214),(1.362,.064,.069,.006,0,.03)],16,.90)
        for s in (-1,1):
            # Rounded ears with lining on the forward surface.
            part.section(14,[(1.252,.036,.032,.032,.17*s,1),
                (1.296,.073,.059,.036,.174*s,.77),
                (1.35,.067,.057,.035,.18*s,.44),
                (1.383,.047,.037,.032,.18*s,.23),
                (1.4,.018,.016,.03,.178*s,0)],9,
                patch=(.225,.04,.55,.48),cap="top")
    else:
        part.section(mat,[(1.122,.224,.224,.018,0,1),(1.14,.246,.243,.016,0,.91),
                   (1.208,.248,.249,.012,0,.728),(1.311,.217,.218,.009,0,.45),
                   (1.378,.128,.119,.008,0,.14),(1.4,.045,.038,0,0,0)],16,.93)
        part.section(mat,[(1.138,.176,.102,.166,0),(1.148,.203,.127,.166,0),
                    (1.173,.161,.1,.166,0)],12,.79,uv=(.32,.74))
    part.emit()
for key,mat in [("sun",4),("mint",5),("sailor",6)]:
    part=Part("shirt_"+key,body)
    part.section(mat,[(.492,.156,.119,.002,0,1),(.523,.175,.135,.003,0,.89),
                    (.598,.181,.141,.007,0,.7),(.73,.163,.132,.008,0,.38),
                    (.814,.158,.115,.006,0,.167),(.872,.101,.091,.008,0,0)],12,.80)
    if key=="mint":
        part.section(mat,[(.761,.126,.056,-.099,0),(.858,.176,.085,-.094,0),
                          (.909,.14,.065,-.06,0)],8,uv=(.25,.41),cap=False)
    part.emit()
for key,mat in [("box",10),("bear",11),("hike",12)]:
    part=Part("pack_"+key,body)
    w=.172 if key=="box" else .151
    part.section(mat,[(.514,w-.025,.066,-.184,0,1),(.539,w,.094,-.184,0,.91),
                  (.766,w,.094,-.184,0,.215),(.801,w+.007,.106,-.184,0,.17),
                  (.867,w-.015,.08,-.184,0,0)],12,.43 if key=="box" else .68,True)
    if key=="bear":
        for s in (-1,1):
            part.section(14,[(.808,.034,.021,-.218,.097*s),(.862,.043,.028,-.218,.097*s),
                     (.898,.018,.012,-.218,.097*s)],6,uv=(.4,.8))
    if key=="hike":
        part.section(mat,[(.57,.105,.023,-.268,0),(.693,.118,.037,-.268,0),
                          (.716,.098,.03,-.268,0)],8,.48,True)
    for s in (-1,1):
        part.section(14,[(.594,.015,.014,.112,.119*s),(.766,.017,.018,.095,.119*s),
                        (.847,.021,.028,.054,.116*s)],5,uv=(.3,.58),cap="bottom")
    part.emit()
for s,side in [(-1,"left"),(1,"right")]:
    a=s*.184
    arm=joint(side+"Arm",(a,.817,0),body)
    elbow=joint(side+"Elbow",(a,.659,.004),arm)
    for key,mat in [("sun",4),("mint",5),("sailor",6)]:
        upper=Part("shirt_"+key+"_"+side,arm)
        upper.section(mat,[(.633,.057,.061,.003,a,.63),(.675,.066,.070,0,a,.52),
                      (.776,.066,.073,0,a,.26),(.838,.041,.044,0,a-.015*s,.17)],9,
                      patch=(.01,0,.175,1))
        upper.emit()
        lower=Part("shirt_"+key+"_"+side+"Cuff",elbow)
        lower.section(mat,[(.516,.048,.048,.012,a,.99),(.546,.052,.053,.01,a,.88),
                        (.562,.061,.063,.007,a,.83),(.679,.058,.060,.003,a,.54)],9,
                        patch=(.01,0,.175,1),cap="bottom")
        lower.emit()
    hand=Part(side+"Glove",elbow)
    hand.section(14,[(.438,.025,.026,.032,a),(.47,.052,.057,.024,a),
                    (.509,.048,.049,.015,a),(.529,.04,.04,.013,a)],8,patch=(.1,.72,.19,.24),cap="bottom")
    hand.section(14,[(.46,.009,.012,.067,a-.033*s),(.498,.023,.019,.061,a-.035*s),
                    (.51,.01,.012,.047,a-.025*s)],5,uv=(.12,.7),cap=False)
    hand.emit()
    x=s*.084
    hip=joint(side+"Leg",(x,.533,0),root)
    knee=joint(side+"Knee",(x,.302,.006),hip)
    ankle=joint(side+"Ankle",(x,.105,0),knee)
    for key,mat in [("ink",7),("sand",8),("denim",9)]:
        part=Part("pants_"+key+"_"+side,hip)
        w=.085 if key!="sand" else .09
        part.section(mat,[(.274,.076,.080,.008,x,.65),(.332,w,.092,.008,x,.48),(.48,.082,.094,0,x,.15),
                        (.556,.072,.088,0,x,0)],9,.85,cap="bottom")
        part.emit()
        part=Part("pants_"+key+"_"+side+"Hem",knee)
        part.section(mat,[(.101,.055,.052,0,x,.994),(.163,.058,.064,-.005,x,.82),
                          (.194,.074,.076,-.004,x,.77),(.319,.076,.08,.008,x,.64)],9,.87,cap="bottom")
        part.emit()
    shoe=Part(side+"Sneaker",ankle)
    shoe.section(13,[(0,.078,.131,.043,x,1),(.036,.084,.14,.043,x,.765),
                   (.089,.081,.123,.038,x,.53),(.128,.065,.08,.003,x,0)],10,.72)
    shoe.emit()

bpy.context.view_layer.update()
groups=("hat","shirt","pants","pack")
common=sum(v for name,v in stats.items() if name.split("_")[0] not in groups)
variants={}
for key in groups:
    variants[key]={}
    for name,count in stats.items():
        if name.startswith(key+"_"):
            option=name.split("_")[1]
            variants[key][option]=variants[key].get(option,0)+count
max_tris=common+sum(max(options.values()) for options in variants.values())
points=[obj.matrix_world @ v.co for obj in bpy.context.scene.objects if obj.type=="MESH" for v in obj.data.vertices]
low=Vector(min(p[i] for p in points) for i in range(3))
high=Vector(max(p[i] for p in points) for i in range(3))
print("Candidate", max_tris,common,variants,list(high-low),list(high+low),flush=True)
assert max_tris<=2000 and .4<=high.x-low.x<=.5 and abs(low.z)<.001 and abs(high.z-1.4)<.001
assert abs(high.y+low.y)<.03
report=dict(dimensions=list(high-low),maxVisibleTriangles=max_tris,common=common,variants=variants,
            allVariantsTriangles=sum(stats.values()),atlasPixels=atlas.size)
print(report)
(OUT/"audit.json").write_text(json.dumps(report,indent=2),encoding="utf8")
tex.image.pack()
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"courier.blend"),compress=True)
bpy.ops.export_scene.gltf(filepath=str(MODEL),export_format="GLB",export_yup=True,export_animations=False,
                          export_meshopt_compression_enable=True,export_meshopt_extension="EXT_meshopt_compression",
                          export_copyright="RongchengOnline original courier and outfit atlas")

# Build the independent scooter via build-v9-scooter.py.
print("Courier GLB:",MODEL.stat().st_size,"bytes")
