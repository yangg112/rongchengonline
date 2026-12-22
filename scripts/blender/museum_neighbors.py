"""The two immediate backdrops of Chengdu Museum, in registered v9 units.

The local BBBike PBF preserves min_height and building:min_level, which are
absent from the v9 drawing layer. Do not extrude these parts to street level.
"""
from math import dist

from shapely import orient_polygons
from shapely.geometry import LineString, Polygon, box


SW_WEST = "building-12528940732-0-0"
SW_BRIDGE = "building-12528940742-0-0"
SW_EAST = "building-12528940752-0-0"
XIYU_BASE = "building-12567930700-0-4"
XIYU_PODIUM = "building-15450107662-0-0"
XIYU_CORE = "building-15450107550-0-0"
XIYU_WINGS = ("building-15450107580-0-0", "building-15450107580-0-2")
XIYU_ANNEX = ("building-15450107642-0-0", "building-15450107652-0-0")
XIYU_CANOPY = "building-15330687810-0-4"
NEIGHBOR_PARTS = frozenset((SW_WEST, SW_BRIDGE, SW_EAST, XIYU_BASE,
    XIYU_PODIUM, XIYU_CORE, XIYU_CANOPY, *XIYU_WINGS, *XIYU_ANNEX))
WALLS = "04 | Museum neighbors"
# Excluded from walk-mesh sampling. Only overhangs and surface trims go here.
TRIM = "04 | Museum trim"


class Edge:
    """A frame on a clockwise outline. Positive offsets face the street."""

    def __init__(self, a, p, q):
        self.a, self.p = a, p
        self.length = dist(p, q)
        self.dx, self.dz = ((v-u)/self.length for u,v in zip(p,q))

    def at(self, x, d, h):
        return self.p[0]+x*self.dx-d*self.dz, self.p[1]+x*self.dz+d*self.dx, h

    def panel(self, l, r, b, t, d, key):
        self.a.face(key,[self.at(l,d,b),self.at(r,d,b),self.at(r,d,t),self.at(l,d,t)])

    def pier(self, x, w, b, t, d, key, back=0):
        shape = Polygon([self.at(u,v,0)[:2] for u,v in
                         ((x-w/2,back),(x+w/2,back),(x+w/2,d),(x-w/2,d))])
        self.a.solid(shape,b,t,key)
        if b>0:
            self.a.flat(shape,b,key)


def edges(a, plan):
    ring = orient_polygons(plan, exterior_cw=True).exterior.coords
    for p,q in zip(ring,ring[1:]):
        if dist(p,q) > .055:
            yield Edge(a,p,q)


def podium_front(side, bottom, sill, top, bridge):
    """Tall paired stone surrounds and a fluted attic over the curtain wall."""
    width = side.length
    bays = max(1,round(width/(1.1 if bridge else .96)))
    pitch = width/bays
    cap = top-.255
    side.panel(0,width,sill,cap,.003,"mirror")
    side.panel(0,width,cap,top,.012,"limestone")
    side.panel(0,width,cap,cap+.026,.021,"rail")
    side.panel(0,width,top-.033,top,.036,"sill")
    if not bridge:
        side.panel(0,width,.04,sill-.11,.004,"smoke")
        side.panel(0,width,.015,.079,.012,"basalt")
        side.panel(0,width,sill-.23,sill-.18,.016,"steel")
        side.panel(0,width,sill-.11,sill,.023,"limestone")
        for j in (1,2,3):
            h = j*sill/4
            side.panel(0,width,h-.068,h+.065,.009,"mirror")
            side.panel(0,width,h-.064,h-.05,.026,"ink")
            side.panel(0,width,h+.034,h+.056,.026,"ink")
            side.panel(0,width,h+.055,h+.062,.029,"steel")
    for j in range(bays+1):
        u = j*pitch
        pier_width = min(.133,pitch*.17)
        center = max(pier_width/2,min(width-pier_width/2,u))
        side.pier(center,pier_width,bottom,top,.046,"limestone")
        side.panel(center-.009,center+.009,bottom,top,.048,"cladding")
        side.panel(center-pier_width*.5,center-pier_width*.33,bottom,top,.049,"sill")
        side.panel(center-pier_width*.49,center+pier_width*.49,
                   cap-.008,cap+.021,.049,"cladding")
        if j==bays:
            break
        l,r = u+pier_width*.5,u+pitch-pier_width*.5
        for k in range(1,6):
            x = l+(r-l)*k/6
            side.panel(x-.008,x+.008,sill,cap,.02,"ink")
            if not bridge:
                side.panel(x-.006,x+.006,.08,sill-.11,.021,"ink")
        for k in range(1,3):
            h = sill+(cap-sill)*k/3
            side.panel(l,r,h-.035,h+.037,.008,"smoke")
            side.panel(l,r,h-.033,h-.022,.022,"ink")
            side.panel(l,r,h+.025,h+.035,.022,"ink")
        for k in range(12):
            x = l+(r-l)*k/12
            side.panel(x,x+.014,cap+.034,top-.038,.018,"rail")
        if not bridge and (j==bays//2 or j==(bays-1)//2):
            # Glazed street doors and their paired metal pulls.
            x = (l+r)/2
            side.panel(x-.143,x+.143,.02,.359,.027,"atrium")
            side.panel(x-.005,x+.005,.02,.362,.032,"ink")
            side.panel(x-.15,x+.15,.357,.375,.034,"steel")
            side.pier(x,pitch-pier_width,.424,.438,.163,"steel")
            side.pier(x,pitch-pier_width,.419,.425,.155,"rail")
            for k in (-1,1):
                side.panel(x+k*.032-.004,x+k*.032+.004,.126,.227,.038,"steel")
                side.a.rod(side.at(x+k*.168,.158,.438),side.at(x+k*.168,0,.588),.004,"steel")
    return bays


def tower(a, key, sill, podium_top):
    item, plan = a.lookup[key]
    tags = item["osmMatch"]["tags"]
    top = float(tags["height"])*a.u
    floors = int(tags["building:levels"])
    parapet = top-(.69 if key==SW_EAST else 1.01)
    a.model.group = WALLS
    a.solid(plan,-.008,podium_top,"smoke","felt")
    # Recess the tower from the common podium. Preserve the two different
    # chamfers at the corners facing the opening.
    shaft = plan.buffer(-.145,join_style="mitre")
    a.solid(shaft,podium_top,parapet,"smoke","rib")
    a.solid(shaft.buffer(-.22,join_style="mitre"),parapet,top-.16,"shutter","felt")
    a.model.group = TRIM
    frontages = sum(podium_front(e,-.005,sill,podium_top,False) for e in edges(a,plan))
    bays = 0
    for e in edges(a,shaft):
        width = e.length
        count = max(1,round(width/.53))
        bays += count
        for j in range(count):
            pitch = width/count
            x = j*pitch
            # The broad recessed centre panel on the upper east tower is
            # divided by dark fins rather than the outer stone pilasters.
            centre = key==SW_EAST and count>=5 and .29<(j+.5)/count<.71
            pier = .033 if centre else .081
            e.panel(x,x+pitch,podium_top,parapet,.004,"smoke" if centre else "mirror")
            e.pier(x+pier/2,pier,podium_top,parapet,.047,"ink" if centre else "limestone")
            e.panel(x+pier,x+pier+.008,podium_top,parapet,.05,"steel")
            for k in (1,2):
                u = x+pier+(pitch-pier)*k/3
                e.panel(u-.006,u+.006,podium_top,parapet,.019,"ink")
            # Open louvred crown reaches the mapped height, with a visible
            # setback to the service enclosure behind it.
            for k in range(3):
                u=x+pitch*(k+.5)/3
                e.pier(u,.025,parapet-.04,top,.012,"seam",-.024)
        for j in range(1,floors-7):
            h = podium_top+(parapet-podium_top)*j/(floors-7)
            e.panel(0,width,h-.031,h+.036,.011,"smoke")
            e.panel(0,width,h-.027,h-.017,.023,"ink")
            e.panel(0,width,h+.027,h+.036,.023,"ink")
        e.panel(0,width,parapet-.071,parapet,.027,"rail")
        for h in (parapet+.12,top-.16,top-.032):
            e.panel(0,width,h,h+.023,.014,"ink")
    a.report.setdefault("southElevations",[]).append({
        "id":key,"bays":bays,"style":"fluted","podiumBays":frontages,
        "facade":"Registered plaza photos r7/81,100. Setbacks and finish sizes estimated."})


def link_paving(a):
    # Extend the covered forecourt to the two carriageway edges. Subtract
    # road surfaces from the builder to preserve the existing widths and
    # eastern footpath. The west and east walls bound the remaining sides.
    edge_ids = {"road-8448940342-0-0","road-9933986650-0-100","road-2779410930-0-55"}
    apron = box(-18,11.9,-13.55,20.2)
    for key in (SW_WEST, SW_EAST):
        apron = apron.difference(a.lookup[key][1])
    # Read only registered local coordinates. Never create a new street.
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]/"data/processed/chengdu-core-v9"
    sources = json.loads((root/"manifest.json").read_bytes())["layers"]["roads"]["files"]
    widths = a.report["widthEstimatesGameUnits"]
    for file in sources:
        for road in json.loads((root/file).read_bytes()):
            if road["id"] in edge_ids:
                surface = LineString(road["centerline"]).buffer(
                    widths[road["sourceClass"]]/2,quad_segs=3,join_style="round")
                apron = apron.difference(surface)
                edge_ids.remove(road["id"])
        if not edge_ids:
            break
    if edge_ids:
        raise ValueError(f"Missing southwest forecourt boundary: {edge_ids}")
    a.model.group = "03 | Streets"
    a.solid(apron,-.008,.023,"curb","sidewalk")
    for x in (-17.44,-14.15):
        a.flat(apron.intersection(box(x,12,x+.08,20.2)),.024,"stone")


def south_pair(a):
    item, plan = a.lookup[SW_BRIDGE]
    # Way 1252894074: levels 4..7 span 25..40 m. No supports in mid-span.
    sill, top = 25*a.u, float(item["osmMatch"]["tags"]["height"])*a.u
    for key in (SW_WEST,SW_EAST):
        tower(a,key,sill,top)
    a.model.group = TRIM
    a.solid(plan,sill,top,"smoke","felt")
    a.flat(plan,sill,"coal")
    for e in edges(a,plan):
        if abs(e.dx)>.9:
            podium_front(e,sill,sill,top,True)
    # Soffit rails run into the bearing walls. No tenant names or logos.
    sw,se,ne,nw = list(plan.exterior.coords)[:4]
    for j in range(1,8):
        x1,z1 = (v+(w-v)*j/8 for v,w in zip(sw,nw))
        x2,z2 = (v+(w-v)*j/8 for v,w in zip(se,ne))
        a.rod((x1,z1,sill-.004),(x2,z2,sill-.004),.008,"rail",4)
    link_paving(a)
    return {"id":item["id"],"way":1252894074,"heightTagsM":[25,40],
            "levels":[4,7],"underpassXZ":[[-15.75,14.25],[-15.75,19.45]]}


def balcony(a, facade, start, count, pitch):
    """Deep continuous sills following each faceted bay on the v9 plan."""
    for e in facade:
        w = e.length
        panes = max(1,round(w/.14))
        e.panel(0,w,start,start+count*pitch,.006,"mirror")
        for j in range(panes):
            x = j*w/panes
            e.panel(x,x+.014,start,start+count*pitch,.016,"sash")
            if j%3==1:
                e.panel(x+.014,x+w/panes,start,start+count*pitch,.009,"atrium")
        for j in range(count):
            y = start+j*pitch
            # Solid curved balconies read in silhouette at plaza distance.
            e.panel(0,w,y,y+.061,.059,"weathered")
            e.panel(0,w,y+.061,y+.072,.06,"sill")
            e.panel(0,w,y+.132,y+.142,.047,"rail")
            a.face("terrace",[e.at(u,d,y+.072) for u,d in ((0,0),(0,.06),(w,.06),(w,0))])
            a.face("coal",[e.at(u,d,y) for u,d in ((0,.06),(0,0),(w,0),(w,.06))])
    for p,q in zip(facade,facade[1:]):
        for j in range(count):
            y = start+j*pitch
            a.face("weathered",[p.at(p.length,.059,y),q.at(0,.059,y),
                                q.at(0,.059,y+.072),p.at(p.length,.059,y+.072)])


def xiyu_wing(a, key, start, pitch):
    """The east-facing pair has wide stone ends around curved window bays."""
    _,plan = a.lookup[key]
    north = key==XIYU_WINGS[0]
    top = start+19*pitch
    a.model.group = WALLS
    a.solid(plan,start,top,"gallery","felt")
    a.flat(plan,start,"coal")
    a.model.group = TRIM
    ring = list(edges(a,plan))
    # East, outside return, west. The vertical blank corners are retained.
    strips = ((0,3),(5,9),(11,14)) if north else ((3,6),(8,12),(14,17))
    for i,j in strips:
        balcony(a,ring[i:j],start,19,pitch)
    xmin,zmin,xmax,zmax = plan.bounds
    ends = (zmin+.36,zmax-.17) if north else (zmin+.17,zmax-.36)
    for z in ends:
        for x in (xmin+.39,xmax-.4):
            # Buttresses turning the corner, upper-level open frames and
            # thin outriggers correspond to the 29–30 floor roof parts.
            w,d = .42,.275
            a.block(x,z,w,d,start,top+pitch*.86,"gallery","felt")
            a.block(x,z,w+.17,d+.13,top+pitch*.86,top+pitch,"sill","felt")
            for j in range(19):
                y = start+j*pitch
                a.block(x,z,w+.015,d+.015,y+.05,y+.065,"sill")
            for m in (-1,1):
                a.block(x+m*.27,z,.016,d+.105,top+pitch,top+pitch+.063,"steel")
                a.block(x,z+m*.183,w+.17,.019,top+pitch+.05,top+pitch+.064,"steel")
    for x in (xmin+.39,xmax-.4):
        a.block(x,sum(ends)/2,.138,ends[1]-ends[0],top+.204,top+.277,"gallery")


def xiyu_upper(a, start, pitch):
    # v9 joined ways 1545010755..757 into one low estimated footprint.
    # The PBF separates a high spine and two opposite, tiled mono-pitches.
    _, core = a.lookup[XIYU_CORE]
    peak = start+21*pitch
    eave = start+20*pitch
    a.model.group = WALLS
    a.solid(core,start,eave,"gallery","felt")
    a.model.group = TRIM
    a.solid(core.intersection(box(-36,6.34,-33,7.14)),eave,peak,"gallery","felt")
    for lo,hi in ((5.04,6.34),(8.59,7.14)):
        west,east = -35.1,-33.85
        roof = [(west,lo,eave),(west,hi,peak),(east,hi,peak),(east,lo,eave)]
        a.face("tiles",roof if lo<hi else roof[::-1])
        for x in (west,east):
            a.face("gallery",[(x,lo,eave),(x,hi,eave),(x,hi,peak)])
            a.rod((x,lo,eave),(x,hi,peak),.018,"sill")
    for i in range(21):
        z = 5.2+i*.153
        if 6.04<z<7.44:
            continue
        a.block(-33.843,z,.018,.098,start,eave,"mirror")
    for i in range(20):
        y = start+i*pitch
        a.block(-33.829,6.815,.016,3.5,y,y+.067,"weathered")

    # East bow window omitted in tile simplification, PBF way 1545010763.
    bay = Polygon([(-33.85,7.44),(-33.58,7.44),(-33.4,7.12),(-33.36,6.75),
                   (-33.41,6.35),(-33.59,6.04),(-33.85,6.04)])
    a.solid(bay,start,start+17*pitch,"gallery","sill")
    balcony(a,list(edges(a,bay))[1:5],start,17,pitch)
    for i in range(8):
        z = 6.12+i*.164
        a.block(-33.836,z,.037,.131,start+17*pitch,eave,"atrium")
    a.block(-33.77,6.74,.196,1.43,eave-.06,eave,"sill")
    a.rod((-34.28,6.74,peak),(-34.28,6.74,peak+.74),.018,"steel",6,.006)
    for z in (6.43,7.05):
        a.block(-34.42,z,1.03,.055,peak+.115,peak+.177,"gallery")
        for x in (-34.91,-34.50,-33.95):
            a.block(x,z,.056,.065,peak,peak+.14,"gallery")


def xiyu(a):
    """West of the museum, behind its bronze facade in the east study."""
    # Derive storey height from the v9 conversion of 10- and 29-level tags.
    podium = a.lookup[XIYU_PODIUM][0]["height"]["renderHeightM"]*a.u
    top = a.lookup[XIYU_WINGS[0]][0]["height"]["renderHeightM"]*a.u
    pitch = (top-podium)/19
    base = podium-5*pitch
    for key,lo,hi,count in ((XIYU_BASE,-.008,base,5),(XIYU_PODIUM,base,podium,5),
                            (XIYU_ANNEX[0],base,base+pitch,1),
                            (XIYU_ANNEX[1],base,base+2*pitch,2)):
        plan = a.lookup[key][1]
        a.model.group = WALLS
        a.solid(plan,lo,hi,"gallery","felt")
        a.flat(plan,lo,"coal")
        a.model.group = TRIM
        for e in edges(a,plan):
            if e.length<.18:
                continue
            for i in range(count):
                h = lo+i*(hi-lo)/count
                e.panel(.031,e.length-.031,h+.077,h+pitch-.02,.008,"mirror")
            n = max(1,round(e.length/.235))
            for i in range(1,n):
                x = e.length*i/n
                e.panel(x,x+.019,lo,hi,.017,"sash")
    # The east canopy is a two-storey-high *roof*, not a solid building.
    _,canopy = a.lookup[XIYU_CANOPY]
    h = base-3*pitch
    a.solid(canopy,h-.053,h,"steel","skylight")
    a.flat(canopy,h-.053,"mirror")
    a.model.group = WALLS
    for z in (5.9,6.74,7.58):
        a.block(-32.82,z,.057,.057,-.006,h-.051,"steel")
    for key in XIYU_WINGS:
        xiyu_wing(a,key,podium,pitch)
    xiyu_upper(a,podium,pitch)
    return {"envelopeWay":598958408,"wingLevels":[10,29],"coreWays":[1545010755,1545010756,1545010757],
            "coreLevels":[10,31],"roofDirections":["N","S"],"roofHeightEstimateM":round((top+pitch*2)/a.u,2)}


def museum_neighbors(a):
    previous = a.model.group
    a.report["museumNeighbors"] = {
        "footprints":sorted(NEIGHBOR_PARTS),
        "southLink":south_pair(a),
        "west":xiyu(a),
        "source":"BBBike OSM, v9 footprints, registered exterior studies r7/81, r7/100 and r5-cdm-8.",
        "estimates":"Upper eastern silhouette of Xiyu visible. Its podium, returns and rear are inferred. "
                    "Stone frames, glazing, roofs and unobserved elevations are estimates, not measured."}
    a.model.group = previous
