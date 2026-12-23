"""Street-facing exteriors on the registered Taikoo Li v9 footprints.

The aerial controls plans and general roof orientation. Eaves, retail bays,
materials and fit-outs are inferred from local street references. Atmospheric
photos and map label overlays are never used as textures.
"""
from collections import Counter
from math import atan2, degrees, dist

from shapely import orient_polygons, union_all
from shapely.affinity import rotate
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import nearest_points

from chunxi_ifs import Wall, glyphs, sign

# The 26-labelled apartment and the rest of its eastern block remain context.
# This view focuses on the inner footway west of that block.
STREET = LineString([(167.88, 45.12), (169.27, 43.43), (170.84, 40.4),
                     (171.92, 37.55), (173.2, 36.1)])
BUILDINGS = {
    "building-202753130-0-1104": ("tile", "锦庭", 1.98),
    "building-202753130-0-1102": ("glass", "蜀光", 0),
    "building-202753130-0-1099": ("tile", "漫庭", 2.32),
    "building-5828451530-0-6": ("courtyard", "蓉间", 2.62),
}
FACADE = "04 | Taikoo Li shopfronts"
ROOF = "04 | Taikoo Li roofs"
SHELL = "04 | Taikoo Li shell"


def _roof(a, foot, others, wall, top, style):
    # The glazing keeps a low flat cap. The timber buildings have separate
    # slopes, end hips, ridge and deep eaves, clipped to the registered envelope.
    if style == "glass":
        parapet = foot.buffer(-.053, join_style="mitre")
        a.solid(foot.difference(parapet), top-.045, top, "ifs-deep", "steel")
        a.flat(parapet, top-.044, "slate")
        lantern = foot.buffer(-.36, join_style="mitre")
        if lantern.area > .14:
            a.solid(lantern, top-.044, top-.008, "ifs-blue", "rib")
        return {"form": "flat glass pavilion", "ridgeRun": 0, "tileRibs": 0,
                "eaveProjection": 0, "peak": top}
    c = foot.centroid
    ring = list(foot.minimum_rotated_rectangle.exterior.coords)
    p,q = max(zip(ring,ring[1:]),key=lambda edge:dist(*edge))
    angle = degrees(atan2(q[1]-p[1],q[0]-p[0]))
    def plan(geom): return rotate(geom, -angle, origin=c)
    def world(geom): return rotate(geom, angle, origin=c)
    # Keep the eaves short where a neighbouring wall is too close.
    reach = .105 if style == "courtyard" else .09
    over = foot.buffer(reach, join_style="mitre", mitre_limit=1.7)
    nearby = [g for g in others if g.distance(foot) < .22]
    if nearby:
        over = foot.union(over.difference(union_all(nearby).buffer(.018)))
    a.solid(over, wall-.022, wall+.009, "darkwood", "ridge")
    local=plan(over)
    x0,y0,x1,y1=local.bounds
    mid=(y0+y1)/2
    hip=min((x1-x0)*.22,(y1-y0)*(.38 if style=="courtyard" else .25))
    ridge=(x0+hip,x1-hip)
    h0=wall+.009
    peak=top-.019
    sections=[
        Polygon([(x0,y0),(x1,y0),(ridge[1],mid),(ridge[0],mid)]),
        Polygon([(ridge[0],mid),(ridge[1],mid),(x1,y1),(x0,y1)]),
        Polygon([(x0,y0),(ridge[0],mid),(x0,y1)]),
        Polygon([(x1,y0),(x1,y1),(ridge[1],mid)]),
    ]
    def height(x,z):
        wx,wz = plan(Point(x,z)).coords[0]
        return h0+(peak-h0)*max(0,min(1,1-abs(wz-mid)/((y1-y0)/2),
                                   (wx-x0)/hip,(x1-wx)/hip))
    rib_count=0
    for i,section in enumerate(sections):
        panel=local.intersection(section)
        if panel.area<1e-7: continue
        a.flat(world(panel),height,"tiles" if i in (0,1) else "slate")
        start,stop=(x0,x1) if i in (0,1) else (y0,y1)
        count=max(2,round((stop-start)/.024))
        for j in range(count):
            t=start+(j+.5)*(stop-start)/count
            rib=box(t-.003,y0-1,t+.003,y1+1) if i in (0,1) else box(x0-1,t-.003,x1+1,t+.003)
            clipped=world(panel.intersection(rib))
            if clipped.area < 1e-6: continue
            a.flat(clipped,lambda x,z:height(x,z)+.006,"slate")
            rib_count+=1
    cap=local.intersection(box(ridge[0],mid-.023,ridge[1],mid+.023))
    a.solid(world(cap),peak-.013,top,"coal", "ridge")
    return {"form":"clipped hipped grey tile", "ridgeRun":round(ridge[1]-ridge[0],4),
            "tileRibs":rib_count, "eaveProjection":reach, "peak":top}


def _shops(w, label, marks, style, frontage_index, base):
    textured = style != "glass"
    frame = "darkwood" if textured else "ifs-deep"
    n = max(1, round(w.length / .51))
    span = w.length/n
    # The collision sill covers the full facade, with the panes exactly flush
    # to its outside face. Neither the canopy nor the ridge enters navigation.
    w.a.model.group = SHELL
    w.slab(.012, w.length-.012, -.018, base+.027, -.034, .008, "coalbrick", "coalbrick")
    w.a.model.group = FACADE
    fascia = .298 + base
    w.slab(.02,w.length-.02,fascia,fascia+.042,-.037,.012,frame,"ridge")
    if textured:
        # Thin timber fascia under grey tile awnings seen in the side lane.
        a,b=.022,w.length-.022
        inner,outer=fascia+.10,fascia+.048
        w.a.face("tiles",[w.p(a,-.108,outer),w.p(b,-.108,outer),w.p(b,.009,inner),w.p(a,.009,inner)])
        w.a.face("darkwood",[w.p(b,-.108,outer-.012),w.p(a,-.108,outer-.012),w.p(a,.009,inner-.013),w.p(b,.009,inner-.013)])
        w.slab(a,b,outer-.016,outer+.001,-.112,-.097,"ridge")
        for i in range(1,round(w.length/.054)):
            u=i*.054
            if u>=b-.006: break
            w.a.face("slate",[w.p(u-.005,-.108,outer+.005),w.p(u+.005,-.108,outer+.005),
                             w.p(u+.004,.007,inner+.005),w.p(u-.004,.007,inner+.005)])
    else:
        w.slab(.02,w.length-.02,fascia+.063,fascia+.075,-.091,.014,"ifs-deep","ifs-blue")
    probes=[]
    for i in range(n):
        l,r = i*span,(i+1)*span
        mid=(l+r)/2
        variant=(i+frontage_index)%4
        sill=base+(.025 if variant==0 else .072)
        top=fascia-.021
        w.face(l+.025,r-.025,sill,top,.095,"cedarwood" if variant in (0,1) else "ifs-shadow")
        w.slab(l+.025,r-.025,top-.013,top+.002,.014,.092,"darkwood")
        w.face(l+.032,r-.032,top-.015,top-.009,.010,"ifs-light")
        if variant in (1,2,3):
            for k,height in enumerate((.04,.063,.048)):
                u=mid+(k-1)*span*.21
                w.slab(u-.011,u+.011,sill+.026,sill+.026+height,.015,.06,
                       ("ifs-linen","ifs-clay","ifs-teal")[(k+variant)%3])
            w.slab(l+.034,r-.034,sill+.015,sill+.025,.012,.091,"darkwood")
            w.face(l+.029,r-.03,sill+.11,top-.020,.087,"ifs-warm")
        else:
            w.face(l+.045,r-.045,sill+.008,top-.014,.087,"ifs-warm")
            w.slab(mid-.007,mid+.007,sill,top,-.038,-.016,frame)
            for u in (mid-.016,mid+.016):
                w.rod((u,-.044,sill+.085),(u,-.044,sill+.126),.003,"brass")
        w.face(l+.022,r-.022,sill,top,-.034,"taikoo-clear")
        w.slab(mid-span*.43,mid+span*.43,top-.038,top-.030,-.039,-.028,frame)
        for u in (l+.018,r-.018):
            w.slab(u-.009,u+.009,base+.023,fascia,-.042,.018,frame)
        w.slab(l+.006,r-.006,base+.022,sill,-.032,.018,"coalbrick")
        probes.append({"pane":w.xy(mid,-.034),"inside":w.xy(mid,.072),"walkup":w.xy(mid,-.106),
                       "sampleHeight":round((sill+top)/2,5),"windowBottom":sill,"windowTop":top})
    if label:
        sign(w,marks,label,w.length*.47,-.040,fascia+.006,min(.030,span*.09),"ifs-light")
    return probes


def _upper(w,wall,style,base):
    # Upper-level dark timber screens and narrowing side piers articulate
    # the pitched roofs. The adjacent pavilion has a different glazing rhythm.
    masonry=style!="glass"
    lower=base+.397
    storeys=2 if wall-lower>.50 else 1
    step=(wall-.044-lower)/storeys
    for floor in range(storeys):
        b=lower+floor*step
        sill,head=b+(.064 if masonry else .019),b+step-.027
        w.slab(.022,w.length-.022,b-.025,b+.004,-.036,.008,
               "coalbrick" if masonry else "ifs-deep","ridge")
        n=max(2,round(w.length/(.27 if masonry else .34)))
        stride=(w.length-.17)/n
        for i in range(n):
            l=.085+stride*i
            r=l+stride
            pane="ifs-blue" if i%4!=2 else "ifs-pane"
            w.face(l+.013,r-.013,sill,head,-.009,pane)
            w.face(l+.016,r-.016,head-.045,head-.020,-.010,"ifs-blue")
            if masonry:
                for u in (l+.007,l+stride*.29,l+stride*.54,l+stride*.79,r-.007):
                    w.slab(u-.0045,u+.0045,sill-.008,head+.006,-.030,-.005,"darkwood")
            else:
                w.slab(l+.004,l+.015,sill,head,-.025,-.005,"ifs-deep")
        for y in (sill-.009,head-.006):
            w.slab(.069,w.length-.069,y,y+.012,-.034,.006,"darkwood" if masonry else "ifs-silver")
    if masonry:
        # Rafter ends below the roof lip, with recessed shadow band.
        w.slab(.010,w.length-.010,wall-.057,wall-.032,-.047,.012,"darkwood")
        for i in range(1,round(w.length/.137)):
            u=i*.137
            if u>w.length-.05: break
            w.slab(u-.010,u+.010,wall-.052,wall-.018,-.087,-.009,"darkwood")
    return storeys+1


def taikoo_building(a, key, foot, top, lookup):
    style, label, roof_rise = BUILDINGS[key]
    original=a.model.group
    other=[g for k,(item,g) in lookup.items()
           if k!=key and "representedByParts" not in item and g.distance(foot)<.30]
    wall=top-roof_rise*a.u if roof_rise else top-.047
    base=.024
    rings=orient_polygons(foot,exterior_cw=True)
    storefronts=[]
    frontages=[]
    marks=glyphs(a)
    a.model.group=SHELL
    a.solid(foot,-.018,.044,"coalbrick")
    a.solid(foot,.354,wall,"stucco" if style!="glass" else "ifs-deep","darkwood")
    for ring in (rings.exterior,*rings.interiors):
        coords=list(ring.coords)
        for p,q in zip(coords,coords[1:]):
            if dist(p,q)<1e-6: continue
            w=Wall(a,p,q)
            middle=Point(w.xy(w.length*.5,-.10))
            nearest=nearest_points(middle,STREET)[1]
            exposed=(w.length>=.71 and middle.distance(STREET)<1.55
                     and middle.distance(STREET)+.055<Point(w.xy(w.length*.5,.04)).distance(STREET)
                     and not any(g.covers(middle) for g in other))
            if not exposed:
                a.model.group=SHELL
                w.face(0,w.length,.041,.355,0,"coalbrick" if style=="courtyard" else "stucco")
                continue
            a.model.group=FACADE
            frontages.append([p,q])
            storefronts.extend(_shops(w,label if not storefronts else None,marks,style,len(frontages),base))
            levels=_upper(w,wall,style,base)
    if not storefronts:
        raise ValueError("Taikoo facade has no mapped exposed frontage: "+key)
    a.model.group=ROOF
    roof=_roof(a,foot,other,wall,top,style)
    a.model.group=original
    a.report.setdefault("taikooStreet",{"walkway":list(STREET.coords),"buildings":[]})["buildings"].append({
        "id":key,"style":style,"heightEvidence":lookup[key][0]["height"]["evidence"],
        "estimatedHeightMetres":round((top-.052)/a.u,2),"storeys":levels,"roof":roof,
        "footprint":list(foot.exterior.coords), "interiorSamples":[list(foot.representative_point().coords[0])],
        "streetEdges":frontages, "storefronts":storefronts,"fictionalSign":label,
        "source":"v9 footprint and private visual reference, facade details estimated"})
