"""Join the mapped Dongmen and Hejiang bridge spans to the street deck."""
from math import hypot

from shapely import orient_polygons, union_all
from shapely.geometry import LineString, Polygon


GROUP = "03 | East bridge approaches"
HEIGHT = .39
RAMP_LENGTH = 3.65
BRIDGE_IDS = {
    "road-1002879262-0-0", "road-9254802272-0-0",
    "road-1152272772-0-0", "road-4590859962-0-0",
    "road-14842590630-0-0", "road-14842590630-0-1", "road-14842590630-0-2",
}
ROAD_PAIRS = (
    ('road-1002879262-0-0', 'road-9254802272-0-0'),
    ('road-1152272772-0-0', 'road-4590859962-0-0'),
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


def build_east_bridge_approaches(model, roads, widths, water, frontage):
    original = model.group
    model.group = GROUP
    matches = {r["id"]: r for r in roads if r["id"] in BRIDGE_IDS and r["grade"] == "bridge"}
    if matches.keys() != BRIDGE_IDS:
        raise ValueError("Recheck the v9 East Gate and Hejiang bridge spans")
    fixes = []
    paired = set()
    for ids in ROAD_PAIRS:
        first, second = (matches[key] for key in ids)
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
        for x,y,road in ends:
            half=widths[road['sourceClass']]/2
            approaches.append(LineString([(x[0]-(RAMP_LENGTH+.6)*ux,x[1]-(RAMP_LENGTH+.6)*uz),
                x,y,(y[0]+(RAMP_LENGTH+.6)*ux,y[1]+(RAMP_LENGTH+.6)*uz)]).buffer(half,cap_style='flat'))
        footprint=union_all([base,*approaches]).difference(frontage)
        model.solid(footprint.intersection(band(deck_start,deck_end)),.26,HEIGHT,'curb','bridge')
        for s,sign in ((deck_start,-1),(deck_end,1)):
            toe=s+sign*RAMP_LENGTH
            ramp=footprint.intersection(band(min(s,toe),max(s,toe)))

            def level(x,z):
                along=(x-ax)*ux+(z-az)*uz
                return HEIGHT-(HEIGHT-ground)*abs(along-s)/RAMP_LENGTH

            strip(model,ramp,level,lambda x,z: min(0.0,level(x,z)-.13),'bridge')
        paired.update(ids)
        fixes.append({'ids':ids,'rise':HEIGHT-ground,'sharedDeck':True})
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
