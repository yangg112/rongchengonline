"""Deterministic lightweight facade detail for v9 north/riverfront shells.

The registered v9 polygon remains the collision and footprint authority. This
module is designed to run in the existing ``city()`` building loop, before the
generic ``Architecture.tianfu_frontage`` pass. It only adds surface decoration
inside two small playable-neighbourhood windows. Height, window rhythm and
materials are estimates and are reported as such.
"""
from __future__ import annotations

from functools import lru_cache
from hashlib import blake2b
from math import hypot
from pathlib import Path
import json

from shapely import orient_polygons
from shapely.geometry import LineString, Point, box
from shapely.ops import nearest_points


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/processed/chengdu-core-v9"
FACADE_GROUP = "04 | R18 neighbour facade"
NORTH_WINDOW = box(-54, -87, 61, -36)
RIVER_WINDOW = box(145, 120, 232, 207)

# IDs receiving a dedicated architectural pass. Their facades are intentionally
# left to north_r18.py / riverfront_r18.py to avoid double layering.
_EXCLUDED_IDS = frozenset({
    "building-66051970-0-2823", "building-66051970-0-2824",
    "building-66051970-0-2825", "building-66051970-0-2826",
    "building-120348670-0-89", "building-3149417830-0-1",
    "building-3149417830-0-2", "building-3149417830-0-4",
    "building-3149417830-0-5", "building-3256913750-0-2",
    "building-4986502912-0-0", "building-6374386320-0-0",
    "building-202753130-0-1240", "building-202753130-0-1241",
    "building-193810500-0-58", "building-193810500-0-56",
    "building-193810500-0-61", "building-193810500-0-220",
    "building-66051970-0-2643", "building-66051970-0-2641",
    "building-193810500-0-59", "building-193810500-0-215",
})

_STYLES = ("stone-frame", "slab-balcony", "ribbon-window", "deep-reveal",
           "retail-base")


@lru_cache(maxsize=1)
def _road_lines() -> tuple[tuple[dict, LineString], ...]:
    """Cache only registered v9 roads that intersect the two detail windows."""
    manifest = json.loads((DATA / "manifest.json").read_bytes())
    result = []
    for filename in manifest["layers"]["roads"]["files"]:
        for row in json.loads((DATA / filename).read_bytes()):
            points = row.get("centerline")
            if not points or len(points) < 2:
                continue
            if row.get("class") not in ("lane", "secondary", "arterial"):
                continue
            line = LineString(points)
            if line.intersects(NORTH_WINDOW.buffer(6)) or line.intersects(RIVER_WINDOW.buffer(6)):
                result.append((row, line))
    return tuple(result)


def _unit_normal(p, q):
    length = hypot(q[0]-p[0], q[1]-p[1])
    if length <= 1e-6:
        return (0.0, 0.0)
    # orient_polygons(... exterior_cw=True) has the same outward convention as
    # the established v9 frontage function: (-dz, dx).
    return (-(q[1]-p[1])/length, (q[0]-p[0])/length)


def _frontage_edges(plan):
    candidates = []
    ring = list(orient_polygons(plan, exterior_cw=True).exterior.coords)
    roads = _road_lines()
    for p, q in zip(ring, ring[1:]):
        edge = LineString((p, q))
        length = edge.length
        if length < .72:
            continue
        mid = edge.interpolate(.5, normalized=True)
        nx, nz = _unit_normal(p, q)
        best = None
        for row, road in roads:
            if edge.distance(road) > 4.8:
                continue
            a, b = nearest_points(edge, road)
            vx, vz = b.x-a.x, b.y-a.y
            distance = hypot(vx, vz)
            if distance < .045:
                continue
            outward = (vx*nx+vz*nz)/distance
            if outward < .20:
                continue
            candidate = (distance, -length, row.get("id", ""),
                         row.get("name") or "unnamed v9 street", outward)
            if best is None or candidate[:3] < best[:3]:
                best = candidate
        if best:
            candidates.append({"p": tuple(p), "q": tuple(q), "length": length,
                               "gap": best[0], "roadId": best[2],
                               "roadName": best[3], "outward": best[4]})
    candidates.sort(key=lambda row: (row["gap"], -row["length"]))
    if not candidates:
        return []
    chosen = [candidates[0]]
    first = chosen[0]
    for candidate in candidates[1:]:
        if (candidate["roadId"] != first["roadId"] and
                candidate["length"] >= 1.1 and candidate["gap"] <= first["gap"]+1.7):
            chosen.append(candidate)
            break
    return chosen


def _polygon_parts(geometry):
    if geometry is None or geometry.is_empty:
        return
    if geometry.geom_type == "Polygon":
        yield geometry
    elif geometry.geom_type == "MultiPolygon":
        yield from geometry.geoms


def _panel(a, edge, start, end, bottom, top, offset, material):
    p, q, length = edge["p"], edge["q"], edge["length"]
    dx, dz = (q[0]-p[0])/length, (q[1]-p[1])/length
    def point(t, d, h):
        return (p[0]+dx*t-dz*d, p[1]+dz*t+dx*d, h)
    if end-start < .008 or top-bottom < .008:
        return
    a.face(material, [point(start, offset, bottom), point(end, offset, bottom),
                      point(end, offset, top), point(start, offset, top)])


def _draw_edge(a, edge, bottom, top, style, seed, unit):
    length = edge["length"]
    height = top-bottom
    if height < .24 or length < .72:
        return {"windows": 0, "floors": 0}
    # The compressed v9 coordinate scale is already reflected in ``top``.
    # Facade dimensions below are deliberately small game-space details.
    height_metres = height / max(unit, 1e-6)
    floor_count = max(1, min(18, round(height_metres / 3.05)))
    floor = height / floor_count
    bays = max(1, min(18, round(length / (.68 if style != "retail-base" else .82))))
    pitch = length / bays
    body = "limestone" if seed % 3 else "porcelain"
    sill = "sill" if seed % 2 else "stone"
    glass = ("glass", "laneglass", "mirror")
    frame = ("steel", "darkwood", "rail")
    _panel(a, edge, .014, length-.014, bottom+.008, min(top, bottom+.105),
           .022, "basalt")
    _panel(a, edge, .012, length-.012, top-.065, top-.027, .018, sill)
    _panel(a, edge, .012, length-.012, top-.083, top-.069, .029, "steel")
    window_count = 0
    for level in range(floor_count):
        floor_bottom = bottom + level*floor
        floor_top = min(top-.09, floor_bottom+floor*.82)
        if floor_top-floor_bottom < .115:
            continue
        if level > 0:
            _panel(a, edge, .012, length-.012, floor_bottom-.019,
                   floor_bottom+.006, .025, sill)
        for bay in range(bays):
            left, right = bay*pitch+.045, min((bay+1)*pitch-.045, length-.045)
            if right-left < .25:
                continue
            kind = (seed + bay*3 + level*5) % 7
            low = floor_bottom + floor*.19
            high = floor_bottom + floor*(.76 if kind in (0, 1) else .70)
            high = min(high, floor_top-.012)
            if high-low < floor*.30:
                continue
            material = glass[(seed+bay+level)%len(glass)]
            trim = frame[(seed+2*bay+level)%len(frame)]
            # Each bay uses one of four modest, buildable window rhythms rather
            # than repeating one exact grille over the whole district.
            reveal = .018 if kind in (0, 2, 5) else .027
            _panel(a, edge, left, right, low, high, reveal, body if kind==6 else "basalt")
            inset = min(.045, (right-left)*.12)
            l, r = left+inset, right-inset
            pane_top = high-.022
            pane_bottom = low+.022
            if kind in (0, 1, 4) and r-l > .32:
                centre = (l+r)*.5
                _panel(a, edge, l, centre-.009, pane_bottom, pane_top, reveal+.012, material)
                _panel(a, edge, centre+.009, r, pane_bottom, pane_top, reveal+.012,
                       glass[(seed+bay+level+1)%len(glass)])
                _panel(a, edge, centre-.008, centre+.008, low+.008, high-.008,
                       reveal+.025, trim)
            else:
                _panel(a, edge, l, r, pane_bottom, pane_top, reveal+.012, material)
            # Small head and sill reveal. Some bays receive a narrow shade band.
            _panel(a, edge, left-.009, right+.009, low-.012, low+.002,
                   reveal+.022, sill)
            if kind in (2, 5):
                _panel(a, edge, l, r, high-.036, high-.021, reveal+.026, trim)
            if style == "slab-balcony" and level > 0 and bay % 2 == seed % 2 and right-left > .34:
                _panel(a, edge, left-.018, right+.018, low-.009, low+.009,
                       .071, "basalt")
                _panel(a, edge, left-.012, right+.012, low+.080, low+.092,
                       .083, "steel")
                for rail_index in range(4):
                    u = left+(right-left)*rail_index/3
                    # Use the wall's X/Z frame, not a world-axis approximation.
                    p, q = edge["p"], edge["q"]
                    dx, dz = (q[0]-p[0])/length, (q[1]-p[1])/length
                    def v(t, d, h):
                        return (p[0]+dx*t-dz*d, p[1]+dz*t+dx*d, h)
                    a.rod(v(u, .083, low+.009), v(u, .083, low+.080), .0035, "steel", 4)
            window_count += 1
    if style == "retail-base" and height > floor*1.5:
        podium = min(.31, floor*.92)
        # Neutral continuous shop fascia. No business names or copied branding.
        _panel(a, edge, .018, length-.018, bottom+.06, bottom+podium,
               .031, "felt")
        _panel(a, edge, .018, length-.018, bottom+podium+.02,
               bottom+podium+.034, .073, "steel")
    return {"windows": window_count, "floors": floor_count}


def _seed_for(building_id: str) -> int:
    return int.from_bytes(blake2b(building_id.encode("utf-8"), digest_size=4).digest(), "big")


def add_neighbor(a, item, plan, top, terrace):
    """Add one differentiated, non-collision facade to an eligible v9 shell.

    Returns ``None`` for footprints outside the two detail windows or those
    already assigned a landmark-specific facade. Eligible records include the
    exact locked footprint id, height evidence, processed edges and window
    count so the caller can append them to its Blender audit report.
    """
    if item.get("id") in _EXCLUDED_IDS or item.get("representedByParts"):
        return None
    if item.get("osmMatch", {}).get("tags", {}).get("building:part"):
        return None
    if plan.geom_type != "Polygon" or not plan.is_valid or plan.area < .20:
        return None
    centre = plan.representative_point()
    north = NORTH_WINDOW.covers(centre)
    river = RIVER_WINDOW.covers(centre)
    if not (north or river):
        return None
    if top < .42 or top > 5.8:
        return None
    tags = item.get("osmMatch", {}).get("tags", {})
    if tags.get("building") in ("steps", "roof", "bridge", "roof_part"):
        return None
    edges = _frontage_edges(plan)
    if not edges:
        return None
    seed = _seed_for(item["id"])
    if tags.get("building") in ("commercial", "retail", "shop"):
        style = "retail-base"
    elif tags.get("building:levels") and int(tags["building:levels"]) <= 5:
        style = _STYLES[seed % 4]
    else:
        style = _STYLES[seed % len(_STYLES)]
    old_group = a.model.group
    a.model.group = FACADE_GROUP
    passes = []
    if terrace is not None and getattr(terrace, "is_valid", False) and terrace.area > plan.area*.42:
        base_top = top*.25
        for edge in _frontage_edges(plan):
            result = _draw_edge(a, edge, .005, base_top, style, seed, a.u)
            if result["windows"]:
                passes.append((edge, result, "podium"))
        for upper in _polygon_parts(terrace):
            if upper.area < max(.04, plan.area*.035):
                continue
            for edge in _frontage_edges(upper):
                result = _draw_edge(a, edge, base_top, top, style, seed+17, a.u)
                if result["windows"]:
                    passes.append((edge, result, "upper-setback"))
    else:
        for edge in edges:
            result = _draw_edge(a, edge, .005, top, style, seed, a.u)
            if result["windows"]:
                passes.append((edge, result, "full-height"))
    a.model.group = old_group
    if not passes:
        return None
    record = {
        "id": item["id"],
        "style": style,
        "zone": "north" if north else "riverfront",
        "heightEvidence": item.get("height", {}).get("evidence", "estimated"),
        "heightMeasuredGroundTruth": item.get("height", {}).get("measuredGroundTruth", False),
        "renderHeightMetres": item.get("height", {}).get("renderHeightM"),
        "registeredFootprintAreaGameUnits2": round(plan.area, 4),
        "facades": [{"roadId": edge["roadId"], "roadName": edge["roadName"],
                     "edge": [list(edge["p"]), list(edge["q"])],
                     "roadCenterlineGapGameUnits": round(edge["gap"], 4),
                     "windows": result["windows"], "levels": result["floors"],
                     "pass": phase}
                    for edge, result, phase in passes],
        "collisionFootprintChanged": False,
        "estimateNote": "Facade rhythm and trim are visual estimates over registered v9 geometry.",
    }
    a.report.setdefault("r18NeighbourFacades", []).append(record)
    return record
