"""Fit a decorative north-bank promenade to the locked v9 shoreline."""
from math import ceil, hypot

from shapely import union_all
from shapely.geometry import LineString, Point, Polygon, box

from east_bridge_approaches import GROUP as BRIDGE_LAYER, JIUYAN_TRIM

LAYER = "04 | Riverfront r19 public"
WINDOW = box(169, 162, 231, 208)


def components(geometry, kind):
    if geometry.is_empty:
        return
    if geometry.geom_type == kind:
        yield geometry
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from components(part, kind)


def bank_at(line, distance, water):
    """Intersect mapped water on the north/east side of the downstream line."""
    centre = line.interpolate(distance)
    q = line.interpolate(max(0, distance - .14))
    r = line.interpolate(min(line.length, distance + .14))
    dx, dz = r.x - q.x, r.y - q.y
    length = hypot(dx, dz)
    if length < 1e-8 or not water.covers(centre):
        return None
    tx, tz = dx / length, dz / length
    nx, nz = tz, -tx
    probe = LineString([(centre.x, centre.y), (centre.x + 12*nx, centre.y + 12*nz)])
    for section in components(probe.intersection(water), "LineString"):
        # Count only the connected water at this river sample. A disconnected
        # pond farther down the probe does not define this bank.
        if section.distance(centre) < 1e-6 and section.length < probe.length - 1e-6:
            edge = max(section.coords, key=lambda p: probe.project(Point(p)))
            return edge[0], edge[1], tx, tz, nx, nz
    return None


def point(row, cross=0, along=0):
    x,z,tx,tz,nx,nz = row
    return x + nx*cross + tx*along, z + nz*cross + tz*along


def footprint(row, cross, width, depth):
    return Polygon([point(row, cross+s*depth/2, t*width/2)
                    for s,t in ((-1,-1), (-1,1), (1,1), (1,-1))])


def projected_bridge_surfaces(model, extent):
    for (group, _), (verts, faces) in model.mesh.items():
        if group not in (BRIDGE_LAYER, JIUYAN_TRIM):
            continue
        for face in faces:
            shape = Polygon([(verts[i][0], -verts[i][1]) for i in face])
            if shape.is_valid and shape.area > 1e-9 and shape.intersects(extent):
                yield shape


def bank_runs(line, water, blocked, step, inset, radius):
    """Retain only connected, clear rail spans. Gaps are never bridged."""
    runs, current = [], []
    count = ceil(line.length / step)
    for index in range(count + 1):
        sample = bank_at(line, line.length*index/count, water)
        location = point(sample, inset) if sample else None
        if location and blocked.intersects(Point(location).buffer(radius)):
            location = None
        if location and current:
            previous = point(current[-1], inset)
            span = LineString([previous, location])
            if span.length > step * 1.8 or blocked.intersects(span.buffer(radius)):
                runs.append(current)
                current = []
        if location:
            current.append(sample)
        elif current:
            runs.append(current)
            current = []
    if current:
        runs.append(current)
    return [run for run in runs if len(run) >= 4]


def furnish(a, kind, row, pad, cross, paving_top):
    unit = a.u
    a.solid(pad, -.008, paving_top, "stone", "paving")
    x,z = point(row, cross)
    if kind == "bench":
        seat = paving_top + .46*unit
        for offset in (-.65*unit,.65*unit):
            px,pz = point(row, cross, offset)
            a.rod((px,pz,paving_top-.004),(px,pz,seat),.04*unit,"rail",6)
        for depth in (-.16, 0, .16):
            plank = footprint(row,cross + depth*unit,1.8*unit,.14*unit)
            a.solid(plank,seat-.038*unit,seat,"darkwood")
        a.solid(footprint(row,cross+.24*unit,1.8*unit,.08*unit),
                seat+.10*unit,seat+.37*unit,"darkwood")
        for offset in (-.65*unit,.65*unit):
            px,pz = point(row,cross+.24*unit,offset)
            a.rod((px,pz,paving_top-.004),(px,pz,seat+.30*unit),.035*unit,"rail",6)
    elif kind == "planter":
        rim = footprint(row,cross,1.08*unit,1.08*unit)
        bed = rim.buffer(-.11*unit)
        a.solid(rim.difference(bed),paving_top-.004,paving_top+.25*unit,"limestone")
        a.solid(bed,paving_top-.004,paving_top+.19*unit,"moss")
        a.rod((x,z,paving_top+.19*unit),(x,z,paving_top+2.51*unit),.09*unit,"bark",7)
        for along,offset,h,colour in ((-.33,0,2.8,"cedar"),(.28,.16,3.17,"celadon"),(.12,-.21,3.48,"garden")):
            px,pz = point(row,cross+offset*unit,along*unit)
            a.rod((x,z,paving_top+2.05*unit),(px,pz,paving_top+h*unit),.04*unit,"bark",5)
            a.rod((px,pz,paving_top+(h-.35)*unit),(px,pz,paving_top+h*unit),
                  .37*unit,colour,8,end=.57*unit)
            a.rod((px,pz,paving_top+h*unit),(px,pz,paving_top+(h+.49)*unit),
                  .57*unit,colour,8,end=.08*unit)
    else:
        head = paving_top+4.6*unit
        lx,lz = point(row,cross,.45*unit)
        a.rod((x,z,paving_top-.004),(x,z,head),.055*unit,"rail",8,end=.032*unit)
        a.rod((x,z,head),(lx,lz,head),.027*unit,"steel",6)
        a.rod((lx,lz,head-.065*unit),(lx,lz,head+.042*unit),.105*unit,"ifs-light",8)


def build_riverfront_public(a, rivers, water_areas, roads, widths, buildings):
    """Dress the legal land side and keep gameplay geometry byte-for-byte stable."""
    unit = a.u
    line = LineString(next(r["centerline"] for r in rivers if r["id"] == "downstream"))
    corridor, = components(line.intersection(WINDOW), "LineString")
    extent = WINDOW.buffer(14)
    water = union_all([shape for shape in water_areas if shape.intersects(extent)])
    # Include the small fallback water ribbons generated by landscape().
    mapped_water_margin = union_all(water_areas).buffer(.45)
    water_ribbons = []
    for row in rivers:
        missing = LineString(row["centerline"]).difference(mapped_water_margin)
        if not missing.is_empty:
            water_ribbons.append(missing.buffer(row["width"]*.25).intersection(extent))
    wet = water.union(union_all(water_ribbons))
    road_areas = []
    for row in roads:
        centre = LineString(row["centerline"])
        if centre.intersects(extent):
            # Use the same width and join as the rendered street deck.
            extra = .16 if row["grade"] == "surface" and row["class"] == "arterial" else 0
            road_areas.append(centre.buffer(widths[row["sourceClass"]]/2 + extra, quad_segs=3))
    road_areas.extend(projected_bridge_surfaces(a.model, extent))
    traffic = union_all(road_areas)
    building = union_all([shape for _,shape in buildings if shape.intersects(extent)])
    obstacles = {"water": wet, "roadAndBridge": traffic, "building": building}
    blocked = union_all([shape.buffer(.025) for shape in obstacles.values()])

    inset = 1.05 * unit
    runs = bank_runs(corridor, water, blocked, 2.65*unit, inset, .12*unit)
    paving_top = .028
    old_group = a.model.group
    occupied, rails, posts, furniture, candidates = [], [], [], [], []
    a.model.group = LAYER
    try:
        for run in runs:
            rail_path = LineString([point(row, inset) for row in run])
            # The bank edge sits at the rail. The paved band extends inland.
            band = LineString([point(row, 2.40*unit) for row in run]).buffer(1.43*unit, cap_style="flat")
            path = band.union(rail_path.buffer(.21*unit)).difference(blocked)
            for shape in components(path, "Polygon"):
                if shape.area > 1e-8:
                    a.solid(shape, -.008, paving_top, "stone", "paving")
            occupied.append(path)
            rails.append(rail_path.buffer(.10*unit))
            for i,row in enumerate(run):
                x,z = point(row, inset)
                a.rod((x,z,paving_top-.003),(x,z,paving_top+1.12*unit),.065*unit,"rail",6)
                posts.append([round(x,5),round(z,5)])
                if i:
                    px,pz = point(run[i-1], inset)
                    for height,material in ((.58,"rail"), (1.08,"steel")):
                        y = paving_top + height*unit
                        a.rod((px,pz,y),(x,z,y),.042*unit,material,6)

            for index, row in enumerate(run[3:-3], start=3):
                if index % 4 == 0:
                    candidates.append((row, rail_path))

        # Spread the small number of pockets across the corridor. A clear
        # candidate farther from existing props wins over another at the start.
        cross = 4.7*unit
        while candidates and len(furniture) < 9:
            kind = ("bench", "planter", "lamp")[len(furniture) % 3]
            picks = []
            for index,(row, rail_path) in enumerate(candidates):
                pad = footprint(row, cross, 2.36*unit, 1.35*unit)
                centre = Point(point(row, cross))
                envelope = pad.union(centre.buffer(.97*unit)) if kind == "planter" else pad
                if envelope.intersects(blocked) or envelope.intersects(rail_path.buffer(2.62*unit)):
                    continue
                spacing = min((envelope.distance(shape) for _,shape,_ in furniture), default=corridor.length)
                if spacing >= 10*unit:
                    picks.append((spacing,index,pad,envelope))
            if not picks:
                break
            _,index,pad,envelope = max(picks,key=lambda pick: (pick[0],-pick[1]))
            row,_ = candidates.pop(index)
            furnish(a,kind,row,pad,cross,paving_top)
            x,z = point(row,cross)
            furniture.append((kind, envelope, [round(x,5),round(z,5)]))
    finally:
        a.model.group = old_group

    actual = union_all([*occupied, *rails, *(item[1] for item in furniture)])
    overlaps = {name: round(actual.intersection(shape).area, 8) for name,shape in obstacles.items()}
    if any(overlaps.values()):
        raise ValueError(f"Riverfront public details cross recorded clearances: {overlaps}")
    a.report["r19RiverfrontPublic"] = {
        "decorativeOnly": True, "navigationChanged": False,
        "shorelineSource": "v9 water polygons, north/east side of downstream centreline",
        "placementEvidence": "positions and details are visual estimates",
        "railRuns": len(runs), "railPosts": len(posts), "postCentres": posts,
        "pavingTop": paving_top, "pavingArea": round(union_all(occupied).area,4),
        "furniture": [{"kind": kind, "centre": centre} for kind,_,centre in furniture],
        "overlapAreaGameUnitsSquared": overlaps,
    }
