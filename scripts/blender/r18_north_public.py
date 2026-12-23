"""R18.3 north-lane public frontage details.

This is a decorative overlay for the already registered v9 footprints used by
``north_r18.py``. It adds ground-floor glazing, entrances, a continuous slim
awning and a small, irregular set of street furnishings. No shell, footprint,
road or navigation surface is changed. The layer intentionally reuses the
existing ``04 | North r18 facade`` exclusion used by the runtime exporter.
"""
from __future__ import annotations

from math import hypot
from shapely.geometry import Polygon

from north_r18 import FACADE_GROUP, R18_BUILDINGS, _frontages


PUBLIC_BUILDINGS = tuple(R18_BUILDINGS)


def _point(edge, along, offset, height):
    p, q = edge["p"], edge["q"]
    length = edge["length"]
    dx, dz = (q[0]-p[0])/length, (q[1]-p[1])/length
    return (p[0]+dx*along-dz*offset,
            p[1]+dz*along+dx*offset, height)


def _panel(a, edge, left, right, bottom, top, offset, material):
    if right-left <= .008 or top-bottom <= .006:
        return
    a.face(material, [_point(edge, left, offset, bottom),
                      _point(edge, right, offset, bottom),
                      _point(edge, right, offset, top),
                      _point(edge, left, offset, top)])


def _rect(edge, along, offset, width, depth):
    """Plan rectangle aligned to an edge tangent and its outward normal."""
    p, q = edge["p"], edge["q"]
    length = edge["length"]
    dx, dz = (q[0]-p[0])/length, (q[1]-p[1])/length
    cx, cz = p[0]+dx*along-dz*offset, p[1]+dz*along+dx*offset
    tx, tz = dx*width*.5, dz*width*.5
    nx, nz = -dz*depth*.5, dx*depth*.5
    return Polygon([(cx-tx-nx, cz-tz-nz), (cx+tx-nx, cz+tz-nz),
                    (cx+tx+nx, cz+tz+nz), (cx-tx+nx, cz-tz+nz)])


def _edge_public(a, edge, top, style_seed):
    """Ground-floor glass, doors, awning and furniture on one mapped edge."""
    unit = a.u
    length = edge["length"]
    # Human-scale dimensions are converted once from metres into v9 game units.
    plinth_h = .18 * unit
    facade_base = .04 * unit
    storefront_top = min(top-.05*unit, 2.82*unit)
    if storefront_top <= plinth_h+.15*unit:
        return {"doors": 0, "shops": 0, "awnings": 0, "furniture": []}
    bay_pitch = 2.65*unit
    bays = max(1, min(12, round(length/bay_pitch)))
    pitch = length/bays
    door_width = min(1.15*unit, pitch*.48)
    door_height = min(2.35*unit, storefront_top-.04*unit)

    # One uninterrupted base band makes the street edge read as a shopfront,
    # while each bay still has a separate recessed pane and jamb rhythm.
    _panel(a, edge, .014, length-.014, facade_base, plinth_h,
           .022*unit, "basalt")
    door_count = 0
    for bay in range(bays):
        left = bay*pitch+.045*unit
        right = min((bay+1)*pitch-.045*unit, length-.045*unit)
        if right-left < .16*unit:
            continue
        # Every second bay is an entrance, with a single central entrance on
        # narrow footprints. The remaining bays are deep display windows.
        is_door = bay == bays//2 or (bays >= 4 and (bay+style_seed)%3 == 1)
        if is_door and right-left > door_width*.95:
            mid = (left+right)*.5
            d0, d1 = mid-door_width*.5, mid+door_width*.5
            _panel(a, edge, left, d0-.012*unit, plinth_h, storefront_top,
                   .026*unit, "darkwood")
            _panel(a, edge, d1+.012*unit, right, plinth_h, storefront_top,
                   .026*unit, "darkwood")
            _panel(a, edge, d0, d1, facade_base, door_height,
                   .052*unit, "glass")
            _panel(a, edge, d0-.032*unit, d0-.010*unit, facade_base,
                   door_height+.04*unit, .074*unit, "steel")
            _panel(a, edge, d1+.010*unit, d1+.032*unit, facade_base,
                   door_height+.04*unit, .074*unit, "steel")
            door_count += 1
        else:
            _panel(a, edge, left, right, plinth_h, storefront_top,
                   .028*unit, "darkwood")
            _panel(a, edge, left+.07*unit, right-.07*unit,
                   plinth_h+.11*unit, storefront_top-.12*unit,
                   .053*unit, "laneglass" if (bay+style_seed)%2 else "mirror")
            _panel(a, edge, left-.02*unit, right+.02*unit,
                   storefront_top-.16*unit, storefront_top-.12*unit,
                   .069*unit, "sill")
    # Cornice and continuous shallow rain canopy. It is a narrow strip, never a
    # free-floating roof, and all support brackets meet the mapped facade line.
    _panel(a, edge, .014, length-.014, storefront_top-.065*unit,
           storefront_top-.027*unit, .020*unit, "stone")
    canopy_z = storefront_top + .08*unit
    _panel(a, edge, .014, length-.014, canopy_z, canopy_z+.065*unit,
           .66*unit, "steel")
    _panel(a, edge, .014, length-.014, canopy_z+.065*unit,
           canopy_z+.085*unit, .63*unit, "sill")
    bracket_count = max(2, min(5, round(length/(3.7*unit))))
    for i in range(bracket_count):
        u = (i+.5)*length/bracket_count
        a.rod(_point(edge, u, .06*unit, storefront_top+.02*unit),
              _point(edge, u, .63*unit, canopy_z+.01*unit),
              .018*unit, "steel", 4)

    furniture = []
    # A deterministic sparse arrangement. Furniture is placed outside the
    # footprint and never used by collision or navigation extraction.
    if length >= 2.05:
        lamp_count = 1 if length < 4.0 else 2
        for i in range(lamp_count):
            u = length*(.26 if i == 0 else .74)
            x, z, _ = _point(edge, u, 1.85*unit, facade_base)
            a.rod((x, z, facade_base), (x, z, facade_base+4.65*unit),
                  .038*unit, "rail", 6)
            a.rod((x, z, facade_base+4.65*unit),
                  _point(edge, u, 1.66*unit, facade_base+4.95*unit),
                  .024*unit, "steel", 5)
            furniture.append({"type": "lamp", "along": round(u, 4)})
        # One tree pit and one compact bench on longer edges, alternating end
        # to keep the lane from looking procedurally mirrored.
        if length >= 3.0:
            pit_u = length*(.34 if style_seed%2 else .66)
            pit = _rect(edge, pit_u, 1.25*unit, 1.15*unit, .58*unit)
            a.solid(pit, facade_base, facade_base+.065*unit, "stone")
            # Low trunk and clipped foliage are intentionally modest, avoiding
            # a full tree root contact pass for this decorative planter.
            x, z, _ = _point(edge, pit_u, 1.25*unit, facade_base+.065*unit)
            a.rod((x, z, facade_base+.065*unit),
                  (x, z, facade_base+2.25*unit), .055*unit, "bark", 5)
            a.circle(x, z, .34*unit, facade_base+1.88*unit,
                     facade_base+2.62*unit, "garden", 10)
            furniture.append({"type": "tree-pit", "along": round(pit_u, 4)})
            bench_u = length*(.78 if style_seed%3 else .22)
            seat = _rect(edge, bench_u, 1.12*unit, 1.45*unit, .34*unit)
            a.solid(seat, facade_base+.31*unit, facade_base+.39*unit, "darkwood")
            for delta in (-.48*unit, .48*unit):
                x, z, _ = _point(edge, bench_u+delta, 1.12*unit,
                                 facade_base+.02*unit)
                a.rod((x, z, facade_base+.02*unit),
                      (x, z, facade_base+.31*unit), .018*unit, "steel", 5)
            furniture.append({"type": "bench", "along": round(bench_u, 4)})
        # A single bin and two bicycle hoops near the less busy end.
        bin_u = length*(.82 if style_seed%2 else .18)
        bin_plan = _rect(edge, bin_u, 1.38*unit, .30*unit, .30*unit)
        a.solid(bin_plan, facade_base, facade_base+.76*unit, "steel")
        furniture.append({"type": "bin", "along": round(bin_u, 4)})
        bike_u = length*.54
        for j in range(2):
            u = bike_u+(j-.5)*.52*unit
            a.rod(_point(edge, u, 1.42*unit, facade_base),
                  _point(edge, u, 1.42*unit, facade_base+.55*unit),
                  .015*unit, "steel", 5)
            a.rod(_point(edge, u-.18*unit, 1.42*unit, facade_base+.55*unit),
                  _point(edge, u+.18*unit, 1.42*unit, facade_base+.55*unit),
                  .015*unit, "steel", 5)
        furniture.append({"type": "bike-hoops", "along": round(bike_u, 4)})
    return {"doors": door_count, "shops": bays, "awnings": 1,
            "furniture": furniture}


def build_north_public(a):
    """Add R18.3 public frontage details to all selected north shells."""
    roads = list(__import__("north_r18", fromlist=["_road_file"])._road_file(a))
    old_group = a.model.group
    a.model.group = FACADE_GROUP
    records = []
    for index, key in enumerate(PUBLIC_BUILDINGS):
        if key not in a.lookup:
            continue
        item, plan = a.lookup[key]
        if not plan.is_valid or plan.geom_type != "Polygon":
            continue
        top = item["height"]["renderHeightM"]*a.u+.052
        edges = [edge for edge in _frontages(a, key, plan, roads)
                 if edge.get("roadId") != "side-elevation"]
        if not edges:
            continue
        # The closest road edge is the shopfront authority. A second edge is
        # only used on corners and receives the same continuous base treatment.
        details = []
        for edge in edges[:2]:
            details.append(_edge_public(a, edge, top, index+1))
        records.append({
            "id": key,
            "heightEvidence": item["height"].get("evidence", "estimated"),
            "renderHeightMetres": item["height"]["renderHeightM"],
            "frontageEdges": [{"roadId": edge["roadId"],
                               "roadName": edge.get("roadName"),
                               "edge": [list(edge["p"]), list(edge["q"])],
                               "roadCenterlineGapGameUnits": round(edge["distance"], 4),
                               "detail": detail}
                              for edge, detail in zip(edges[:2], details)],
            "collisionFootprintChanged": False,
            "layer": FACADE_GROUP,
        })
    a.model.group = old_group
    a.report["r18NorthPublic"] = {
        "revision": "r18.3",
        "buildingCount": len(records),
        "decorativeOnly": True,
        "navigationChanged": False,
        "dimensionsBasis": "metres converted through Architecture.u",
        "buildings": records,
    }
    return records
