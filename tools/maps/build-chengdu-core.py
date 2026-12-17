"""Generate the review vectors and local overlays from manually traced references."""

import json
from html import escape
from math import ceil, cos, pi, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import get_parts
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import nearest_points, polygonize, unary_union


ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / "references" / "private"
DOCS = ROOT / "docs" / "maps"
PROCESSED = ROOT / "data" / "processed"
GAME_SCALE = 0.5
FONT = Path("C:/Windows/Fonts/msyh.ttc")
INK = {"arterial": "#485b72", "secondary": "#7d8fa4", "lane": "#a4b2c1"}


def load_private(name):
    return json.loads((PRIVATE / name).read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def simple_polygon(polygon, project):
    return [project(point) for point in polygon]


def unique_points(points):
    unique = []
    for point in points:
        if not unique or point != unique[-1]:
            unique.append(point)
    return unique


def road_junctions(road_lines, roads):
    candidates = {}
    for index, first in enumerate(road_lines):
        for other in range(index + 1, len(road_lines)):
            second = road_lines[other]
            for crossing in get_parts(first.intersection(second)):
                if crossing.geom_type != "Point":
                    continue
                position = [round(crossing.x, 2), round(crossing.y, 2)]
                linked = candidates.setdefault(tuple(position), set())
                linked.update((roads[index]["id"], roads[other]["id"]))
    return [
        {"point": list(position), "roadIds": sorted(road_ids), "kind": "planar-crossing"}
        for position, road_ids in sorted(candidates.items())
    ]


def road_blocks(road_lines, roads, rivers, excluded):
    surfaces = [
        line.buffer(road["width"] / 2 + road["sidewalk"] + 0.6)
        for line, road in zip(road_lines, roads)
    ]
    surfaces += [LineString(water["centerline"]).buffer(water["width"] / 2 + 1.2)
                 for water in rivers]
    reserved = unary_union(surfaces + excluded)
    network = unary_union(road_lines + [LineString(water["centerline"]) for water in rivers])
    blocks = []
    for face in sorted(polygonize(network), key=lambda face: (face.centroid.y, face.centroid.x)):
        for cell in get_parts(face.difference(reserved)):
            if cell.geom_type != "Polygon" or cell.area < 44:
                continue
            shape = cell.simplify(0.33, preserve_topology=True)
            boundaries = lambda ring: [[round(x, 2), round(z, 2)] for x, z in list(ring.coords)[:-1]]
            blocks.append({
                "id": f"block-{len(blocks) + 1:03}",
                "source": "street-enclosure",
                "outline": boundaries(shape.exterior),
                "holes": [boundaries(ring) for ring in shape.interiors],
            })
    return blocks


def bridge_candidates(road_lines, roads, rivers):
    roads_by_id = {road["id"]: line for road, line in zip(roads, road_lines)}
    water_by_id = {river["id"]: LineString(river["centerline"]) for river in rivers}
    bridges = []
    for id, name, road_id, river_id in [
        ("renmin-south-bridge", "人民南路跨南河", "renmin-south", "nan"),
        ("dongmen", "东门大桥", "dongdajie", "fu"),
        ("jiuyan", "九眼桥", "east-ring", "downstream"),
    ]:
        crossing = roads_by_id[road_id].intersection(water_by_id[river_id])
        status = "planar-crossing-candidate"
        if crossing.geom_type != "Point":
            crossing = nearest_points(roads_by_id[road_id], water_by_id[river_id])[1]
            status = "unresolved-crossing"
        bridges.append({
            "id": id, "name": name, "roadId": road_id, "riverId": river_id,
            "position": [round(crossing.x, 2), round(crossing.y, 2)],
            "status": status,
        })
    return bridges


def overview_to_view(points, view):
    scale = view["scale"]
    rotation = view["rotationComponent"]
    matrix = np.array([[scale, rotation], [-rotation, scale]])
    return np.array(points) @ matrix + view["offset"]


def view_to_overview(points, view):
    scale = view["scale"]
    rotation = view["rotationComponent"]
    matrix = np.array([[scale, rotation], [-rotation, scale]])
    return (np.array(points) - view["offset"]) @ np.linalg.inv(matrix)


def review_points(segment, registration):
    points = np.array(segment["points"])
    view = segment["view"]
    if view == "overview":
        return points
    if view == "plaza":
        controls = registration["calibration"]
        matrix = np.linalg.lstsq(
            [source + [1] for _, source, _ in controls],
            [satellite for _, _, satellite in controls], rcond=None,
        )[0]
        return (points - matrix[2]) @ np.linalg.inv(matrix[:2])
    return view_to_overview(points, registration["reviewViews"][view])


def compile_review(traces, registration):
    # The full map defines the coordinate system. Each close-up is registered
    # to that map before a trace can replace a feature.
    config, to_overview, to_satellite = compile_reference_base(traces, registration)
    origin = np.array(registration["origin"])

    def to_world(point):
        return np.round((point - origin) * GAME_SCALE, 2).tolist()

    def trace_line(segments):
        points = np.concatenate([review_points(segment, registration) for segment in segments])
        # Long joins require a separate, visibly traced connector in the input.
        for first, second in zip(segments, segments[1:]):
            gap = np.linalg.norm(review_points(first, registration)[-1] - review_points(second, registration)[0])
            if gap > 8:
                raise ValueError(f"Untraced gap between {first['view']} and {second['view']}: {gap:.1f}px")
        return unique_points([to_world(point) for point in points])

    for layer, key in [("roads", "reviewRoads"), ("rivers", "reviewRivers")]:
        overrides = registration[key]
        unknown = set(overrides) - {item["id"] for item in config[layer]}
        if unknown:
            raise ValueError(f"Review entries with no matching feature: {sorted(unknown)}")
        for item in config[layer]:
            if item["id"] in overrides:
                item["centerline"] = trace_line(overrides[item["id"]])
                item["source"] = "registered-reference-trace"
            else:
                item["source"] = "previous-reference-trace"
            item["widthBasis"] = "gameplay-estimate"

    for layer in ("districts", "openSpaces"):
        for feature in config[layer]:
            key = "renmin-park" if feature["id"] == "renmin-park-gardens" else feature["id"]
            override = registration["reviewOutlines"].get(key)
            if override:
                feature["outline"] = [to_world(point) for point in review_points(override, registration)]
    for landmark in config["landmarks"]:
        override = registration["reviewLandmarks"].get(landmark["id"])
        if override:
            landmark["position"] = to_world(review_points(override, registration)[0])
            landmark["status"] = "registered-reference-anchor"

    roads, rivers = config["roads"], config["rivers"]
    lines = [LineString(road["centerline"]) for road in roads]
    config["bridges"] = bridge_candidates(lines, roads, rivers)
    config["junctions"] = road_junctions(lines, roads)
    road_connections = {road["id"]: [] for road in roads}
    for index, junction in enumerate(config["junctions"], start=1):
        junction["id"] = f"junction-{index:03}"
        for road_id in junction["roadIds"]:
            road_connections[road_id].append(junction["id"])
    for road in roads:
        road["candidateJunctionIds"] = road_connections[road["id"]]
    join = next(river for river in rivers if river["id"] == "fu")["centerline"][-1]
    config["waterConnections"][0]["position"] = join
    bridge_anchors = {item["id"]: item["position"] for item in config["bridges"]}
    for item in config["landmarks"]:
        if item["id"] in bridge_anchors:
            item["position"] = bridge_anchors[item["id"]]
            item["status"] = "planar-crossing-candidate"
        elif item["id"] == "hejiang":
            item["position"] = join
            item["status"] = "registered-reference-anchor"
        elif item["id"] == "renmin-park":
            park = next(space for space in config["openSpaces"] if space["kind"] == "park")
            item["position"] = [round(value, 2) for value in Polygon(park["outline"]).representative_point().coords[0]]

    excluded = [Polygon(feature["outline"]).buffer(0)
                for feature in [*config["openSpaces"], *config["buildingFootprints"]]]
    config["blocks"] = road_blocks(lines, roads, rivers, excluded)
    config["version"] = 7
    config["status"] = "pending-osm-and-overlay-approval"
    bounds = config["bounds"]
    coordinates = [point for item in [*roads, *rivers] for point in item["centerline"]]
    for axis, index in (("X", 0), ("Z", 1)):
        values = [point[index] for point in coordinates]
        bounds["min" + axis] = min(bounds["min" + axis], int(min(values)) - 4)
        bounds["max" + axis] = max(bounds["max" + axis], ceil(max(values)) + 4)
    config["geometryBasis"].update(
        roadCenterlines="overview-with-registered-detail-retraces",
        riverCenterlines="overview-with-registered-west-detail-retrace",
        bridgeCrossings="planar-crossing-candidates",
    )
    config["meta"] = {
        **config["coordinates"],
        "originLandmarkId": "tianfu",
        "uniformScale": GAME_SCALE,
        "scaleBasis": "game-units-per-overview-pixel",
        "osmIntegrated": False,
    }
    config["parks"] = [item for item in config["openSpaces"] if item["kind"] == "park"]
    phase_one = {"tianfu", "science-museum", "sports-center", "chengdu-museum", "renmin-park",
                 "kuanzhai", "chunxi", "ifs", "taikoo"}
    phase_three = {"339"}
    config["nodes"] = [
        {"id": point["id"], "name": point["name"], "position": point["position"],
         "type": point["kind"], "layer": "landmarks", "status": point["status"],
         "stage": 1 if point["id"] in phase_one else 3 if point["id"] in phase_three else 2}
        for point in config["landmarks"]
    ]
    return config, to_overview, to_satellite


def compile_reference_base(traces, registration):
    origin = np.array(registration["origin"])
    anchors = registration["calibration"]
    anchor_input = np.array([source + [1] for _, source, _ in anchors])
    anchor_output = np.array([satellite for _, _, satellite in anchors])
    transform = np.linalg.lstsq(anchor_input, anchor_output, rcond=None)[0]
    inverse = np.vstack((transform.T, [0, 0, 1]))
    inverse = np.linalg.inv(inverse)

    def uncorrected_world(point):
        return np.round((np.array(point) - origin) * GAME_SCALE, 2).tolist()

    def satellite_to_world(point):
        return uncorrected_world((inverse @ [*point, 1])[:2])

    def world_to_map(point):
        return np.array(point) / GAME_SCALE + origin

    def world_to_satellite(point):
        return np.r_[world_to_map(point), 1] @ transform

    roads = []
    for road in traces["roads"]:
        kind = road["class"]
        roads.append({
            "id": road["id"], "name": road["name"], "class": kind,
            "width": road["width"], "sidewalk": 2 if kind == "arterial" else 1.35 if kind == "secondary" else 0.9,
            "centerline": unique_points([uncorrected_world(point) for point in road["sourcePoints"]]),
        })
    rivers = [
        {"id": river["id"], "name": river["name"], "width": river["width"],
         "centerline": unique_points([uncorrected_world(point) for point in river["sourcePoints"]])}
        for river in traces["rivers"]
    ]
    site_outlines = {
        "tianfu": simple_polygon(registration["plaza"], satellite_to_world),
        "science-forecourt": simple_polygon(registration["sciencePrecinct"], satellite_to_world),
        "renmin-park": simple_polygon(registration["park"], satellite_to_world),
    }
    districts = [
        {"id": entry["id"], "name": entry["name"],
         "outline": site_outlines.get(entry["id"]) or simple_polygon(entry["sourcePolygon"], uncorrected_world)}
        for entry in traces["districts"]
    ]
    open_spaces = [
        {"id": "tianfu-square", "name": "天府广场铺装边界", "kind": "plaza",
         "outline": site_outlines["tianfu"]},
        {"id": "science-forecourt", "name": "四川科技馆馆区", "kind": "landmark-precinct",
         "outline": site_outlines["science-forecourt"]},
        {"id": "renmin-park-gardens", "name": "人民公园园林", "kind": "park",
         "outline": site_outlines["renmin-park"]},
    ]
    buildings = [
        {"id": item["id"], "name": item["name"], "source": "satellite-outline",
         "outline": simple_polygon(item["sourcePolygon"], satellite_to_world)}
        for item in traces["buildings"] if item["id"] != "kuanzhai-courtyard"
    ]
    buildings.extend({
        "id": id, "name": name, "source": "satellite-roof-group",
        "outline": simple_polygon(points, satellite_to_world),
    } for id, name, points in registration["otherFootprints"])
    stadium = traces["stadium"]
    center = stadium["sourceCenter"]
    radius_x, radius_z = stadium["sourceRadii"]
    buildings.append({
        "id": stadium["id"], "name": stadium["name"], "source": "satellite-outline",
        "outline": [satellite_to_world([center[0] + radius_x * cos(i * pi / 24),
                                        center[1] + radius_z * sin(i * pi / 24)]) for i in range(48)],
    })
    landmarks = [
        {"id": id, "name": name, "position": uncorrected_world(position), "kind": kind,
         "status": "approximate" if id in {"ifs", "339", "jianshe", "wuhou", "jinli", "jiuyan"} else "candidate"}
        for id, name, position, kind in traces["landmarks"]
    ]
    fixed = {
        "science-museum": satellite_to_world([610, 436]),
        "sports-center": satellite_to_world(center),
        "chengdu-museum": satellite_to_world([551, 516]),
        "renmin-park": list(Polygon(site_outlines["renmin-park"]).representative_point().coords[0]),
    }
    for landmark in landmarks:
        if landmark["id"] in fixed:
            landmark["position"] = [round(value, 2) for value in fixed[landmark["id"]]]
            landmark["status"] = "satellite-precinct" if landmark["id"] == "renmin-park" else "satellite-outline"

    config = {
        "coordinates": {"origin": [0, 0, 0], "east": "+X", "up": "+Y", "north": "-Z", "unit": "game-unit"},
        "bounds": {"minX": -315, "minZ": -280, "maxX": 380, "maxZ": 211},
        "geometryBasis": {
            "buildingFootprints": "satellite-exteriors-and-roof-groups",
            "blockParcels": "road-network-enclosure",
            "roadWidths": "gameplay-estimates",
            "junctions": "planar-crossing-candidates",
        },
        "roads": roads,
        "rivers": rivers,
        "waterConnections": [{"id": "hejiang", "position": rivers[0]["centerline"][-1],
                              "inbound": ["fu", "nan"], "outbound": "downstream"}],
        "districts": districts,
        "openSpaces": open_spaces,
        "buildingFootprints": buildings,
        "landmarks": landmarks,
        "plazaFeatures": registration["plazaFeatures"],
    }
    return config, world_to_map, world_to_satellite


def validate_blueprint(config):
    roads = {road["id"]: LineString(road["centerline"]) for road in config["roads"]}
    rivers = {river["id"]: LineString(river["centerline"]) for river in config["rivers"]}
    for id, line in {**roads, **rivers}.items():
        if line.length == 0 or not line.is_simple:
            raise ValueError(f"Invalid centerline: {id}")
    confluence = config["waterConnections"][0]
    join = tuple(confluence["position"])
    if any(rivers[id].coords[-1] != join for id in confluence["inbound"]):
        raise ValueError("The Fu and Nan rivers must end at Hejiangting")
    if rivers[confluence["outbound"]].coords[0] != join:
        raise ValueError("The downstream river must start at Hejiangting")
    for index, first in enumerate(config["rivers"]):
        for second in config["rivers"][index + 1:]:
            crossing = rivers[first["id"]].intersection(rivers[second["id"]])
            if not crossing.equals(Point(join)):
                raise ValueError(f"Unexpected river crossing: {first['id']} / {second['id']}")
    for layer in ("districts", "openSpaces", "buildingFootprints", "blocks"):
        for feature in config[layer]:
            if not Polygon(feature["outline"], feature.get("holes", [])).is_valid:
                raise ValueError(f"Invalid polygon in {layer}: {feature['id']}")
    plaza = next(item for item in config["openSpaces"] if item["id"] == "tianfu-square")
    plaza_interior = Polygon(plaza["outline"]).buffer(-0.1)
    if not plaza_interior.contains(Point(0, 0)) or any(line.intersects(plaza_interior) for line in roads.values()):
        raise ValueError("Tianfu Square must contain the origin with no road through its interior")
    if any(line.intersects(plaza_interior) for line in rivers.values()):
        raise ValueError("The rivers must avoid Tianfu Square")


def svg_coordinates(points):
    return " ".join(f"{x:g},{z:g}" for x, z in points)


def svg_polygons(features, fill, stroke, width=0.65):
    return [
        f'<polygon points="{svg_coordinates(feature["outline"])}" fill="{fill}" '
        f'stroke="{stroke}" stroke-width="{width}"><title>{escape(feature.get("name", feature["id"]))}</title></polygon>'
        for feature in features
    ]


def write_svg(config):
    bounds = config["bounds"]
    width = bounds["maxX"] - bounds["minX"]
    height = bounds["maxZ"] - bounds["minZ"]
    view_box = f'{bounds["minX"]} {bounds["minZ"]} {width} {height}'
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view_box}" role="img" aria-labelledby="title">',
        '<title id="title">蓉城Online 成都核心区 2D 矢量校准图</title>',
        f'<rect x="{bounds["minX"]}" y="{bounds["minZ"]}" width="{width}" height="{height}" fill="#fcfdff"/>',
    ]

    def layer(name, markup):
        svg.append(f'<g id="{name}">')
        svg.extend(markup)
        svg.append("</g>")

    def closed_path(ring):
        return "M " + svg_coordinates(ring) + " Z"

    layer("blocks", [
        f'<path d="{" ".join(closed_path(ring) for ring in [item["outline"], *item["holes"]])}" '
        'fill="#ebeff1" fill-rule="evenodd" stroke="#99a8b4" stroke-width=".55"/>'
        for item in config["blocks"]
    ])
    layer("open-spaces", [
        *svg_polygons([x for x in config["openSpaces"] if x["kind"] == "park"], "#e3eadd", "#aebfa7"),
        *svg_polygons([x for x in config["openSpaces"] if x["kind"] == "plaza"], "#ebeff6", "#849bb5"),
        *svg_polygons([x for x in config["openSpaces"] if x["kind"] == "landmark-precinct"], "#edf3f8", "#a0b0c4"),
        *svg_polygons([x for x in config["openSpaces"] if x["kind"] == "water"], "#aed0e1", "#81b5cf"),
    ])
    layer("footprints", svg_polygons(config["buildingFootprints"], "#a8b5c6", "#6b8199", .65))
    layer("water", [
        f'<polyline points="{svg_coordinates(river["centerline"])}" fill="none" stroke="#83bde1" '
        f'stroke-width="{river["width"] * .62:g}" stroke-linecap="round" stroke-linejoin="round">'
        f'<title>{river["name"]}</title></polyline>' for river in config["rivers"]
    ])
    layer("roads", [
        f'<polyline class="{road["class"]}" points="{svg_coordinates(road["centerline"])}" fill="none" '
        f'stroke="{INK[road["class"]]}" stroke-width="{3.15 if road["class"] == "arterial" else 1.6 if road["class"] == "secondary" else 1.05}" '
        f'stroke-linecap="round" stroke-linejoin="round"><title>{escape(road["name"])}</title></polyline>'
        for road in sorted(config["roads"], key=lambda item: {"lane": 0, "secondary": 1, "arterial": 2}[item["class"]])
    ])
    layer("districts", [
        f'<polygon points="{svg_coordinates(dist["outline"])}" fill="none" stroke="#5972aa" '
        f'stroke-width=".9" stroke-dasharray="3 2"><title>{escape(dist["name"])}</title></polygon>'
        for dist in config["districts"]
    ])
    layer("plaza-features", [
        f'<ellipse cx="{item["center"][0]}" cy="{item["center"][1]}" rx="{item["radii"][0]}" ry="{item["radii"][1]}" '
        f'fill="#b2c5d3" fill-opacity=".7" stroke="#526d86" stroke-width=".7"><title>{item["name"]}</title></ellipse>'
        for item in config["plazaFeatures"]
    ])
    layer("junctions", [
        f'<circle cx="{junction["point"][0]}" cy="{junction["point"][1]}" r="1.05" fill="#253c59"/>'
        for junction in config["junctions"]
    ])
    layer("bridges", [
        f'<rect x="{item["position"][0] - 1.8:g}" y="{item["position"][1] - 1.8:g}" width="3.6" height="3.6" '
        f'rx=".55" fill="#fff" stroke="#2676a0" stroke-width="1"><title>{escape(item["name"])}</title></rect>'
        for item in config["bridges"]
    ])
    layer("landmarks", [
        f'<circle data-landmark="{item["id"]}" cx="{item["position"][0]}" cy="{item["position"][1]}" '
        f'r="{3.2 if item["id"] == "tianfu" else 2.0}" fill="{ "#bd3e3b" if item["id"] == "tianfu" else "#365d8e"}" '
        f'stroke="#fff" stroke-width=".65"><title>{escape(item["name"])}</title></circle>'
        for item in config["landmarks"]
    ])
    svg.append("</svg>")
    (DOCS / "chengdu-core-calibration.svg").write_text("\n".join(svg) + "\n", encoding="utf-8")


def measure_checks(before, after, project, entries):
    def shape(config, kind, feature_id):
        if kind == "point":
            item = next(item for item in config["landmarks"] if item["id"] == feature_id)
            return Point(project(item["position"]))
        if kind == "outline":
            items = [*config["openSpaces"], *config["buildingFootprints"], *config["districts"]]
            item = next(item for item in items if item["id"] == feature_id)
            return Polygon([project(point) for point in item["outline"]]).boundary
        item = next(item for item in [*config["roads"], *config["rivers"]] if item["id"] == feature_id)
        return LineString([project(point) for point in item["centerline"]])

    checks = []
    for key, name, kind, feature_id, reference in entries:
        target = Point(reference)
        pair = [nearest_points(shape(config, kind, feature_id), target)[0] for config in (before, after)]
        checks.append({
            "id": key, "name": name, "feature": feature_id, "reference": reference,
            "predictions": [[point.x, point.y] for point in pair],
            "beforePx": round(pair[0].distance(target), 1), "afterPx": round(pair[1].distance(target), 1),
        })
    return checks


def overlay_panel(config, base, crop, project, checks, revision, plaza):
    scale = base.width / (crop[2] - crop[0])
    aa = 2
    layer = Image.new("RGBA", (base.width * aa, base.height * aa))
    draw = ImageDraw.Draw(layer)

    def local(point, multiplier=1):
        return ((point[0] - crop[0]) * scale * multiplier, (point[1] - crop[1]) * scale * multiplier)

    def paint(points, fill, width, closed=False):
        projected = [local(project(point), aa) for point in points]
        if closed:
            projected.append(projected[0])
        draw.line(projected, fill=fill, width=max(1, round(width * aa)), joint="curve")

    def composite(image):
        return Image.alpha_composite(image, layer.resize(base.size, Image.Resampling.LANCZOS))

    width_scale = np.linalg.norm(np.array(project([1, 0])) - project([0, 0])) * scale
    for item in config["rivers"]:
        paint(item["centerline"], (27, 210, 145, 58), item["width"] * width_scale * .75)
    for item in config["roads"]:
        if item["class"] == "arterial":
            paint(item["centerline"], (223, 39, 64, 37), item["width"] * width_scale * .65)
    panel = composite(base.convert("RGBA"))
    layer.paste((0, 0, 0, 0), (0, 0, layer.width, layer.height))

    for item in config["blocks"]:
        for ring in [item["outline"], *item["holes"]]:
            paint(ring, (149, 95, 29, 133), .75, True)
    for key, color in [("districts", (184, 115, 20, 167)), ("openSpaces", (24, 214, 110, 203)),
                       ("buildingFootprints", (24, 219, 116, 225))]:
        for item in config[key]:
            paint(item["outline"], color, 1.3 if plaza else .85, True)
    for item in config["roads"]:
        main = item["class"] == "arterial"
        paint(item["centerline"], (221, 24, 55, 218 if main else 145), 1.5 if main else .8)
    for item in config["rivers"]:
        paint(item["centerline"], (0, 155, 92, 225), 1.8)
    if plaza:
        for item in config["plazaFeatures"]:
            x, z = item["center"]
            rx, rz = item["radii"]
            ring = [(x + rx * cos(i*pi/24), z + rz * sin(i*pi/24)) for i in range(48)]
            paint(ring, (253, 209, 62, 221), 1.2, True)
    x, y = local(project([0, 0]), aa)
    draw.ellipse((x-8, y-8, x+8, y+8), fill="#bf2436", outline="#fff", width=2)
    panel = composite(panel).convert("RGB")

    markers = ImageDraw.Draw(panel)
    font = ImageFont.truetype(str(FONT), 13)
    used = []
    for check in checks:
        target = local(check["reference"])
        tx, ty = target
        px, py = local(check["predictions"][revision])
        markers.line([target, (px, py)], fill="#831b55", width=2)
        markers.ellipse((px-4, py-4, px+4, py+4), outline="#952463", width=2)
        markers.ellipse((tx-2, ty-2, tx+2, ty+2), fill="#fff5d0", outline="#7e4b08")
        for dx, dy in [(10,-24), (10,10), (-42,-24), (-42,10), (14,-42), (-46,23), (35,10), (0,40)]:
            lx = min(max(tx + dx, 4), panel.width - 36)
            ly = min(max(ty + dy, 4), panel.height - 22)
            box = (lx, ly, lx + 30, ly + 18)
            if any(box[0] < prior[2]+3 and box[2]+3 > prior[0] and box[1] < prior[3]+3
                   and box[3]+3 > prior[1] for prior in used):
                continue
            used.append(box)
            markers.line([target, (lx+15, ly+9)], fill="#69535d")
            markers.rounded_rectangle(box, radius=4, fill="#fffdfa", outline="#917886")
            markers.text((lx+5, ly+1), check["id"], font=font, fill="#572544")
            break
    return panel


def write_comparison(path, title, source, crop, project, before, after, checks, plaza=False):
    width = 860
    height = round(width * (crop[3] - crop[1]) / (crop[2] - crop[0]))
    base = source.convert("RGB").crop(crop).resize((width, height), Image.Resampling.LANCZOS)
    margin, gap, header = 24, 18, 122
    footer = 54 + ceil(len(checks) / 2) * 25
    sheet = Image.new("RGB", (width * 2 + gap + margin * 2, header + height + footer), "#f7f8f6")
    title_font = ImageFont.truetype(str(FONT), 28)
    small_font = ImageFont.truetype(str(FONT), 17)
    draw = ImageDraw.Draw(sheet)
    draw.text((margin, 16), title, font=title_font, fill="#1e2b38")
    draw.text((margin, 62), "红线道路 · 绿色水系/轮廓 · 棕色街坊 · 紫线偏差 · 红点原点", font=small_font, fill="#495967")
    for index, config in enumerate((before, after)):
        left = margin + index * (width + gap)
        draw.text((left, 96), ("修正前 · v6", "修正后 · v7")[index], font=small_font, fill="#203c52")
        panel = overlay_panel(config, base, crop, project, checks, index, plaza)
        sheet.paste(panel, (left, header))
    draw.text((margin, header + height + 12), "样点偏差单位为对应参考图像素。图中保留偏差连线，便于逐点复核。", font=small_font, fill="#495967")
    for index, item in enumerate(checks):
        column, row = index % 2, index // 2
        x = margin + column * (width + gap)
        y = header + height + 38 + row * 25
        draw.text((x, y), f'{item["id"]} {item["name"]}  {item["beforePx"]:.1f} → {item["afterPx"]:.1f}px', font=small_font, fill="#314252")
    sheet.save(path, optimize=True)


def main():
    traces = load_private("chengdu-traces.private.json")
    registration = load_private("core-registration.private.json")
    before = load_private("core-v6-baseline.json")
    config, to_overview, to_satellite = compile_review(traces, registration)
    validate_blueprint(config)
    check_dir = ROOT / "docs" / "map-check"
    private_output = check_dir / "private"
    private_output.mkdir(exist_ok=True)
    offset = np.array(registration["referenceCropOffset"])
    views = [
        ("overview", "成都核心区 · 总览前后叠图", "core-road-reference.png", (255, 5, 1645, 977), to_overview, np.zeros(2), False),
        ("west", "人民公园与南河 · 西部特写前后叠图", "core-detail-west.png", (45, 130, 1685, 983), lambda point: overview_to_view(to_overview(point), registration["reviewViews"]["west"]), np.zeros(2), False),
        ("east", "春熙路与太古里 · 东部特写前后叠图", "core-detail-east.png", (250, 150, 1620, 925), lambda point: overview_to_view(to_overview(point), registration["reviewViews"]["east"]), np.zeros(2), False),
        ("plaza", "天府广场 · 科技馆与体育中心前后叠图", "chengdu-tiff-review.jpg", (950, 1060, 1555, 1504), to_satellite, offset, True),
    ]
    summary = {}
    for name, title, filename, crop, project, shift, plaza in views:
        entries = registration["reviewChecks"][name]
        checks = measure_checks(before, config, project, entries)
        summary[name] = [{key: item[key] for key in ("id", "name", "feature", "beforePx", "afterPx")} for item in checks]
        shifted = [{**item, "reference": (np.array(item["reference"]) + shift).tolist(), "predictions": [(np.array(p) + shift).tolist() for p in item["predictions"]]} for item in checks]
        with Image.open(PRIVATE / filename) as source:
            write_comparison(private_output / f"{name}-before-after.png", title, source, crop, lambda point: np.array(project(point)) + shift, before, config, shifted, plaza)
    write_json(check_dir / "deviations.json", {"unit": "pixels-in-each-source-view", "views": summary})
    PROCESSED.mkdir(parents=True, exist_ok=True)
    write_json(PROCESSED / "chengdu-core-calibration.json", config)
    write_svg(config)
    print(json.dumps({key: len(config[key]) for key in ("roads", "rivers", "blocks", "buildingFootprints", "junctions", "landmarks")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
