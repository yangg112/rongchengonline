"""Visible Taikoo Li lane ends and service facades on the registered v9 plan."""

from math import dist

from shapely import orient_polygons
from shapely.geometry import Point

from chunxi_ifs import Wall, glyphs, sign
from taikoo_v9 import _roof

FACADE = "04 | Taikoo Li r17 backstreet"
ROOF = "04 | Taikoo Li r17 roofs"
SHELL = "04 | Taikoo Li r17 shell"

# The fixed-camera rays meet 1095 to the left, 1096 to the right and 1261 at
# the end of the lane. The three eastern footprints face the parallel lane
# behind the original four Taikoo Li storefronts. Frontage controls refer to
# actual edge midpoints. Heights and facade designs remain estimates.
R17_BUILDINGS = {
    "building-202753130-0-1095": ("courtyard", 2.30, "锦庭", ((171.55, 36.29), (168.35, 38.265))),
    "building-202753130-0-1096": ("glass", 0.0, "玉树", ((173.275, 36.815), (173.775, 38.84))),
    "building-120348670-0-1261": ("tile", 2.75, "锦织", ((172.85, 32.515), (176.625, 31.915))),
    "building-202753130-0-1101": ("tile", 2.20, None, ((175.5, 40.99), (176.025, 43.015))),
    "building-202753130-0-1103": ("glass", 0.0, None, ((174.075, 43.69), (174.8, 45.315))),
    "building-202753130-0-1105": ("courtyard", 2.10, None, ((172.85, 46.015), (173.575, 47.615))),
}


def _cladding(w, style, levels, wall_top, label, marks):
    # Vitrines present an opaque, warm interior back plane outside the
    # collision shell. At the shallower service bays we use metal doors and
    # rain awnings rather than copying front-of-house display furniture.
    a = w.a
    service = label is None
    frame = "ifs-deep" if style == "glass" else "darkwood"
    n = max(2, round(w.length / (.52 if service else .48)))
    pitch = (w.length - .12) / n
    low, head = .095, .293
    w.slab(.024, w.length-.024, .025, low+.010, -.026, .004,
           "coalbrick", "sill")
    for j in range(n):
        l, r = .06+j*pitch+.027, .06+(j+1)*pitch-.023
        centre = (l+r)/2
        door = j == n//2
        bottom = .045 if door else low
        glass = ("ifs-deep" if door else "ifs-blue") if service else ("ifs-warm" if j%3==1 else "ifs-pane")
        w.face(l, r, bottom, head, -.008, "ifs-shadow")
        w.face(l+.018, r-.018, bottom+.012, head-.019, -.012, glass)
        if not service and not door and j%3!=1:
            w.face(l+.020, r-.020, bottom+.032, bottom+.056, -.013, "ifs-warm")
            w.face(l+.024, r-.024, head-.036, head-.025, -.013, "ifs-linen")
        w.slab(l, l+.014, bottom, head, -.027, -.009, frame)
        w.slab(r-.014, r, bottom, head, -.027, -.009, frame)
        w.face(centre-.005, centre+.005, bottom, head, -.030, frame)
        if door:
            for u in (centre-.019,centre+.019):
                w.rod((u,-.033,.139),(u,-.033,.167),.0026,"brass")
        else:
            w.slab(l-.005, r+.005, low-.016, low-.006, -.026, .002, "sill")
    fascia = .304
    span = (0.04, w.length-0.04)
    if style == "glass":
        w.slab(*span, fascia+.031, fascia+.043, -.075, .010, "ifs-deep", "steel")
        w.face(*span, fascia+.009, fascia+.030, -.012, "ifs-blue")
    else:
        outer, inner = fascia+.052, fascia+.110
        l,r = span
        a.face("tiles", [w.p(r,.009,inner), w.p(l,.009,inner),
                         w.p(l,-.094,outer), w.p(r,-.094,outer)])
        a.face("darkwood", [w.p(l,.009,inner-.012), w.p(r,.009,inner-.012),
                            w.p(r,-.094,outer-.012), w.p(l,-.094,outer-.012)])
        w.slab(*span, outer-.013, outer+.004, -.096, -.086, "ridge")
        w.slab(*span, fascia-.003, fascia+.028, -.032, .006, frame, "ridge")
    if label:
        sign(w, marks, label, w.length*.5, -.036 if style != "glass" else -.017,
             fascia+.012, min(.024,pitch*.072), "ifs-light")

    storey_base=.433
    level_height=(wall_top-.032-storey_base)/(levels-1)
    for level in range(levels-1):
        y0=storey_base+level*level_height
        sill, lintel=y0+.038, y0+level_height-.049
        upper_pitch=(w.length-.12)/n
        for j in range(n):
            u=.06+j*upper_pitch
            inset=(.046 if style=="courtyard" else .024)
            l,r=u+inset, u+upper_pitch-inset
            w.face(l,r,sill,lintel,-.009,"ifs-deep")
            for k in range(2):
                t=l+(r-l)*(.5*k)
                w.face(t+.011,t+(r-l)*.5-.009,sill+.012,lintel-.012,-.012,
                       "ifs-pane" if (j+k+level)%4==0 else "ifs-blue")
            if style != "glass":
                for t in (l+.005,(l+r)/2,r-.005):
                    w.slab(t-.005,t+.005,sill-.008,lintel+.009,-.031,-.010,"darkwood")
            else:
                # A slender mullion plus a head transom suits the wider glass bays.
                t=(l+r)/2
                w.face(t-.004,t+.004,sill,lintel,-.015,"ifs-silver")
                w.face(l,r,lintel-.032,lintel-.027,-.017,"ifs-silver")
        w.slab(*span, sill-.019, sill-.008, -.033, .006,
               "darkwood" if style=="tile" else "stone","ridge")
    return n


def build_backstreet(a, key, foot, top, lookup):
    style, rise_metres, label, controls = R17_BUILDINGS[key]
    wall_top = top-(rise_metres*a.u if rise_metres else .048)
    levels = 3 if wall_top>.96 else 2
    source, original_group = lookup[key][0], a.model.group
    if foot.geom_type!="Polygon" or not foot.is_valid:
        raise ValueError(f"Invalid locked Taikoo building footprint {key}")
    marks = glyphs(a) if label else None
    a.model.group = SHELL
    # Keep an unbroken building block in the navigation sampler. The opaque
    # walls, plinth and all roof overhangs preserve the registered outline.
    a.solid(foot,-.006,wall_top,"stucco" if style!="glass" else "ifs-deep","porcelain")
    coords = list(orient_polygons(foot,exterior_cw=True).exterior.coords)
    n, fronts = 0, []
    for p, q in zip(coords, coords[1:]):
        midpoint=((p[0]+q[0])/2,(p[1]+q[1])/2)
        if not any(dist(midpoint,c)<.023 for c in controls):
            continue
        w=Wall(a,p,q)
        if w.length<.65 or not foot.buffer(.001).covers(Point(w.xy(w.length*.5,.019))):
            raise ValueError(f"Taikoo r17 control is not a usable outward frontage: {key} {midpoint}")
        a.model.group=FACADE
        n+=_cladding(w,style,levels,wall_top,label if not fronts else None,marks)
        fronts.append([p,q])
    if len(fronts)!=len(controls):
        raise ValueError(f"Taikoo r17 frontage controls no longer register: {key}")
    others=[g for k,(b,g) in lookup.items() if k!=key and "representedByParts" not in b
            and g.distance(foot)<.30]
    a.model.group=ROOF
    roof = _roof(a,foot,others,wall_top,top,style)
    a.model.group = original_group
    record={
        "id":key,"heightEvidence":source["height"]["evidence"],
        "renderHeightMetres":source["height"]["renderHeightM"],
        "style":style,"levels":levels,"storefrontBays":n,"roof":roof,
        "footprint":list(foot.exterior.coords),"streetEdges":fronts,
        "source":"v9 registered footprint with visual estimates of roof and frontage",
    }
    a.report.setdefault("taikooBackstreetR17",[]).append(record)
    return record
