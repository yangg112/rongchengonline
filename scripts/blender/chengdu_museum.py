"""Chengdu Museum, west of Tianfu Square. Dimensions other than the v9
footprint and height tag are estimates from the east and SE public views.
No photography is used for materials.
"""
from math import cos, dist, pi, sin

from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, Polygon, box


def chengdu_museum(a):
    a.model.group = "04 | Chengdu Museum"
    b, footprint = a.lookup[a.CHENGDU_MUSEUM]
    sw, se, ne, nw = list(footprint.exterior.coords)[:4]
    width = dist(ne, se)
    height = b["height"]["renderHeightM"] * a.u

    # u runs from north to south, d measures setback from the east screen.
    def at(u, y, d=0):
        along = u / width
        across = d / dist(ne, nw)
        return (*(ne[i] + along*(se[i]-ne[i]) + across*(nw[i]-ne[i])
                  for i in (0, 1)), y)

    def plan(start, end, near, far):
        return Polygon([at(u, 0, d)[:2] for u, d in
                        ((start, near), (end, near), (end, far), (start, far))])

    def slab(start, end, near, far, low, high, key, top=None):
        a.solid(plan(start, end, near, far), low, high, key, top)

    def plate(poly, depth, key):
        for tri in constrained_delaunay_triangles(poly).geoms:
            pts = list(tri.exterior.coords)[:-1]
            if tri.exterior.is_ccw:
                pts.reverse()
            a.face(key, [at(u, y, depth) for u, y in pts])

    def line(start, end, radius, material):
        a.rod(at(*start), at(*end), radius, material, 4)

    # The height datum incl. the stone sill was obtained by rectifying
    # r5-cdm-7 onto the v9 frontage. The folds are NOT a single triangular cut.
    base = .158
    heel, knee, peak, foot = (6.65, base), (9.94, 2.82), (12.64, 3.61), (13.03, base)
    outline = [heel, knee, peak, foot]
    elevation = Polygon([(0, base), *outline, (width, base), (width, height), (0, height)])
    shell = Polygon([sw, at(width, 0, 1.015)[:2], at(0, 0, 1.015)[:2], nw])
    a.solid(shell, -.006, height, "screen", "felt")
    a.flat(footprint.difference(shell), height, "felt")
    for start, end in ((0, 7.49), (11.29, width)):
        slab(start, end, -.008, 1.015, -.006, base, "limestone", "stone")
    slab(7.49, 11.29, .36, 1.015, -.006, base, "limestone", "wornstep")
    for i in range(10):
        slab(7.49, 11.29, i*.036, (i+1)*.036, -.006, (i+1)*base/10, "basalt", "wornstep")
    # Fill the strip between the v9 path and the first nosing, below the
    # first tread. Retain the mapped footpath and its raised stone edge.
    # Both the avenue and verge passes previously planted the forecourt.
    # Preserve the actual public approach and the square's trees opposite.
    a.clearings.append(plan(6.1, width+.2, -2.1, .04))
    a.model.group = "03 | Streets"
    slab(.05, width-.05, -.95, .002, -.006, .008, "curb", "stone")
    for u in (7.49, 11.29):
        a.flat(plan(u-.038, u+.038, -.95, -.005), .0088, "limestone")
    a.model.group = "04 | Chengdu Museum"
    # The round stone stops line the plinth, leaving the stairs entirely
    # clear. Their bases and bronze lettering are visible in r5-cdm-0.
    for i in range(12):
        u = 12.05 + .288*i
        line((u, .006, -.093), (u, .018, -.093), .019, "basalt")
        for j in range(5):
            p, q = (-.34+j*.166)*pi, (-.34+(j+1)*.166)*pi
            a.rod(at(u, .036+.022*sin(p), -.093), at(u, .036+.022*sin(q), -.093),
                  .022*cos(p), "limestone", 10, .022*cos(q))
    # Raised beds are set into the landing, clear of the street and treads.
    for start, end in ((6.86, 7.45), (11.36, 12.75)):
        slab(start, end, .055, .37, base, base+.083, "limestone", "basalt")
        for i in range(round((end-start)/.105)):
            x, z, y = at(start+.071+i*.1, base+.083, .18+.055*(-1)**i)
            a.shrub(x, z, y, .065+.013*(i % 3))
    for u in (7.51, 11.27):
        for j in (0, 4, 9):
            d, y = .036*(j+.5), (j+1)*base/10
            line((u, y-.008, d), (u, y+.092, d), .0045, "steel")
        line((u, .102, .005), (u, base+.092, .345), .006, "steel")
    # Bilingual bronze letters at the south end of the retaining wall.
    a.lettering("city-museum-name", lambda x, y: at(15.14-.119*x-.182*int(x), .034+.119*y, -.013), "fold")
    a.lettering("city-museum-latin", lambda x, y: at(13.55-.052*x, .058+.062*y, -.013), "screen")

    # There is glass and spandrel *behind* the copper mesh. Keeping the
    # slats open avoids the opaque brown wall of the first version.
    pitch = (height-base)/9
    plate(elevation, .105, "ink")
    for i in range(9):
        y = base+pitch*i
        window = box(0, y+.045, width, y+pitch*.72).intersection(elevation)
        plate(window, .088, "smoke" if i % 3 else "mirror")
        plate(box(0, y+pitch*.74, width, y+pitch*.98).intersection(elevation), .071, "sash")
    for i in range(276):
        u = (i+.5)*width/276
        strip = box(u-.015, base, u+.015, height).intersection(elevation)
        plate(strip, .037, "screen" if i % 4 else "fold")
        if i % 3 == 1:
            for seg in cuts(elevation, (u, base), (u, height)):
                p, q = seg.coords[0], seg.coords[-1]
                line((*p, .031), (*q, .031), .005, "bronze")
    # Equal diamonds in section, clipped against all three portal edges.
    for sign in (-1, 1):
        for i in range(-20, 26):
            y = base+i*(height-base)/5
            for seg in cuts(elevation, (0, y), (width, y+sign*width)):
                p, q = seg.coords[0], seg.coords[-1]
                line((*p, .016), (*q, .016), .021, "screen")
                line((*p, -.001), (*q, -.001), .009, "dust")
    for u in (0, width):
        slab(u-.018, u+.018, -.019, .115, base, height, "bronze")
    slab(0, width, -.019, .12, height-.04, height+.006, "bronze")
    # The screened lintel folds along a shallow V and rises to the corners.
    # A recessed dark spandrel remains visible between fine vertical ribbons.
    for p, q in zip([(0, height-.21), knee, peak], [knee, peak, (width, height-.04)]):
        a.face("ink", [at(*p, .026), at(*q, .026), at(q[0], height-.026, .026),
                       at(p[0], height-.026, .026)])
        line((*p, -.011), (*q, -.011), .014, "sash")
        count = round((q[0]-p[0])/.083)
        for i in range(count):
            u, y = mix(p, q, (i+.5)/count)
            line((u, y, .019), (u, height-.026, .019), .008, "screen")

    # Glass is bent in plan, with a shallow ridge at the inside knee.
    # The folded green soffit drops towards the south jamb.
    apex = (12.8, 2.19)
    opening = Polygon([heel, knee, apex, foot])

    def glass_depth(u):
        return .875+abs(u-knee[0])*.022

    for i in range(22):
        u0 = heel[0] + (foot[0]-heel[0])*i/22
        u1 = heel[0] + (foot[0]-heel[0])*(i+1)/22
        for j in range(7):
            v = base+.42*j
            tile = box(u0, v, u1, v+.42).intersection(opening)
            if tile.area > .00001:
                if tile.exterior.is_ccw:
                    tile = tile.reverse()
                tint = "mirror" if i < 11 else "smoke"
                if (i + 3*j) % 11 == 2:
                    tint = "atrium" if i < 11 else "mirror"
                a.face(tint, [at(u, y, glass_depth(u)) for u, y in list(tile.exterior.coords)[:-1]])
        for seg in cuts(opening, (u0, base), (u0, height)):
            p, q = seg.coords[0], seg.coords[-1]
            line((*p, glass_depth(u0)-.004), (*q, glass_depth(u0)-.004), .005, "ink")
    for j in range(1, 26):
        y = base+j*.104
        for start, end in ((heel[0], knee[0]), (knee[0], foot[0])):
            for seg in cuts(opening, (start, y), (end, y)):
                p, q = seg.coords[0], seg.coords[-1]
                line((*p, glass_depth(p[0])-.009), (*q, glass_depth(q[0])-.009), .009, "ink")
                line((*p, glass_depth(p[0])-.017), (*q, glass_depth(q[0])-.017), .003, "steel")
    # Deep folded reveals, including the green triangular soffit and the
    # return to the stone sill. All vertices share the glass-edge endpoints.
    def inner(p):
        return at(*p, glass_depth(p[0]))

    for p, q in zip(outline, outline[1:]):
        line((*p, -.01), (*q, -.01), .036, "ink")
        line((*p, -.039), (*q, -.039), .0055, "steel")
    a.face("ink", [at(*heel), at(*knee), inner(knee), inner(heel)])
    a.face("ink", [at(*foot), inner(foot), inner(apex)])
    a.face("patina", [at(*peak), at(*foot), inner(apex)])
    a.face("canopy", [at(*peak), inner(apex), inner(knee)])
    a.face("canopy", [at(*peak), inner(knee), at(*knee)])
    for i in range(1, 12):
        t = i/12
        front = mix(at(*peak), at(*knee), t)
        back = mix(inner(apex), inner(knee), t)
        edge = mix(at(*peak), inner(knee), t)
        for start, end in ((front, edge), (edge, back)):
            a.rod(start, end, .003, "patina", 4)
    for i in range(1, 7):
        t = i/7
        brim = mix(at(*peak), inner(apex), t)
        edge = mix(at(*peak), inner(knee), t)
        bend = mix(at(*knee), inner(knee), t)
        for start, end in ((brim, edge), (edge, bend)):
            a.rod(start, end, .003, "patina", 4)

    # Satin steel entry portals with recessed leaves and projecting pulls.
    for centre in (8.75, 9.97, 11.19):
        d = glass_depth(centre)-.12
        slab(centre-.43, centre+.43, d, d+.108, base+.446, base+.48, "steel")
        for u in (centre-.42, centre+.42):
            slab(u-.014, u+.014, d, d+.108, base, base+.446, "steel")
        for i in range(6):
            u = centre-.406+i*.812/6
            w = .812/6
            slab(u, u+w, d+.07, d+.083, base, base+.446, "atrium" if i % 2 else "mirror")
            line((u, base, d+.067), (u, base+.446, d+.067), .004, "steel")
            h = u+(.018 if i % 2 else w-.018)
            line((h, base+.081, d+.053), (h, base+.18, d+.053), .003, "steel")
            for y in (base+.081, base+.18):
                line((h, y, d+.053), (h, y, d+.07), .0025, "steel")
        for y in (base+.023, base+.287, base+.432):
            line((centre-.41, y, d+.065), (centre+.41, y, d+.065), .007, "steel")

    # South wall with six courses of overlapping, independently folded
    # bronze leaves. Dark seams open onto a recessed backing.
    a.face("sash", [(*ne, base), (*nw, base), (*nw, height), (*ne, height)])
    a.face("sash", [(*se, base), (*sw, base), (*sw, height), (*se, height)])

    def south(t, v, depth=0):
        return (sw[0]+(se[0]-sw[0])*t, sw[1]+(se[1]-sw[1])*t+depth, base+(height-base)*v)

    for row in range(6):
        for col in range(8):
            lo, hi = (row+.008)/6, (row+.992)/6
            x, z = (col+.008)/8, (col+.992)/8
            f = .06 + (.11 if (row-col) % 4 in (1, 2) else .03)
            corner = south(x, lo, f)
            end = south(z, hi, .012)
            a.face("fold" if col % 3 else "weathered", [corner, end, south(x, hi, .012)])
            a.face("screen" if (col-row) % 3 else "bronze", [corner, south(z, lo, .012), end])
            a.face("sash", [corner, south(x, lo), south(z, lo, .012)])
            for i in (1, 2, 3):
                t = i/4
                a.rod(mix(south(x, hi, .012), end, t), mix(corner, end, t), .0026, "sash", 4)
                a.rod(mix(corner, end, t), mix(corner, south(z, lo, .012), t), .0026, "sash", 4)
    # Low sawtooth rooflights visible above the southern parapet. Exact
    # ridge depth and roof returns are inferred from oblique street views.
    for i in range(7):
        u = 10.72+i*.56
        start, end = .74, 3.92
        slab(u, u+.52, start, end, height, height+.076, "rib")
        pane = [at(u, height+.077, start), at(u+.52, height+.179, start),
                at(u+.52, height+.179, end), at(u, height+.077, end)]
        a.face("mirror", pane)
        a.face("seam", [pane[1], at(u+.52, height+.076, start), at(u+.52, height+.076, end), pane[2]])
        for j in range(10):
            d = start+(end-start)*j/9
            line((u, height+.077, d), (u+.52, height+.179, d), .008, "steel")
        for d in (start, end):
            a.face("seam", [at(u, height+.077, d), at(u+.52, height+.179, d), at(u+.52, height+.076, d)])
    a.report["chengduMuseumExterior"] = {
        "id": a.CHENGDU_MUSEUM, "heightTagM": b["height"]["renderHeightM"],
        "source": "v9 footprint, r5-cdm-0/7/8/18 photographs. Openings, folds and rooflights estimated.",
        "frontage": round(width, 4), "aperture": outline, "screenFins": 276,
        "doorLeaves": 18, "entrySteps": 10, "southPanels": 48, "rooflights": 7,
        "plinthBollardsEstimated": 12, "apronHeight": .008,
    }
    a.report["estimatedDetails"].append("Chengdu Museum portal, bronze screen, south folds, skylight layout")


def mix(p, q, t):
    return tuple(x*(1-t) + y*t for x, y in zip(p, q))


def cuts(poly, start, end):
    intersection = poly.intersection(LineString((start, end)))
    for seg in getattr(intersection, "geoms", [intersection]):
        if seg.geom_type == "LineString" and seg.length > .001:
            yield seg
