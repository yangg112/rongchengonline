"""Chunxi North street faces built on registered v9 OSM-derived edges.

All dimensions, colours, uses and names of the new facade details are
estimates. Only the occupied outlines and height evidence come from v9.
No source images or tenant marks are shipped by this module.
"""
from collections import Counter
from math import dist

from shapely import orient_polygons
from shapely.geometry import Point
from shapely.strtree import STRtree

from chunxi_ifs import Wall, glyphs, sign


# Each pair is an exact oriented boundary from the v9 building polygon
# (X,Z). Unseen party walls, inner courts and roof shapes stay unchanged.
FRONTAGES = {
    "building-3149417810-0-5": ("ribbon", "蜀光", (
        ((124.65, -.06), (118.90, -3.16)), ((117.85, -2.81), (114.85, 2.49)))),
    "building-3149417830-0-42": ("brick", "漫庭", (
        ((114.85, 2.49), (113.90, 4.39)), ((113.90, 4.39), (112.90, 6.09)))),
    "building-3149417830-0-44": ("reveal", "锦织", (
        ((121.35, 11.64), (125.35, 4.79)), ((120.10, 10.89), (121.35, 11.64)))),
    "building-3149417830-0-46": ("brick", "玉树", (
        ((120.90, 12.54), (118.90, 11.44)), ((119.75, 14.54), (120.90, 12.54)))),
    "building-4986502570-0-23": ("reveal", "蓉庭", (
        ((113.50, 1.14), (114.70, -.96)),)),
    "building-4986502570-0-25": ("ribbon", "织里", (
        ((109.20, 5.04), (110.75, 5.89)), ((110.75, 5.89), (113.30, 1.54)))),
    "building-4986502570-0-30": ("reveal", "蓉间", (
        ((112.20, 7.24), (109.70, 11.49)), ((115.00, 8.89), (112.20, 7.24)))),
    "building-6639897010-0-1": ("tower", "蓉光", (
        ((125.35, 4.79), (126.50, 2.54)), ((126.50, 2.54), (125.95, .64)))),
}
NORTH_IDS = frozenset(FRONTAGES)
NORTH_LAYER = "04 | Chunxi North facade"
NORTH_COLLISION = "04 | Chunxi North shell"

# Palette separation reflects materials found in successive blocks in the
# supplied private Spring Road street review rather than repeating IFS bays.
STYLES = {
    "ribbon": dict(panel="limestone", frame="bronze", pane="chunxi-green", sign="ifs-teal", step=.59),
    "brick": dict(panel="coalbrick", frame="cedarwood", pane="ifs-blue", sign="ifs-clay", step=.52),
    "reveal": dict(panel="gallery", frame="sill", pane="smoke", sign="cedarwood", step=.56),
    "tower": dict(panel="ifs-deep", frame="ifs-silver", pane="ifs-pane", sign="rail", step=.44),
}


def _checked_wall(a, foot, edge):
    ring = list(orient_polygons(foot, exterior_cw=True).exterior.coords)
    for start, end in zip(ring, ring[1:]):
        if dist(start, edge[0]) < 1e-6 and dist(end, edge[1]) < 1e-6:
            wall = Wall(a, start, end)
            u = .5 * wall.length
            if not foot.contains(Point(*wall.xy(u, .012))) or foot.covers(Point(*wall.xy(u, -.012))):
                break
            return wall
    raise ValueError(f"Chunxi North edge no longer matches the exterior: {edge}")


def _window(w, l, r, b, t, style, accent):
    # Fine recessed outer frame, offset sill and central glazed mullion.
    w.face(l, r, b, t, -.009, "ifs-deep")
    w.face(l + .012, r - .012, b + .012, t - .010, -.013,
           accent if accent else style["pane"])
    m = (l + r) * .5
    w.slab(m - .007, m + .007, b, t, -.026, -.006, style["frame"])
    w.slab(l - .007, r + .007, b - .019, b + .004, -.045, .003, style["frame"])
    w.face(l + .009, r - .009, t - .035, t - .027, -.017, "ifs-silver")


def _upper(w, top, kind, style):
    length = w.length
    base = .442
    rows = max(2, round((top - base - .09) / (.35 if kind != "tower" else .325)))
    pitch = (top - base - .046) / rows
    bays = max(2, round(length / style["step"]))
    span = (length - .048) / bays
    w.face(.022, length - .022, base, top - .006, -.004, style["panel"])
    for j in range(rows):
        y = base + j * pitch
        b, t = y + pitch * .22, y + pitch * .87
        for i in range(bays):
            x = .024 + i * span
            inset = .055 if kind in ("brick", "reveal") else .019
            _window(w, x + inset, x + span - inset, b, t, style,
                    "ifs-deep" if kind == "tower" and (i + j * 2) % 7 == 0 else None)
        if kind == "ribbon":
            w.slab(.020, length - .020, y + .017, y + .037, -.057, -.006, style["frame"])
            w.face(.024, length - .024, y + .025, y + .033, -.058, "ifs-silver")
        elif kind == "tower":
            w.face(.018, length - .018, y + .015, y + .033, -.038, "steel")
        elif j % 2 == 0:
            w.slab(.020, length - .020, y + .008, y + .026, -.039, -.003, style["frame"])
    if kind in ("ribbon", "tower"):
        for i in range(1, bays, 2 if kind == "ribbon" else 1):
            u = .024 + i * span
            w.slab(u - .012, u + .012, base, top - .050, -.060, -.006, style["frame"])
    w.slab(.012, length - .012, top - .064, top + .008, -.062, .002,
           style["frame"], "steel")
    w.face(.015, length - .015, top - .061, top - .047, -.065, "ifs-deep")
    return rows * bays


def _fitout(w, l, r, sequence):
    # Shallow physical still life behind the glass. The depths are kept
    # clear of the pavement and any sill collision at walking height.
    span = r - l
    if sequence == "console":
        w.slab(l + .022, r - .022, .117, .127, -.046, -.024, "brass")
        for i, h in enumerate((.032, .047, .029)):
            u = l + span * (.24 + i * .24)
            w.rod((u, -.035, .127), (u, -.035, .127 + h), .011, "ifs-linen" if i % 2 else "ifs-clay")
    elif sequence == "clothes":
        w.rod((l + .022, -.037, .240), (r - .022, -.037, .240), .003, "brass")
        for i in range(2):
            u = l + span * (.32 + .34 * i)
            w.face(u - .025, u + .025, .135 + .015 * i, .222, -.039, ("ifs-linen", "ifs-clay")[i])
    else:
        for y in (.112, .184):
            w.slab(l + .010, r - .010, y, y + .007, -.039, -.021, "timber")
            for i in range(4):
                u = l + span * (.20 + i * .20)
                w.slab(u - .007, u + .007, y + .007, y + .034 + .009 * (i % 3),
                       -.040, -.025, ("ifs-opal", "ifs-clay", "ifs-teal", "ifs-linen")[i])


def _street(w, label, marks, style, first):
    a = w.a
    length = w.length
    count = max(1, round(length / 1.18))
    pitch = (length - .068) / count
    a.model.group = NORTH_COLLISION
    # Bring the low collision sill to the same outside plane as the glazing.
    # Without this small extension two bays left a 0.007 v9-unit seam where
    # the sampled navigation cell could enter the window plane.
    w.slab(.034, length - .034, .002, .045, -.055, .002, "basalt")
    a.model.group = NORTH_LAYER
    w.slab(.025, length - .025, .286, .343, -.049, -.003, style["panel"])
    w.slab(.024, length - .024, .346, .430, -.049, .002, style["sign"], style["frame"])
    for i in range(count):
        l, r = .034 + i * pitch, .034 + (i + 1) * pitch
        d0, d1 = l + pitch * .57, r - .029
        middle = (d0 + d1) * .5
        w.face(l + .025, d0 - .012, .051, .284, -.018, "ifs-warm" if i % 2 else "cedarwood")
        _fitout(w, l + .026, d0 - .013, ("console", "clothes", "books")[(i + first) % 3])
        w.face(l + .022, d0 - .010, .052, .288, -.046, "chunxi-display")
        w.face(d0 + .008, d1, .046, .285, -.019, "ifs-deep")
        w.face(d0 + .011, d1 - .011, .056, .262, -.025, "smoke")
        for j in (-1, 1):
            x = middle + j * .016
            w.rod((x, -.038, .117), (x, -.038, .162), .002, "brass")
        for u in (l + .014, d0, d1 + .012):
            w.slab(u - .009, u + .009, .038, .314, -.049, .000, style["frame"])
        w.face(l + .022, r - .016, .319, .327, -.051, "ifs-light")
        if i % 3 == 1:
            w.slab(l + .024, r - .024, .426, .446, -.124, -.012, "canopy", "glass")
            for u in (l + pitch * .23, l + pitch * .74):
                w.rod((u, -.012, .480), (u, -.116, .438), .003, "steel")
    if first:
        assert all(c in marks for c in label), f"Missing glyph in {label}"
        sign(w, marks, label, length * .47, -.054, .360, .057, "ifs-light")
    return count


def build_chunxi_north(a):
    """Add exteriors to eight existing shells, batching by layer and material."""
    marks = glyphs(a)
    candidates = [(key, geom) for key, (source, geom) in a.lookup.items()
                  if "representedByParts" not in source and not geom.is_empty]
    index = STRtree([geom for _, geom in candidates])
    rows = []
    height_evidence = Counter()
    original = a.model.group
    try:
        for key, (kind, label, edges) in FRONTAGES.items():
            source, footprint = a.lookup[key]
            height = source["height"]
            if footprint.geom_type != "Polygon" or "representedByParts" in source:
                raise ValueError("Cannot fit Chunxi North facade to " + key)
            evidence = height["evidence"]
            top = height["renderHeightM"] * a.u + .052
            height_evidence[evidence] += 1
            style = STYLES[kind]
            windows = shops = 0
            probes = []
            for i, edge in enumerate(edges):
                w = _checked_wall(a, footprint, edge)
                u = w.length * .5
                # Keep narrow sidewalks, even beside a source-data party wall.
                p = Point(*w.xy(u, -.072))
                if any(candidates[j][0] != key for j in index.query(p, predicate="within")):
                    raise ValueError("Buried Chunxi North facade " + key)
                shops += _street(w, label, marks, style, i == 0)
                windows += _upper(w, top, kind, style)
                probes.append({
                    "startXZ": edge[0], "endXZ": edge[1],
                    "shopSillXZ": w.xy(u, -.027),
                    "windowXZ": w.xy(u, -.013),
                    "outsideXZ": w.xy(u, -.194),
                    "roofV9": top,
                })
            rows.append({"id": key, "style": kind, "heightM": height["renderHeightM"],
                         "heightEvidence": evidence, "shopBays": shops, "upperWindows": windows,
                         "facades": probes})
    finally:
        a.model.group = original
    a.report["chunxiNorth"] = {
        "rows": rows, "heightEvidence": dict(height_evidence),
        "resolvedStoreys": "Facade divisions based on exterior references. Roof, footprint and v9 height retained.",
        "registeredFacades": sum(len(row["facades"]) for row in rows),
        "shopBays": sum(row["shopBays"] for row in rows),
        "upperWindows": sum(row["upperWindows"] for row in rows),
        "estimated": "Facade divisions, finishes, and fictional retail fit-out are estimates. No reference pixels.",
    }
    return rows
