"""Compare one approved v8 footprint with raw BBBike OSM building ways/relations.

This is a local data-quality audit. The report deliberately excludes geographic
coordinates and does not modify the locked processed geometry.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pbf", type=Path, required=True)
    parser.add_argument("--v8", type=Path, default=Path("data/processed/chengdu-core-v8"))
    parser.add_argument("--feature-id", required=True)
    parser.add_argument("--radius", type=float, default=20.0, help="candidate search radius in game units")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--osmium-python", type=Path, default=Path("work/pyosmium"))
    parser.add_argument("--geometry-python", type=Path, default=Path("work/map-geometry"))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else None)
    args.pbf = (ROOT / args.pbf).resolve()
    args.v8 = (ROOT / args.v8).resolve()
    args.output = (ROOT / args.output).resolve()
    args.osmium_python = (ROOT / args.osmium_python).resolve()
    args.geometry_python = (ROOT / args.geometry_python).resolve()
    return args


def read_v8_buildings(directory: Path) -> list[dict]:
    buildings = []
    for filename in ("buildings-01.json", "buildings-02.json", "buildings-03.json"):
        buildings.extend(json.loads((directory / filename).read_text(encoding="utf-8")))
    return buildings


def polygon_centroid(points: list[tuple[float, float]]) -> tuple[float, float]:
    if len(points) >= 4 and points[0] == points[-1]:
        area2 = cx = cy = 0.0
        for first, second in zip(points, points[1:]):
            cross = first[0] * second[1] - second[0] * first[1]
            area2 += cross
            cx += (first[0] + second[0]) * cross
            cy += (first[1] + second[1]) * cross
        if abs(area2) > 1e-12:
            return cx / (3 * area2), cy / (3 * area2)
    return sum(x for x, _ in points) / len(points), sum(y for _, y in points) / len(points)


def game_transform(origin_lon: float, origin_lat: float):
    earth_radius = 6378137.0
    grid_meters = 2 * math.pi * earth_radius / (2**14 * 4096)
    game_scale = 0.05 / grid_meters
    origin_x = earth_radius * math.radians(origin_lon)
    origin_y = earth_radius * math.log(math.tan(math.pi / 4 + math.radians(origin_lat) / 2))

    def project(lon_lat: tuple[float, float]) -> tuple[float, float]:
        lon, lat = lon_lat
        mercator_x = earth_radius * math.radians(lon)
        mercator_y = earth_radius * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
        return ((mercator_x - origin_x) * game_scale, -(mercator_y - origin_y) * game_scale)

    return project


def main() -> None:
    args = parse_args()
    sys.path[:0] = [str(args.osmium_python), str(args.geometry_python)]
    import osmium
    from shapely.geometry import LineString, Polygon
    from shapely.ops import polygonize, unary_union

    buildings = read_v8_buildings(args.v8)
    target = next((item for item in buildings if item.get("id") == args.feature_id), None)
    if target is None:
        raise ValueError(f"v8 building not found: {args.feature_id}")
    v8_polygon = Polygon(target["outline"], target.get("holes", []))

    class Handler(osmium.SimpleHandler):
        def __init__(self) -> None:
            super().__init__()
            self.named_origin_ways: list[list[tuple[float, float]]] = []
            self.building_ways: list[tuple[int, dict[str, str], list[tuple[float, float]]]] = []
            self.way_geometry: dict[int, list[tuple[float, float]]] = {}
            self.building_relations: list[tuple[int, dict[str, str], list[list[tuple[float, float]]]]] = []

        def way(self, obj) -> None:
            tags = dict(obj.tags)
            points = [(node.location.lon, node.location.lat) for node in obj.nodes if node.location.valid()]
            if len(points) >= 2:
                self.way_geometry[int(obj.id)] = points
            if len(points) < 3:
                return
            if (tags.get("name:zh") or tags.get("name")) == "天府广场":
                self.named_origin_ways.append(points)
            if "building" in tags or "building:part" in tags:
                self.building_ways.append((int(obj.id), tags, points))

        def relation(self, obj) -> None:
            tags = dict(obj.tags)
            if "building" not in tags and "building:part" not in tags:
                return
            outer_rings = [
                self.way_geometry[member.ref]
                for member in obj.members
                if member.type == "w" and member.role in ("", "outer") and member.ref in self.way_geometry
            ]
            if outer_rings:
                self.building_relations.append((int(obj.id), tags, outer_rings))

    handler = Handler()
    handler.apply_file(str(args.pbf), locations=True)
    if not handler.named_origin_ways:
        raise RuntimeError("The local PBF has no named Tianfu Square way for registration")

    origin_lon_lat = polygon_centroid(handler.named_origin_ways[0])
    project = game_transform(*origin_lon_lat)
    candidates = []
    height_keys = ("height", "building:levels", "building:min_level", "min_height")
    other_keys = ("building", "building:part", "name", "name:zh", "name:en", "roof:shape", "roof:levels", "roof:material", "roof:colour", "start_date", "layer")

    def add_candidate(osm_type: str, osm_id: int, tags: dict[str, str], source_polygon) -> None:
        if not source_polygon.is_valid:
            source_polygon = source_polygon.buffer(0)
        if source_polygon.is_empty:
            return
        distance = source_polygon.distance(v8_polygon)
        if distance > args.radius:
            return
        intersection_area = source_polygon.intersection(v8_polygon).area
        union_area = source_polygon.union(v8_polygon).area
        min_x, min_z, max_x, max_z = source_polygon.bounds
        candidates.append({
            "osmType": osm_type,
            "osmId": osm_id,
            "distanceGameUnits": round(distance, 2),
            "intersectionOverUnion": round(intersection_area / union_area, 3) if union_area else 0,
            "areaRatioSourceToV8": round(source_polygon.area / v8_polygon.area, 3) if v8_polygon.area else None,
            "centroidOffsetGameUnits": [
                round(source_polygon.centroid.x - v8_polygon.centroid.x, 2),
                round(source_polygon.centroid.y - v8_polygon.centroid.y, 2),
            ],
            "boundsGameUnits": [round(max_x - min_x, 2), round(max_z - min_z, 2)],
            "heightTags": {key: tags[key] for key in height_keys if key in tags},
            "buildingTags": {key: tags[key] for key in other_keys if key in tags},
        })

    for osm_id, tags, source_points in handler.building_ways:
        add_candidate("way", osm_id, tags, Polygon([project(point) for point in source_points]))

    relation_candidates = []
    for osm_id, tags, outer_rings in handler.building_relations:
        lines = [LineString([project(point) for point in ring]) for ring in outer_rings]
        polygons = list(polygonize(unary_union(lines)))
        if not polygons:
            continue
        geometry = unary_union(polygons)
        relation_candidates.append((osm_id, tags, geometry))
    for osm_id, tags, source_geometry in relation_candidates:
        add_candidate("relation", osm_id, tags, source_geometry)

    candidates.sort(key=lambda row: (-row["intersectionOverUnion"], row["distanceGameUnits"]))
    way_candidates = [row for row in candidates if row["osmType"] == "way"]
    relation_rows = [row for row in candidates if row["osmType"] == "relation"]

    def candidate_summary(rows: list[dict]) -> dict:
        iou_thresholds = {}
        for threshold in (0.0, 0.1, 0.25, 0.5, 0.75):
            selected = (
                [row for row in rows if row["intersectionOverUnion"] > 0]
                if threshold == 0.0
                else [row for row in rows if row["intersectionOverUnion"] >= threshold]
            )
            iou_thresholds[f"{'gt' if threshold == 0.0 else 'gte'}{threshold:.2f}"] = {
                "candidateCount": len(selected),
                "candidatePercent": round(100 * len(selected) / len(rows), 1) if rows else 0,
                "withHeightOrLevelTags": sum(bool(row["heightTags"]) for row in selected),
            }
        return {
            "candidateCount": len(rows),
            "withHeightOrLevelTags": sum(bool(row["heightTags"]) for row in rows),
            "iouThresholds": iou_thresholds,
        }

    combined_summary = candidate_summary(candidates)
    ways_summary = candidate_summary(way_candidates)
    relations_summary = candidate_summary(relation_rows)
    report = {
        "method": "Register raw BBBike OSM PBF to the approved v8 game origin, polygonize building relation outer members, then compare nearby way/relation polygons with the target footprint.",
        "sourceAttribution": "© OpenStreetMap contributors · ODbL-1.0",
        "rawCoordinatesIncluded": False,
        "v8FeatureId": args.feature_id,
        "v8Footprint": {
            "areaGameUnits": round(v8_polygon.area, 2),
            "perimeterGameUnits": round(v8_polygon.length, 2),
            "boundsGameUnits": [round(v8_polygon.bounds[2] - v8_polygon.bounds[0], 2), round(v8_polygon.bounds[3] - v8_polygon.bounds[1], 2)],
        },
        "searchRadiusGameUnits": args.radius,
        "nearbyRawOsmBuildingWays": ways_summary["candidateCount"],
        "nearbyWaysWithHeightOrLevelTags": ways_summary["withHeightOrLevelTags"],
        "parsedBuildingRelations": len(handler.building_relations),
        "relationsWithPolygonizedOuterGeometry": len(relation_candidates),
        "nearbyRawOsmBuildingRelations": relations_summary["candidateCount"],
        "nearbyRelationsWithHeightOrLevelTags": relations_summary["withHeightOrLevelTags"],
        "overlapSummary": {
            "combined": combined_summary,
            "ways": ways_summary,
            "relations": relations_summary,
        },
        "bestFootprintMatches": candidates[:20],
        "interpretation": "Way and relation geometries are separate source candidates and may represent the same physical building. Polygon proximity and overlap identify candidates only. OSM height or level tags are reported as source annotations and must not be described as field-measured values.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "bestFootprintMatches"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
