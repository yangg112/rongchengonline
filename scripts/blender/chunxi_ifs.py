"""Chunxi Road's west-facing IFS frontage, v9 game coordinates (X,Z,height).

The survey polygons determine the street tangent and party walls. The stepped
shopfronts, roof garden and curtain-wall details are visual estimates from the
eight supplied model views. No logo, image pixels or original lettering.
"""
import json
from math import cos, dist, pi, sin, tau
from random import Random

from shapely import constrained_delaunay_triangles, orient_polygons, union_all
from shapely.geometry import Polygon
from shapely.ops import polygonize


PODIUM = "building-4300607242-0-0"
# Original BBBike tags. The v9 tile cut assigned the second tower's north and
# south slices to different source ways. Treat them as one continuous envelope.
TOWERS = (
    (653498824, 248, 48, ("building-6534988240-0-0",)),
    (653498825, 248, 48, ("building-6534988240-0-1", "building-6534988252-0-0")),
    (653498823, 188, 48, ("building-6534988232-0-0",)),
    (653498822, 198, 46, ("building-6534988222-0-0",)),
)
LINKS = ("building-6527239040-0-0", "building-6529709300-0-28")
IFS_PARTS = frozenset([PODIUM, *LINKS, *(k for *_, ids in TOWERS for k in ids)])
IFS_LAYER = "11 | Chunxi IFS"
IFS_COLLISION = "11 | IFS shell"
IFS_FORECOURT = "11 | IFS forecourt"
IFS_COLORS = {
    "ifs-pane":"404f5a", "ifs-deep":"243340", "ifs-blue":"51616b",
    "ifs-silver":"d2d7d8", "ifs-warm":"9a714a", "ifs-light":"f7edd3",
    "ifs-opal":"bdd1cf", "ifs-shadow":"202228", "ifs-joint":"607579",
    "ifs-linen":"d9d3c4", "ifs-clay":"a45f45", "ifs-teal":"37545a",
    "chunxi-print":"ffffff", "chunxi-green":"477978", "chunxi-tile":"bdb6aa",
    "chunxi-display":"7c939a", "chunxi-contact":"ffffff", "chunxi-retail":"ffffff",
}


def finish_ifs_materials(mats):
    for key in IFS_COLORS:
        m = mats[key]
        shader = m.node_tree.nodes["Principled BSDF"].inputs
        if key in ("ifs-pane", "ifs-blue", "ifs-deep", "ifs-opal", "chunxi-green"):
            shader["Metallic"].default_value = .32
            shader["Coat Weight"].default_value = .55
            shader["Roughness"].default_value = .19
        if key == "ifs-silver":
            shader["Metallic"].default_value = .61
            shader["Roughness"].default_value = .26
        if key in ("ifs-warm", "ifs-light", "ifs-opal"):
            shader["Emission Color"].default_value = m.diffuse_color
            shader["Emission Strength"].default_value = {
                "ifs-light":1.3, "ifs-warm":.47, "ifs-opal":.11,
            }[key]


class Wall:
    """U increases to the viewer's right. D increases into the building."""
    def __init__(self, a, start, end):
        self.a = a
        self.length = dist(start,end)
        self.x,self.z = start
        self.dx,self.dz = ((v-u)/self.length for u,v in zip(start,end))

    def xy(self,u,d):
        return self.x + self.dx*u + self.dz*d, self.z + self.dz*u - self.dx*d

    def p(self,u,d,h):
        return (*self.xy(u,d),h)

    def face(self,l,r,b,t,d,key):
        self.a.face(key,[self.p(l,d,b),self.p(r,d,b),self.p(r,d,t),self.p(l,d,t)])

    def slab(self,l,r,b,t,d,D,key,roof=None):
        poly = Polygon([self.xy(l,d),self.xy(l,D),self.xy(r,D),self.xy(r,d)])
        self.a.solid(poly,b,t,key,roof)
        self.a.face(key,[self.p(l,d,b),self.p(l,D,b),self.p(r,D,b),self.p(r,d,b)])

    def rod(self,u,v,r,key,n=6):
        self.a.rod(self.p(*u),self.p(*v),r,key,n)

    def oval(self,u,d,x,z,steps=48):
        return Polygon([self.xy(u+x*cos(tau*i/steps),d+z*sin(tau*i/steps)) for i in range(steps)])


def edges(a, shape):
    ring = list(orient_polygons(shape,exterior_cw=True).exterior.coords)
    for start,end in zip(ring,ring[1:]):
        if dist(start,end) > .10:
            yield Wall(a,start,end)


def tower(a, shape, index, height, levels, rng):
    # Broad silver corner returns, two scales of mullions, mechanical crown
    # and continuous dark reveals. The north-west faces are more reflective.
    top, lobby = height*a.u, 2.78 if index<2 else 2.38
    a.solid(shape,-.008,top-.25,"ifs-deep","terrace")
    inset = shape.buffer(-.073,join_style="mitre")
    a.solid(shape.difference(inset),top-.25,top,"ifs-pane","ifs-silver")
    for wall in edges(a,shape):
        length = wall.length
        count = max(2,round(length/.84))
        pitch = length/count
        main = -wall.dz < -.55
        for i in range(4):
            b = .035 + i*(lobby-.035)/4
            wall.face(0,length,b,b+.03,-.023,"ifs-silver")
        for j in range(count*4):
            x = j*pitch/4
            wall.face(x,x+.015,.032,lobby,-.020,"ifs-silver")
            if j%5 == 2:
                wall.face(x+.017,x+pitch/4,.034,lobby,-.009,"ifs-pane")
        for b,width in [(lobby,.085),(lobby+2.47,.075),(top-.065,.065)]:
            wall.slab(-.01,length+.01,b,b+width,-.043,.004,"ifs-silver" if main else "seam")
        for k in range(levels-5):
            h = (top-lobby-.13)/(levels-5)
            b = lobby+.084+k*h
            wall.face(0,length,b,b+.024,-.007,"ifs-shadow")
            for j in range(count):
                l,r = pitch*j,pitch*(j+1)
                pane = rng.choices(("ifs-pane","ifs-deep","ifs-blue","ifs-warm"),
                                   (66,14,18,2) if main else (14,82,3,1))[0]
                wall.face(l,r,b+.026,b+h*.79,-.006,pane)
                if main:
                    wall.face(l,r,b+h*.79,b+h-.007,-.006,"ifs-blue")
        for j in range(count*4+1):
            x = j*pitch/4
            if j in (0,count*4):
                wall.slab(x-.041,x+.041,.032,top,-.053,.036,"ifs-silver")
            elif j%4 == 0:
                wall.slab(x-.009,x+.009,lobby,top-.018,-.031,.002,"steel" if main else "seam")
            else:
                wall.face(x-.005,x+.005,lobby,top-.06,-.016,"ifs-deep" if main else "ifs-shadow")
    # Bank of condensers set into the mechanical well and screened by parapets.
    side = max(edges(a,shape),key=lambda w:w.length)
    for j in range(1,int((side.length-.42)/.42)):
        u = j*.42+.10
        side.slab(u-.16,u+.16,top-.25,top-.092,.31,.74,"shutter","rib")
        a.circle(*side.xy(u,.525),.114,top-.093,top-.081,"ifs-shadow",12)
        for k in range(3):
            d = .455+k*.07
            side.slab(u-.097,u+.097,top-.082,top-.072,d,d+.018,"steel")
    core = shape.buffer(-.83,join_style="mitre")
    if not core.is_empty:
        a.solid(core,top-.25,top-.103,"shutter","rib")


def glyphs(a):
    # Font outlines prepared by prepare-v9-surfaces.py. Keep holes in every
    # ideograph and orient each triangle toward the street, including counters.
    marks = {}
    text = "春熙里锦织蜀光蓉间玉树漫庭路步行街南段成都CHUNXIROAD"
    data = json.loads((a.files/"chunxi-marks.json").read_bytes())
    for char,glyph in zip(text,data,strict=True):
        # TrueType uses non-zero winding. XOR would punch a hole at every
        # crossing between strokes, especially visible in 春, 蜀 and 路.
        rings = [Polygon(path) for path in glyph]
        cells = polygonize(union_all([p.boundary for p in rings]))
        filled = []
        for cell in cells:
            point = cell.representative_point()
            if sum(1 if p.exterior.is_ccw else -1 for p in rings if p.contains(point)):
                filled.append(cell)
        shape = union_all(filled)
        if shape.is_empty:
            raise ValueError("Empty Chunxi glyph "+char)
        marks[char] = [list(orient_polygons(tri).exterior.coords)[:-1]
                       for tri in constrained_delaunay_triangles(shape).geoms]
    return marks


def sign(w,marks,text,centre,d,b,size,key):
    for j,c in enumerate(text):
        x = centre+(j-(len(text)-1)*.5)*size*1.26
        for tri in marks[c]:
            w.a.face(key,[w.p(x+(u-.5)*size,d,b+v*size) for u,v in tri])


def vitrine(w,u,d,sill,top,width,variant):
    # Estimated fit-out, set back between the metal reveals. Small volumes
    # stay on the ledges and inside the depth of the shopfront frame.
    half=width*.37
    back,front=d-.007,d-.034
    w.face(u-half,u+half,sill,top,back,"cedarwood" if variant%2 else "ifs-teal")
    w.slab(u-half,u+half,top-.012,top,front,back,"brass")
    w.face(u-half+.006,u+half-.006,top-.01,top-.005,front-.001,"ifs-light")
    if variant==0:
        # A row of ceramic vessels, turned on a shared axis at the base.
        for k,height in enumerate((.052,.079,.042)):
            x,z=w.xy(u+half*(k-1)*.56,d-.021)
            key=("ifs-linen","ifs-clay","ifs-linen")[k]
            levels=[(0,.009),(.24,.013),(.62,.012),(.90,.006),(1,.006)]
            for (a,r),(b,s) in zip(levels,levels[1:]):
                w.a.rod((x,z,sill+height*a),(x,z,sill+height*b),r,key,8,s)
    elif variant==1:
        # Backlit folded textile display with two brass-edged shelves.
        for i in range(2):
            y=sill+.025+i*.068
            w.slab(u-half,u+half,y-.004,y,front-.002,back,"brass")
            for j in range(3):
                h=y+j*.009
                cx=u+half*(j-1)*.035
                w.slab(cx-half*.55,cx+half*.55,h,h+.008,front+.004,back,
                       ("ifs-clay","ifs-linen","ifs-teal")[(j+i)%3])
    else:
        # A suspended rail with coat outlines. Keep the hangers clear of
        # the outer glass and the plinth even in the shorter upper windows.
        y=min(top-.024,sill+.151)
        w.rod((u-half,d-.017,y),(u+half,d-.017,y),.0027,"brass")
        for i in (-1,1):
            cx=u+i*half*.42
            w.rod((cx,d-.019,y),(cx,d-.019,y-.017),.0018,"brass")
            for z,a,b in ((d-.023,-1,0),(d-.025,0,1)):
                w.a.face("ifs-linen" if i<0 else "ifs-clay",[
                    w.p(cx+a*.026,z,y-.128),w.p(cx+b*.026,z,y-.128),
                    w.p(cx+b*.019,z,y-.027),w.p(cx+a*.019,z,y-.027)])
            for s in (-1,1):
                w.a.face("ifs-linen" if i<0 else "ifs-clay",[
                    w.p(cx,d-.024,y-.015),w.p(cx+s*.026,d-.024,y-.028),
                    w.p(cx+s*.033,d-.024,y-.091),w.p(cx+s*.015,d-.024,y-.091)])


def showcase(w,l,r,d,b,t,door=False):
    # Recessed bronze window set, tinted side panes and a lit reveal above
    # the display plinth. Real depth remains visible at oblique street angles.
    w.face(l,r,b,t,d,"ifs-deep")
    w.slab(l,r,b,b+.043,d-.041,d+.01,"basalt")
    w.slab(l,r,t-.024,t,d-.044,d+.01,"ifs-light")
    count = max(2,round((r-l)/.21))
    pitch = (r-l)/count
    for i in range(count):
        x=l+pitch*i
        middle = door and i in (count//2-1,count//2)
        mat = "ifs-pane" if middle else ["ifs-warm","bronze","ifs-deep","ifs-warm"][i%4]
        w.face(x+.009,x+pitch-.008,b+.043,t-.024,d-.004,mat)
        w.slab(x,x+.01,b+.024,t-.004,d-.029,d+.002,"ink")
        w.face(x+.010,x+.014,b+.047,t-.024,d-.03,"brass")
        if middle:
            handle=x+pitch-.031 if i==count//2-1 else x+.031
            w.rod((handle,d-.038,b+.10),(handle,d-.038,b+.235),.006,"ifs-silver")
            w.face(x,x+pitch,t-.106,t-.094,d-.026,"ifs-silver")
        elif i%2==0:
            w.slab(x+.017,x+pitch-.017,b+.042,b+.102,d-.019,d-.003,"sand")
            w.face(x+.017,x+pitch-.017,b+.10,b+.11,d-.022,"ifs-light")
            if b<.1 and t-b>.298:
                w.slab(x+.019,x+pitch-.019,b+.106,b+.111,d-.036,d-.006,"rail")
                vitrine(w,x+pitch/2,d,b+.111,t-.027,pitch,(round(10*l)+i)%3)
        elif b<.1:
            for k in (1,2,3):
                u=x+k*pitch/4
                w.face(u-.002,u+.002,b+.045,t-.026,d-.009,"brass")
    w.slab(r-.01,r,b,t,d-.031,d,"brass")


def shops(w,marks):
    # Five distinct cladding systems in the sequence visible along the
    # reference frontage. All names are fictional, without the retail logos.
    bays = [
        (0.,5.30,-.329,"limestone","锦织"),
        (5.32,8.54,-.358,"stucco","蜀光"),
        (8.56,10.96,-.304,"ifs-shadow","蓉间"),
        (10.98,13.13,-.335,"limestone","玉树"),
        (13.15,15.81,-.356,"bronze","漫庭"),
    ]
    for i,(l,r,d,key,text) in enumerate(bays):
        w.a.model.group=IFS_COLLISION
        w.slab(l,r,-.007,1.025,d+.067,.04,key,"terrace")
        w.a.model.group=IFS_LAYER
        w.slab(l,r,.034,.073,d-.014,d+.07,"basalt")
        w.slab(l,r,.988,1.05,d-.012,d+.078,"steel")
        w.slab(l,r,.915,.922,d-.008,d+.069,"ifs-light")
        if i==0:
            for k in range(14):
                u=l+.036+k*.153
                w.slab(u,u+.058,.065,.905,d-.029,d+.075,"limestone")
            for b,t in ((.056,.42),(.486,.887)):
                showcase(w,l+.035,l+2.11,d+.05,b,t)
                showcase(w,l+2.16,l+3.59,d+.026,b,t,b<.4)
            for k in range(5):
                u=l+3.60+.322*k
                w.face(u,u+.005,.064,.903,d+.056,"steel")
            showcase(w,r-.55,r-.05,d+.024,.058,.42,True)
            w.slab(l,r,.424,.477,d-.045,d+.075,"limestone")
            w.slab(l,r,.438,.446,d-.048,d-.043,"brass")
        elif i==1:
            for j in range(3):
                u=l+.25+1.01*j
                showcase(w,u,u+.69,d+.025,.054,.396,j==1)
                showcase(w,u,u+.69,d+.025,.492,.783)
                for edge in (u,u+.69):
                    w.slab(edge-.016,edge+.016,.053,.80,d-.02,d+.069,"stucco")
        elif i==2:
            for j in range(14):
                u=l+.008+j*(r-l)/14
                w.a.face("shutter",[w.p(u,d+.053,.052),w.p(u+.009,d+.053,.052),
                                    w.p(u+.167,d+.053,.903),w.p(u+.158,d+.053,.903)])
            showcase(w,l+.53,r-.53,d+.019,.053,.419,True)
            showcase(w,l+.53,r-.53,d+.019,.478,.758)
            w.slab(l+.45,r-.45,.425,.459,d-.096,d+.07,"ifs-shadow")
            w.face(l+.46,r-.46,.427,.434,d-.099,"ifs-light")
        else:
            showcase(w,l+.055,r-.055,d+.043,.048,.399,True)
            showcase(w,l+.14,r-.14,d+.04,.487,.755)
            if i==4:
                for j in range(48):
                    u=l+.021+j*(r-l)/48
                    w.slab(u,u+.016,.415,.906,d-.026,d+.051,"brass")
                w.slab(l,r,.612,.658,d-.035,d+.05,"steel")
        if i==4:
            w.slab((l+r)*.5-.271,(l+r)*.5+.271,.744,.905,d-.046,d+.066,"ifs-shadow")
        sign(w,marks,text,(l+r)*.5,d-.058,.812 if i else .932,.104 if i else .055,
             "ifs-light" if i in (2,4) else "rail")
    return len(bays)


def projectors(w,marks,deck):
    boxes = [(4.78,1.41,1.31,2.58,"锦织"), (7.87,1.92,1.31,2.82,"蜀光"),
             (11.48,1.93,1.32,2.83,"蓉间"), (16.40,1.95,1.10,3.12,"春熙里")]
    for i,(u,width,b,t,text) in enumerate(boxes):
        l,r = u-width/2,u+width/2
        d = -.179 if i!=3 else -.261
        w.slab(l,r,b,t,d,1.31,"ifs-pane","rib")
        w.slab(l,r,b-.025,b+.015,d-.017,1.325,"steel")
        w.slab(l,r,t-.022,t+.027,d-.017,1.325,"seam")
        w.slab(l+.061,r-.061,t+.027,t+.033,d+.052,1.22,"ifs-opal")
        w.face(l+.013,r-.013,b+.018,t-.024,d-.013,"ifs-opal")
        # Laminated glass skins stand clear of the backing. Split the
        # panels at their supports and model the fixing discs and edge caps.
        n = round(width/.162)
        for k in range(1,n):
            x = l+k*width/n
            w.face(x-.009,x+.009,b+.018,t-.024,d-.016,"ifs-joint")
            w.face(x-.005,x+.003,b+.018,t-.024,d-.019,"ifs-silver")
            for j in (.07,.52,.93):
                h=b+j*(t-b)
                w.rod((x,d-.028,h),(x,d-.016,h),.009,"steel",6)
        for j in (.08,.52,.92):
            h=b+j*(t-b)
            w.face(l,r,h-.003,h+.003,d-.021,"ifs-joint")
        if i==1:
            for k in range(19):
                x=l+.075+k*.039
                w.face(x,x+.017,t-.31,t-.082,d-.024,"ifs-joint")
        for x in (l,r):
            for k in range(10):
                z=d+.014+(1.30-d)*k/10
                w.slab(x-.007,x+.007,max(b,deck),t-.02,z,z+.013,"steel")
        if i==3:
            w.face(l,r,b+.14,b+.49,d-.023,"ifs-pane")
            for j in range(11):
                x=l+j*width/11
                w.face(x,x+.014,b+.14,b+.49,d-.031,"ifs-silver")
                w.slab(x+.067,x+.108,b+.48,b+.509,d-.045,d-.009,"ifs-light")
        y=b+(t-b)*(.688 if i==3 else .40)
        w.slab(u-.33,u+.33,y-.136,y+.112,d-.035,d-.02,"ifs-deep" if i!=2 else "bronze")
        sign(w,marks,text,u,d-.043,y-.067,.156,"ifs-light")
    return boxes


def ellipsoid(w,u,d,y,rx,rz,ry,key,n=12,m=8,tilt=0):
    def p(i,j):
        lat,lon = pi*(i/m-.5),tau*j/n
        x,z = rx*cos(lat)*cos(lon),rz*cos(lat)*sin(lon)
        h = ry*sin(lat)
        return w.p(u+x*cos(tilt)+h*sin(tilt),d+z,y+h*cos(tilt)-x*sin(tilt))
    for j in range(n):
        w.a.face(key,[p(0,0),p(1,j+1),p(1,j)])
        for i in range(1,m-1):
            w.a.face(key,[p(i,j),p(i,j+1),p(i+1,j+1),p(i+1,j)])
        w.a.face(key,[p(m-1,j),p(m-1,j+1),p(m,0)])


def facade_silhouette(w):
    # Original black-and-ivory silhouette. The bent limbs turn back onto
    # the cladding and the forepaws rest on the parapet cap.
    x = 14.13
    ellipsoid(w,x,-.222,1.776,.366,.29,.535,"porcelain",22,15,-.32)
    ellipsoid(w,x-.126,-.191,2.075,.399,.291,.303,"ifs-shadow",20,14,-.27)
    ellipsoid(w,x-.216,-.025,2.351,.302,.273,.273,"porcelain",20,14)
    for side in (-1,1):
        ellipsoid(w,x-.216+side*.232,-.052,2.529,.092,.085,.105,"ifs-shadow")
        shoulder=x-.128+side*.29
        elbow=shoulder+side*.197
        w.rod((shoulder,-.191,2.045),(elbow,-.169,2.19),.141,"ifs-shadow",12)
        ellipsoid(w,elbow,-.17,2.19,.13,.14,.136,"ifs-shadow")
        w.rod((elbow,-.171,2.19),(elbow+side*.032,.12,2.165),.119,"ifs-shadow",12)
        ellipsoid(w,elbow+side*.032,.124,2.163,.127,.13,.121,"ifs-shadow")
        knee=x+.072+side*.26
        height=1.415+side*.093
        ellipsoid(w,knee,-.191,height+.052,.139,.206,.228,"ifs-shadow",15,10,-side*.5)
        w.rod((knee,-.179,height),(knee-side*.039,.008,height-.117),.102,"ifs-shadow",12)
        ellipsoid(w,knee-side*.039,-.041,height-.111,.106,.094,.131,"ifs-shadow",15,10,side*.3)
    ellipsoid(w,x+.112,-.492,1.646,.082,.065,.073,"porcelain")


def entrance(w):
    # Glazed lobby with a cantilevered corner canopy. Twin escalators start at
    # the plaza datum and run back into the first floor rather than ending in air.
    w.slab(15.86,18.34,1.042,1.109,-.76,.97,"steel","rib")
    w.slab(18.34,22.60,1.02,1.073,-.52,.97,"seam","rib")
    w.a.model.group=IFS_COLLISION
    w.slab(18.33,22.58,-.007,1.019,-.173,.6,"ifs-deep")
    w.a.model.group=IFS_LAYER
    for j in range(6):
        u=18.35+.70*j
        showcase(w,u+.025,u+.681,-.19,.033,.56,j in (1,3))
        showcase(w,u+.025,u+.681,-.19,.577,.993)
    for u in (15.916,18.231,19.79,21.97):
        w.a.model.group=IFS_COLLISION
        w.rod((u,-.411,-.007),(u,-.411,1.052),.042,"ifs-silver",12)
        w.a.model.group=IFS_LAYER
    for j in range(18):
        u=15.989+.36*j
        w.slab(u,u+.043,1.009,1.044,-.487,-.429,"ifs-light")
    w.a.model.group=IFS_FORECOURT
    w.slab(15.811,18.304,-.007,.034,-1.04,.1,"basalt","stone")
    for k in range(2):
        u=16.31+k*.39
        for j in range(25):
            d=-.926+j*.0372
            h=.034+.017*(j+1)
            w.slab(u,u+.369,.027,h,d,d+.0373,"shutter","wornstep")
            w.a.model.group=IFS_LAYER
            w.face(u,u+.369,h-.006,h,d-.0009,"brass")
            w.a.model.group=IFS_FORECOURT
        for s in (u,u+.357):
            w.a.face("ifs-pane",[w.p(s,-.926,.035),w.p(s,.004,.449),
                                 w.p(s,.004,.552),w.p(s,-.926,.138)])
            w.rod((s,-.926,.138),(s,.004,.552),.012,"ifs-shadow")
    w.a.model.group=IFS_LAYER
    w.slab(16.205,17.184,.431,.461,-.022,.04,"steel")
    w.face(16.205,17.184,.461,.96,-.004,"ifs-deep")
    for j in range(4):
        w.face(16.205+j*.24,16.215+j*.24,.461,.96,-.012,"ifs-silver")


def forecourt(w,rng):
    # v9 lane 73703992 runs at D=-4.61..-4.06 with a .4 half-width.
    # Keep the hardscape inside its kerb and leave two cross-street gaps
    # opposite the service alley and pedestrian path (U=6.43 and U=16).
    w.slab(-3.21,18.02,-.009,.028,-3.60,-.012,"basalt","sidewalk")
    w.a.clearings.append(Polygon([w.xy(u,d) for u,d in ((-3.21,-3.60),(18.02,-3.60),(18.02,0),(-3.21,0))]))
    for z in (-3.515,-2.693,-.979):
        w.slab(-3.20,18.015,.028,.030,z,z+.052,"basalt")
    for u in (-2.22,0,5.32,8.54,10.96,13.15,15.82,17.28):
        w.slab(u,u+.049,.028,.030,-3.448,-.527,"basalt")
    for u,n in ((-2.94,3),(1.06,4),(7.98,3),(12.03,3)):
        end=u+.834*(n-1)
        w.slab(u-.34,end+.34,.026,.087,-3.315,-2.848,"basalt","stone")
        w.slab(u-.292,end+.292,.087,.091,-3.264,-2.897,"garden")
        for j in range(n):
            w.a.tree(*w.xy(u+.834*j,-3.088),.686,.087,terrain=False,rng=rng)
    for u in (.23,4.943,11.319,14.981,17.584):
        w.rod((u,-3.176,.028),(u,-3.176,.854),.013,"shutter",8)
        w.rod((u,-3.176,.028),(u,-3.176,.144),.022,"steel",8)
        for h,k in ((.826,"ifs-light"),(.845,"steel")):
            w.a.circle(*w.xy(u,-3.176),.094,h,h+.019,k,12)


def roof_garden(w,deck,rng):
    # Elliptical arcade traced around the back of the public garden.
    # Fixed supports and overhead ribs share one ring, with a continuous deck.
    def edge(i,offset):
        th = -.18+i*(pi+.36)/64
        return w.xy(9.565+(6.75+offset)*cos(th),5.098+(4.06+offset)*sin(th))
    for i in range(64):
        p,q = edge(i,0),edge(i+1,0)
        a,b = edge(i,1.02),edge(i+1,1.02)
        plan = Polygon([p,q,b,a])
        w.a.solid(plan,deck+.472,deck+.514,"ifs-silver","rib")
        w.a.face("ifs-pane" if i%3 else "ifs-deep",[(*p,deck),(*q,deck),(*q,deck+.47),(*p,deck+.47)])
        w.a.rod((*p,deck),(*p,deck+.48),.014,"ifs-silver",5)
        w.a.rod((*p,deck+.517),(*a,deck+.517),.009,"steel",4)
        w.a.rod((*p,deck+.42),(*q,deck+.42),.013,"ifs-light",4)
    for u,v in ((5.395,6.945),(8.81,10.52),(12.448,13.182)):
        w.slab(u,v,deck,deck+.354,.41,1.295,"ifs-pane","rib")
        for i in range(1,round((v-u)/.145)):
            x=u+.145*i
            w.face(x,x+.011,deck,deck+.35,.401,"steel")
    # Rear mechanical volumes are recessed behind the garden.
    for u in (3.02,8.47,12.9):
        w.slab(u,u+3.5,deck,deck+.673,10.31,11.75,"limestone","rib")
        for i in range(7):
            x=u+.18+.45*i
            w.slab(x,x+.347,deck+.67,deck+.849,10.84,11.62,"shutter","steel")
            for d in (11.05,11.408):
                w.a.circle(*w.xy(x+.178,d),.111,deck+.849,deck+.868,"ifs-shadow",12)
    # These trees root in the raised planter. Do not run terrain snap on them.
    trees=0
    for u,d,x,z,n in [(4.83,4.07,1.41,1.48,7),(6.75,6.59,1.49,.71,4),
                      (9.63,7.59,1.02,.61,3),(12.33,6.24,1.227,1.01,5),
                      (13.85,3.99,1.285,1.19,4),(9.804,3.05,1.62,.699,3)]:
        w.a.solid(w.oval(u,d,x,z),deck,deck+.061,"limestone")
        w.a.solid(w.oval(u,d,x-.041,z-.041),deck+.06,deck+.083,"lawn")
        for i in range(n):
            q = tau*i/n
            U,D = u+.644*x*cos(q),d+.609*z*sin(q)
            w.a.tree(*w.xy(U,D),rng.uniform(.46,.76),deck+.078,terrain=False,rng=rng)
            trees+=1
    w.a.solid(w.oval(8.82,5.098,1.247,.877),deck,deck+.07,"basalt")
    w.a.solid(w.oval(8.82,5.098,1.168,.808),deck+.07,deck+.081,"pool")
    w.a.circle(*w.xy(8.82,5.098),.31,deck+.076,deck+.156,"limestone")
    for j in range(4):
        u=8.82+.135*cos(j*pi*.5)
        d=5.098+.135*sin(j*pi*.5)
        w.rod((u,d,deck+.15),(u,d,deck+.70-.08*j),.071,"bronze",6)
    return trees


def chunxi_ifs(a):
    a.model.group = IFS_LAYER
    rng = Random(430060724)
    outline = a.lookup[PODIUM][1]
    start,end = list(outline.exterior.coords)[7:9]
    if dist(start,(144.90,15.79))>.025 or dist(end,(135.55,30.44))>.025:
        raise ValueError("Re-register the IFS frontage after a change to its v9 outline")
    w = Wall(a,start,end)
    marks = glyphs(a)
    deck = 21*a.u
    a.model.group = IFS_COLLISION
    a.solid(outline,-.008,deck,"limestone","terrace")
    for key in LINKS:
        a.solid(a.lookup[key][1],-.008,deck+.279,"ifs-deep","rib")
    a.model.group = IFS_LAYER
    for wall in edges(a,outline):
        if wall.length < .85:
            continue
        for j in range(1,12):
            h=j*deck/12
            wall.face(0,wall.length,h,h+.006,-.002,"seam")
        wall.slab(0,wall.length,deck-.029,deck+.046,-.03,.055,"shutter","steel")
        if wall.length < w.length-.01:
            for j in range(2):
                h=.087+j*.659
                wall.face(0,wall.length,h,h+.547,-.005,"ifs-pane")
                n=round(wall.length/.212)
                for k in range(n):
                    x=wall.length*k/n
                    wall.face(x,x+.012,h,h+.547,-.01,"steel")
    towers = []
    for i,(way,h,floors,ids) in enumerate(TOWERS):
        plan = union_all([a.lookup[k][1] for k in ids]).simplify(.026)
        if plan.geom_type!="Polygon":
            raise ValueError("IFS office footprint fragments do not meet")
        tower(a,plan,i,h,floors,rng)
        towers.append({"way":way,"heightM":h,"levels":floors,
                       "areaM2":round(plan.area/a.u**2),"centreXZ":list(plan.centroid.coords[0])})
    w.slab(-.05,15.833,-.008,.034,-.509,.015,"basalt","stone")
    for j in range(48):
        u=.049+j*.328
        w.slab(u,u+.036,1.047,1.064,-.079,-.014,"ifs-light")
    bays = shops(w,marks)
    boxes = projectors(w,marks,deck)
    entrance(w)
    facade_silhouette(w)
    trees = roof_garden(w,deck,rng)
    a.model.group = IFS_FORECOURT
    forecourt(w,rng)
    a.report["chunxiIFS"] = {
        "footprints":sorted(IFS_PARTS), "towers":towers,
        "source":"BBBike OSM ways, tower source:height=emporis.com, not field verified",
        "podium":{"way":430060724,"heightM":21,"levels":7,"source":"OSM estimate"},
        "detailEvidence":"Estimated from eight user model views. Original generic facade silhouette and fictional labels. No image pixels.",
        "retailFronts":bays,"projectingCases":len(boxes),"roofTrees":trees,"forecourtTrees":13,
        "frontage":[start,end],"frontLengthM":round(w.length/a.u,2),
    }


def ifs_cameras(detail,views):
    views.update({"ifs-front":(140,23,21,-122,9,(2080,1140)),
                  "ifs-roof":(144,27,34,-109,38,(2100,1400)),
                  "ifs-towers":(144,27,40,-119,22,(1640,1920))})
    detail.near_views.update({
        "ifs-front":((134.86,20.02,.815),(139.31,25.56,1.45),20),
        "ifs-roof":((128.04,6.3,15.55),(143.61,26.80,3.715),35),
        "ifs-towers":((96.,13.,33.),(144.,26.4,11.3),51),
    })
