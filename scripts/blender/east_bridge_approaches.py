"""Join the mapped east river bridges to their street decks."""
from math import hypot

from shapely import orient_polygons, union_all
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import linemerge


GROUP = "03 | East bridge approaches"
JIUYAN_TRIM = "03 | Jiuyan parapet trim"
HEIGHT = .39
RAMP_LENGTH = 3.65
JIUYAN_LINKS = ('road-1152272812-0-0', 'road-3379313882-0-0',
                'road-8408522242-0-0', 'road-8408522262-0-0')
BRIDGE_IDS = {
    "road-1002879262-0-0", "road-9254802272-0-0",
    "road-1152272772-0-0", "road-4590859962-0-0",
    "road-14842590630-0-0", "road-14842590630-0-1", "road-14842590630-0-2",
    *JIUYAN_LINKS,
}
ROAD_PAIRS = (
    ('road-1002879262-0-0', 'road-9254802272-0-0'),
    ('road-1152272772-0-0', 'road-4590859962-0-0'),
    JIUYAN_LINKS,
)


def polygons(shape):
    if shape.is_empty:
        return
    if shape.geom_type == "Polygon":
        yield shape
    elif hasattr(shape, "geoms"):
        for part in shape.geoms:
            yield from polygons(part)


def strip(model, shape, level, underside, material):
    model.flat(shape, level, material)
    for p in polygons(orient_polygons(shape, exterior_cw=True)):
        for ring in (p.exterior, *p.interiors):
            for a, b in zip(ring.coords, list(ring.coords)[1:]):
                model.face("curb", [(*a, underside(*a)), (*b, underside(*b)), (*b, level(*b)), (*a, level(*a))])


def jiuyan_parapets(model, deck, ux, uz):
    """Keep the shared deck and barrier; dress only the exposed rail tops."""
    base_top = .477
    rails = []
    for poly in polygons(deck):
        for a,b in zip(poly.exterior.coords,list(poly.exterior.coords)[1:]):
            # Leave the abutment cross-sections open.
            if abs((b[0]-a[0])*ux+(b[1]-a[1])*uz) >= .3:
                rails.append(LineString([a,b]))
    for rail in rails:
        model.solid(rail.buffer(.020,cap_style='flat'),.35,base_top,'curb','stone')
    if not rails:
        raise ValueError("Missing Jiuyan parapet edges")

    model.group = JIUYAN_TRIM
    # The base remains the collision surface. Caps and intermittent coping
    # blocks are for rendering and stay on top of this same barrier.
    joined = linemerge(rails)
    paths = list(getattr(joined,'geoms',[joined]))
    caps = union_all([line.buffer(.024,cap_style='flat',join_style='mitre') for line in paths])
    model.solid(caps,base_top-.004,base_top+.013,'limestone')
    posts = []
    for line in paths:
        if line.length < 1:
            continue
        count = max(1, round(line.length/.66))
        for i in range(count):
            d = (i+.5)*line.length/count
            p = line.interpolate(d)
            a,b = line.interpolate(d-.04),line.interpolate(d+.04)
            span = LineString([a,b]).buffer(.034,cap_style='flat')
            # A bend cannot create a cap that extends away from its base.
            if not span.covers(Point(p)):
                continue
            model.solid(span,base_top-.069,base_top+.038,'stone','limestone')
            posts.append([round(p.x,4),round(p.y,4)])
    model.group = GROUP
    return {"runs":len(paths),"copingBlocks":len(posts),
            "blockCentres":posts,"estimated":True}


def build_east_bridge_approaches(model, roads, widths, water, frontage):
    original = model.group
    model.group = GROUP
    matches = {r["id"]: r for r in roads if r["id"] in BRIDGE_IDS and r["grade"] == "bridge"}
    if matches.keys() != BRIDGE_IDS:
        raise ValueError("Recheck the v9 East Gate and Hejiang bridge spans")
    fixes = []
    paired = set()
    for ids in ROAD_PAIRS:
        first, second = (matches[key] for key in ids[:2])
        a,b = first['centerline'][0],first['centerline'][-1]
        c,d = second['centerline'][0],second['centerline'][-1]
        if hypot(a[0]-c[0],a[1]-c[1]) > hypot(a[0]-d[0],a[1]-d[1]):
            c,d = d,c
        ax,az = (a[0]+c[0])/2,(a[1]+c[1])/2
        bx,bz = (b[0]+d[0])/2,(b[1]+d[1])/2
        length = hypot(bx-ax,bz-az)
        ux,uz = (bx-ax)/length,(bz-az)/length
        ground = .021

        def local(s,t):
            return ax+s*ux-t*uz, az+s*uz+t*ux

        def band(lo,hi):
            return Polygon([local(lo,-4),local(hi,-4),local(hi,4),local(lo,4)])

        # These OSM lines are the two carriageways of one physical bridge.
        # A single split plane across both widths prevents alternating grades
        # through their overlap. Keep the deck flat over the mapped spans.
        deck_start = min((x-ax)*ux+(z-az)*uz for x,z in (a,c))-.3
        deck_end = max((x-ax)*ux+(z-az)*uz for x,z in (b,d))+.3
        ends = [(a,b,first),(c,d,second)]
        base = union_all([LineString(road['centerline']).buffer(widths[road['sourceClass']]/2,
                           cap_style='flat') for road in (first, second)])
        approaches = []
        for key in ids[2:]:
            road = matches[key]
            x, y = road['centerline'][0], road['centerline'][-1]
            if hypot(x[0]-a[0],x[1]-a[1]) > hypot(y[0]-a[0],y[1]-a[1]):
                x, y = y, x
            ends.append((x,y,road))
        for x,y,road in ends:
            half=widths[road['sourceClass']]/2
            # The cycleway markings only cover part of the span. Continue
            # them on the shared deck rather than starting a second ramp above water.
            if len(ids)>2:
                def at(point,s):
                    along=(point[0]-ax)*ux+(point[1]-az)*uz
                    return point[0]+(s-along)*ux,point[1]+(s-along)*uz
                seq=[at(x,deck_start-RAMP_LENGTH-.6),x,y,at(y,deck_end+RAMP_LENGTH+.6)]
            else:
                seq=[(x[0]-(RAMP_LENGTH+.6)*ux,x[1]-(RAMP_LENGTH+.6)*uz),
                     x,y,(y[0]+(RAMP_LENGTH+.6)*ux,y[1]+(RAMP_LENGTH+.6)*uz)]
            approaches.append(LineString(seq).buffer(half,cap_style='flat'))
        footprint=union_all([base,*approaches]).difference(frontage)
        if ids == JIUYAN_LINKS:
            # Join the adjacent edge lanes and carriageway into one slab.
            footprint=footprint.buffer(.16,join_style='mitre').buffer(-.16,join_style='mitre').difference(frontage)
        deck=footprint.intersection(band(deck_start,deck_end))
        model.solid(deck,.26,HEIGHT,'curb','bridge')
        trim = jiuyan_parapets(model, deck, ux, uz) if ids == JIUYAN_LINKS else None
        for s,sign in ((deck_start,-1),(deck_end,1)):
            toe=s+sign*RAMP_LENGTH
            ramp=footprint.intersection(band(min(s,toe),max(s,toe)))

            def level(x,z):
                along=(x-ax)*ux+(z-az)*uz
                return HEIGHT-(HEIGHT-ground)*abs(along-s)/RAMP_LENGTH

            strip(model,ramp,level,lambda x,z: min(0.0,level(x,z)-.13),'bridge')
        paired.update(ids)
        fixes.append({'ids':ids,'rise':HEIGHT-ground,'sharedDeck':True,
                      **({'parapetTrim':trim} if trim else {})})
    for key, r in sorted(matches.items()):
        if key in paired:
            continue
        points = r["centerline"]
        line = LineString(points)
        half = widths[r["sourceClass"]]/2
        ground = .026 if r["sourceClass"]=="path" else .021
        deck = line.buffer(half, cap_style="flat", quad_segs=3)
        model.solid(deck,.26,HEIGHT,"curb","bridge")
        record = {"id":key,"rise":HEIGHT-ground,"width":half*2,"joins":[]}
        for a,b in ((points[0],points[1]),(points[-1],points[-2])):
            dx,dz=a[0]-b[0],a[1]-b[1]
            norm=hypot(dx,dz)
            dx,dz=dx/norm,dz/norm
            # The mapped adjacent carriageway is tangent to the bridge at
            # both ends. Extend its grade into dry approach space without
            # moving the road centreline or filling water beyond the span.
            toe=(a[0]+RAMP_LENGTH*dx,a[1]+RAMP_LENGTH*dz)
            flank=(-dz*half,dx*half)
            ramp=Polygon([(p[0]+s*flank[0],p[1]+s*flank[1]) for p,s in
                         ((a,-1),(toe,-1),(toe,1),(a,1))]).difference(frontage)
            def level(x,z):
                d=max(0,min(RAMP_LENGTH, (x-a[0])*dx+(z-a[1])*dz))
                return HEIGHT - (HEIGHT-ground)*d/RAMP_LENGTH
            strip(model,ramp,level,lambda x,z: min(0.0,level(x,z)-.13),"bridge")
            # Cap the underside at the mapped shore and keep the raised deck
            # over the water. Grade and footing profile are game estimates.
            sill=LineString([a,(a[0]-dx*.22,a[1]-dz*.22)]).buffer(half,cap_style="flat")
            model.solid(sill.difference(water),-.014,.32,"stone")
            record["joins"].append({"head":a,"toe":toe,"surface":ground,
                                   "samplePoints":[[a[0]+dx*t,a[1]+dz*t] for t in (.12,.60,1.20,2.10,3.10)]})
        fixes.append(record)
    model.group = original
    return fixes
