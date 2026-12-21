"""Tianfu exterior studies in the registered v9 coordinate system.

Ground locations follow v9. The elevations and finish sizes are estimates
from separate east/west and south-facing photo studies, not survey data.
"""
from math import cos, sin, tau, pi, hypot
from shapely import orient_polygons

# The southeast and southwest high-rise footprints have different setbacks,
# including two round corners. Preserve the supplied boundary at the base.
TOWERS = {
    "building-12528940732-0-0": ("fluted", 31),
    "building-12528940752-0-0": ("fluted", 40),
    "building-210411040-0-0": ("cross", 30),
    "building-6525775802-0-0": ("blue", 37),
    "building-6525775822-0-0": ("blue", 38),
}

def south_canopy(a,g,h):
    """The two long narrow southern footprints include a tagged roof.
    Keep the frame on the v9 outline. Post spacing and glazing are estimates.
    """
    a.solid(g,.383,.405,"steel","skylight")
    a.flat(g,.382,"glass")
    edges=orient_polygons(g,exterior_cw=True).exterior.coords
    for (x,z),(u,v) in zip(edges,edges[1:]):
        length=hypot(u-x,v-z)
        if length<.2:
            continue
        bays=max(1,round(length/.43))
        def point(t,y):
            return x+(u-x)*t,z+(v-z)*t,y
        a.rod(point(0,.356),point(1,.356),.018,"rail",6)
        a.rod(point(0,.146),point(1,.146),.006,"steel",5)
        for j in range(bays):
            t=j/bays
            a.rod(point(t,h),point(t,.389),.014,"steel",8)
            a.rod(point(t,h),point(t,.117),.022,"basalt",8)
            a.rod(point(t,.315),point(t+.27/bays,.382),.01,"sill",6)
            a.rod(point(t+.5/bays,.159),point(t+.5/bays,.376),.004,"rail",5)
            a.face("glass",[point(t,.078),point(t,.137),point(t+1/bays,.137),point(t+1/bays,.078)])
    a.report.setdefault("southCanopyBays",[]).append(round(g.area,4))

def south_podium(a, g, top):
    """Warm stone podium with a continuous glazed base and folded metal screen."""
    a.model.group="04 | South skyline"
    a.solid(g,-.006,top,"gallery","rib")
    a.solid(g.buffer(.044,join_style="mitre"),top-.056,top+.01,"weathered")
    a.model.group="04 | Tianfu facade"
    edges=orient_polygons(g,exterior_cw=True).exterior.coords
    for (x,z),(u,v) in zip(edges,edges[1:]):
        dx,dz=u-x,v-z
        length=hypot(dx,dz)
        if length<.19:
            continue
        def plane(lo,hi,y,h,d,mat):
            def p(f,b):
                return x+dx*f-dz*d/length,z+dz*f+dx*d/length,b
            a.face(mat,[p(lo,y),p(hi,y),p(hi,h),p(lo,h)])
        plane(0,1,.06,.94,.006,"atrium")
        plane(0,1,.94,1.05,.036,"weathered")
        plane(0,1,top-.39,top-.15,.008,"smoke")
        bays=max(1,round(length/.52))
        for i in range(bays):
            plane(i/bays,(i+.14)/bays,.032,1.06,.046,"sill")
            plane((i+.14)/bays,(i+.99)/bays,.47,.49,.022,"steel")
            for j in (0,.5):
                plane((i+j)/bays,(i+j+.047)/bays,top-.41,top-.14,.014,"rail")
        # A recessed blank of vertical bronze fins replaces advertising.
        if length>3:
            width=max(32,round(length*13))
            plane(.126,.874,1.266,top-.727,.032,"weathered")
            plane(.14,.86,1.34,top-.81,.046,"mirror")
            for j in range(width):
                start=.14+.72*j/width
                plane(start,start+.28/width,1.34,top-.81,.063,"fold")
            for i in range(3):
                plane(.04,.071,1.38+i*.55,1.62+i*.55,.016,"ink")
                plane(.929,.96,1.38+i*.55,1.62+i*.55,.016,"ink")

def south_elevation(a, key, g, top):
    style, floors = TOWERS[key]
    a.model.group="04 | South skyline"
    sill=1.67 if style=="blue" else 1.26
    a.solid(g,-.006,sill,"terrace","sill")
    tower=g.buffer(-.058,join_style="mitre")
    a.solid(tower,sill,top,"smoke","felt")
    a.solid(tower.buffer(.045,join_style="mitre"),top-.11,top,"steel")
    a.solid(tower.buffer(-.26,join_style="mitre"),top,top+.135,"seam","rib")
    if style=="blue":
        a.solid(tower.buffer(.028),top*.64,top*.64+.24,"ink")
    a.model.group="04 | Tianfu facade"
    pitch=(top-sill)/(floors-4)
    panels=0
    for footprint,base in [(g,True),(tower,False)]:
        edges=orient_polygons(footprint,exterior_cw=True).exterior.coords
        for (x,z),(u,v) in zip(edges,edges[1:]):
            dx,dz=u-x,v-z
            length=hypot(dx,dz)
            if length<.065:
                continue
            def panel(l,r,b,t,d,mat):
                def pt(f,h):
                    return x+dx*f-dz*d/length,z+dz*f+dx*d/length,h
                a.face(mat,[pt(l,b),pt(r,b),pt(r,t),pt(l,t)])
            if base:
                n=max(1,round(length/.51))
                panel(0,1,.065,.49,.004,"mirror")
                panel(0,1,sill-.215,sill-.13,.006,"smoke")
                for j in range(n):
                    panel(j/n,(j+.17)/n,.054,sill-.016,.015,"sill")
                    panel((j+.2)/n,(j+.99)/n,.45,.54,.025,"rail")
                    if style!="blue":
                        panel((j+.2)/n,(j+.97)/n,.56,sill-.263,.008,"smoke")
                        panel((j+.55)/n,(j+.6)/n,.56,sill-.263,.012,"steel")
                continue
            n=max(1,round(length/(.32 if style=="fluted" else .18)))
            panels+=n
            for j in range(n):
                panel(j/n,(j+.982)/n,sill,top-.11,.004,"mirror" if j%6 in (0,1) else "smoke")
                colour="sill" if style=="fluted" else "steel" if style=="cross" else "ink"
                panel(j/n,(j+(.165 if style=="fluted" else .066))/n,sill,top-.11,.016,colour)
                if style=="fluted" and j%3==0:
                    panel(j/n,(j+.34)/n,sill,top,.027,"limestone")
            for j in range(floors-4):
                h=sill+j*pitch
                panel(0,1,h,h+.027 if style!="cross" else h+.052,.012,"steel" if style=="cross" else "ink")
            if style=="cross":
                # Cross-bracing follows the facets of the rounded tower.
                for j in range(0,24,4):
                    low=sill+j*pitch
                    for k in range(max(1,round(length/.72))):
                        w=1/max(1,round(length/.72))
                        for s in (0,1):
                            a.face("steel",[(x+dx*w*(k+b)-dz*.026/length,z+dz*w*(k+b)+dx*.026/length,low+h)
                                for b,h in ((s,0),(s,.055),(1-s,pitch*4),(1-s,pitch*4-.055))])
    a.report.setdefault("southElevations",[]).append({"id":key,"bays":panels,"style":style,
        "facade":"photo interpretation on v9 footprint, proportions estimated"})

def fountain(a,x,z,y,east):
    height=1.86 if east else 1.16
    cap=.40 if east else .54
    radius=.085 if east else .076
    def at(t,r,h):
        return (x+cos(t)*r*height,z+sin(t)*r*height,y+h*height)
    def drum(r,b,t,mat):
        a.circle(x,z,r*height,y+b*height,y+t*height,mat,64)
    drum(radius,0,cap-.028,"patina")
    drum(radius+.027,0,.045,"basalt")
    for h in (.047,.066,cap-.105,cap-.087):
        drum(radius+.004,h,h+.007,"gilt")
    # Interlocking right-angle frets around the foot and neck of the drum.
    for low in (.054,cap-.098):
        for j in range(24):
            def key(u,v):
                return at(tau*(j+u)/24,radius+.0045,low+v*.012)
            for l,b,r,t in ((0,0,.5,.22),(.42,.2,.5,.69),(.42,.68,.82,.9),(.74,0,.82,.7),(.74,0,1,.22)):
                a.face("gilt",[key(l,b),key(r,b),key(r,t),key(l,t)])
    # Shallow gilded curls on the bronze drum. Kept independent of signage.
    for j in range(12):
        for k in range(4 if east else 6):
            def scroll(t,dr):
                r=.021*(1-t)+dr
                theta=t*tau*1.24
                return at((j+.5*(k%2))*tau/12+cos(theta)*r/radius,radius+.001,
                          .092+k*.055+sin(theta)*r*1.36)
            for i in range(13):
                a.face("gilt",[scroll(i/13,0),scroll(i/13,.005),
                               scroll((i+1)/13,.005),scroll((i+1)/13,0)])
    def dish(r,h):
        # A flattened, stepped shell and pale metal drip edge.
        profile=[(.065,h-.073),(.133*r+.065,h-.060),(.7*r,h-.036),
                 (.87*r,h-.027),(.96*r,h-.018),(r,h-.006),(r,h),(.94*r,h+.005),(.04,h+.005)]
        for (r1,h1),(r2,h2),mat in zip(profile,profile[1:],
                ("patina","verdigris","gilt","verdigris","verdigris","steel","porcelain","verdigris")):
            a.arch_ring(x,z,r1*height,y+h1*height,r2*height,y+h2*height,mat,112)
        for j in range(56):
            a.rod(at(tau*j/56,r*.92,h),at(tau*j/56,r*.92,h+.013),.0035,"steel",5)
        # Recessed meander: each corner follows the slope of the saucer
        # between its 70% and 87% rings. Narrow seams catch the underside light.
        count=108 if not east else 64
        for j in range(count):
            def fret(u,v):
                return at(tau*(j+u)/count,r*(.711+.14*v),h-.0369+.00741*v)
            for l,b,u,t in ((0,0,.16,.78),(.15,.55,.72,.78),(.56,.27,.72,.55),
                            (.16,.02,.87,.25),(.85,0,1,1)):
                a.face("patina",[fret(l,b),fret(u,b),fret(u,t),fret(l,t)])
    drum(.017,cap-.032,1.001,"porcelain")
    dish(.345 if east else .825,cap)
    if east:
        drum(.039,cap,.689,"sill")
        dish(.265,.70)
    def ribbon(t,w,d):
        angle=(-.14 if east else -.08)-tau*(1.40 if east else .91)*t
        h=(.394 if east else .018)+t*(.587 if east else .96)
        r=(.349 if east else .775)*(1-.70*t*t)
        thickness=(.055 if east else .102)*(1-.49*t)
        return at(angle,r+d,h+w*thickness)
    # Rounded edge returns and two channels across the full length. The
    # lower end of the east ribbon seats in the lower dish.
    shape=[(0,-.005),(.04,.001),(.16,.004),(.295,.002),(.32,-.001),(.344,.002),
           (.49,.006),(.62,.002),(.646,-.001),(.67,.002),(.86,.004),(.96,.001),
           (1,-.005),(1,-.018),(.94,-.024),(.08,-.024),(0,-.018)]
    for j in range(168):
        p,q=j/168,(j+1)/168
        for i,((w,d),(v,e)) in enumerate(zip(shape,shape[1:]+shape[:1])):
            mat="brass" if i in (3,4,7,8,12,16) else "gilt"
            a.face(mat,[ribbon(p,w,d),ribbon(q,w,d),ribbon(q,v,e),ribbon(p,v,e)])
    for t in (0,1):
        a.face("gilt",[ribbon(t,w,d) for w,d in shape])
    a.rod(ribbon(1,.48,-.012),at(0,0,.99),.016,"gilt",8,.021)
    a.report.setdefault("fountainStudy",[]).append({"side":"east" if east else "west",
        "base":[x,z,y],"estimatedHeight":height,"dishes":2 if east else 1})

def west_pool_edge(a,x,z):
    # Separate joints on the stone facing from the metal water lip. No
    # projecting geometry on the adjoining walkable paving.
    for j in range(144):
        def edge(u,r,h):
            t=tau*(j+u)/144
            return x+r*cos(t),z+r*sin(t),h
        colour=("basalt","basalt","rail","basalt","basalt","patina","basalt")[j%7]
        a.face(colour,[edge(0,2.491,.092),edge(.976,2.491,.092),
                       edge(.976,2.491,.136),edge(0,2.491,.136)])
        a.face("ink",[edge(.976,2.491,.092),edge(1,2.491,.092),
                      edge(1,2.491,.136),edge(.976,2.491,.136)])
        a.rod(edge(.5,2.334,.105),edge(.5,2.334,.136),.0038,"steel",5,.002)
    for i in range(16):
        u,v=x+1.16*cos(tau*i/16),z+1.16*sin(tau*i/16)
        a.circle(u,v,.049,.127,.204,"patina",16)
        a.circle(u,v,.051,.191,.196,"gilt",16)
        a.circle(u,v,.042,.204,.207,"basalt",16)

def east_gallery(a,x,z):
    # Two opposing crescent canopies, separated by a clear central apron.
    a.circle(x,z,.643,-.618,-.548,"basalt",96)
    a.circle(x,z,.599,-.548,-.534,"pool",96)
    a.rim(x,z,.65,.044,-.559,-.494,"patina")
    a.circle(x,z,.278,-.536,-.484,"basalt")
    a.rim(x,z,1.38,.019,-.618,-.612,"patina")
    for side in (0,pi):
        def point(t,r,h):
            return x+cos(t+side)*r,z+sin(t+side)*r,h
        for j in range(26):
            l,r=-.82+1.64*j/26,-.82+1.64*(j+1)/26
            for r0,h0,r1,h1,mat in [(1.42,-.616,1.42,-.337,"canopy"),
                    (1.42,-.337,1.93,-.248,"glass"),(1.93,-.248,2.35,-.305,"skylight"),
                    (2.35,-.305,2.35,-.612,"mirror")]:
                a.face(mat,[point(l,r0,h0),point(r,r0,h0),point(r,r1,h1),point(l,r1,h1)])
                a.rod(point(l,r0,h0),point(l,r1,h1),.006,"steel",5)
                a.rod(point(l,r1,h1),point(r,r1,h1),.007,"steel",5)
        for t in (-.82,.82):
            a.face("canopy",[point(t,r,h) for r,h in [(1.42,-.616),(1.42,-.337),
                        (1.93,-.248),(2.35,-.305),(2.35,-.616)]])
            for j in range(8):
                r=1.42+j*.13
                a.rod(point(t,r,-.617),point(t,r,-.337+.07*sin(j*pi/7)),.009,"sash",5)
    # Broad copper fascia with alternating raised diamond folds and a narrow cornice.
    for i in range(128):
        def point(w,r,h):
            return (x+r*cos((i+w)*tau/128),z+r*sin((i+w)*tau/128),h)
        ring=[point(0,2.59,-.14),point(1,2.59,-.14),point(1,2.667,.069),point(0,2.667,.069)]
        peak=point(.5,2.60,-.036)
        for j,mat in enumerate(("redstone","weathered","fold","granitejoint")):
            a.face(mat,[peak,ring[j-1],ring[j]])
        a.rod(point(0,2.616,.095),point(1,2.616,.169),.0035,"patina",4)
        a.rod(point(0,2.616,.169),point(1,2.616,.095),.0035,"patina",4)
    for h in (.093,.166):
        a.rim(x,z,2.625,.012,h,h+.006,"patina",128)

def medallion(a):
    # Low convex bronze cap with concentric stone courses and radial inlays.
    for r,h,m in [(.88,.082,"basalt"),(.842,.096,"patina"),(.793,.111,"basalt"),
                  (.71,.154,"patina"),(.701,.16,"brass")]:
        a.circle(0,0,r,.067,h,m,108)
    def surface(r):
        return .16+.054*(1-(r/.70)**2)
    for j in range(12):
        r=.70*j/12
        a.arch_ring(0,0,r,surface(r),r+.70/12,surface(r+.70/12),"brass",108)
    a.rim(0,0,.563,.011,surface(.563),surface(.553)+.002,"gilt")
    for i in range(36):
        t=tau*i/36
        def point(angle,r):
            return r*cos(angle+t),r*sin(angle+t),surface(r)+.003
        for j in range(6):
            def edge(s,f):
                return point(.34*s+f*.103,.137+.34*s)
            a.face("gilt",[edge(j/6,0),edge((j+1)/6,0),edge((j+1)/6,1),edge(j/6,1)])
        a.circle(.707*cos(t),.707*sin(t),.007,.112,.153,"gilt",8)
    a.circle(0,0,.14,.211,.221,"gilt",64)

def lamp(a,x,z,h):
    # Sectioned dark green bronze standard with gold collars and globe.
    a.circle(x,z,.089,h,h+.052,"basalt",16)
    a.circle(x,z,.068,h+.052,h+.076,"patina",16)
    for i in range(3):
        low=h+.076+i*.233
        w=.083-.009*i
        a.block(x,z,w,w,low,low+.218,"patina")
        a.block(x,z,w+.008,w+.008,low+.199,low+.212,"gilt")
        a.circle(x,z,w*.33,low+.217,low+.237,"brass",12)
        for side in (-1,1):
            a.block(x,z+side*w*.505,.012,.002,low+.03,low+.165,"brass")
    a.circle(x,z,.037,h+.755,h+.825,"patina",12)
    for i in range(4):
        t=tau*i/4
        a.rod((x,z,h+.78),(x+.064*cos(t),z+.064*sin(t),h+.863),.011,"patina",6,.017)
    for i in range(10):
        l,r=i*pi/10,(i+1)*pi/10
        a.arch_ring(x,z,.059*sin(l),h+.885-.059*cos(l),.059*sin(r),h+.885-.059*cos(r),"gilt",20)
