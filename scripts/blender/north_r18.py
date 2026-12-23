"""R18 facade pass for the stadium-to-Luomashi north corridor.

All plan geometry and heights come from the registered v9 building layer.
This module adds facade-only faces over twelve selected footprints. It does
not alter footprint shells, walk meshes, road lines, or estimated heights.
"""

from math import hypot

from shapely import orient_polygons
from shapely.geometry import LineString, Point
from shapely.ops import nearest_points


FACADE_GROUP = "04 | North r18 facade"  # decorative layer excluded from runtime nav
R18_BUILDINGS = {
    # West frontage along the registered minor road, toward Luomashi.
    "building-66051970-0-2823": "walkup",
    "building-66051970-0-2824": "walkup",
    "building-66051970-0-2825": "walkup",
    "building-66051970-0-2826": "walkup",
    # Registered commercial frontage near Renmin Middle Road.
    "building-120348670-0-89": "retail",
    # East frontage on existing service lanes / Shuncheng Avenue.
    "building-3149417830-0-1": "apartment",
    "building-3149417830-0-2": "apartment",
    "building-3149417830-0-4": "apartment",
    "building-3149417830-0-5": "apartment",
    "building-3256913750-0-2": "apartment",
    "building-4986502912-0-0": "apartment",
    "building-6374386320-0-0": "apartment",
    # Camera-facing neighbours beside the first four registered north fronts.
    "building-66051970-0-2643": "apartment",
    "building-66051970-0-2641": "apartment",
}

R18_VIEW = {
    "key": "north-r18-frontage",
    # Eye stays on the registered mapped lane. View aims toward the apartment
    # frontage IDs 2824/2825 while retaining the lane in frame.
    "eye": (-32.368, -56.141, .215),
    "look": (-29.75, -57.81, 1.10),
    "lens": 26,
    # The orthographic registry entry provides the target, framing and output
    # resolution. The perspective eye/look override is applied at render time.
    "ortho": (-34.0, -62.5, 12.5, -90, 49, (1680, 1100)),
}


def _road_file(a):
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[2] / "data/processed/chengdu-core-v9"
    meta = json.loads((root / "manifest.json").read_bytes())
    for name in meta["layers"]["roads"]["files"]:
        for road in json.loads((root / name).read_bytes()):
            if road.get("centerline") and len(road["centerline"]) > 1:
                yield road, LineString(road["centerline"])


def _frontages(a, key, plan, roads):
    """Find edges whose outward normal points at an existing OSM/v9 road."""
    polygon = orient_polygons(plan, exterior_cw=True)
    edges = []
    for p, q in zip(polygon.exterior.coords, polygon.exterior.coords[1:]):
        length = hypot(q[0] - p[0], q[1] - p[1])
        if length < .78:
            continue
        midpoint = Point((p[0] + q[0]) * .5, (p[1] + q[1]) * .5)
        # orient_polygons(..., exterior_cw=True) makes (-dz, dx) the outward
        # normal in the v9 X/Z plane, matching the established facade builder.
        normal = (-(q[1] - p[1]) / length, (q[0] - p[0]) / length)
        candidates = []
        for road, line in roads:
            if line.distance(midpoint) > 6.0:
                continue
            closest = nearest_points(midpoint, line)[1]
            vx, vz = closest.x - midpoint.x, closest.y - midpoint.y
            distance = hypot(vx, vz)
            if distance < .06:
                # A centreline on the building edge is an ambiguous frontage.
                continue
            facing = (vx * normal[0] + vz * normal[1]) / distance
            if facing < .24:
                continue
            road_rank = {"primary": 0, "secondary": 1, "tertiary": 2,
                         "minor": 3, "residential": 4, "service": 5,
                         "path": 6}.get(road.get("sourceClass"), 7)
            candidates.append((distance, road_rank, -length, road, facing))
        if candidates:
            distance, _, _, road, facing = min(candidates, key=lambda c: c[:3])
            edges.append({"p": tuple(p), "q": tuple(q), "length": length,
                          "distance": distance, "facing": facing,
                          "roadId": road["id"], "roadName": road.get("name"),
                          "roadClass": road.get("sourceClass")})
    # One full primary frontage, plus a second edge only when it is a genuine
    # corner exposure and reaches another road. This avoids making mesh seams
    # look like additional facades on small registered polygons.
    edges.sort(key=lambda e: (e["distance"], -e["length"]))
    if not edges:
        raise ValueError(f"No road-facing registered edge for {key}")
    chosen = [edges[0]]
    if len(edges) > 1:
        second = edges[1]
        different_road = second["roadId"] != chosen[0]["roadId"]
        if different_road and second["length"] >= 1.05 and second["distance"] <= chosen[0]["distance"] + 2.6:
            chosen.append(second)
    # Fixed cameras also expose the short side elevations of these registered
    # shells. Add the remaining outline edges as decorative side elevations so
    # a blank party wall is not left in the playable lane. They do not change
    # the v9 footprint or navigation surface.
    ring = list(orient_polygons(plan, exterior_cw=True).exterior.coords)
    selected = {(tuple(edge["p"]), tuple(edge["q"])) for edge in chosen}
    for p, q in zip(ring, ring[1:]):
        edge_key = (tuple(p), tuple(q))
        if edge_key in selected or (tuple(q), tuple(p)) in selected:
            continue
        length = hypot(q[0] - p[0], q[1] - p[1])
        if length < .78:
            continue
        chosen.append({"p": tuple(p), "q": tuple(q), "length": length,
                       "distance": 0.0, "facing": 0.0,
                       "roadId": "side-elevation", "roadName": "registered side elevation",
                       "roadClass": "side"})
    return chosen


def _point(edge, along, offset, height):
    p, q = edge["p"], edge["q"]
    length = edge["length"]
    dx, dz = (q[0] - p[0]) / length, (q[1] - p[1]) / length
    return (p[0] + dx * along - dz * offset,
            p[1] + dz * along + dx * offset, height)


def _panel(a, edge, left, right, bottom, top, offset, material):
    if right <= left or top <= bottom:
        raise ValueError(f"Invalid northern frontage panel: {material}")
    a.face(material, [_point(edge, left, offset, bottom),
                      _point(edge, right, offset, bottom),
                      _point(edge, right, offset, top),
                      _point(edge, left, offset, top)])


def _trim(a, edge, left, right, bottom, top, offset, material, depth=.012):
    """Narrow raised reveal/pilaster with a visibly lit return edge."""
    if right - left < .009 or top - bottom < .009:
        return
    _panel(a, edge, left, right, bottom, top, offset, material)
    _panel(a, edge, left, right, bottom, bottom + min(depth, (top-bottom)*.35),
           offset + .008, "sill")


def _draw_apartment(a, key, plan, top, edges, item):
    tags = item.get("osmMatch", {}).get("tags", {})
    raw_levels = tags.get("building:levels")
    source_height_m = float(item["height"]["renderHeightM"])
    levels = int(raw_levels) if raw_levels and str(raw_levels).isdigit() else max(2, round(source_height_m / 3.05))
    levels = max(2, min(12, levels))
    floor = max(.12, (top-.052) / levels)
    reports = []
    for edge_index, edge in enumerate(edges):
        length = edge["length"]
        n = max(1, min(12, round(length / (.76 if levels >= 6 else .92))))
        pitch = length / n
        # Stone plinth and pressed-metal parapet remain inside the footprint
        # projection; they are trim surfaces and do not affect collision.
        _panel(a, edge, .025, length-.025, .042, min(.155, floor*.54), .022, "basalt")
        _panel(a, edge, .025, length-.025, top-.065, top-.025, .020, "sill")
        _panel(a, edge, .018, length-.018, top-.084, top-.071, .032, "steel")
        # Side elevations need a readable ground-floor rhythm as well. Keep a
        # shallow glazed band on the non-road-facing faces so fixed cameras do
        # not see an unbroken white podium. It is an overlay inside the locked
        # footprint and remains excluded from navigation.
        if edge.get("roadId") == "side-elevation" and length >= 1.1:
            bays0 = max(1, min(6, round(length / .92)))
            pitch0 = length / bays0
            base_top = min(floor*.82, .47)
            pane_top = min(floor*.82 - .035, .43)
            if base_top > .165 and pane_top > .205:
                for bay0 in range(bays0):
                    l0, r0 = bay0 * pitch0 + .09, (bay0 + 1) * pitch0 - .09
                    if r0 - l0 < .24 or r0 - l0 <= .07:
                        continue
                    _panel(a, edge, l0, r0, .165, base_top, .033,
                           "basalt")
                    _panel(a, edge, l0 + .035, r0 - .035, .205,
                           pane_top, .052,
                           "laneglass" if bay0 % 2 else "glass")
        for level in range(1, levels):
            base = level * floor
            # Continuous slab edges break up the plain floor-by-floor mass.
            _panel(a, edge, .018, length-.018, base-.022, base+.009,
                   .018, "limestone")
            _panel(a, edge, .018, length-.018, base-.030, base-.020,
                   .029, "sill")
            for bay in range(n):
                l = bay * pitch + .075
                r = min((bay+1)*pitch - .075, length-.075)
                if r-l < .21:
                    continue
                low = base + max(.035, floor*.20)
                high = min(base + floor*.79, top-.095)
                if high-low < floor*.34:
                    continue
                # A shallow dark reveal, grey-blue glazing, sill and head
                # produce a real window recess without enlarging the shell.
                _panel(a, edge, l, r, low, high, .027, "basalt")
                glass_l = l + min(.055, (r-l)*.12)
                glass_r = r - min(.055, (r-l)*.12)
                pane_low, pane_high = low+.028, high-.026
                pane_material = "glass" if (bay+level)%4 else "laneglass"
                if glass_r-glass_l > .39:
                    mid = (glass_l+glass_r)*.5
                    _panel(a, edge, glass_l, mid-.012, pane_low, pane_high,
                           .041, pane_material)
                    _panel(a, edge, mid+.012, glass_r, pane_low, pane_high,
                           .041, "laneglass" if pane_material=="glass" else "glass")
                    _panel(a, edge, mid-.009, mid+.009, low+.012, high-.008,
                           .052, "steel")
                else:
                    _panel(a, edge, glass_l, glass_r, pane_low, pane_high,
                           .041, pane_material)
                _trim(a, edge, l, l+.012, low-.005, high+.006, .050, "steel")
                _trim(a, edge, r-.012, r, low-.005, high+.006, .050, "steel")
                sash = pane_low + (pane_high-pane_low)*.62
                _panel(a, edge, glass_l, glass_r, sash, sash+.009, .055, "steel")
                _panel(a, edge, l-.012, r+.012, low-.022, low-.009,
                       .051, "sill")
                _panel(a, edge, l-.012, r+.012, high+.006, high+.018,
                       .049, "limestone")
                if levels >= 5 and bay % 2 == 0 and edge["length"] >= 2.1:
                    # Slim rail balcony, only where a mapped wall has enough
                    # width. A stepped fascia keeps it inside a believable scale.
                    _panel(a, edge, l-.025, r+.025, low-.008, low+.009,
                           .067, "basalt")
                    _panel(a, edge, l-.020, r+.020, low+.088, low+.100,
                           .078, "steel")
                    for j in range(5):
                        x = l + (r-l) * j/4
                        a.rod(_point(edge, x, .078, low+.009),
                              _point(edge, x, .078, low+.088), .0035, "steel", 4)
        # Street entrance frame and shallow metal canopy at ground level.
        if edge_index == 0 and length >= 1.25:
            door_w = min(1.55*a.u, length*.32)
            mid = length*.50
            d0, d1 = max(.055, mid-door_w/2), min(length-.055, mid+door_w/2)
            door_h = min(.225, floor*.82, top-.024)
            _panel(a, edge, d0, d1, .04, door_h, .036, "felt")
            _panel(a, edge, d0+.010, d1-.010, .047, door_h-.012, .051, "darkwood")
            _trim(a, edge, d0-.045, d0-.014, .045, door_h+.045, .075, "limestone")
            _trim(a, edge, d1+.014, d1+.045, .045, door_h+.045, .075, "limestone")
            _panel(a, edge, d0-.045, d1+.045, door_h+.012, door_h+.027,
                   .092, "steel")
        reports.append({"edge": [list(edge["p"]), list(edge["q"])],
                        "roadId": edge["roadId"], "roadName": edge["roadName"],
                        "centerlineGapM": round(edge["distance"]/a.u, 3),
                        "facadeLengthM": round(length/a.u, 3)})
    return levels, reports


def _draw_retail(a, key, plan, top, edges, item):
    edge = edges[0]
    length = edge["length"]
    bays = max(2, min(8, round(length/.85)))
    pitch = length / bays
    source_height_m = float(item["height"]["renderHeightM"])
    fascia = min(.315, top*.23)
    # Continuous stone base, flush blank fascia and broad storefront openings.
    _panel(a, edge, .025, length-.025, .04, .081, .026, "basalt")
    for bay in range(bays):
        l, r = bay*pitch+.055, (bay+1)*pitch-.055
        if r-l < .20:
            continue
        door = bay == bays//2
        _panel(a, edge, l, r, .079, fascia-.055, .028, "felt")
        _panel(a, edge, l+.019, r-.019, .096, fascia-.074,
               .044, "laneglass" if not door else "darkwood")
        _panel(a, edge, l-.011, l+.011, .077, fascia-.053, .067, "steel")
        _panel(a, edge, r-.011, r+.011, .077, fascia-.053, .067, "steel")
    _panel(a, edge, .035, length-.035, fascia-.052, fascia-.015,
           .058, "darkwood")
    # A continuous canopy with thin edge and two light brackets.
    _panel(a, edge, .025, length-.025, fascia+.012, fascia+.026,
           .075, "steel")
    _panel(a, edge, .025, length-.025, fascia+.008, fascia+.012,
           .081, "sill")
    for u in (.13, length-.13):
        if length > .50:
            a.rod(_point(edge, u, .024, fascia+.006),
                  _point(edge, u, .073, fascia+.019), .005, "steel", 4)
    # Upper windows are aligned to the same real frontage width, not repeated
    # beyond the registered roofline.
    levels = max(2, min(9, round(source_height_m/3.15)))
    floor = max(.12, (top-.052)/levels)
    for level in range(1, levels):
        base = level*floor
        _panel(a, edge, .025, length-.025, base-.018, base+.008,
               .018, "limestone")
        n = max(1, min(8, round(length/.82)))
        pitch = length/n
        for j in range(n):
            l, r = j*pitch+.07, (j+1)*pitch-.07
            if r-l < .22:
                continue
            low, high = base+floor*.23, min(base+floor*.76, top-.095)
            if high-low < floor*.34:
                continue
            _panel(a, edge, l, r, low, high, .03, "darkwood")
            _panel(a, edge, l+.018, r-.018, low+.012, high-.012,
                   .041, "mirror" if j%3==0 else "laneglass")
            _panel(a, edge, l-.012, r+.012, low-.020, low-.009,
                   .049, "sill")
    return levels, [{"edge": [list(edge["p"]), list(edge["q"])],
                     "roadId": edge["roadId"], "roadName": edge["roadName"],
                     "centerlineGapM": round(edge["distance"]/a.u, 3),
                     "facadeLengthM": round(length/a.u, 3),
                     "blankFascia": True}]


def build_north_corridor(a, views=None):
    """Build the registered R18 facade slice and install its Blender view.

    Integration contract for ``city()``: exclude IDs in ``R18_BUILDINGS``
    from the generic ``tianfu_frontage`` call, then call this once after base
    building shells and road groups have been generated. The decorative layer
    is excluded by runtime nav extraction.
    """
    roads = list(_road_file(a))
    records = []
    old_group = a.model.group
    a.model.group = FACADE_GROUP
    for key, style in R18_BUILDINGS.items():
        if key not in a.lookup:
            raise ValueError(f"Missing locked v9 building {key}")
        item, plan = a.lookup[key]
        if plan.geom_type != "Polygon" or not plan.is_valid or plan.area <= .5:
            raise ValueError(f"Invalid registered v9 footprint {key}")
        top = item["height"]["renderHeightM"] * a.u + .052
        edges = _frontages(a, key, plan, roads)
        if style == "retail":
            levels, frontages = _draw_retail(a, key, plan, top, edges, item)
        else:
            levels, frontages = _draw_apartment(a, key, plan, top, edges, item)
        tags = item.get("osmMatch", {}).get("tags", {})
        records.append({
            "id": key,
            "style": style,
            "osmBuildingTag": tags.get("building"),
            "levelsTag": tags.get("building:levels"),
            "renderHeightMetres": item["height"]["renderHeightM"],
            "heightEvidence": item["height"]["evidence"],
            "heightMeasuredGroundTruth": item["height"].get("measuredGroundTruth", False),
            "facadeLevels": levels,
            "frontages": frontages,
            "registeredFootprintAreaM2": round(plan.area / (a.u*a.u), 3),
            "collisionFootprintChanged": False,
        })
    a.model.group = old_group
    view = getattr(a, "near_views", None)
    if view is not None:
        view[R18_VIEW["key"]] = (R18_VIEW["eye"], R18_VIEW["look"], R18_VIEW["lens"])
    if views is not None:
        views[R18_VIEW["key"]] = R18_VIEW["ortho"]
    a.report["northCorridorR18"] = {
        "route": "sports-center north edge / Renmin Middle Road toward Luomashi",
        "buildingCount": len(records),
        "heightBasis": "registered v9 estimated renderHeightM; OSM building:levels used only when present",
        "footprintsRemainRegistered": True,
        "decorativeGeometryExcludedFromNavigation": True,
        "buildings": records,
        "camera": R18_VIEW,
    }
    return records
