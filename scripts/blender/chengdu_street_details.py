"""Reference-led frontage and tea garden models, in the registered v9 scene."""
from math import cos, hypot, pi, sin, tau

from shapely.geometry import Point, Polygon


# Explicit footprint-edge selections. These local reference cues are transferable forms;
# images don't identify the exact storefronts represented by these OSM-derived footprints.
FRONTAGES = {
    "building-66051970-0-1244": ("timber", (-125.775, -70.36)),
    "building-66051970-0-1247": ("plaster", (-123.025, -67.785)),
    "building-66051970-0-1445": ("brick-arch", (-121.475, -68.285)),
    "building-66051970-0-1447": ("lattice", (-119.725, -67.435)),
    "building-66051970-0-1448": ("brick-arch", (-116.95, -65.835)),
    "building-66051970-0-1450": ("timber", (-118.375, -65.56)),
    "building-66051970-0-1451": ("plaster", (-116.775, -64.835)),
    "building-66051970-0-1453": ("lattice", (-113.8, -63.335)),
}


class Frontage:
    def __init__(self, a, outline, building_id, wall):
        self.a = a
        self.style, anchor = FRONTAGES[building_id]
        pts = list(outline.exterior.coords)
        p,q = min(zip(pts,pts[1:]), key=lambda e: hypot((e[0][0]+e[1][0])/2-anchor[0], (e[0][1]+e[1][1])/2-anchor[1]))
        dx,dz = q[0]-p[0],q[1]-p[1]
        self.length = hypot(dx,dz)
        self.edge = (p,q)
        self.axis = dx/self.length,dz/self.length
        self.normal = -self.axis[1],self.axis[0]
        self.mid = self.length/2
        if outline.contains(Point(*self.pt(self.mid,.02,0)[:2])):
            self.normal = -self.normal[0],-self.normal[1]
        self.wall = wall
        self.base = .119
        self.door_height = min(.368,wall-.090)
        self.half = .121 if self.style=="brick-arch" else .154
        self.is_entry = self.style in ("brick-arch","timber")
        self.recess = .068
        # Limit the recess to the chosen face of the registered footprint.
        self.cut = self.quad(self.mid-self.half,self.mid+self.half,-self.recess,.07)

    def pt(self,u,v,y):
        p,_ = self.edge
        return p[0]+u*self.axis[0]+v*self.normal[0],p[1]+u*self.axis[1]+v*self.normal[1],y

    def quad(self, left, right, back, front):
        return Polygon([self.pt(u,v,0)[:2] for u,v in [(left,back),(right,back),(right,front),(left,front)]])

    def panel(self,l,r,b,t,v,key):
        self.a.face(key,[self.pt(u,v,y) for u,y in [(l,b),(r,b),(r,t),(l,t)]])

    def lintel(self,l,r,b,t,back,front,key):
        self.a.solid(self.quad(l,r,back,front),b,t,key)

    def rail(self,u,y,U,Y,v,rad,key):
        self.a.rod(self.pt(u,v,y),self.pt(U,v,Y),rad,key,6)

    def trim(self,half,low,high,depth,key):
        x=self.mid
        for i in (-1,1):
            self.lintel(x+i*half-.010,x+i*half+.010,low,high,depth-.013,depth,key)
        for y in (low,high):
            self.lintel(x-half,x+half,y-.008,y+.008,depth-.013,depth,key)

    def lattice(self,l,r,b,t,depth,columns,diamond=False):
        self.panel(l,r,b,t,depth,"laneglass")
        for n in range(columns+1):
            u=l+(r-l)*n/columns
            self.rail(u,b,u,t,depth+.009,.004,"darkwood")
        for n in range(4):
            y=b+(t-b)*n/3
            self.rail(l,y,r,y,depth+.009,.004,"darkwood")
        if diamond:
            dx=(r-l)/columns
            dy=(t-b)/3
            for i in range(columns):
                for j in range(3):
                    x,y=l+i*dx,b+j*dy
                    for (u,v),(U,V) in zip(
                        ((x,y+dy/2),(x+dx/2,y),(x+dx,y+dy/2),(x+dx/2,y+dy)),
                        ((x+dx/2,y),(x+dx,y+dy/2),(x+dx/2,y+dy),(x,y+dy/2)),
                    ):
                        self.rail(u,v,U,V,depth+.014,.0018,"timber")

    def door(self):
        x,h,s,b,d=self.mid,self.door_height,self.half,self.base,self.recess
        arch=self.style=="brick-arch"
        rise=.050 if arch else 0
        for j in range(20):
            l,r=x-s+2*s*j/20,x-s+2*s*(j+1)/20
            def top(u):
                return h+rise*max(0,1-((u-x)/s)**2)**.5
            self.a.face("coalbrick",[self.pt(l,0,top(l)),self.pt(r,0,top(r)),
                                      self.pt(r,0,self.wall),self.pt(l,0,self.wall)])
            self.a.face("timber",[self.pt(l,-d+.003,b),self.pt(r,-d+.003,b),
                                   self.pt(r,-d+.003,top(r)),self.pt(l,-d+.003,top(l))])
            if j%2==0:
                self.rail(l,b,l,top(l),-d+.007,.0015,"darkwood")
            self.a.face("sill",[self.pt(l,0,top(l)),self.pt(r,0,top(r)),
                                 self.pt(r,-d,top(r)),self.pt(l,-d,top(l))])
        self.rail(x,b,x,h,-d+.010,.0035,"darkwood")
        for sign in (-1,1):
            self.rail(x+sign*.026,b+.101,x+sign*.026,b+.125,-d+.015,.004,"brass")
        for j in range(2 if arch else 3):
            self.lintel(x-s-.047,x+s+.047,.021,b-.044+j*.021,-d,.104-.028*j,
                        "wornstep" if j==0 else "limestone")
        self.lintel(x-s,x+s,b-.019,b,-d,.017,"wornstep")
        if arch:
            for side in (-1,1):
                l,r=sorted([x+side*s,x+side*(s+.052)])
                self.lintel(l,r,b,h,-.009,.036,"wornstep")
                for y in (b+.044,b+.083,b+.128,h-.017):
                    self.lintel(l,r,y,y+.003,.035,.037,"sill")
                l,r=sorted([x+side*(s+.052),x+side*(s+.079)])
                self.lintel(l,r,.044,h+.054,-.008,.018,"coalbrick")
            for j in range(13):
                def point(angle,pad,offset):
                    return self.pt(x+(s+pad)*cos(angle),offset,h+(rise+.6*pad)*sin(angle))
                lo,hi=(j+.02)*pi/13,(j+.98)*pi/13
                for inner,outer,v in [(0,.028,.049),(.030,.052,.036)]:
                    self.a.face("wornstep",[point(lo,inner,v),point(hi,inner,v),
                                             point(hi,outer,v),point(lo,outer,v)])
                    self.a.face("sill",[point(lo,inner,v),point(lo,inner,-.010),
                                         point(hi,inner,-.010),point(hi,inner,v)])
            self.lintel(x-.235,x+.235,h+.090,h+.115,-.008,.061,"coalbrick")
            self.lintel(x-.248,x+.248,h+.115,h+.127,-.008,.069,"wornstep")
            self.lintel(x-.021,x+.021,h+.041,h+.093,.031,.068,"limestone")
        else:
            for sign in (-1,1):
                u=x+sign*(s+.018)
                self.lintel(u-.021,u+.021,b-.019,h+.036,-.015,.050,"darkwood")
                self.lintel(u-.027,u+.027,.051,b+.015,-.017,.056,"wornstep")
            self.lintel(x-s-.052,x+s+.052,h,h+.035,-.013,.052,"timber")
            self.lintel(x-s-.060,x+s+.060,h+.037,h+.059,-.013,.063,"darkwood")
            self.lintel(x-.160,x+.160,h+.077,h+.126,-.009,.028,"timber")
            self.trim(.157,h+.079,h+.124,.035,"darkwood")
            self.a.eaves(self.pt,self.mid,.70,h+.128,.08,.042,.05,18,outer=.118,inner=-.091)
            self.a.lantern(*self.pt(x-s-.039,.079,h+.021))

    def build(self):
        x,span,top=self.mid,self.length,self.wall
        if self.is_entry:
            self.door()
        if self.style=="brick-arch":
            # The reference street has long sections of uninterrupted brick.
            if span>2:
                self.panel(.18,.47,.20,.34,.009,"darkwood")
                self.lattice(.198,.452,.217,.324,.016,5,True)
            return
        for center in ([x] if not self.is_entry else [x-.42,x+.42]):
            half=min(.265,span*.21) if not self.is_entry else min(.150,span*.135)
            bottom=.224 if self.style=="plaster" else .176
            high=min(top-.072,.423)
            if self.style=="plaster":
                self.panel(center-half-.055,center+half+.055,bottom-.032,high+.035,.007,"stucco")
                self.panel(center-half,center+half,bottom,high,.012,"laneglass")
                self.rail(center,bottom,center,high,.021,.005,"timber")
                for u in (center-half,center+half):
                    self.rail(u,bottom,u,high,.025,.007,"timber")
                self.lintel(center-half-.028,center+half+.028,bottom-.031,bottom-.009,-.01,.045,"wornstep")
                for y in (bottom,high):
                    self.rail(center-half,y,center+half,y,.021,.006,"timber")
            else:
                self.panel(center-half-.026,center+half+.026,.122,bottom-.010,.013,"timber")
                self.lattice(center-half,center+half,bottom,high,.016,8 if not self.is_entry else 5,True)
                for y in (bottom-.011,high+.006):
                    self.rail(center-half-.021,y,center+half+.021,y,.034,.008,"darkwood")
            for u in (center-half-.043,center+half+.043):
                self.lintel(u-.011,u+.011,.121,high+.044,-.005,.029,"darkwood")


def tea_gate(a, path):
    # The path establishes the heading. Central clear opening and side bays use
    # human-scale proportions inferred from the existing photo group.
    center = path.interpolate(.34)
    sample = path.interpolate(.55)
    dx,dz = sample.x-center.x,sample.y-center.y
    scale=hypot(dx,dz)
    tx,tz=dx/scale,dz/scale
    def p(u,v,h):
        return center.x-tz*u+tx*v,center.y+tx*u+tz*v,h
    def slab(l,r,b,t,back,front,key):
        a.solid(Polygon([p(u,v,0)[:2] for u,v in [(l,back),(r,back),(r,front),(l,front)]]),b,t,key)
    # Four wood columns, staggered heights, stone shoes and articulated brackets.
    for u in (-.277,-.130,.130,.277):
        central=abs(u)<.2
        y=.369 if central else .257
        slab(u-.029,u+.029,.045,.082,-.036,.036,"wornstep")
        slab(u-.025,u+.025,.082,.101,-.028,.028,"stone")
        slab(u-.014,u+.014,.095,y,-.016,.016,"darkwood")
        for v in (-.016,.016):
            a.rod(p(u,v,y-.077),p(u,v*3.1,y-.026),.008,"timber",5)
            a.rod(p(u,v,y-.052),p(u+(.026 if u<0 else -.026),v,y-.016),.006,"darkwood",6)
        slab(u-.024,u+.024,y-.018,y+.007,-.031,.031,"timber")
    for mid,wide,y,lift in [(0,.338,.368,.047),(-.219,.230,.249,.050),(.219,.230,.249,.050)]:
        slab(mid-wide*.46,mid+wide*.46,y-.026,y,-.038,.038,"darkwood")
        a.eaves(p,mid,wide,y,.068,.038,lift,15,outer=.087,inner=-.087)
    slab(-.112,.112,.281,.348,-.022,.022,"darkwood")
    slab(-.093,.093,.289,.339,-.024,.024,"ink")
    a.lettering("park-name",lambda u,v:p(.034*u-.069,-.026,.298+.035*v),"sill", reverse=True)
    for u in (-.177,.177):
        a.lantern(*p(u,-.062,.247),scale=.58)
    # Ribbon paving sits on the existing walking alignment. No step across the path.
    apron=path.buffer(.227, cap_style="flat")
    a.solid(apron,.002,.045,"wornstep","path")
    side=path.offset_curve(.251)
    other=path.offset_curve(-.251)
    for line in (side,other):
        for j in range(1,5):
            q=line.interpolate(j/5,normalized=True)
            a.circle(q.x,q.y,.016,.05,.128,"timber",6)
    eye=p(.035,-.87,.215)
    look=p(.018,.11,.261)
    a.near_views["tea-gate"]=(eye,look,24)
    a.report["teaGate"]={"clearWidthGameUnits":.232,"roofBays":3,"placement":"inferred on mapped pedestrian path"}
    a.report["streetProbes"]["gateClearance"] = [
        [p(u,-.115,.055),p(u,.115,.055)] for u in (-.075,0,.075)
    ] + [[p(u,-.115,.208),p(u,.115,.208)] for u in (-.075,0,.075)]
    return apron


def tea_table(a,x,z,angle):
    ca,sa=cos(angle),sin(angle)
    def p(u,v,h):
        return x+ca*u-sa*v,z+sa*u+ca*v,h
    a.circle(x,z,.064,.101,.111,"timber",16)
    for j in range(4):
        t=tau*j/4+angle
        end=x+.048*cos(t),z+.048*sin(t)
        a.rod((x,z,.093),(*end,.048),.006,"cedarwood",5)
    for u,v in [(0,0),(.035,.022),(-.030,-.026)]:
        a.rod(p(u,v,.112),p(u,v,.128),.009,"porcelain",8,.013)
        a.rod(p(u,v,.129),p(u,v,.130),.004,"sill",6)
    for s in (-1,1):
        # Side frames meet actual inclined backrests. Woven seat field has a
        # narrow perimeter frame and two subtly different bands of bamboo.
        inner=s*.082
        outer=s*.135
        z0=.087
        a.face("wicker",[p(-.032,inner,z0),p(.032,inner,z0),p(.032,outer,z0+.003),p(-.032,outer,z0+.003)])
        for u in (-.035,.035):
            a.rod(p(u,inner,.046),p(u,inner,.111),.0045,"bamboo",6)
            a.rod(p(u,outer,.046),p(u,outer+s*.010,.157),.005,"bamboo",6)
            a.rod(p(u,inner,.11),p(u,outer+s*.004,.119),.0045,"bamboo",6)
            a.rod(p(u,inner,.089),p(u,outer,.093),.004,"bamboo",6)
        for h in (.092,.117,.142,.157):
            a.rod(p(-.036,outer+s*(h-.093)*.14,h),p(.036,outer+s*(h-.093)*.14,h),.0045,"bamboo",6)
        for j in range(1,8):
            u=-.034+.068*j/8
            a.rod(p(u,outer,.094),p(u,outer+s*.008,.15),.0015,"wicker",4)
