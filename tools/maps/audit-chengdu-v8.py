"""Compare v8 geometry against local GeoTIFF observations and OSM tile source."""

import argparse
import json
from importlib import import_module
from math import ceil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from shapely import distance, points
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import nearest_points, unary_union
from shapely.strtree import STRtree

build = import_module("build-chengdu-v8")
render = import_module("render-chengdu-v8")
LAYER_KEYS = ("roads", "rivers", "blocks", "buildings")
GEOTIFF_THRESHOLDS = dict(zip(LAYER_KEYS, (20, 25, 24, 25)))
CORE = box(*next(crop for name, _, crop in render.VIEWS if name == "core"))
MAIN_WATER_SCREENING_DISTANCE = 120


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_config():
    directory = build.review.PROCESSED / "chengdu-core-v8"
    manifest = read_json(directory / "manifest.json")
    return {
        name: [feature for file in manifest["layers"][name]["files"] for feature in read_json(directory / file)]
        for name in (*LAYER_KEYS, "waterAreas")
    }


def image_geometry(feature, project):
    if "centerline" in feature:
        return LineString([project(point) for point in feature["centerline"]])
    polygon = Polygon([project(point) for point in feature["outline"]],
                      [[project(point) for point in hole] for hole in feature["holes"]])
    return polygon if feature["id"].startswith("water-area-") else polygon.boundary


def summarize(errors, threshold):
    values = np.asarray(errors)
    if not values.size:
        raise ValueError("Cannot report an empty audit stratum")
    exceeds = np.count_nonzero(values > threshold)
    p90, p95 = np.percentile(values, (90, 95))
    return {
        "samples": len(values), "meanPx": round(float(values.mean()), 2),
        "p90Px": round(float(p90), 2), "p95Px": round(float(p95), 2),
        "thresholdPx": threshold, "aboveThreshold": int(exceeds),
        "abovePct": round(100 * exceeds / len(values), 1),
        "withinPct": round(100 * (len(values) - exceeds) / len(values), 1),
    }


def positions(path, interval):
    # Equal-length intervals with every test point at its interval midpoint.
    count = max(1, ceil(path.length / interval))
    return [path.interpolate((index + 0.5) / count, normalized=True) for index in range(count)]


def geotiff_sample(config, source, project):
    windows = read_json(source / "windows.json")
    traces = read_json(source / "traces.json")
    results = {}
    details = []
    river_coverage = {}
    water = STRtree([image_geometry(area, project) for area in config["waterAreas"]])
    for layer in LAYER_KEYS:
        features = config[layer]
        geometries = [image_geometry(feature, project) for feature in features]
        lookup = STRtree(geometries)
        by_id = {feature["id"]: index for index, feature in enumerate(features)}
        rows = []
        for window, lines in traces[layer].items():
            offset = np.asarray(windows[window])
            for ordinal, observation in enumerate(lines, 1):
                # A fixed ID covers the branches at the Y junction. Unidentified
                # water segments are compared with the nearest exported river.
                river_id, coordinates = observation if layer == "rivers" else (None, observation)
                path = LineString(np.asarray(coordinates) + offset)
                for point in positions(path, 32):
                    index = by_id[river_id] if river_id else int(lookup.nearest(point))
                    target = nearest_points(point, geometries[index])[1]
                    row = {
                        "layer": layer, "window": window, "trace": ordinal,
                        "point": list(point.coords[0]), "nearest": list(target.coords[0]),
                        "id": features[index]["id"], "error": point.distance(target),
                        "inCore": CORE.covers(point),
                    }
                    if layer == "rivers":
                        row["waterSurfaceCovered"] = len(water.query(point, predicate="within")) > 0
                    rows.append(row)
        details.extend(rows)
        for scope in ("full", "core"):
            if layer == "rivers":
                selected = [row for row in rows if scope == "full" or row["inCore"]]
            else:
                prefix = "A" if scope == "full" else "C"
                selected = [row for row in rows if row["window"].startswith(prefix)]
                if scope == "core" and not all(row["inCore"] for row in selected):
                    raise ValueError(f"Core observation outside review bounds: {layer}")
            results.setdefault(scope, {})[layer] = {
                **summarize([row["error"] for row in selected], GEOTIFF_THRESHOLDS[layer]),
                "windows": len({row["window"] for row in selected}),
                "traces": len({(row["window"], row["trace"]) for row in selected}),
            }
            if layer == "rivers":
                outside = [row for row in selected if row["error"] > MAIN_WATER_SCREENING_DISTANCE]
                inside = [row["error"] for row in selected if row["error"] <= MAIN_WATER_SCREENING_DISTANCE]
                river_coverage[scope] = {
                    "screeningDistancePx": MAIN_WATER_SCREENING_DISTANCE,
                    "outsideScreeningDistance": len(outside),
                    "waterSurfaceCoversOutsidePoints": sum(row["waterSurfaceCovered"] for row in outside),
                    "waterSurfaceCoversSamples": sum(row["waterSurfaceCovered"] for row in selected),
                    "conditionalDistance": summarize(inside, GEOTIFF_THRESHOLDS[layer]),
                }
    return results, river_coverage, details


def render_audit_marks(details):
    colors = dict(zip(LAYER_KEYS, ("#ff5e80", "#26fbca", "#88eaff", "#ffe17c")))
    for name, _, crop in render.VIEWS:
        left, top, right, bottom = crop
        scale = render.review_width(name) / (right - left)
        size = (round((right - left) * scale), round((bottom - top) * scale))
        out = Image.new("RGBA", size)
        draw = ImageDraw.Draw(out)
        for row in details:
            x, y = row["point"]
            if not (left <= x < right and top <= y < bottom):
                continue
            start = ((x - left) * scale, (y - top) * scale)
            end = ((row["nearest"][0] - left) * scale, (row["nearest"][1] - top) * scale)
            ink = colors[row["layer"]]
            if row["error"] > GEOTIFF_THRESHOLDS[row["layer"]]:
                draw.line((start, end), fill=ink, width=1)
            x, y = start
            radius = 2 if name == "overview" else 2.6
            draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=ink, outline="#25343b")
        out.save(render.PRIVATE / f"{name}-observations.png")


def osm_sources(layers, config, registration):
    def project(geometry):
        origin = registration.tile_pixel_offset
        x, z = registration.tile_to_pixel_ratio
        return build.affine_transform(geometry, [x, 0, 0, z, *origin])

    roads = {f"road-{key}-{index}": project(line)
             for key, _, geometry in build.group_layer(layers["transportation"], "LineString")
             for index, line in enumerate(build.parts(geometry, "LineString"))}
    rivers = {key: unary_union([
        project(geometry)
        for _, tags, geometry in build.group_layer(layers["waterway"], "LineString")
        if tags.get("name") == name and tags.get("class") == "river" and tags.get("brunnel") != "tunnel"
    ]) for key, name in build.RIVER_SOURCE.items()}
    buildings = {f"building-{key}-{index}": project(polygon).boundary
                 for key, _, geometry in build.group_layer(layers["building"], "Polygon")
                 for index, polygon in enumerate(build.parts(geometry, "Polygon"))}
    # A street enclosure is generated by v8. Its source support is the
    # union of raw surface road and main river centerlines, not a source polygon.
    blocks = unary_union([
        *(roads[feature["id"]] for feature in config["roads"] if feature["grade"] == "surface"),
        *rivers.values(),
    ])
    return {"roads": roads, "rivers": rivers, "blocks": blocks, "buildings": buildings}


def source_consistency(config, source, project):
    results = {"full": {}, "core": {}}
    for layer in LAYER_KEYS:
        full_errors, core_errors = [], []
        full_features = core_features = excluded = 0
        for feature in config[layer]:
            if feature["source"] == "reference-exterior-trace":
                excluded += 1
                continue
            geometry = image_geometry(feature, project)
            raw = source[layer] if layer == "blocks" else source[layer][feature["id"]]
            xy = np.array([point.coords[0] for line in build.parts(geometry, "LineString")
                           for point in positions(line, 20)])
            mask = ((CORE.bounds[0] <= xy[:, 0]) & (xy[:, 0] <= CORE.bounds[2])
                    & (CORE.bounds[1] <= xy[:, 1]) & (xy[:, 1] <= CORE.bounds[3]))
            errors = distance(points(xy), raw)
            full_errors.extend(errors)
            core_errors.extend(errors[mask])
            full_features += 1
            core_features += bool(mask.any())
        for scope, errors, count in (("full", full_errors, full_features), ("core", core_errors, core_features)):
            results[scope][layer] = {
                **summarize(errors, 1),
                "features": count,
                "excludedManualTracesInFullExport": excluded,
            }
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--observations", type=Path, required=True)
    args = parser.parse_args()
    Image.MAX_IMAGE_PIXELS = 400_000_000
    traces = read_json(build.review.PRIVATE / "v8-traces.private.json")
    with Image.open(args.reference) as image:
        registration = build.Registration(image, traces["plazaCenter"])
    config = read_config()
    geotiff, river_coverage, details = geotiff_sample(config, args.observations, registration.game_to_pixel)
    source = osm_sources(build.load_tiles(registration.window), config, registration)
    osm = source_consistency(config, source, registration.game_to_pixel)
    summary = {
        "unit": "original GeoTIFF pixels",
        "coreView": "core",
        "method": {
            "geotiff": "Manual stratified visible-feature traces, sampled at up to 32 px spacing; one-way nearest geometric support.",
            "osm": "All exported OSM-backed features at up to 20 px spacing, compared with the cached OpenFreeMap z14 source geometry.",
            "blocks": "Road centerline enclosure proxy for the image audit; source centerline network support for the OSM check.",
        },
        "geotiff": geotiff, "riverCoverage": river_coverage, "osm": osm,
    }
    build.review.write_json(render.OUTPUT / "v8-overlap.json", summary)
    render.PRIVATE.mkdir(parents=True, exist_ok=True)
    build.review.write_json(render.PRIVATE / "overlap-observations.json", details)
    (render.PRIVATE / "overlap.js").write_text(
        "window.mapV8Overlap = " + json.dumps(summary, ensure_ascii=False) + ";\n", encoding="utf-8",
    )
    render_audit_marks(details)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
