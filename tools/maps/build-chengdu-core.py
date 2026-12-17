"""Generate the review vectors and local overlays from manually traced references."""

import json
from html import escape
from math import ceil, cos, pi, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
from shapely import get_parts
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union


ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / "references" / "private"
DOCS = ROOT / "docs" / "maps"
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


def reviewed_bridges(road_lines, roads, rivers):
    roads_by_id = {road["id"]: line for road, line in zip(roads, road_lines)}
    water_by_id = {river["id"]: LineString(river["centerline"]) for river in rivers}
    bridges = []
    for id, name, road_id, river_id in [
        ("renmin-south-bridge", "人民南路跨南河", "renmin-south", "nan"),
        ("dongmen", "东门大桥", "dongdajie", "fu"),
        ("jiuyan", "九眼桥", "east-ring", "downstream"),
    ]:
        crossing = roads_by_id[road_id].intersection(water_by_id[river_id])
        if crossing.geom_type != "Point":
            raise ValueError(f"Expected one crossing for {id}")
        bridges.append({
            "id": id, "name": name, "roadId": road_id, "riverId": river_id,
            "position": [round(crossing.x, 2), round(crossing.y, 2)],
            "status": "road-and-satellite-review",
        })
    return bridges


def compile_blueprint(traces, registration, *, calibrate_east=True):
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

    controls = registration["eastControlPoints"] if calibrate_east else []
    control_sites = np.array([source for _, source, _, _ in controls]).reshape(-1, 2)
    control_radius = np.array([radius for _, _, _, radius in controls])
    shifts = np.array([(inverse @ [*satellite, 1])[:2] - source
                       for _, source, satellite, _ in controls]).reshape(-1, 2)

    def to_world(point):
        distances = np.linalg.norm(control_sites - point, axis=1)
        influence = distances < control_radius
        if not influence.any():
            return uncorrected_world(point)
        nearest = np.argmin(distances)
        if distances[nearest] < 1e-5:
            return uncorrected_world(np.array(point) + shifts[nearest])
        # Blend measured offsets only around corresponding bridge and river
        # features. The fixed satellite-to-game transform remains uniform.
        weights = (1 - distances[influence] / control_radius[influence]) ** 2 / distances[influence] ** 2
        correction = np.sum(weights[:, None] * shifts[influence], axis=0) / (weights.sum() + 1 / 58**2)
        return uncorrected_world(np.array(point) + correction)

    def project_line(points):
        if not controls:
            return unique_points([to_world(point) for point in points])
        vertices = []
        for start, end in zip(points, points[1:]):
            a, b = np.array(start), np.array(end)
            line = LineString([a, b])
            samples = max(1, ceil(line.length / 5)) if any(
                line.distance(Point(site)) < radius for site, radius in zip(control_sites, control_radius)
            ) else 1
            vertices.extend(to_world(a + (b - a) * (i / samples)) for i in range(samples))
        return unique_points([*vertices, to_world(points[-1])])

    def registered_centerline(feature):
        points = feature["sourcePoints"]
        trace = registration["satelliteCenterlines"].get(feature["id"]) if calibrate_east else None
        if trace is None:
            overrides = registration.get("roadVertexOverrides", {}).get(feature["id"], {}) if calibrate_east else {}
            if not overrides:
                return project_line(points)
            return unique_points([
                satellite_to_world(overrides[str(index)]) if str(index) in overrides else to_world(point)
                for index, point in enumerate(points)
            ])
        prefix = points[:trace.get("keepRoadReferenceVertices", 0)]
        return unique_points([*(project_line(prefix) if prefix else []),
                              *(satellite_to_world(point) for point in trace["points"])])

    roads = []
    for road in traces["roads"]:
        kind = road["class"]
        roads.append({
            "id": road["id"], "name": road["name"], "class": kind,
            "width": road["width"], "sidewalk": 2 if kind == "arterial" else 1.35 if kind == "secondary" else 0.9,
            "centerline": registered_centerline(road),
        })
    rivers = [
        {"id": river["id"], "name": river["name"], "width": river["width"],
         "centerline": registered_centerline(river)}
        for river in traces["rivers"]
    ]
    site_outlines = {
        "tianfu": simple_polygon(registration["plaza"], satellite_to_world),
        "science-forecourt": simple_polygon(registration["sciencePrecinct"], satellite_to_world),
        "renmin-park": simple_polygon(registration["park"], satellite_to_world),
    }
    districts = [
        {"id": entry["id"], "name": entry["name"],
         "outline": site_outlines.get(entry["id"]) or simple_polygon(entry["sourcePolygon"], to_world)}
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
        {"id": id, "name": name, "position": to_world(position), "kind": kind,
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

    # Split candidate street blocks against roads, water, and reserved public spaces.
    road_lines = [LineString(road["centerline"]) for road in roads]
    bridges = reviewed_bridges(road_lines, roads, rivers)
    bridge_positions = {bridge["id"]: bridge["position"] for bridge in bridges}
    for landmark in landmarks:
        if landmark["id"] == "hejiang":
            landmark["position"] = rivers[0]["centerline"][-1]
        elif landmark["id"] == "ifs":
            footprint = next(item["outline"] for item in buildings if item["id"] == "chunxi-ifs")
            landmark["position"] = [round(value, 2) for value in Polygon(footprint).centroid.coords[0]]
            landmark["status"] = "satellite-roof-group"
        elif landmark["id"] in bridge_positions:
            landmark["position"] = bridge_positions[landmark["id"]]
            landmark["status"] = "road-and-satellite-review" if calibrate_east else "road-reference"
    excluded = [Polygon(feature["outline"]).buffer(0)
                for feature in [*open_spaces, *buildings]]
    blocks = road_blocks(road_lines, roads, rivers, excluded)
    residuals = np.linalg.norm(anchor_input @ transform - anchor_output, axis=1)
    checkpoints = []
    for name, source, satellite in registration["checks"]:
        measured = np.linalg.norm(np.array(source + [1]) @ transform - satellite)
        checkpoints.append({"name": name, "offsetReviewPixels": round(float(measured), 1)})
    bridge_checks = []
    for bridge in bridges:
        satellite_point = registration["bridgeChecks"][bridge["id"]]
        delta = float(np.linalg.norm(world_to_satellite(bridge["position"]) - satellite_point))
        used_for_local_fit = bridge["id"] in {"dongmen", "jiuyan"} and calibrate_east
        checkpoints.append({"name": bridge["name"], "offsetReviewPixels": round(delta, 1),
                            "usedForLocalFit": used_for_local_fit})
        bridge_checks.append((bridge, satellite_point, delta))
    if calibrate_east:
        centerlines = {feature["id"]: feature["centerline"] for feature in [*roads, *rivers]}
        for name, feature_id, satellite_point in registration["eastIndependentChecks"]:
            satellite_centerline = LineString([world_to_satellite(point) for point in centerlines[feature_id]])
            delta = satellite_centerline.distance(Point(satellite_point))
            checkpoints.append({"name": name, "offsetReviewPixels": round(delta, 1)})
    readout = {
        "registrationControlPoints": len(anchors),
        "fitMeanReviewPixels": round(float(residuals.mean()), 1),
        "fitMaxReviewPixels": round(float(residuals.max()), 1),
        "checkpoints": checkpoints,
    }
    config = {
        "version": 6, "status": "pending-overlay-review",
        "coordinates": {"origin": [0, 0, 0], "east": "+X", "up": "+Y", "north": "-Z", "unit": "game-unit"},
        "bounds": {"minX": -315, "minZ": -280, "maxX": 380, "maxZ": 211},
        "geometryBasis": {
            "roadCenterlines": "road-reference-with-local-satellite-registration",
            "riverCenterlines": "road-reference-with-satellite-trace-in-east",
            "buildingFootprints": "satellite-exteriors-and-roof-groups",
            "blockParcels": "road-network-enclosure",
            "roadWidths": "gameplay-estimates",
            "junctions": "planar-crossing-candidates",
            "bridgeCrossings": "registered-centerline-crossings",
        },
        "roads": roads,
        "junctions": road_junctions(road_lines, roads),
        "rivers": rivers,
        "bridges": bridges,
        "waterConnections": [{"id": "hejiang", "position": rivers[0]["centerline"][-1],
                              "inbound": ["fu", "nan"], "outbound": "downstream"}],
        "districts": districts,
        "openSpaces": open_spaces,
        "blocks": blocks,
        "buildingFootprints": buildings,
        "landmarks": landmarks,
        "plazaFeatures": registration["plazaFeatures"],
    }
    return config, readout, world_to_map, world_to_satellite, bridge_checks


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
        'fill="#edf0f3" fill-rule="evenodd" stroke="#dbe2e9" stroke-width=".45"/>'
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


def overlay(config, source, crop, project, path, caption, satellite=False, checkpoints=(), offset=(0, 0),
            parcel_boundaries=False, review_lines=None, review_outlines=None, review_checks=None,
            review_transform=None, opacity=0.62, line_width=2):
    base = ImageOps.colorize(source.convert("L").crop(crop), "#253343", "#b0b8c2")
    base = base.resize((base.width * 2, base.height * 2), Image.Resampling.LANCZOS)
    sheet = Image.new("RGB", (base.width, base.height + 56), "#f3f5f9")
    sheet.paste(base, (0, 56))
    draw = ImageDraw.Draw(sheet)

    def source_pixel(point):
        x, y = point
        return ((x + offset[0] - crop[0]) * 2, (y + offset[1] - crop[1]) * 2 + 56)

    def pixel(point):
        return source_pixel(project(point))

    if parcel_boundaries:
        for feature in config["blocks"]:
            for ring in [feature["outline"], *feature["holes"]]:
                outline = [pixel(point) for point in ring]
                draw.line(outline + outline[:1], fill="#c9a6ef", width=2)
        for feature in config["districts"]:
            outline = [pixel(point) for point in feature["outline"]]
            draw.line(outline + outline[:1], fill="#f58ab9", width=2)
    if review_lines is None:
        for river in config["rivers"]:
            draw.line([pixel(point) for point in river["centerline"]], fill="#38d4ff", width=5, joint="curve")
        for road in sorted(config["roads"], key=lambda item: {"arterial": 2, "secondary": 1, "lane": 0}[item["class"]]):
            color = "#ffcb68" if road["class"] == "arterial" else "#fdf5e3" if road["class"] == "secondary" else "#96b2e3"
            draw.line([pixel(point) for point in road["centerline"]], fill=color, width=3 if road["class"] == "arterial" else 2)
    else:
        for view in review_lines.values():
            for feature in view:
                draw.line([project(point) for point in feature["points"]], fill=feature.get("color", "#e42e58"),
                          width=feature.get("width", line_width), joint="curve")
        if review_outlines:
            for feature in review_outlines.values():
                draw.line([project(point) for point in feature["points"] + [feature["points"][0]]],
                          fill=feature.get("color", "#28a86b"), width=feature.get("width", line_width), joint="curve")
        if review_checks:
            for check in review_checks:
                x, y = project(check["point"])
                rx, ry = project(check["reference"])
                draw.line([(x, y), (rx, ry)], fill="#e04775", width=2)
                draw.ellipse((x - 5, y - 5, x + 5, y + 5), outline="#e04775", width=2)
                draw.ellipse((rx - 4, ry - 4, rx + 4, ry + 4), fill="#29a56c", outline="#fff", width=1)
                draw.text((rx + 8, ry - 10), f'{check["id"]} {check["offset"]:.1f}px',
                          font=ImageFont.truetype(str(FONT), 17), fill="#7f193f", stroke_width=2, stroke_fill="#fff")
    if satellite:
        features = [*config["buildingFootprints"],
                    *config["openSpaces"]]
        for feature in features:
            outline = [pixel(point) for point in feature["outline"]]
            draw.line(outline + outline[:1], fill="#96f2b5", width=3, joint="curve")
        for feature in config["plazaFeatures"]:
            radii = feature["radii"]
            x, z = feature["center"]
            shape = [pixel([x + radii[0] * cos(i*pi/20), z + radii[1] * sin(i*pi/20)]) for i in range(41)]
            draw.line(shape, fill="#96f2b5", width=2)
    for landmark in config["landmarks"]:
        if landmark["id"] not in {"tianfu", "science-museum", "sports-center", "chengdu-museum",
                                  "renmin-park", "kuanzhai", "chunxi", "taikoo", "hejiang"}:
            continue
        x, y = pixel(landmark["position"])
        if 16 < x < sheet.width - 20 and 72 < y < sheet.height - 24:
            draw.ellipse((x - 3, y - 3, x + 3, y + 3), fill="#faffff")
            draw.text((x + 9, y - 11), landmark["name"], font=ImageFont.truetype(str(FONT), 17),
                      fill="#fff", stroke_width=2, stroke_fill="#24344b")
    for bridge, reference, offset_pixels in checkpoints:
        predicted = pixel(bridge["position"])
        x, y = source_pixel(reference)
        if not (16 < x < sheet.width - 20 and 72 < y < sheet.height - 24):
            continue
        draw.line([predicted, (x, y)], fill="#ff82b0", width=3)
        for (px, py), color in [(predicted, "#ffc668"), ((x, y), "#ff82b0")]:
            draw.ellipse((px - 5, py - 5, px + 5, py + 5), fill=color, outline="#263345", width=1)
        draw.text((x + 10, y + 8), f"{bridge['name']}  {offset_pixels:.1f} px",
                  font=ImageFont.truetype(str(FONT), 23), fill="#fff",
                  stroke_width=3, stroke_fill="#24344b")
    draw.rectangle((0, 0, sheet.width, 55), fill="#f3f5f9")
    draw.line([(0, 55), (sheet.width, 55)], fill="#7d91a7", width=2)
    draw.text((24, 12), caption, font=ImageFont.truetype(str(FONT), 25), fill="#182e48")
    sheet.save(path)


if __name__ == "__main__":
    traces = load_private("chengdu-traces.private.json")
    registration = load_private("core-registration.private.json")
    before, before_metrics, world_to_map, world_to_satellite, before_bridges = compile_blueprint(
        traces, registration, calibrate_east=False,
    )
    config, after_metrics, _, _, bridge_checks = compile_blueprint(traces, registration)
    validate_blueprint(config)
    metrics = {"beforeLocalRegistration": before_metrics, "afterLocalRegistration": after_metrics}
    write_json(DOCS / "chengdu-core-calibration.json", config)
    write_json(PRIVATE / "chengdu-core-overlay-metrics.json", metrics)
    write_svg(config)
    road_reference = Image.open(PRIVATE / "core-road-reference.png")
    satellite_reference = Image.open(PRIVATE / "chengdu-tiff-review.jpg")
    overlay(before, road_reference, (202, 0, 1610, 975), world_to_map,
            PRIVATE / "chengdu-core-road-overlay.png", "内部叠图 · 路网图描线 / 金色主干道 · 浅色街巷 · 蓝色水系")
    overlay(config, road_reference, (202, 0, 1610, 975), world_to_map,
            PRIVATE / "chengdu-core-road-after.png", "内部叠图 · 路网、街坊与片区 / 紫色街坊边界 · 粉色片区边界",
            parcel_boundaries=True)
    offset = registration["referenceCropOffset"]
    overlay(config, satellite_reference, (950, 1060, 1555, 1504), world_to_satellite,
            PRIVATE / "chengdu-tianfu-satellite-overlay.png", "内部叠图 · 天府广场 / 绿色为建筑与开放空间外轮廓",
            satellite=True, offset=offset)
    for name, drawing, checkpoints, caption in [
        ("chengdu-core-satellite-before", before, before_bridges,
         "内部叠图 · 局部配准前 / 黄点为路网图，粉点为 TIFF 读点"),
        ("chengdu-core-satellite-overlay", config, bridge_checks,
         "内部叠图 · 局部配准后 / 粉点为 TIFF 读点 · 东门大桥、九眼桥参与校正"),
    ]:
        overlay(drawing, satellite_reference, (920, 1000, 2060, 1930), world_to_satellite,
                PRIVATE / f"{name}.png", caption, satellite=True, checkpoints=checkpoints, offset=offset)
    print(json.dumps({
        "roads": len(config["roads"]), "junctions": len(config["junctions"]), "blocks": len(config["blocks"]),
        "footprints": len(config["buildingFootprints"]), "fit": metrics,
    }, ensure_ascii=True))
