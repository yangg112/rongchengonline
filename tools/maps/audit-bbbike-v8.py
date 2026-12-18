"""Audit local BBBike OSM geometry against the locked v8 game-coordinate layers.

The raw extract is never copied to the output. The report contains only game
coordinates, distance summaries, tags, and aggregate counts. It uses the
Tianfu Square feature tagged in the extract as the local origin and the same
uniform scale used by the v8 build. This is a source-matching diagnostic, not
an approval to replace v8 geometry.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pbf", type=Path, required=True)
    parser.add_argument("--v8", type=Path, default=Path("data/processed/chengdu-core-v8"))
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def polygon_centroid(points):
    if len(points) >= 4 and points[0] == points[-1]:
        area2 = cx = cy = 0.0
        for first, second in zip(points, points[1:]):
            cross = first[0] * second[1] - second[0] * first[1]
            area2 += cross
            cx += (first[0] + second[0]) * cross
            cy += (first[1] + second[1]) * cross
        if abs(area2) > 1e-12:
            return cx / (3 * area2), cy / (3 * area2)
    if not points:
        return None
    return (
        sum(point[0] for point in points) / len(points),
        sum(point[1] for point in points) / len(points),
    )


def line_centroid(points):
    if len(points) < 2:
        return points[0] if points else None
    total = sx = sy = 0.0
    for first, second in zip(points, points[1:]):
        length = math.hypot(second[0] - first[0], second[1] - first[1])
        total += length
        sx += (first[0] + second[0]) * 0.5 * length
        sy += (first[1] + second[1]) * 0.5 * length
    return (sx / total, sy / total) if total else points[0]


def line_length(points):
    return sum(
        math.hypot(second[0] - first[0], second[1] - first[1])
        for first, second in zip(points, points[1:])
    )


def load_v8(v8_dir: Path):
    roads = read_json(v8_dir / "roads.json")
    rivers = read_json(v8_dir / "rivers.json")
    buildings = []
    for filename in ("buildings-01.json", "buildings-02.json", "buildings-03.json"):
        buildings.extend(read_json(v8_dir / filename))
    landmarks = read_json(v8_dir / "landmarks.json")
    districts = read_json(v8_dir / "districts.json")
    return roads, rivers, buildings, landmarks, districts


def game_transform(origin_lon, origin_lat):
    earth_radius = 6378137.0
    grid_meters = 2 * math.pi * earth_radius / (2**14 * 4096)
    game_scale = 0.05 / grid_meters
    origin_y = math.log(math.tan(math.pi / 4 + math.radians(origin_lat) / 2))

    def project(lon, lat):
        mercator_x = earth_radius * math.radians(lon)
        mercator_y = earth_radius * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
        origin_x = earth_radius * math.radians(origin_lon)
        return ((mercator_x - origin_x) * game_scale, -(mercator_y - earth_radius * origin_y) * game_scale)

    return project, game_scale


def quantize(value):
    return round(value, 2)


def nearest_distance(point, candidates):
    if not candidates:
        return None
    return min(math.hypot(point[0] - other[0], point[1] - other[1]) for other in candidates)


def orientation_degrees(line):
    if len(line) < 2:
        return None
    angle = math.degrees(math.atan2(line[-1][1] - line[0][1], line[-1][0] - line[0][0]))
    return angle % 180.0


def undirected_angle_difference(first, second):
    if first is None or second is None:
        return None
    difference = abs(first - second) % 180.0
    return min(difference, 180.0 - difference)


def point_to_segment(point, first, second):
    dx = second[0] - first[0]
    dy = second[1] - first[1]
    if dx == 0 and dy == 0:
        return math.hypot(point[0] - first[0], point[1] - first[1])
    t = ((point[0] - first[0]) * dx + (point[1] - first[1]) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return math.hypot(point[0] - (first[0] + t * dx), point[1] - (first[1] + t * dy))


def line_to_line_distance(line, candidates):
    distances = []
    for point in line:
        best = None
        for candidate in candidates:
            for first, second in zip(candidate, candidate[1:]):
                distance = point_to_segment(point, first, second)
                if best is None or distance < best:
                    best = distance
        if best is not None:
            distances.append(best)
    return sum(distances) / len(distances) if distances else None


def point_to_polyline_distances(points, target):
    distances = []
    for point in points:
        best = None
        for first, second in zip(target, target[1:] + target[:1]):
            distance = point_to_segment(point, first, second)
            if best is None or distance < best:
                best = distance
        if best is not None:
            distances.append(best)
    return distances


def summarize(distances, thresholds=(2, 5, 10, 20)):
    values = sorted(value for value in distances if value is not None and math.isfinite(value))
    if not values:
        return {"samples": 0}
    percentile = lambda p: values[min(len(values) - 1, int(math.ceil(len(values) * p) - 1))]
    return {
        "samples": len(values),
        "meanGameUnits": quantize(sum(values) / len(values)),
        "medianGameUnits": quantize(percentile(0.5)),
        "p90GameUnits": quantize(percentile(0.9)),
        "p95GameUnits": quantize(percentile(0.95)),
        "withinPercent": {str(t): round(sum(value <= t for value in values) * 100 / len(values), 1) for t in thresholds},
    }


def geometry_metrics(points):
    if not points:
        return None
    closed = list(points)
    if closed[0] != closed[-1]:
        closed.append(closed[0])
    area2 = cx = cy = 0.0
    for first, second in zip(closed, closed[1:]):
        cross = first[0] * second[1] - second[0] * first[1]
        area2 += cross
        cx += (first[0] + second[0]) * cross
        cy += (first[1] + second[1]) * cross
    if abs(area2) > 1e-12:
        centroid = (cx / (3 * area2), cy / (3 * area2))
    else:
        centroid = polygon_centroid(points)
    xs = [point[0] for point in points]
    zs = [point[1] for point in points]
    return {
        "pointCount": len(points),
        "centroid": [quantize(centroid[0]), quantize(centroid[1])],
        "bbox": {"minX": quantize(min(xs)), "minZ": quantize(min(zs)), "maxX": quantize(max(xs)), "maxZ": quantize(max(zs))},
        "width": quantize(max(xs) - min(xs)),
        "depth": quantize(max(zs) - min(zs)),
        "area": quantize(abs(area2) / 2),
    }


def main() -> None:
    args = parse_args()
    sys.path.insert(0, str(Path("work/pyosmium").resolve()))
    import osmium

    class Handler(osmium.SimpleHandler):
        def __init__(self):
            super().__init__()
            self.ways = {}
            self.buildings = []
            self.highways = []
            self.highway_points = []
            self.waterways = []
            self.named_ways = []
            self.relations = []

        def way(self, obj):
            points = []
            for node in obj.nodes:
                if node.location.valid():
                    points.append((node.location.lon, node.location.lat))
            if len(points) < 2:
                return
            tags = dict(obj.tags)
            self.ways[int(obj.id)] = points
            if "building" in tags or "building:part" in tags:
                self.buildings.append((int(obj.id), tags, points))
            if "highway" in tags:
                self.highways.append((int(obj.id), tags, points))
                self.highway_points.extend(points)
            if "waterway" in tags:
                self.waterways.append((int(obj.id), tags, points))
            if tags.get("name:zh") or tags.get("name"):
                self.named_ways.append((int(obj.id), tags, points))

        def relation(self, obj):
            tags = dict(obj.tags)
            if "building" not in tags and "building:part" not in tags and "name:zh" not in tags and "name" not in tags:
                return
            members = [int(member.ref) for member in obj.members if member.type == "w" and member.ref in self.ways]
            self.relations.append((int(obj.id), tags, members))

    handler = Handler()
    handler.apply_file(str(args.pbf), locations=True)
    tianfu_candidates = [
        points for _id, tags, points in handler.named_ways
        if (tags.get("name:zh") or tags.get("name")) == "天府广场"
    ]
    if not tianfu_candidates:
        raise RuntimeError("The BBBike extract has no named Tianfu Square way")
    origin = polygon_centroid(tianfu_candidates[0])
    project, game_scale = game_transform(origin[0], origin[1])

    pbf_building_centroids = [project(*polygon_centroid(points)) for _id, _tags, points in handler.buildings]
    pbf_highway_points = [project(*point) for point in handler.highway_points]
    pbf_highway_centroids = []
    pbf_highway_names = defaultdict(list)
    pbf_named_highways = []
    for _id, tags, points in handler.highways:
        name = tags.get("name:zh") or tags.get("name")
        if not name:
            continue
        projected_line = [project(*point) for point in points]
        centroid = line_centroid(projected_line)
        pbf_highway_centroids.append(centroid)
        pbf_highway_names[name].append((centroid, projected_line))
        pbf_named_highways.append((int(_id), name, projected_line, tags))
    pbf_waterway_lines = []
    for _id, tags, points in handler.waterways:
        kind = tags.get("waterway")
        if kind:
            pbf_waterway_lines.append((kind, [project(*point) for point in points]))

    pbf_named_features = defaultdict(list)
    for _id, tags, points in handler.named_ways:
        name = tags.get("name:zh") or tags.get("name")
        if name:
            pbf_named_features[name].append(project(*polygon_centroid(points)))
    for _id, tags, members in handler.relations:
        name = tags.get("name:zh") or tags.get("name")
        if not name:
            continue
        member_points = [point for member in members for point in handler.ways.get(member, [])]
        centroid = polygon_centroid(member_points)
        if centroid:
            pbf_named_features[name].append(project(*centroid))

    roads, rivers, buildings, landmarks, districts = load_v8(args.v8)
    v8_building_centroids = [polygon_centroid(item["outline"]) for item in buildings if item.get("outline")]
    v8_building_centroids = [point for point in v8_building_centroids if point]
    v8_road_centroids = [line_centroid(item["centerline"]) for item in roads if item.get("centerline")]
    core_box = (-190, -210, 245, 245)
    in_box = lambda point: core_box[0] <= point[0] <= core_box[2] and core_box[1] <= point[1] <= core_box[3]

    highway_grid = defaultdict(list)
    highway_cell_size = 5.0
    for point in pbf_highway_points:
        highway_grid[(math.floor(point[0] / highway_cell_size), math.floor(point[1] / highway_cell_size))].append(point)

    def nearest_highway_point(point):
        cx, cy = math.floor(point[0] / highway_cell_size), math.floor(point[1] / highway_cell_size)
        best = None
        for radius in range(0, 20):
            for gx in range(cx - radius, cx + radius + 1):
                for gy in range(cy - radius, cy + radius + 1):
                    for candidate in highway_grid.get((gx, gy), []):
                        distance = math.hypot(point[0] - candidate[0], point[1] - candidate[1])
                        if best is None or distance < best:
                            best = distance
            if best is not None and best <= radius * highway_cell_size:
                return best
        return best

    named_road_distances = []
    named_road_orientation_differences = []
    named_road_core_distances = []
    named_road_core_orientation_differences = []
    named_road_rows = []
    core_road_endpoint_distances = []
    for road in roads:
        name = road.get("name")
        if not name or name not in pbf_highway_names:
            continue
        v8_centroid = line_centroid(road["centerline"])
        if in_box(v8_centroid) and len(road["centerline"]) >= 2:
            for endpoint in (road["centerline"][0], road["centerline"][-1]):
                distance = nearest_highway_point(endpoint)
                if distance is not None:
                    core_road_endpoint_distances.append(distance)
        candidate = min(pbf_highway_names[name], key=lambda item: math.hypot(v8_centroid[0] - item[0][0], v8_centroid[1] - item[0][1]))
        distance = math.hypot(v8_centroid[0] - candidate[0][0], v8_centroid[1] - candidate[0][1])
        named_road_distances.append(distance)
        angle_difference = undirected_angle_difference(orientation_degrees(road["centerline"]), orientation_degrees(candidate[1]))
        if angle_difference is not None:
            named_road_orientation_differences.append(angle_difference)
        if in_box(v8_centroid):
            named_road_core_distances.append(distance)
            if angle_difference is not None:
                named_road_core_orientation_differences.append(angle_difference)
        if len(named_road_rows) < 80:
            named_road_rows.append({"name": name, "distanceGameUnits": quantize(distance), "orientationDifferenceDegrees": quantize(angle_difference) if angle_difference is not None else None})

    route_keywords = ("蜀都", "人民", "东大街", "红星", "大慈", "总府", "顺城", "春熙", "东门")
    route_rows = []
    route_line_distances = []
    route_orientation_differences = []
    for road in roads:
        name = road.get("name") or ""
        center = line_centroid(road.get("centerline", []))
        if not in_box(center) or not any(keyword in name for keyword in route_keywords):
            continue
        v8_centroid = center
        exact_candidates = [(candidate_id, pbf_name, line, tags) for candidate_id, pbf_name, line, tags in pbf_named_highways if pbf_name == name]
        contains_candidates = [(candidate_id, pbf_name, line, tags) for candidate_id, pbf_name, line, tags in pbf_named_highways if pbf_name in name or name in pbf_name]
        keyword_candidates = [(candidate_id, pbf_name, line, tags) for candidate_id, pbf_name, line, tags in pbf_named_highways if any(keyword in pbf_name and keyword in name for keyword in route_keywords)]
        if exact_candidates:
            candidates = exact_candidates
            match_mode = "exact"
        elif contains_candidates:
            candidates = contains_candidates
            match_mode = "contains"
        else:
            candidates = keyword_candidates
            match_mode = "keyword-overlap"
        if not candidates:
            continue
        scored = []
        for candidate_id, candidate_name, candidate, candidate_tags in candidates:
            forward = line_to_line_distance(road["centerline"], [candidate])
            reverse = line_to_line_distance(candidate, [road["centerline"]])
            if forward is not None and reverse is not None:
                angle_difference = undirected_angle_difference(orientation_degrees(road["centerline"]), orientation_degrees(candidate))
                scored.append((0.5 * (forward + reverse), candidate_id, candidate_name, candidate, candidate_tags, angle_difference))
        if not scored:
            continue
        scored.sort(key=lambda item: item[0])
        distance, candidate_id, candidate_name, candidate, candidate_tags, angle_difference = scored[0]
        route_line_distances.append(distance)
        if angle_difference is not None:
            route_orientation_differences.append(angle_difference)
        all_highway_point_distances = [nearest_highway_point(point) for point in road["centerline"]]
        route_rows.append({
            "id": road.get("id"),
            "name": name,
            "candidateCount": len(candidates),
            "matchMode": match_mode,
            "candidateNames": sorted({candidate_name for _candidate_id, candidate_name, _candidate, _candidate_tags in candidates})[:8],
            "v8Centroid": [quantize(value) for value in v8_centroid],
            "v8LengthGameUnits": quantize(line_length(road["centerline"])),
            "v8OrientationDegrees": quantize(orientation_degrees(road["centerline"])) if orientation_degrees(road["centerline"]) is not None else None,
            "allHighwayPointMatch": summarize(all_highway_point_distances, thresholds=(1, 2, 5, 10)),
            "symmetricLineDistanceGameUnits": quantize(distance),
            "orientationDifferenceDegrees": quantize(angle_difference) if angle_difference is not None else None,
            "candidateDiagnostics": [
                {
                    "candidateId": item[1],
                    "candidateName": item[2],
                    "candidateCentroid": [quantize(value) for value in line_centroid(item[3])],
                    "candidateLengthGameUnits": quantize(line_length(item[3])),
                    "candidateOrientationDegrees": quantize(orientation_degrees(item[3])) if orientation_degrees(item[3]) is not None else None,
                    "tags": {key: item[4].get(key) for key in ("highway", "oneway", "lanes", "layer", "bridge", "junction", "ref") if item[4].get(key) is not None},
                    "symmetricLineDistanceGameUnits": quantize(item[0]),
                    "orientationDifferenceDegrees": quantize(item[5]) if item[5] is not None else None,
                }
                for item in scored[:5]
            ],
        })
    route_rows.sort(key=lambda row: row["symmetricLineDistanceGameUnits"], reverse=True)

    water_distances = []
    for river in rivers:
        candidates = [line for _kind, line in pbf_waterway_lines]
        if candidates:
            water_distances.append(line_to_line_distance(river["centerline"], candidates))

    landmark_rows = []
    landmark_distances = []
    for landmark in landmarks:
        name = landmark.get("name")
        candidates = pbf_named_features.get(name, [])
        if not name or not candidates:
            continue
        distance = nearest_distance(landmark["position"], candidates)
        landmark_distances.append(distance)
        landmark_rows.append({
            "id": landmark.get("id"),
            "name": name,
            "candidateCount": len(candidates),
            "distanceGameUnits": quantize(distance),
        })

    def transformed_polygon(points):
        return [project(*point) for point in points]

    sports_outer = None
    for _id, tags, members in handler.relations:
        name = tags.get("name:zh") or tags.get("name") or ""
        if "体育中心" in name:
            outer_ids = [member for member in members if member in handler.ways]
            if outer_ids:
                sports_outer = handler.ways[outer_ids[0]]
                break
    taikoo_candidates = [points for _id, tags, points in handler.named_ways if (tags.get("name:zh") or tags.get("name")) == "成都太古里"]
    v8_sports = next((item["outline"] for item in buildings if item.get("id") == "sports-center"), None)
    v8_taikoo = next((item["outline"] for item in districts if item.get("id") == "taikoo"), None)
    landmark_geometry = {}
    if sports_outer and v8_sports:
        source = geometry_metrics(transformed_polygon(sports_outer))
        baseline = geometry_metrics(v8_sports)
        landmark_geometry["sportsCenter"] = {
            "source": source,
            "v8": baseline,
            "centroidDistanceGameUnits": quantize(math.hypot(source["centroid"][0] - baseline["centroid"][0], source["centroid"][1] - baseline["centroid"][1])),
            "areaRatioSourceToV8": quantize(source["area"] / baseline["area"]) if baseline["area"] else None,
        }
    if taikoo_candidates and v8_taikoo:
        source = geometry_metrics(transformed_polygon(taikoo_candidates[0]))
        baseline = geometry_metrics(v8_taikoo)
        landmark_geometry["taikooCommercialArea"] = {
            "source": source,
            "v8": baseline,
            "centroidDistanceGameUnits": quantize(math.hypot(source["centroid"][0] - baseline["centroid"][0], source["centroid"][1] - baseline["centroid"][1])),
            "areaRatioSourceToV8": quantize(source["area"] / baseline["area"]) if baseline["area"] else None,
        }

    def symmetric_boundary_match(source_points, baseline_points):
        forward = point_to_polyline_distances(source_points, baseline_points)
        reverse = point_to_polyline_distances(baseline_points, source_points)
        return {"sourceToV8": summarize(forward, thresholds=(1, 2, 5, 10)), "v8ToSource": summarize(reverse, thresholds=(1, 2, 5, 10))}

    if sports_outer and v8_sports:
        landmark_geometry["sportsCenter"]["boundaryMatch"] = symmetric_boundary_match(
            transformed_polygon(sports_outer), v8_sports
        )
    if taikoo_candidates and v8_taikoo:
        landmark_geometry["taikooCommercialArea"]["boundaryMatch"] = symmetric_boundary_match(
            transformed_polygon(taikoo_candidates[0]), v8_taikoo
        )

    v8_building_core = [point for point in v8_building_centroids if in_box(point)]
    v8_building_full = v8_building_centroids
    # A uniform grid keeps the nearest-centroid audit bounded without retaining raw coordinates.
    grid = defaultdict(list)
    cell_size = 10.0
    for point in pbf_building_centroids:
        grid[(math.floor(point[0] / cell_size), math.floor(point[1] / cell_size))].append(point)

    def nearest_grid(point):
        cx, cy = math.floor(point[0] / cell_size), math.floor(point[1] / cell_size)
        best = None
        for radius in range(0, 16):
            for gx in range(cx - radius, cx + radius + 1):
                for gy in range(cy - radius, cy + radius + 1):
                    for candidate in grid.get((gx, gy), []):
                        distance = math.hypot(point[0] - candidate[0], point[1] - candidate[1])
                        if best is None or distance < best:
                            best = distance
            if best is not None and best <= radius * cell_size:
                return best
        return best

    building_core_distances = [nearest_grid(point) for point in v8_building_core]
    building_full_distances = [nearest_grid(point) for point in v8_building_full]
    report = {
        "method": {
            "source": "local BBBike OSM PBF",
            "baseline": "locked data/processed/chengdu-core-v8",
            "registration": "named Tianfu Square centroid as local origin, Web Mercator east/north projection, v8 uniform game scale",
            "distanceUnit": "game units",
            "buildingMatch": "nearest building centroid, not polygon overlap or physical-building identity",
            "rawCoordinatesIncluded": False,
        },
        "sourceAudit": {
            "pbfBytes": args.pbf.stat().st_size,
            "tianfuNamedWayCandidates": len(tianfu_candidates),
            "rawBuildingWays": len(handler.buildings),
            "rawHighwayWays": len(handler.highways),
            "rawWaterwayWays": len(handler.waterways),
            "v8BuildingFeatures": len(buildings),
            "v8RoadFeatures": len(roads),
        },
        "registration": {"gameUnitsPerMercatorMetre": game_scale},
        "namedRoadCenterlineMatch": {
            "summary": summarize(named_road_distances),
            "orientationDifferenceDegrees": summarize(named_road_orientation_differences, thresholds=(5, 15, 30, 45)),
            "coreSummary": summarize(named_road_core_distances),
            "coreOrientationDifferenceDegrees": summarize(named_road_core_orientation_differences, thresholds=(5, 15, 30, 45)),
            "rows": named_road_rows,
        },
        "coreRoadEndpointMatch": summarize(core_road_endpoint_distances, thresholds=(1, 2, 5, 10)),
        "coreRouteSemanticMatch": {
            "keywords": list(route_keywords),
            "summary": summarize(route_line_distances, thresholds=(1, 2, 5, 10)),
            "orientationDifferenceDegrees": summarize(route_orientation_differences, thresholds=(5, 15, 30, 45)),
            "outliers": route_rows[:40],
        },
        "riverCenterlineMatch": summarize(water_distances),
        "landmarkAnchorMatch": {"summary": summarize(landmark_distances), "rows": landmark_rows},
        "landmarkGeometryMatch": landmark_geometry,
        "buildingCentroidMatch": {
            "coreBox": {"minX": core_box[0], "minZ": core_box[1], "maxX": core_box[2], "maxZ": core_box[3]},
            "core": summarize(building_core_distances, thresholds=(1, 2, 5, 10)),
            "full": summarize(building_full_distances, thresholds=(1, 2, 5, 10)),
            "pbfCandidateCentroids": len(pbf_building_centroids),
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
