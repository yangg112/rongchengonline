"""Original articulated courier and interchangeable clothing. Blender Z up, face -Y."""
from pathlib import Path
import importlib.util
import json, sys, math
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

def panda(x,y,r):
    for sign in (-1,1):
        oval(x+sign*r*.68,y-r*.67,r*.34,r*.36,"#29303a")
    oval(x,y,r,r*.89,"#fff6de")
    for sign in (-1,1):
        q=x+sign*r*.39
        oval(q,y-r*.02,r*.25,r*.31,"#303139")
        oval(q-1,y-r*.08,r*.075,r*.075,"white")
    oval(x,y+r*.17,r*.115,r*.075,"#403236")
    d.arc((x-r*.17,y+r*.13,x+r*.17,y+r*.39),10,170,fill="#514037",width=3)

tile(0,"#ffcea5")
for x in (196,316):
    for k in range(26,0,-1):
        f=1-k/26
        oval(x,348,k*.98,k*1.17,(255,206-int(77*f),165-int(32*f)))
    for j in (-4,2,8):
        d.line((x+j,343,x+j-2,352),fill="#eb967f",width=2)
for x in (219,293):
    oval(x,294,15.2,40,"#532f29")
    oval(x,290,13.8,37,"#2b2226")
    oval(x,310,10,16,"#915c49")
    oval(x,297,9,22,"#39262c")
    oval(x-4,275,6,11,"#fffaf0")
    oval(x+5,308,3.3,5.5,"#ffdfba")
    d.arc((x-10,227,x+10,247),193,343,fill="#634032",width=5)
oval(256,323,3,4,"#ed9276")
d.arc((246,333,256,352),10,171,fill="#773935",width=4)
d.arc((256,333,266,352),10,171,fill="#773935",width=4)
# A dark cap of hair with rounded sideburns and a broken fringe.
hair="#3d2c2b"
d.rectangle((0,0,511,153),hair)
for x in (0,332):
    d.rectangle((x,0,x+180,378),hair)
for x,y,rx,ry in [(182,177,14,118),(330,177,14,118),(205,142,26,53),
                  (233,163,22,39),(264,135,23,52),(290,132,18,38),(308,155,15,49)]:
    oval(x,y,rx,ry,hair)
finish(0)
for i,color,edge in [(1,"#1d6866","#153d43"),(2,"#be6041","#6f3b3d"),(3,"#fbebcf","#433f3c")]:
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
        for x in (221,291):
            oval(x,335,18,55,"#373337")
            oval(x-2,321,4,10,"#ffefdd")
        oval(256,362,7,10,"#332e2a")
    band(474,37,edge)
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
    band(450,62,edge)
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
        d.rounded_rectangle((221,126,291,275),12,fill="#20534b")
        leaf(255,207,"#ffedbc")
    elif i==11:
        panda(256,261,61)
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
band(140,48,"#f5dfb5")
finish(14)
tile(15,"#3d2c2b")
band(285,226,"#ffbe91")
finish(15)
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

    def section(self,mat,rings,n=10,shape=1,back=False,uv=None,cap=True):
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
face=Part("cheeks",head)
face.section(0,[(.889,.061,.074,.034,0,.997),(.915,.138,.139,.041,0,.89),
                (.963,.205,.185,.037,0,.78),(1.048,.224,.21,.026,0,.63),
                (1.152,.212,.206,.013,0,.414),(1.244,.18,.181,.007,0,.17),
                (1.29,.099,.091,0,0,.02)],20,.95)
for s in (-1,1):
    face.section(15,[(.985,.018,.02,.011,s*.20),(1.033,.038,.033,.011,s*.20),
                     (1.083,.017,.02,.011,s*.20)],6,uv=(.2,.82))
    face.section(15,[(.943,.016,.05,-.02,s*.174),(1.05,.034,.075,-.023,s*.174),
                     (1.185,.026,.118,-.018,s*.166)],6,uv=(.5,.15))
face.emit()
for key,mat in [("jade",1),("maple",2),("panda",3)]:
    part=Part("hat_"+key,head)
    if key=="panda":
        part.section(mat,[(1.143,.215,.22,.006,0),(1.17,.236,.238,.006,0),
                 (1.229,.23,.225,.006,0),(1.306,.192,.189,.006,0),
                 (1.358,.086,.085,.006,0)],12,.89)
        for s in (-1,1):
            part.section(14,[(1.263,.049,.035,.014,.148*s),(1.319,.078,.058,.017,.157*s),
                      (1.378,.066,.041,.02,.164*s),(1.4,.022,.015,.02,.156*s)],10,uv=(.2,.7))
    else:
        part.section(mat,[(1.144,.206,.213,.003,0,1),(1.168,.233,.23,.003,0,.914),
                   (1.228,.234,.231,.002,0,.732),(1.318,.199,.196,0,0,.45),
                   (1.378,.114,.105,0,0,.14),(1.4,.045,.038,0,0,0)],14,.93)
        part.section(mat,[(1.167,.184,.098,.166,0),(1.181,.205,.115,.166,0),
                    (1.199,.163,.098,.166,0)],10,.79,uv=(.32,.74))
    part.emit()
for key,mat in [("sun",4),("mint",5),("sailor",6)]:
    part=Part("shirt_"+key,body)
    part.section(mat,[(.512,.144,.102,0,0),(.548,.162,.111,0,0),(.662,.155,.123,.008,0),
                    (.815,.166,.115,.003,0),(.888,.139,.092,.001,0),(.932,.075,.071,0,0)],10,.85)
    if key=="mint":
        part.section(mat,[(.761,.126,.056,-.099,0),(.858,.176,.085,-.094,0),
                          (.93,.14,.065,-.06,0)],8,uv=(.25,.41))
    part.emit()
for key,mat in [("box",10),("bear",11),("hike",12)]:
    part=Part("pack_"+key,body)
    w=.174 if key=="box" else .151
    part.section(mat,[(.514,w-.025,.066,-.184,0,1),(.539,w,.094,-.184,0,.91),
                  (.784,w,.094,-.184,0,.2),(.831,w+.005,.097,-.184,0,.13),
                  (.867,w-.015,.08,-.184,0,0)],12,.28 if key=="box" else .57,True)
    if key=="bear":
        for s in (-1,1):
            part.section(14,[(.808,.034,.021,-.218,.097*s),(.862,.043,.028,-.218,.097*s),
                     (.898,.018,.012,-.218,.097*s)],6,uv=(.4,.8))
    if key=="hike":
        part.section(mat,[(.57,.105,.023,-.268,0),(.693,.118,.037,-.268,0),
                          (.716,.098,.03,-.268,0)],8,.48,True)
    for s in (-1,1):
        part.section(14,[(.577,.016,.013,.099,.122*s),(.801,.019,.018,.093,.119*s),
                        (.882,.021,.035,.057,.116*s)],5,uv=(.3,.58))
    part.emit()
for s,side in [(-1,"left"),(1,"right")]:
    a=s*.184
    arm=joint(side+"Arm",(a,.817,0),body)
    elbow=joint(side+"Elbow",(a,.659,.004),arm)
    for key,mat in [("sun",4),("mint",5),("sailor",6)]:
        upper=Part("shirt_"+key+"_"+side,arm)
        upper.section(mat,[(.634,.055,.058,.003,a,.7),(.664,.062,.065,0,a,.63),(.79,.065,.073,0,a,.3),
                      (.84,.053,.054,0,a,.24),(.867,.032,.035,0,a,.19)],9)
        upper.emit()
        lower=Part("shirt_"+key+"_"+side+"Cuff",elbow)
        lower.section(mat,[(.51,.044,.044,.012,a,.94),(.553,.056,.058,.009,a,.85),
                        (.68,.058,.060,.003,a,.65)],9)
        lower.emit()
    hand=Part(side+"Glove",elbow)
    hand.section(14,[(.437,.024,.025,.032,a),(.477,.052,.058,.024,a),
                    (.52,.046,.048,.013,a),(.532,.048,.045,.013,a)],7)
    hand.emit()
    x=s*.084
    hip=joint(side+"Leg",(x,.533,0),root)
    knee=joint(side+"Knee",(x,.302,.006),hip)
    ankle=joint(side+"Ankle",(x,.105,0),knee)
    for key,mat in [("ink",7),("sand",8),("denim",9)]:
        part=Part("pants_"+key+"_"+side,hip)
        w=.088 if key!="sand" else .10
        part.section(mat,[(.274,.076,.080,.008,x,.65),(.332,w,.092,.008,x,.48),(.498,.086,.098,0,x,.15),
                        (.585,.075,.092,0,x,0)],10,.83)
        part.emit()
        part=Part("pants_"+key+"_"+side+"Hem",knee)
        part.section(mat,[(.087,.058,.055,0,x,.994),(.137,.069,.071,-.005,x,.822),
                          (.319,.079,.084,.008,x,.64)],10,.86)
        part.emit()
    shoe=Part(side+"Sneaker",ankle)
    shoe.section(13,[(0,.073,.124,.044,x),(.034,.081,.131,.044,x),
                   (.077,.079,.117,.04,x),(.119,.066,.075,0,x)],8,.69)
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

# Retain the existing scooter silhouette. Export each wheel around its axle
# for animation, on the v9 path only.
spec=importlib.util.spec_from_file_location("chengdu_scooter",Path(__file__).with_name("build-chengdu-slice.py"))
source=importlib.util.module_from_spec(spec)
spec.loader.exec_module(source)
from shapely import constrained_delaunay_triangles
from shapely.geometry import box
from shapely.geometry.polygon import orient
source.box,source.orient,source.triangulate=box,orient,constrained_delaunay_triangles
bpy.ops.wm.read_factory_settings(use_empty=True)
from io_scene_gltf2.io.exp import meshopt
meshopt.EXP_FILTER_BITS=24
tris=source.scooter(source.materials(),MODEL.parent,OUT,articulated=True)
assert tris<=3000
report["scooterTriangles"]=tris
(OUT/"audit.json").write_text(json.dumps(report,indent=2),encoding="utf8")
