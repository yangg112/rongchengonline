"""Add non-collision street-front details to six registered riverfront buildings.

The v9 footprint and existing generic building body remain authoritative. This
module only contributes measured-in-game-unit surface pieces to one or two
road-facing edges per selected footprint. Height, floor rhythm, materials and
fit-out are visual estimates and are not survey claims.
"""
from __future__ import annotations

import json
from math import floor
from pathlib import Path

from shapely import orient_polygons
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import nearest_points

from chunxi_ifs import Wall, glyphs, sign

ROOT = Path(__file__).resolve().parents[2]
ROAD_DATA = ROOT / "data/processed/chengdu-core-v9/roads.json"
FACADE_LAYER = "04 | Riverfront r18 facade"

# Each id is an existing, locked v9 footprint adjacent to the Hejiang / Jiuyan
# playable corridor. Styles describe only facade rhythm, never new geometry.
RIVERFRONT_BUILDINGS = {
    "building-202753130-0-1240": "hotel-corner",
    "building-202753130-0-1241": "hotel-slim",
    "building-193810500-0-58": "mixed-use",
    "building-193810500-0-56": "apartment-slim",
    "building-193810500-0-61": "apartment-corner",
    "building-193810500-0-220": "apartment-slab",
    # Camera-facing riverfront neighbours visible on the downstream fixed view.
    "building-193810500-0-59": "apartment-slim",
    "building-193810500-0-215": "apartment-corner",
}

# Short fictional names fit the existing podium fascia and use the same
# prepared open-font glyph atlas as the Chunxi street modules.
_FICTIONAL_SIGNS = {
    "building-202753130-0-1240": "蜀光",
    "building-202753130-0-1241": "漫庭",
    "building-193810500-0-58": "蓉间",
    "building-193810500-0-56": "玉树",
    "building-193810500-0-61": "锦织",
    "building-193810500-0-220": "春熙",
    "building-193810500-0-59": "蓉间",
    "building-193810500-0-215": "锦织",
}

_STONE_LOBBY_ID = "building-193810500-0-61"

_ROAD_LINES: list[tuple[dict, LineString]] | None = None


def _road_lines() -> list[tuple[dict, LineString]]:
    """Load only nearby v9 centerlines for facade-edge classification."""
    global _ROAD_LINES
    if _ROAD_LINES is None:
        rows = json.loads(ROAD_DATA.read_text(encoding="utf-8"))
        corridor = box(162, 142, 232, 207)
        _ROAD_LINES = [(row, LineString(row["centerline"])) for row in rows
                       if row.get("centerline") and
                       row.get("class") in ("lane", "secondary", "arterial") and
                       LineString(row["centerline"]).intersects(corridor)]
    return _ROAD_LINES


def _frontage_edges(foot: Polygon) -> list[tuple[tuple[float, float], tuple[float, float], str, float]]:
    """Return up to two outward-facing footprint edges backed by a v9 road."""
    local_roads = _road_lines()
    candidates = []
    ring = list(orient_polygons(foot, exterior_cw=True).exterior.coords)
    for start, end in zip(ring, ring[1:]):
        edge = LineString([start, end])
        length = edge.length
        if length < 1.05:
            continue
        midpoint = edge.interpolate(.5, normalized=True)
        dx, dz = ((end[0] - start[0]) / length, (end[1] - start[1]) / length)
        # Wall's positive depth points inward, so the outward unit normal is
        # (-dz, dx). Reject centerlines that lie behind a party wall.
        outward = (-dz, dx)
        best = None
        for row, road in local_roads:
            distance = edge.distance(road)
            if distance > 3.25:
                continue
            on_edge, on_road = nearest_points(edge, road)
            vx, vz = on_road.x - on_edge.x, on_road.y - on_edge.y
            outward_distance = vx * outward[0] + vz * outward[1]
            if outward_distance < .04:
                continue
            item = (distance, -length, row.get("id", ""), row.get("name") or "unnamed lane")
            if best is None or item < best:
                best = item
        if best is not None:
            candidates.append((best[0], best[1], start, end, best[3]))
    candidates.sort(key=lambda row: (row[0], row[1]))
    if not candidates:
        return []
    # Prefer the clearest frontage. Add the second public side only when it is
    # independently near a mapped v9 road and at least 1.6 game units long.
    first = candidates[0]
    chosen = [first]
    for candidate in candidates[1:]:
        if candidate[0] <= first[0] + .7 and candidate[1] <= -1.6:
            chosen.append(candidate)
            break
    result = [(row[2], row[3], row[4], row[0]) for row in chosen]
    # The riverfront fixed views also see the short side walls of the mapped
    # footprints. Add the remaining registered outline edges as decorative
    # elevations so the visible shell does not remain a blank slab. Collision
    # and water boundaries are unchanged.
    selected = {(tuple(row[2]), tuple(row[3])) for row in chosen}
    for start, end in zip(ring, ring[1:]):
        key = (tuple(start), tuple(end))
        if key in selected or (tuple(end), tuple(start)) in selected:
            continue
        length = LineString([start, end]).length
        if length < 1.05:
            continue
        result.append((tuple(start), tuple(end), "registered side elevation", 0.0))
    return result


def _front_materials(style: str) -> tuple[str, str, str, str, str]:
    if style.startswith("hotel"):
        return "weathered", "ifs-deep", "ifs-pane", "steel", "ifs-warm"
    if style == "mixed-use":
        return "sill", "ifs-deep", "ifs-pane", "darkwood", "ifs-warm"
    if style == "apartment-corner":
        return "sill", "ifs-deep", "ifs-blue", "steel", "ifs-linen"
    if style == "apartment-slim":
        return "stone", "ifs-shadow", "ifs-pane", "steel", "ifs-linen"
    return "stone", "ifs-deep", "ifs-blue", "steel", "ifs-warm"


def _podium(wall: Wall, style: str, length: float, top: float, unit: float,
            base_key: str, frame_key: str, glass_key: str, trim_key: str,
            warm_key: str, label: str, marks, stone_lobby=False) -> dict:
    """Build a warm, transparent street lobby with sheltered display bays."""
    podium = min(3.05 * unit, max(.21 * unit, top * .19))
    wall.face(0, length, .025 * unit, podium, -.010 * unit, base_key)
    bays = max(1, round(length / (2.65 * unit)))
    pitch = length / bays
    entrance = min(bays - 1, bays // 2)
    display_bays = 0
    masonry_bays = 0
    for index in range(bays):
        left, right = index * pitch, (index + 1) * pitch
        inset = min(.11 * unit, pitch * .13)
        sill = .34 * unit
        head = podium - .30 * unit
        if stone_lobby:
            # The registered apartment block has an estimated solid podium.
            # Hold each pane between piers with a stone sill and deeper head.
            inset = min(.33 * unit, pitch * .19)
            sill = (.34 if index == entrance else .76) * unit
            pier = min(.24 * unit,pitch*.12)
            wall.slab(left+.015*unit,left+pier,.025*unit,podium,
                      -.173*unit,-.010*unit,"weathered","stone")
            wall.slab(right-pier,right-.015*unit,.025*unit,podium,
                      -.173*unit,-.010*unit,"weathered","stone")
            wall.slab(left+pier,right-pier,head,podium,
                      -.155*unit,-.010*unit,"weathered","stone")
            if index != entrance:
                wall.slab(left+pier,right-pier,.026*unit,sill,
                          -.150*unit,-.010*unit,"sill","stone")
                if bays >= 3 and index % 4 == 0:
                    wall.slab(left+pier,right-pier,sill,head,
                              -.144*unit,-.011*unit,"weathered","stone")
                    masonry_bays += 1
                    continue
        # Back wall and warm alcove sit just off the collision shell. The
        # translucent face is forward of them, so the product silhouettes read
        # through the glazing instead of becoming a black opaque rectangle.
        wall.face(left + inset, right - inset, sill, head, -.018 * unit, "ifs-shadow")
        wall.face(left + inset * 1.45, right - inset * 1.45,
                  sill + .11 * unit, head - .105 * unit, -.030 * unit, warm_key)
        wall.face(left + inset, right - inset, sill, head,
                  -.125 * unit, "chunxi-display" if not stone_lobby or index % 3 == 1 else glass_key)
        width = .045 * unit
        for u in (left + inset * .45, right - inset * .45 - width):
            wall.slab(u, u + width, .16 * unit, podium - .19 * unit,
                      -.190 * unit, -.126 * unit, frame_key)
        # Small horizontal transom and two sash divisions make each bay legible.
        wall.slab(left + inset * .45, right - inset * .45,
                  head - .055 * unit, head - .012 * unit,
                  -.190 * unit, -.122 * unit, trim_key)
        for fraction in (.35, .68):
            u = left + inset + (right - left - inset * 2) * fraction
            wall.slab(u - .012 * unit, u + .012 * unit, sill, head,
                      -.172 * unit, -.126 * unit, frame_key)

        # Shallow interior shelf, boxes and ceramic forms add a warm shop depth.
        shelf_y = sill + .085 * unit
        wall.slab(left + inset * 1.35, right - inset * 1.35,
                  shelf_y, shelf_y + .018 * unit, -.096 * unit, -.035 * unit,
                  "ifs-linen", "darkwood")
        item_width = (right - left - inset * 3.4) / 3
        for item_index in range(3):
            centre = left + inset * 1.7 + item_width * (item_index + .5)
            material_key = ("ifs-clay", "ifs-linen", "ifs-teal")[(index + item_index) % 3]
            if (index + item_index) % 2:
                bottom = shelf_y + .023 * unit
                height = (.10 + .025 * (item_index % 2)) * unit
                wall.slab(centre - .065 * unit, centre + .065 * unit,
                          bottom, bottom + height, -.091 * unit, -.044 * unit,
                          material_key, "bronze")
                wall.slab(centre - .044 * unit, centre + .044 * unit,
                          bottom + height - .026 * unit, bottom + height - .016 * unit,
                          -.099 * unit, -.091 * unit, "ifs-linen")
            else:
                bottom = shelf_y + .023 * unit
                wall.rod((centre, -.073 * unit, bottom),
                         (centre, -.073 * unit, bottom + .105 * unit),
                         .045 * unit, material_key, 8)
                wall.rod((centre, -.073 * unit, bottom + .105 * unit),
                         (centre, -.073 * unit, bottom + .155 * unit),
                         .030 * unit, material_key, 8)
        # Low integrated planter with a compact leaf cluster. It remains inside
        # the shopfront projection and never occupies the pedestrian route.
        if index % 3 == 1 or index == entrance:
            planter_l = left + inset * 1.35
            planter_r = right - inset * 1.35
            plant_y = sill + .02 * unit
            wall.slab(planter_l, planter_r, plant_y, plant_y + .038 * unit,
                      -.110 * unit, -.035 * unit, "stone", "ifs-linen")
            for leaf_index in range(4):
                stem_u = planter_l + (leaf_index + .5) * (planter_r - planter_l) / 4
                stem_h = (.19 + .025 * (leaf_index % 2)) * unit
                wall.rod((stem_u, -.078 * unit, plant_y + .03 * unit),
                         (stem_u, -.078 * unit, plant_y + stem_h),
                         .006 * unit, "jade", 5)
                for side in (-1, 1):
                    tip_u = stem_u + side * .085 * unit
                    wall.a.face("garden", [
                        wall.p(stem_u, -.077 * unit, plant_y + .075 * unit),
                        wall.p(tip_u, -.083 * unit, plant_y + .145 * unit),
                        wall.p(stem_u + side * .035 * unit, -.078 * unit,
                               plant_y + stem_h),
                    ])
            display_bays += 1
        if index == entrance:
            # A framed pair of glazed doors replaces the old blank dark slab.
            centre = (left + right) * .5
            door_half = min(.46 * unit, pitch * .25)
            door_bottom, door_top = .035 * unit, head - .06 * unit
            wall.face(centre - door_half, centre + door_half, door_bottom,
                      door_top, -.020 * unit, "ifs-shadow")
            for direction in (-1, 1):
                dl = centre + (0 if direction > 0 else -door_half)
                dr = centre + (door_half if direction > 0 else 0)
                wall.face(dl + .018 * unit, dr - .018 * unit,
                          door_bottom + .018 * unit, door_top - .018 * unit,
                          -.125 * unit, "chunxi-display")
                handle_u = centre + direction * .075 * unit
                wall.rod((handle_u, -.185 * unit, door_bottom + .10 * unit),
                         (handle_u, -.185 * unit, door_bottom + .37 * unit),
                         .006 * unit, "bronze", 6)
                for y in (door_bottom + .12 * unit, door_bottom + .34 * unit):
                    wall.rod((handle_u, -.18 * unit, y),
                             (handle_u, -.13 * unit, y), .004 * unit, "bronze", 6)
            wall.slab(centre - door_half - .045 * unit, centre + door_half + .045 * unit,
                      door_top - .010 * unit, door_top + .030 * unit,
                      -.18 * unit, -.018 * unit, trim_key)
            # Transom glow and warm lobby line remain visible behind the door.
            wall.face(centre - door_half * .72, centre + door_half * .72,
                      door_top - .055 * unit, door_top - .025 * unit,
                      -.035 * unit, "ifs-warm")

    # Door canopy remains well below the upper windows and outside collision.
    centre = (entrance + .5) * pitch
    hood_half = min(.96 * unit, pitch * .84)
    hood_z = podium - .11 * unit
    wall.slab(max(0, centre - hood_half), min(length, centre + hood_half),
              hood_z, hood_z + .052 * unit, -.68 * unit, -.020 * unit,
              trim_key, "steel")
    for u in (centre - hood_half * .82, centre + hood_half * .82):
        wall.rod((u, -.06 * unit, hood_z - .02 * unit),
                 (u, -.62 * unit, hood_z - .22 * unit),
                 .009 * unit, frame_key, 6)
    # Wood soffit and three recessed light strips are tucked beneath the hood.
    wall.a.face("darkwood", [wall.p(max(0, centre - hood_half), -.67 * unit, hood_z),
                              wall.p(min(length, centre + hood_half), -.67 * unit, hood_z),
                              wall.p(min(length, centre + hood_half), -.025 * unit, hood_z),
                              wall.p(max(0, centre - hood_half), -.025 * unit, hood_z)])
    for fraction in (.28, .50, .72):
        u = max(0, centre - hood_half) + (min(length, centre + hood_half) - max(0, centre - hood_half)) * fraction
        wall.a.face("ifs-light", [wall.p(u - .022 * unit, -.56 * unit, hood_z + .001 * unit),
                                   wall.p(u + .022 * unit, -.56 * unit, hood_z + .001 * unit),
                                   wall.p(u + .022 * unit, -.18 * unit, hood_z + .001 * unit),
                                   wall.p(u - .022 * unit, -.18 * unit, hood_z + .001 * unit)])
    wall.slab(0, length, podium + .025 * unit, podium + .055 * unit,
              -.046 * unit, -.010 * unit, trim_key)
    if label and marks:
        sign(wall, marks, label, centre, -.052 * unit,
             podium - .20 * unit, min(.027, pitch * .12), "ifs-light")
    return {"bays": bays, "entranceBay": entrance, "podiumTop": podium,
            "visibleDisplayBays": display_bays, "masonryBays": masonry_bays,
            "stoneLobby": stone_lobby, "fictionalSign": label if marks else None}


def _upper_floors(wall: Wall, style: str, length: float, base: float, top: float,
                  unit: float, base_key: str, glass_key: str,
                  trim_key: str, warm_key: str) -> dict:
    """Add proportioned floor reveals, window bays and restrained balcony rails."""
    floor_height = 3.05 * unit
    available = max(0, top - base - .11 * unit)
    levels = max(1, floor(available / floor_height))
    pitch_y = available / levels
    bays = max(2, round(length / (2.65 * unit)))
    pitch_x = length / bays
    balconies = 0
    for level in range(levels):
        floor_base = base + level * pitch_y
        sill = floor_base + .43 * unit
        head = min(top - .12 * unit, floor_base + pitch_y - .40 * unit)
        if head <= sill + .10 * unit:
            continue
        reveal = floor_base + .055 * unit
        wall.slab(0, length, reveal, reveal + .031 * unit,
                  -.040 * unit, -.010 * unit, trim_key)
        wall.face(0, length, sill, head, -.011 * unit,
                  "ifs-deep" if style == "hotel-corner" else base_key)
        for index in range(bays):
            left, right = index * pitch_x, (index + 1) * pitch_x
            if style == "hotel-corner":
                window_left, window_right = left + pitch_x * .10, right - pitch_x * .10
            elif style == "hotel-slim":
                centre = (left + right) * .5
                half = min(.56 * unit, pitch_x * .25)
                window_left, window_right = centre - half, centre + half
            elif style == "mixed-use":
                centre = (left + right) * .5
                half = min(.94 * unit, pitch_x * .34)
                window_left, window_right = centre - half, centre + half
            else:
                centre = (left + right) * .5
                half = min(.72 * unit, pitch_x * .29)
                window_left, window_right = centre - half, centre + half
            edge = min(.06 * unit, (window_right - window_left) * .10)
            pane_bottom = sill + .035 * unit
            pane_top = max(pane_bottom + .045 * unit, head - .075 * unit)
            pane_key = warm_key if (index + level) % 11 == 4 else glass_key
            wall.face(window_left + edge, window_right - edge, pane_bottom, pane_top,
                      -.022 * unit, pane_key)
            wall.face(window_left + edge, window_right - edge, pane_top, head - .025 * unit,
                      -.020 * unit, "ifs-pane" if style.startswith("hotel") else glass_key)
            mullion = .032 * unit
            frame_positions = ((window_left + edge * .45, (window_left + window_right - mullion) * .5,
                                window_right - edge * .45 - mullion)
                               if style in ("hotel-corner", "mixed-use") else
                               ((window_left + window_right - mullion) * .5,))
            for u in frame_positions:
                wall.slab(u, u + mullion, sill - .015 * unit, head + .012 * unit,
                          -.046 * unit, -.017 * unit, trim_key)
            wall.slab(window_left + edge * .45, window_right - edge * .45,
                      head - .039 * unit, head - .012 * unit,
                      -.049 * unit, -.017 * unit, trim_key)
            if style.startswith("apartment") and level % 2 == 0 and index % 3 == 1:
                # Light balcony slabs and open rails signal residential use.
                wall.slab(left + .14 * unit, right - .14 * unit,
                          sill - .105 * unit, sill - .045 * unit,
                          -.43 * unit, -.018 * unit, "stone")
                wall.slab(left + .14 * unit, right - .14 * unit,
                          sill + .89 * unit, sill + .92 * unit,
                          -.44 * unit, -.39 * unit, "steel")
                wall.slab(left + .14 * unit, left + .158 * unit,
                          sill - .045 * unit, sill + .92 * unit,
                          -.44 * unit, -.39 * unit, "steel")
                wall.slab(right - .158 * unit, right - .14 * unit,
                          sill - .045 * unit, sill + .92 * unit,
                          -.44 * unit, -.39 * unit, "steel")
                balconies += 1
            if style == "hotel-corner" and index % 4 == 0:
                wall.slab(left + .015 * unit, left + .075 * unit,
                          sill - .04 * unit, head + .04 * unit,
                          -.050 * unit, -.012 * unit, "steel")
        wall.slab(0, length, head + .025 * unit, head + .055 * unit,
                  -.045 * unit, -.010 * unit, trim_key)

    # A slightly heavier top band terminates each facade beneath the existing roof.
    wall.slab(0, length, top - .11 * unit, top - .055 * unit,
              -.048 * unit, -.010 * unit, trim_key)
    return {"upperFloors": levels, "upperBaysPerFloor": bays, "balconies": balconies}


def build_riverfront(a, key, foot, top, lookup):
    """Overlay facade detailing on a generic building shell, without changing it.

    Args match the v9 detail pass. Call after the generic building and before
    emit(). No body/collision mesh is created or modified here. Coordinates are
    v9 X/Z game coordinates and ``top`` is the existing render shell height.
    """
    style = RIVERFRONT_BUILDINGS.get(key)
    if style is None:
        return None
    if foot.geom_type != "Polygon" or not foot.is_valid or foot.area <= 0:
        raise ValueError(f"Invalid locked v9 riverfront footprint {key}")
    if key not in lookup:
        raise KeyError(f"Riverfront detail has no v9 height/source record {key}")
    source = lookup[key][0]
    frontages = _frontage_edges(foot)
    if not frontages:
        raise ValueError(f"No road-facing v9 edge found for riverfront detail {key}")

    old_group = a.model.group
    a.model.group = FACADE_LAYER
    frontage_rows = []
    surfaces = getattr(a, "files", None)
    marks_path = surfaces / "chunxi-marks.json" if surfaces else None
    marks = glyphs(a) if marks_path and marks_path.is_file() else {}
    label = _FICTIONAL_SIGNS[key]
    for start, end, road_name, road_distance in frontages:
        wall = Wall(a, start, end)
        length = wall.length
        base_key, frame_key, glass_key, trim_key, warm_key = _front_materials(style)
        podium = _podium(wall, style, length, top, a.u,
                         base_key, frame_key, glass_key, trim_key, warm_key,
                         label, marks, stone_lobby=key == _STONE_LOBBY_ID)
        upper = _upper_floors(wall, style, length, podium["podiumTop"], top,
                              a.u, base_key, glass_key, trim_key, warm_key)
        frontage_rows.append({
            "edge": [list(start), list(end)],
            "road": road_name,
            "v9RoadCenterlineDistance": round(road_distance, 4),
            "lengthGameUnits": round(length, 4),
            **podium,
            **upper,
        })
    a.model.group = old_group

    record = {
        "id": key,
        "style": style,
        "heightEvidence": source.get("height", {}).get("evidence", "unknown"),
        "renderHeightM": source.get("height", {}).get("renderHeightM"),
        "frontages": frontage_rows,
        "collisionShell": "unchanged existing generic v9 shell",
        "detailsEvidence": "Facade bay rhythm, materials and floor fit-out are estimates",
        "source": "locked v9 footprint and road centerlines; visual details are estimated",
    }
    a.report.setdefault("riverfrontR18", []).append(record)
    return record
