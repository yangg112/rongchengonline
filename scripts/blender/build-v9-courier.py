"""Original articulated courier and interchangeable clothing. Blender Z up, face -Y."""
from pathlib import Path

import argparse, json, sys, math
from io_scene_gltf2.io.exp import meshopt
from math import sin, cos, pi, tau
import bpy
import numpy as np
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT/"work/map-geometry"))
from PIL import Image, ImageDraw, ImageFilter

parser=argparse.ArgumentParser()
parser.add_argument('--output',type=Path,help='Review directory; do not overwrite the live game asset.')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
OUT=(args.output or ROOT/"outputs/v9-courier").resolve()
OUT.mkdir(exist_ok=True,parents=True)
MODEL=(OUT if args.output else ROOT/"apps/client/public/assets/models/v9")/"courier.glb"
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
    # Bake restrained fabric grain, seam shadows and folds in the same UV
    # atlas. Repeat the weave across tiled seams and leave the eyes clean.
    y,x=np.mgrid[:N,:N].astype('float32')
    shade=1-.15*(abs(y-244)/270)**3
    if i in (1,2,3,4,5,6,7,8,9,10,11,12,13):
        thread=.011*np.cos(x*pi/4)*np.sin(y*pi/4)+.007*np.cos((x+y)*pi/4)
        shade+=thread
    if i in range(4,10):
        shade+=.038*np.sin(tau*x/64+.68*np.sin(y/55))+.017*np.sin(tau*x/32+y/80)
        for cy,depth,spread in [(36,.15,47),(338,.085,17),(399,.13,15),(453,.10,11)]:
            dy=y-cy-15*np.cos(tau*x/128+cy)-8*np.sin(tau*x/64+cy)
            shade-=depth*np.exp(-(dy/spread)**2)
            shade+=depth*.56*np.exp(-((dy+spread*1.4)/spread)**2)
    if i in (10,11,12):
        shade-=.18*np.exp(-((y-116)/20)**2)
        shade-=.11*np.exp(-((y-449)/15)**2)
    colour=np.asarray(im,dtype='float32')*shade[:,:,None]
    atlas.paste(Image.fromarray(np.clip(colour+.5,0,255).astype('uint8')),(i%4*N,i//4*N))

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

def curve(points,color,width):
    """One painted stroke, with endpoints and quadratic control."""
    a,b,c=points
    xy=[tuple((1-t)**2*v+2*t*(1-t)*w+t*t*u for v,w,u in zip(a,b,c)) for t in np.linspace(0,1,20)]
    line(xy,color,width)

def draw_face(blink):
    # Two expression tiles share identical UVs. A single 0.75 offset swaps
    # the eyelids in the scene without touching the fitting room preview.
    i=tile(15 if blink else 0,"#ffdbbc")
    fade(256,176,128,83,"#de986f",40)
    fade(256,446,129,28,"#f6b58e",29)
    fade(256,343,49,88,"#ffe4c9",24)
    hair="#40272a"
    band(0,167,hair)
    for sign in (-1,1):
        # Cross the seam at the middle of the nape with the same colour.
        side=256+sign*177
        d.rectangle((side-111,0,side+111,385),fill=hair)
        for j in range(13):
            x=256+sign*(73+j*16)
            bottom=422+13*cos(j*2.32+sign)+10*sin(j*.6)
            oval(x,343,17,bottom-343,hair)
            curve([(x-7,216),(x-14,313),(x+3,bottom-11)],"#482d2c",8)
            curve([(x-4,280),(x-8,338),(x+4,bottom-28)],"#553631",3)
            curve([(x+6,222),(x-3,302),(x+10,bottom-40)],"#34212a",3)
            curve([(x-10,271),(x-10,286),(x-9,301)],"#58372f",2)
        for j in range(4):
            x=256+sign*(60+j*3)
            oval(x,237+13*j,9,47+13*j,hair)
        # Diffuse cheek colour and two fine glints instead of hard circles.
        x=256+sign*50
        fade(x,372,9,21,"#f59486",8)
        fade(x,377,5,8,"#fb8c80",5)
        for j in (-3,2):
            line([(x+j,373),(x+j-2,379)],"#e87b71",1)
        oval(x-2,366,1.5,2.5,"#ffe3cf")
        x=256+sign*32
        curve([(x-9*sign,251),(x+2*sign,239),(x+10*sign,251)],"#7a4332",5)
        if blink:
            curve([(x-13,332),(x,307),(x+13,332)],"#47252b",7)
        else:
            # The wrap expands the frontal UVs about 2.8x horizontally.
            # The lower amber crescent and pin lights survive mipmapping.
            fade(x,314,13,54,"#dc8967",6)
            oval(x,319,15.5,49,"#512a2c")
            oval(x,319,14.4,44,"#261924")
            for j in range(21):
                oval(x,332+j*.68,13.5-j*.31,28-j*.74,(97+j*6,45+j*5,30+j*2))
            oval(x,311,10.7,33,"#311e29")
            line([(x-14,307),(x-11,285),(x-5,274),(x+4,274),(x+10,281),(x+14,302)],hair,5)
            line([(x+13*sign,303),(x+17*sign,298)],hair,3)
            oval(x-5.2,296,5.2,13.3,"#fffefa")
            oval(x+6.3,319,2.6,6.8,"#fff7ea")
            oval(x-2,351,2.6,4,"#ffe0ae")
    # Resting smile, tiny dimples and a soft button nose.
    fade(256,352,3.8,6,"#ec9f80",3)
    oval(255,349,1.4,2.8,"#fff5da")
    fade(256,389,8,5,"#eea585",3)
    curve([(246,376),(256,397),(266,375)],"#6f3732",4)
    line([(245,375),(247,373)],"#8a4d45",2)
    line([(265,373),(267,374)],"#8a4d45",2)
    # Irregular swept fringe under the separate sculpted locks.
    for x,y,rx,ry in [(193,179,14,118),(208,168,15,66),(226,152,16,68),
                     (245,155,15,58),(267,163,14,61),(276,156,14,58),
                     (291,150,16,69),(302,168,11,64),(317,181,13,101)]:
        oval(x,y,rx+1,ry+5,"#d88f6f")
        oval(x,y,rx+1,ry,hair)
        d.arc((x-rx+2,y-ry,x+rx-1,y+ry-6),26,96,fill="#5a3830",width=3)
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
        for x in (70,138,374,442):
            d.line((x,0,x,424),fill="#cdb699",width=3)
            d.line((x+2,0,x+2,424),fill="#fff9f0",width=2)
            for y in range(35,405,15):
                d.line((x-4,y,x-4,y+7),fill="#dbc7b2",width=1)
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
        # The rear badge meets the wrap seam. The sprout leaves are narrow
        # in the source to compensate for the shallow side of the beanie.
        for x in (0,512):
            oval(x,331,32,84,"#e5cab0")
            oval(x,335,29,78,"#734639")
            oval(x,335,25,67,"#4b3331")
            d.rounded_rectangle((x-58,350,x+58,411),7,fill="#97674a")
            d.rounded_rectangle((x-57,352,x+57,403),7,fill="#24645b")
            for j in range(-44,45,9):
                oval(x+j,377,1.2,4.5,"#d2baa2")
            d.rounded_rectangle((x-15,334,x+15,419),5,fill="#aa6139")
            d.rounded_rectangle((x-13,339,x+13,412),5,fill="#f0ac57")
            line([(x,400),(x,367)],"#354b44",3)
            line([(x,376),(x-6,360)],"#354b44",5)
            line([(x+2,378),(x+7,367)],"#354b44",5)
        band(422,15,"#e5d1bf")
        stitch(437,"#bda48d")
        band(445,7,"#fff9ee")
    if i!=3:
        for x in (0,512):
            d.rounded_rectangle((x-42,310,x+42,398),7,fill=edge)
            d.rounded_rectangle((x-35,318,x+35,390),7,fill=color)
            for j in range(-3,4):
                oval(x+j*8,353,1.7,6,edge)
    band(478,33,edge)
    finish(i)
for i,color,trim in [(4,"#d77a3c","#225453"),(5,"#73ab96","#174c43"),(6,"#fbefdb","#284762")]:
    tile(i,color)
    band(460,52,trim)
    stitch(452,"#fff3cd")
    if i==4:
        band(0,60,trim)
        band(61,9,"#f4dec3")
        band(118,45,trim)
        band(130,19,"#ffebc4")
        d.rectangle((250,12,262,480),fill=trim)
        for y in range(0,467,6):
            d.rectangle((255,y,257,y+2),fill="#bcb8a1")
        d.rounded_rectangle((251,123,261,156),3,fill="#99572e")
        d.rounded_rectangle((252,121,260,150),3,fill="#ffe0a1")
        d.rectangle((254,132,258,141),fill="#9b6542")
        for x in (191,280):
            d.rounded_rectangle((x,265,x+41,393),8,fill="#a45530")
            d.rounded_rectangle((x+2,270,x+39,387),7,fill="#d86e32")
            d.rounded_rectangle((x-1,261,x+42,298),5,fill="#a45734")
            d.rounded_rectangle((x,260,x+41,291),4,fill="#e6914b")
            oval(x+21,284,2,4,"#fbe0b4")
        d.rounded_rectangle((273,180,305,242),8,fill=trim)
        leaf(288,224,"#fff1d8")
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
    for a in (42,365):
        d.rectangle((a,0,a+104,511),fill=color)
        # Leave the elbow overlap free of contrasting sailor stripes.
        for y in ([157,208] if i==4 else [174] if i==5 else [123,182,241,343]):
            d.rectangle((a,y,a+104,y+21),fill=trim)
        if i==4:
            d.rectangle((a,180,a+104,203),fill="#ffe8c0")
        d.rectangle((a,447,a+104,511),fill=trim)
        d.rectangle((a,436,a+104,443),fill="#e8d8b4")
        if i==4:
            d.rounded_rectangle((a+22,266,a+71,357),9,fill="#345b54")
            d.rounded_rectangle((a+25,271,a+68,350),9,outline="#ffe4c7",width=3)
            leaf(a+46,326,"#fff0d0")
    finish(i)
for i,c,edge in [(7,"#36485c","#172734"),(8,"#b89269","#77553e"),(9,"#577994","#2e4e70")]:
    tile(i,c)
    fade(257,220,70,70,"#465f76" if i==7 else "#cda780" if i==8 else "#7f9db4",42)
    for x in (0,512):
        fade(x,142,54,66,edge,41)
        d.rounded_rectangle((x-57,34,x+57,146),radius=17,outline=edge,width=3)
        d.line((x-55,66,x,92,x+55,66),fill=edge,width=3)
        line([(x+24,64),(x+48,64)],"#c17e4c",6)
    for x in (113,383):
        d.line((x,0,x,512),fill=edge,width=5)
        for y in range(45,391,8): d.line((x+5,y,x+5,y+3),fill="#978c7b",width=2)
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
for i,c,trim in [(10,"#d08743","#234441"),(11,"#e9d8b7","#77493a"),(12,"#527c6c","#243f40")]:
    tile(i,c)
    band(10,88,trim)
    band(15,66,c)
    stitch(78,"#ffdead")
    band(91,10,"#192e35")
    band(446,66,trim)
    band(453,8,"#45635b")
    for x in (91,394):
        d.rectangle((x,14,x+27,478),fill=trim)
        for y in range(137,437,8):
            d.line((x+6,y,x+6,y+4),fill="#809984",width=2)
        d.rounded_rectangle((x-4,78,x+31,145),7,fill="#14282b")
        d.rounded_rectangle((x,89,x+27,132),3,outline="#c6b996",width=5)
    if i==10:
        # Reflective strips, two corner clips and a padded embroidered badge.
        band(369,57,"#ad5628")
        band(371,43,"#ffeccf")
        band(383,11,"#f7be67")
        d.rounded_rectangle((133,135,379,351),26,fill="#8e492b")
        d.rounded_rectangle((134,131,378,344),26,fill="#f4bc63")
        d.rounded_rectangle((140,146,372,337),22,fill="#265750")
        panda(256,247,81,.79)
        line([(251,183),(230,166)],"#98c990",9)
        line([(260,185),(278,168)],"#dfc268",9)
        for x in (57,455):
            d.rounded_rectangle((x-17,156,x+17,310),6,fill="#593b2e")
            d.rounded_rectangle((x-13,171,x+13,253),6,fill="#f2bb6e")
        stitch(417,"#fff0d3")
    elif i==11:
        panda(256,254,123,.85)
        stitch(409,"#987653")
        band(419,22,"#c0a380")
    else:
        d.rounded_rectangle((121,221,391,430),25,fill=trim)
        d.rounded_rectangle((125,240,387,425),21,fill="#709982")
        d.rectangle((236,71,276,299),fill="#82472f")
        d.rectangle((240,75,272,291),fill="#bd764a")
        oval(256,275,9,12,"#f3db9c")
    finish(i)
tile(13,"#f9edda")
band(0,55,"#d29b69")
band(57,48,"#265451")
band(361,21,"#234740")
band(390,12,"#d59e68")
band(440,72,"#bd875d")
for x in (128,384):
    for dx in (-24,12):
        d.polygon([(x+dx-18,163),(x+dx+6,163),(x+dx+29,265),(x+dx+4,265)],fill="#c46740")
    d.line((x-64,295,x+55,328),fill="#c3a77e",width=3)
for x in (0,512):
    d.rounded_rectangle((x-48,27,x+48,304),13,fill="#bda17d")
    d.rounded_rectangle((x-43,29,x+43,294),13,fill="#cf7949")
    d.rectangle((x-22,33,x+22,201),fill="#234740")
    d.rectangle((x-15,43,x+15,187),fill="#f1dcad")
    for y in (223,246,269):
        d.line((x-24,y,x+24,y),fill="#edb991",width=4)
for y in (125,172,220):
    for x in (223,289):
        oval(x,y,6,14,"#93634c")
    d.rounded_rectangle((224,y-8,288,y+16),6,fill="#bca180")
    d.rounded_rectangle((224,y-12,288,y+5),6,fill="#fff9eb")
stitch(417,"#d4b889")
finish(13)
tile(14,"#27353b")
# Isolate the ear lining above the UV islands shared by gloves and straps.
# Both ears use the same centered lining with a solid rim and crown.
oval(256,143,43,77,"#373734")
oval(256,146,34,65,"#5a4844")
fade(256,159,24,45,"#88675d",8)
# Shared webbing and leather use two small vertical islands.
for x in (35,145):
    d.rectangle((x,300,x+95,511),fill="#28514c")
    for y in range(300,511,6):
        d.line((x,y,x+95,y),fill="#365e55",width=2)
    d.rounded_rectangle((x+2,395,x+93,439),6,fill="#142930")
    d.rounded_rectangle((x+15,400,x+80,434),5,outline="#cfaa72",width=5)
for y in (381,413,445):
    curve([(301,y-16),(374,y+8),(447,y-15)],"#505057",4)
d.rounded_rectangle((277,312,474,354),6,fill="#d68a4c")
finish(14)
# The atlas is opaque. Keep full chroma resolution at the eye and stitch
# edges without paying the cost of a lossless 2048² fabric texture.
atlas.save(OUT/"courier.jpg",quality=88,subsampling=0,optimize=True)

material=bpy.data.materials.new("RongchengCourier")
tree=material.node_tree
tex=tree.nodes.new("ShaderNodeTexImage")
tex.image=bpy.data.images.load(str(OUT/"courier.jpg"))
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

    def section(self,mat,rings,n=10,shape=1,back=False,uv=None,cap=True,patch=None,flatpack=False):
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
            if flatpack:
                # A superellipse assigns most of the flat rear panel to just
                # two faces. Reparameterise by projected width there, keeping
                # narrow UV islands for the sides and the unseen front.
                if abs(u-.5)<=.17:
                    u=.5+.35*signed(sin(tau*(u-.5)))
                else:
                    u=.32*u if u<.5 else 1-.32*(1-u)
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
face.section(0,[(.846,.055,.074,.047,0,.986),(.866,.134,.148,.044,0,.925),
                (.908,.193,.187,.041,0,.846),(.969,.225,.210,.034,0,.729),
                (1.041,.232,.220,.026,0,.568),(1.123,.222,.212,.018,0,.39),
                (1.207,.172,.170,.016,0,.10)],20,.96,cap='bottom')
for s in (-1,1):
    face.section(0,[(.928,.011,.017,.047,s*.216),(.963,.031,.037,.045,s*.218),
                     (1.006,.015,.016,.041,s*.217)],7,uv=(.455,.856),cap=False)
    # A tapered side lock in front of each ear with an inward curl.
    face.section(0,[(.943,.007,.012,.122,s*.174),(1.016,.028,.044,.126,s*.198),
                   (1.155,.030,.042,.113,s*.180)],6,patch=(.253,.481,.018,.233),cap=False)
# Swept fringe, with roots concealed under the cap. Keep every UV on the
# face tile for the in-game blink swap, including these raised hair locks.
for x,y,w,z,slope in [(-.130,1.065,.043,.202,-.037),(-.045,1.083,.061,.233,-.052),
                      (.041,1.091,.051,.227,.012),(.113,1.077,.043,.203,.038)]:
    face.section(0,[(y,.008,.007,z,x+slope),(y+.036,w,.025,z-.006,x),
                    (1.156,w*.87,.019,z-.026,x-slope*.3)],5,
                    patch=(.229,.44,.027,.26),cap=False)
# The nape is a layered, scalloped mesh over the painted hair. Its lower
# edge turns back into the neck, so the hem is closed in the rear camera.
nape=len(face.verts)
segments=14
for j,(height,w,b) in enumerate([(.897,.144,.146),(.957,.237,.222),(1.144,.241,.230)]):
    for k in range(segments+1):
        t=pi*(k/segments-.5)
        z=.017-cos(t)*b
        y=height+(0 if j else .011*sin(k*3.6)+.008*sin(k*1.8)+.048*abs(sin(t))**4)
        inset=.036 if k in (0,segments) else 0
        face.verts.append(Vector(((w-inset)*sin(t),-z,y))-origins[head])
for j in range(2):
    for k in range(segments):
        a=nape+j*(segments+1)+k
        face.faces.append((a+1,a,a+segments+1,a+segments+2))
        for i,h in ((k+1,j),(k,j),(k,j+1),(k+1,j+1)):
            face.coords.append(((.019+.016*i)/4,1-(.737-.157*h)/4))
face.emit()
for key,mat in [("jade",1),("maple",2),("panda",3)]:
    part=Part("hat_"+key,head)
    if key=="panda":
        part.section(mat,[(1.121,.222,.221,.017,0,1),(1.133,.246,.251,.017,0,.931),
                    (1.166,.25,.258,.013,0,.819),(1.258,.232,.235,.010,0,.448),
                    (1.326,.177,.180,.007,0,.209),(1.361,.074,.076,.003,0,.025)],16,.9)
        for s in (-1,1):
            # Rounded ears with lining on the forward surface.
            part.section(14,[(1.253,.032,.037,.010,.164*s,1),
                (1.297,.078,.060,.010,.167*s,.77),
                (1.354,.069,.059,.009,.171*s,.44),
                (1.389,.042,.046,.008,.170*s,.191),
                (1.4,.016,.019,.008,.166*s,0)],8,
                patch=(.225,.04,.55,.48),cap="top")
    else:
        part.section(mat,[(1.122,.224,.224,.018,0,1),(1.14,.246,.243,.016,0,.91),
                   (1.208,.248,.249,.012,0,.728),(1.311,.217,.218,.009,0,.45),
                   (1.378,.128,.119,.008,0,.14),(1.4,.045,.038,0,0,0)],16,.93)
        reach=.151 if key=="maple" else .119
        part.section(mat,[(1.133,.17,.106,.164,0),(1.146,.202,reach,.168,0),
                    (1.16,.17,.113,.16,0)],12,.78,uv=(.32,.74))
    part.emit()
for key,mat in [("sun",4),("mint",5),("sailor",6)]:
    part=Part("shirt_"+key,body)
    part.section(mat,[(.492,.148,.114,.003,0,1),(.529,.165,.135,.004,0,.90),
                    (.607,.168,.140,.008,0,.668),(.716,.155,.136,.008,0,.379),
                    (.802,.150,.123,.013,0,.181),(.873,.091,.088,.012,0,0)],12,.9)
    if key=="mint":
        part.section(mat,[(.761,.126,.056,-.099,0),(.858,.176,.085,-.094,0),
                          (.909,.14,.065,-.06,0)],8,uv=(.25,.41),cap=False)
    part.emit()
for key,mat in [("box",10),("bear",11),("hike",12)]:
    part=Part("pack_"+key,body)
    w=.163 if key=="box" else .149
    part.section(mat,[(.529,w-.022,.071,-.186,0,1),(.553,w,.094,-.184,0,.911),
                  (.758,w,.097,-.179,0,.235),(.770,w+.011,.110,-.179,0,.185),
                  (.811,w+.006,.106,-.177,0,.058),(.829,w-.015,.086,-.172,0,0)],
                 12,.49 if key=="box" else .74,True,flatpack=True)
    if key=="bear":
        for s in (-1,1):
            part.section(14,[(.792,.034,.021,-.218,.097*s),(.837,.043,.028,-.218,.097*s),
                     (.860,.018,.012,-.218,.097*s)],5,uv=(.4,.8),cap=False)
    if key=="hike":
        part.section(mat,[(.566,.106,.023,-.268,0),(.676,.118,.037,-.268,0),
                          (.703,.098,.03,-.268,0)],8,.48,True,patch=(.17,.411,.66,.47))
    for s in (-1,1):
        part.section(14,[(.593,.018,.017,.083,.137*s),(.748,.020,.019,.115,.099*s),
                        (.848,.023,.033,.057,.102*s)],5,patch=(.069,.594,.18,.396),cap="bottom")
    part.emit()
for s,side in [(-1,"left"),(1,"right")]:
    a=s*.184
    arm=joint(side+"Arm",(a,.817,0),body)
    elbow=joint(side+"Elbow",(a,.659,.004),arm)
    for key,mat in [("sun",4),("mint",5),("sailor",6)]:
        upper=Part("shirt_"+key+"_"+side,arm)
        upper.section(mat,[(.635,.050,.057,.002,a,.625),(.698,.063,.069,-.007,a,.489),
                      (.774,.074,.075,.002,a-.007*s,.254),(.816,.062,.063,.005,a-.016*s,.162),
                      (.843,.033,.033,.005,a-.023*s,.117)],7,
                      patch=(.088,0,.188,1))
        upper.emit()
        lower=Part("shirt_"+key+"_"+side+"Cuff",elbow)
        lower.section(mat,[(.514,.043,.045,.017,a,.99),(.545,.048,.051,.01,a,.88),
                        (.578,.061,.063,.006,a,.78),(.678,.056,.059,.001,a,.56)],8,
                        patch=(.088,0,.188,1),cap="bottom")
        lower.emit()
    hand=Part(side+"Glove",elbow)
    hand.section(14,[(.438,.024,.025,.033,a),(.466,.047,.053,.024,a),
                    (.498,.047,.049,.015,a),(.528,.039,.04,.013,a)],6,patch=(.534,.59,.38,.39),cap="bottom")
    hand.section(14,[(.46,.009,.012,.067,a-.033*s),(.498,.023,.019,.061,a-.035*s),
                    (.51,.01,.012,.047,a-.025*s)],5,uv=(.51,.7),cap=False)
    hand.emit()
    x=s*.084
    hip=joint(side+"Leg",(x,.533,0),root)
    knee=joint(side+"Knee",(x,.302,.006),hip)
    ankle=joint(side+"Ankle",(x,.105,0),knee)
    for key,mat in [("ink",7),("sand",8),("denim",9)]:
        part=Part("pants_"+key+"_"+side,hip)
        w=.077 if key!="sand" else .082
        part.section(mat,[(.274,.068,.068,.011,x,.65),(.327,w,.085,.014,x,.48),(.463,.085,.091,.001,x,.15),
                        (.556,.076,.088,.001,x,0)],8,.91,cap="bottom")
        part.emit()
        part=Part("pants_"+key+"_"+side+"Hem",knee)
        part.section(mat,[(.101,.054,.05,0,x,.994),(.163,.055,.061,-.005,x,.82),
                          (.213,.071,.073,-.008,x,.75),(.319,.070,.076,.008,x,.59)],8,.9,cap="bottom")
        part.emit()
    shoe=Part(side+"Sneaker",ankle)
    shoe.section(13,[(0,.073,.128,.043,x,1),(.028,.080,.141,.043,x,.766),
                   (.060,.079,.139,.042,x,.635),(.095,.073,.113,.026,x,.393),
                   (.133,.061,.071,.001,x,0)],10,.69)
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
