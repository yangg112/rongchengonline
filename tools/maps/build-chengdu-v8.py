"""Build v8 from OpenFreeMap vector tiles and local registration references."""

import argparse
import json
from collections import defaultdict
from importlib import import_module
from math import ceil, floor, pi
from pathlib import Path

import mapbox_vector_tile
import numpy as np
from PIL import Image
from shapely import get_parts, make_valid, normalize
from shapely.affinity import affine_transform
from shapely.geometry import LineString, Point, Polygon, box, shape
from shapely.ops import linemerge, polygonize, unary_union
from shapely.strtree import STRtree

review = import_module("build-chengdu-core")
TILE_INPUT = review.ROOT / "work" / "osm-v8"
TILE_ORIGIN = (12928, 6725)
TILE_ZOOM = 14
TILE_EXTENT = 4096
GRID_METRES = 2 * pi * 6378137 / (2**TILE_ZOOM * TILE_EXTENT)
GAME_UNITS_PER_GRID_UNIT = .05
TILE_LAYERS = {"transportation", "transportation_name", "building", "waterway", "water", "landcover", "landuse", "park"}
ROAD_CLASS = {"motorway": "arterial", "trunk": "arterial", "primary": "arterial",
              "secondary": "secondary", "tertiary": "secondary", "minor": "lane",
              "service": "lane", "path": "lane"}
SENSITIVE_AREAS = {"military", "school", "college", "university", "kindergarten"}
RIVER_SOURCE = {"fu": "府河", "nan": "南河", "downstream": "锦江"}
CREDIT = "© OpenStreetMap contributors · OpenMapTiles / OpenFreeMap · ODbL"
# The southbound carriageway is unnamed in this tile snapshot. The two
# exported pieces meet at a shared vertex and follow the south carriageway.
REVIEWED_ROAD_NAMES = {"8951114542": "人民东路"}


def parts(geometry, kind):
    if geometry.is_empty:
        return
    if geometry.geom_type == kind:
        yield geometry
    elif hasattr(geometry, "geoms"):
        for inner in get_parts(geometry):
            yield from parts(inner, kind)


class Registration:
    def __init__(self, image, plaza_center):
        keys = image.tag_v2.get(34735, ())
        web_mercator = any(
            keys[i:i+4] == (3072, 0, 1, 3857) for i in range(4, len(keys), 4)
        ) or "Web_Mercator_Auxiliary_Sphere" in str(image.tag_v2.get(34737, ""))
        if not web_mercator or 34264 in image.tag_v2:
            raise ValueError("Expected a north-up Web Mercator GeoTIFF with a scale and tiepoint")
        pixel_x, pixel_z, _ = image.tag_v2[33550]
        image_x, image_z, _, easting, northing, _ = image.tag_v2[33922]
        west = TILE_ORIGIN[0] * TILE_EXTENT * GRID_METRES - pi * 6378137
        north = pi * 6378137 - TILE_ORIGIN[1] * TILE_EXTENT * GRID_METRES
        self.tile_to_pixel_ratio = np.array([GRID_METRES / pixel_x, GRID_METRES / pixel_z])
        self.tile_pixel_offset = np.array([
            image_x + (west - easting) / pixel_x,
            image_z + (northing - north) / pixel_z,
        ])
        self.plaza = np.array(plaza_center)
        self.origin = self.pixel_to_tile(plaza_center)
        self.window = box(*self.pixel_to_tile([0, 0]), *self.pixel_to_tile(image.size))

    def pixel_to_tile(self, point):
        return (np.asarray(point) - self.tile_pixel_offset) / self.tile_to_pixel_ratio

    def pixel_to_game(self, point):
        return (np.asarray(point) - self.plaza) / self.tile_to_pixel_ratio * GAME_UNITS_PER_GRID_UNIT

    def game_to_pixel(self, point):
        return np.asarray(point) / GAME_UNITS_PER_GRID_UNIT * self.tile_to_pixel_ratio + self.plaza

    def project(self, geometry):
        scale = GAME_UNITS_PER_GRID_UNIT
        x, z = -self.origin * scale
        return affine_transform(geometry, [scale, 0, 0, scale, x, z])


def load_tiles(window):
    layers = defaultdict(lambda: defaultdict(list))
    for x in range(12925, 12931):
        for y in range(6722, 6728):
            path = TILE_INPUT / f"{x}-{y}.pbf"
            decoded = mapbox_vector_tile.decode(path.read_bytes(), default_options={"y_coord_down": True})
            for layer in TILE_LAYERS & decoded.keys():
                data = decoded[layer]
                size = data["extent"]
                ox, oy = (x - TILE_ORIGIN[0]) * size, (y - TILE_ORIGIN[1]) * size
                if size != TILE_EXTENT:
                    raise ValueError(f"Unexpected extent in {path.name}/{layer}")
                clip = box(ox, oy, ox + size, oy + size).intersection(window)
                if clip.is_empty:
                    continue
                for index, item in enumerate(data["features"]):
                    geometry = affine_transform(shape(item["geometry"]), [1, 0, 0, 1, ox, oy])
                    if not geometry.intersects(clip):
                        continue
                    if not geometry.is_valid:
                        geometry = make_valid(geometry)
                    geometry = geometry.intersection(clip)
                    if not geometry.is_empty:
                        key = item["id"] or f"{x}-{y}-{index}"
                        layers[layer][str(key)].append((item["properties"], geometry))
    return layers


def group_layer(layer, geometry_type):
    for key, entries in sorted(layer.items()):
        subgroups = defaultdict(list)
        for tags, geometry in entries:
            subgroups[tuple(sorted(tags.items()))].extend(parts(geometry, geometry_type))
        for index, (properties, geometries) in enumerate(sorted(subgroups.items(), key=lambda item: repr(item[0]))):
            if not geometries:
                continue
            united = unary_union(geometries)
            if geometry_type == "LineString" and united.geom_type == "MultiLineString":
                united = linemerge(united)
            yield f"{key}-{index}", dict(properties), united


def ring_line(points):
    return review.unique_points([[round(x, 2), round(z, 2)] for x, z in points])


def polygon_feature(geometry):
    outline = ring_line(geometry.exterior.coords)[:-1]
    holes = [ring_line(interior.coords)[:-1] for interior in geometry.interiors]
    holes = [hole for hole in holes if len(hole) > 2]
    if len(outline) < 3:
        return None
    polygon = Polygon(outline, holes)
    if not polygon.is_valid or polygon.area <= 0:
        return None
    return {"outline": outline, "holes": holes}


def road_names(layers):
    labels = []
    for key, tags, geometry in group_layer(layers["transportation_name"], "LineString"):
        name = tags.get("name:zh") or tags.get("name")
        if name and not any(word in name for word in ("学校", "军事", "公安局", "政府")):
            labels.append((key.rsplit("-", 1)[0], name, tags.get("class"), geometry))
    return labels, STRtree([row[-1] for row in labels])


def osm_roads(layers, project, sensitive):
    names, name_index = road_names(layers)
    records = []
    for key, tags, geometry in group_layer(layers["transportation"], "LineString"):
        source_class = tags.get("class")
        if source_class not in ROAD_CLASS or tags.get("brunnel") == "tunnel" or tags.get("subclass") == "steps":
            continue
        kind = ROAD_CLASS[source_class]
        grade = "bridge" if tags.get("brunnel") == "bridge" else "surface"
        for index, path in enumerate(parts(geometry, "LineString")):
            if kind == "lane" and len(sensitive.query(path, predicate="intersects")):
                continue
            line = project(path)
            points = ring_line(line.coords)
            if line.length < .6 or len(points) < 2:
                continue
            record = {
                "id": f"road-{key}-{index}", "class": kind, "sourceClass": source_class,
                "grade": grade, "source": "osm-vector-tile", "centerline": points,
                "width": {"arterial": 3.4, "secondary": 2.4, "lane": 1.35}[kind],
                "widthBasis": "gameplay-estimate-per-mapped-line",
            }
            name = None
            if kind != "lane":
                samples = [path.interpolate(t, normalized=True) for t in (.15, .5, .85)]
                possible = []
                for label_index in name_index.query(samples[1], predicate="dwithin", distance=34):
                    label_id, label, label_class, label_line = names[label_index]
                    if "隧道" in label and grade == "surface":
                        continue
                    if label_id == key.rsplit("-", 1)[0]:
                        possible.append((0, label))
                    elif source_class == label_class:
                        error = max(label_line.distance(sample) for sample in samples)
                        if error <= 34:
                            possible.append((error + .1, label))
                if possible:
                    name = min(possible)[1]
            name = REVIEWED_ROAD_NAMES.get(key.rsplit("-", 1)[0], name)
            if name:
                record["name"] = name
                if "一环路" in name and kind != "lane":
                    record["ring"] = 1
                if ("二环路" in name or "二环高架" in name) and kind != "lane":
                    record["ring"] = 2
            if tags.get("subclass"):
                record["subclass"] = tags["subclass"]
            records.append(record)
    return records


def osm_polygons(layer, project, sensitive=None, *, prefix, min_area):
    result = []
    seen = set()
    for key, tags, geometry in group_layer(layer, "Polygon"):
        for index, raw in enumerate(parts(geometry, "Polygon")):
            if sensitive is not None and len(sensitive.query(raw.representative_point(), predicate="within")):
                continue
            polygon = project(raw)
            if polygon.area < min_area:
                continue
            canonical = normalize(polygon).wkb
            if canonical in seen:
                continue
            feature = polygon_feature(polygon)
            if feature:
                seen.add(canonical)
                result.append({"id": f"{prefix}-{key}-{index}", "source": "osm-vector-tile", **feature})
    return result


def rivers_from_osm(layers, project, confluence):
    rivers = []
    for key, name in RIVER_SOURCE.items():
        geometries = [geometry for _, tags, geometry in group_layer(layers["waterway"], "LineString")
                      if tags.get("name") == name and tags.get("class") == "river"
                      and tags.get("brunnel") != "tunnel"]
        merged = unary_union(geometries)
        if merged.geom_type == "MultiLineString":
            merged = linemerge(merged)
        segments = list(parts(merged, "LineString"))
        matching = [line for line in segments if line.distance(confluence) < .01]
        if len(matching) != 1:
            raise ValueError(f"Expected one OSM centerline incident to Hejiang Pavilion for {key}")
        # Clipping and quantization in adjacent vector tiles may move matching
        # edge vertices by a fraction of a grid unit. Rejoin only endpoints
        # of this named branch, keeping all source curvature between seams.
        chain = list(matching[0].coords)
        if chain[0] != confluence.coords[0]:
            chain.reverse()
        unused = [line for line in segments if line is not matching[0]]
        while unused:
            tip = Point(chain[-1])
            candidates = []
            for index, line in enumerate(unused):
                for reverse, end in ((False, line.coords[0]), (True, line.coords[-1])):
                    gap = tip.distance(Point(end))
                    if gap <= 1:
                        candidates.append((gap, index, reverse))
            if not candidates:
                break
            _, index, reverse = min(candidates)
            following = list(unused.pop(index).coords)
            if reverse:
                following.reverse()
            chain.extend(following[1:])
        coordinates = ring_line(project(LineString(chain)).coords)
        joined = ring_line([project(confluence).coords[0]])[0]
        should_start = key == "downstream"
        if (coordinates[0] == joined) != should_start:
            coordinates.reverse()
        if coordinates[0 if should_start else -1] != joined:
            raise ValueError(f"Confluence is not an endpoint of {key}")
        rivers.append({"id": key, "name": name, "width": 9, "source": "osm-vector-tile",
                       "centerline": coordinates})
    return rivers


def build_blocks(roads, rivers):
    ground = [LineString(road["centerline"]) for road in roads if road["grade"] == "surface"]
    river_lines = [LineString(river["centerline"]) for river in rivers]
    network = unary_union([*ground, *river_lines])
    blocks = []
    for polygon in sorted(polygonize(network), key=lambda p: (p.centroid.y, p.centroid.x, p.area)):
        if polygon.area < 1.8:
            continue
        feature = polygon_feature(polygon)
        if feature:
            blocks.append({"id": f"block-{len(blocks) + 1:05}", "source": "osm-street-enclosure", **feature})
    return blocks


def trace_polygon(trace, registration):
    left, top, right, _ = trace["crop"]
    points = np.array(trace["points"]) * ((right - left) / trace["width"]) + [left, top]
    polygon = Polygon(registration.pixel_to_game(points))
    if not polygon.is_valid:
        raise ValueError("Invalid hand-traced polygon")
    return polygon


def build_config(layers, baseline, registration, traces, legacy_to_game):
    project = registration.project
    sensitive = STRtree([
        geometry for entries in layers["landuse"].values() for tags, geometry in entries
        if tags.get("class") in SENSITIVE_AREAS
    ])
    roads = osm_roads(layers, project, sensitive)
    rivers = rivers_from_osm(layers, project, Point(3558, 2596))
    buildings = osm_polygons(layers["building"], project, sensitive, prefix="building", min_area=.65)
    waters = osm_polygons(layers["water"], project, prefix="water-area", min_area=1)
    parks = osm_polygons(layers["landcover"], project, prefix="green", min_area=2)
    parks.extend(osm_polygons(layers["park"], project, sensitive, prefix="park", min_area=2))
    verified = {key: trace_polygon(value, registration) for key, value in traces.items()}
    names = {item["id"]: item["name"] for item in baseline["landmarks"]}

    def traced(key, name):
        return {"id": key, "name": name, "source": "reference-exterior-trace",
                **polygon_feature(verified[key])}

    exterior_ids = ["sports-center", "science-museum-main"]
    replacement_areas = [verified[key] for key in exterior_ids]
    buildings = [
        item for item in buildings
        if not any(area.contains(Polygon(item["outline"]).representative_point()) for area in replacement_areas)
    ]
    buildings.extend([traced("sports-center", "成都体育中心外缘"), traced("science-museum-main", "四川科技馆")])
    park = traced("renmin-park", names["renmin-park"])
    parks = [item for item in parks if Polygon(item["outline"]).intersection(verified["renmin-park"]).area
             < Polygon(item["outline"]).area * .98]
    parks.append(park)
    districts = [traced(key, names[key]) for key in ("renmin-park", "kuanzhai", "chunxi", "taikoo")]
    open_spaces = [traced("tianfu-square", "天府广场铺装边界"), traced("science-forecourt", "科技馆前广场")]
    join = rivers[0]["centerline"][-1]
    bridge_definitions = [
        ("renmin-south-bridge", "人民南路跨南河", "人民南路", "nan"),
        ("dongmen", "东门大桥", "东门桥", "fu"),
        ("jiuyan", "九眼桥", "九眼桥", "downstream"),
    ]
    waterways = {river["id"]: LineString(river["centerline"]) for river in rivers}
    bridges = []
    for key, title, name, river in bridge_definitions:
        for road in roads:
            if road["grade"] != "bridge" or name not in road.get("name", ""):
                continue
            crossing = LineString(road["centerline"]).intersection(waterways[river])
            if crossing.geom_type == "Point" and not crossing.is_empty:
                new_point = ring_line([crossing.coords[0]])[0]
                existing = next((item for item in bridges if item["id"] == key), None)
                if existing:
                    existing["roadIds"].append(road["id"])
                else:
                    bridges.append({"id": key, "name": title, "riverId": river, "position": new_point,
                                    "roadIds": [road["id"]], "source": "osm-tagged-bridge-crossing"})
    fixes = {key: ring_line([verified[key].centroid.coords[0]])[0]
             for key in ("sports-center", "renmin-park", "kuanzhai", "chunxi", "taikoo")}
    fixes.update({item["id"]: item["position"] for item in bridges})
    fixes.update({"tianfu": [0, 0], "science-museum": ring_line([verified["science-museum-main"].centroid.coords[0]])[0],
                  "hejiang": join})
    landmarks = []
    for item in baseline["landmarks"]:
        key = item["id"]
        position = fixes[key] if key in fixes else ring_line([legacy_to_game(item["position"])])[0]
        landmarks.append({**item, "position": position,
                          "source": "v8-aligned-reference-or-osm" if key in fixes else "v7-approximate-anchor"})
    node_positions = {item["id"]: item["position"] for item in landmarks}
    nodes = [{**item, "position": node_positions[item["id"]]} for item in baseline["nodes"]]
    shared_vertices = defaultdict(set)
    for road in roads:
        if road["grade"] == "surface":
            for point in road["centerline"]:
                shared_vertices[tuple(point)].add(road["id"])
    junctions = [
        {"point": list(point), "roadIds": sorted(ids)}
        for point, ids in sorted(shared_vertices.items()) if len(ids) > 1
    ]
    blocks = build_blocks(roads, rivers)
    left, top, right, bottom = project(registration.window).bounds
    return {
        "version": 8, "status": "pending-overlay-approval",
        "meta": {
            "origin": [0, 0, 0], "originLandmarkId": "tianfu",
            "axes": {"x": "east", "y": "up", "z": "south"}, "units": "game units",
            "gameUnitsPerSourceGridUnit": GAME_UNITS_PER_GRID_UNIT,
            "registration": "north-up GeoTIFF affine and a single uniform game scale",
            "source": "OpenFreeMap / OpenMapTiles z14 based on OpenStreetMap",
            "attribution": CREDIT, "license": "ODbL-1.0",
            "attributionUrl": "https://www.openstreetmap.org/copyright",
            "roadWidths": "gameplay estimates per mapped line",
            "junctions": "shared vertices on surface lines, subject to source data topology",
        },
        "bounds": {"minX": floor(left), "minZ": floor(top), "maxX": ceil(right), "maxZ": ceil(bottom)},
        "roads": roads, "rivers": rivers, "waterAreas": waters, "parks": parks, "blocks": blocks,
        "buildings": sorted(buildings, key=lambda item: item["id"]), "landmarks": landmarks,
        "nodes": nodes, "junctions": junctions, "districts": districts, "openSpaces": open_spaces,
        "bridges": bridges,
        "waterConnections": [{"id": "hejiang", "position": join, "inbound": ["fu", "nan"], "outbound": "downstream"}],
    }


def save_layers(config):
    directory = review.PROCESSED / "chengdu-core-v8"
    directory.mkdir(exist_ok=True)
    manifest = {key: config[key] for key in ("version", "status", "meta", "bounds")}
    manifest["layers"] = {}
    for name, value in config.items():
        if name in manifest:
            continue
        layer_files = []
        for start in range(0, len(value), 10_000):
            end = start + 10_000
            filename = f"{name}.json" if len(value) <= 10_000 else f"{name}-{len(layer_files) + 1:02}.json"
            payload = "[\n" + ",\n".join(json.dumps(item, ensure_ascii=False, separators=(",", ":"))
                                             for item in value[start:end]) + "\n]\n"
            if len(payload.encode("utf-8")) > 4_900_000:
                raise ValueError(f"Layer shard exceeds Git size limit: {filename}")
            (directory / filename).write_text(payload, encoding="utf-8", newline="\n")
            layer_files.append(filename)
        manifest["layers"][name] = {"count": len(value), "files": layer_files}
    review.write_json(directory / "manifest.json", manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--traces", type=Path, default=review.PRIVATE / "v8-traces.private.json")
    args = parser.parse_args()
    # Only the user's known, locally supplied large GeoTIFF is opened here.
    Image.MAX_IMAGE_PIXELS = 400_000_000
    traces = json.loads(args.traces.read_text(encoding="utf-8"))
    baseline = json.loads((review.PROCESSED / "chengdu-core-calibration.json").read_text(encoding="utf-8"))
    _, _, legacy_to_preview = review.compile_reference_base(
        review.load_private("chengdu-traces.private.json"),
        review.load_private("core-registration.private.json"),
    )
    legacy_offset = review.load_private("core-registration.private.json")["referenceCropOffset"]
    with Image.open(review.PRIVATE / "chengdu-tiff-review.jpg") as legacy_reference:
        legacy_image_size = np.array(legacy_reference.size)
    with Image.open(args.reference) as image:
        registration = Registration(image, traces["plazaCenter"])
        legacy_to_pixel = lambda point: (legacy_to_preview(point) + legacy_offset) * np.array(image.size) / legacy_image_size
        config = build_config(load_tiles(registration.window), baseline, registration, traces["traces"],
                              lambda point: registration.pixel_to_game(legacy_to_pixel(point)))
        save_layers(config)
        import_module("render-chengdu-v8").render(image, config, baseline, registration, legacy_to_pixel,
                                                legacy_image_size)
    print(json.dumps({key: len(value) for key, value in config.items() if isinstance(value, list)}))


if __name__ == "__main__":
    main()
