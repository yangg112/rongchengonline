"""Derive L1 height evidence from a local BBBike PBF, without moving any v8 vertex."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import re
from statistics import median
import sys

ROOT = Path(__file__).resolve().parents[2]
V8 = ROOT / "data/processed/chengdu-core-v8"
PBF = ROOT / "data/raw/bbbike/chengdu-core.osm.pbf"
OUTPUT = ROOT / "data/processed/chengdu-core-v9"
WORK = ROOT / "work"
sys.path[:0] = [str(WORK / pkg) for pkg in ("pyosmium", "map-geometry", "geotiff-python-pkgs")]
# Keep Windows DLL directory handles open for this process.
DLLS = [os.add_dll_directory(str(p)) for p in (WORK/"pyosmium/osmium.libs", WORK/"map-geometry/shapely.libs")
        if hasattr(os, "add_dll_directory") and p.is_dir()]

import osmium
from shapely import STRtree, union_all
from shapely.affinity import translate
from shapely.geometry import Polygon, shape

RADIUS = 6378137.0
SCALE = 0.05 * 2**14 * 4096 / (2 * math.pi * RADIUS)
IOU_MIN = 0.80
OFFSET_MAX = 0.35


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    path.write_bytes((json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode())


def parse_height(raw):
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(m|metres?|meters?|ft|feet|')?", (raw or "").strip().lower().replace(",", "."))
    if not match:
        return None
    value = float(match[1]) * (0.3048 if match[2] in ("ft", "feet", "'") else 1)
    return value if 0.5 <= value <= 600 else None


def parse_levels(raw):
    value = float(raw) if re.fullmatch(r"\d+(\.\d+)?", (raw or "").strip()) else 0
    return value if 1 <= value <= 120 else None


def raw_buildings():
    """Use libosmium to stitch relation members and holes. No geographic data is exported."""
    class Buildings(osmium.SimpleHandler):
        def __init__(self):
            super().__init__()
            self.squares = []
            self.items = []
            self.factory = osmium.geom.GeoJSONFactory()

        def area(self, area):
            tags = dict(area.tags)
            is_square = (tags.get("name:zh") or tags.get("name")) == "天府广场"
            if not is_square and not ({"building", "building:part"} & tags.keys()):
                return
            geo = shape(json.loads(self.factory.create_multipolygon(area)))
            if is_square:
                self.squares.append(geo)
            if {"building", "building:part"} & tags.keys():
                self.items.append(("way" if area.from_way() else "relation", area.orig_id(), tags, geo))

    handler = Buildings()
    handler.apply_file(str(PBF), locations=True)
    origin = max(handler.squares, key=lambda geo: geo.area).centroid
    lat = math.radians(origin.y)
    units_per_m = SCALE / math.cos(lat)

    def project(ring):
        return [(RADIUS * SCALE * math.radians(x-origin.x),
                 RADIUS * SCALE * (math.asinh(math.tan(lat)) - math.asinh(math.tan(math.radians(y)))))
                for x, y in ring.coords]

    candidates = []
    for kind, oid, tags, geo in handler.items:
        for part_index, part in enumerate(geo.geoms):
            geom = Polygon(project(part.exterior), [project(h) for h in part.interiors])
            if not geom.is_valid:
                geom = geom.buffer(0)
            if geom.area >= 0.5:
                candidates.append((kind, oid, part_index, tags, geom))
    return candidates, units_per_m


def registration(buildings, polygons, candidates):
    """Use tile ID hints only for consensus, never to assign heights directly."""
    ways = {oid: g for typ, oid, _, _, g in candidates if typ == "way"}
    offsets = []
    for item, g in zip(buildings, polygons):
        hint = re.fullmatch(r"building-(\d+)2-\d+-\d+", item["id"])
        source = ways.get(int(hint[1])) if hint else None
        if source is None or not .96 < g.area/source.area < 1.04 or g.centroid.distance(source.centroid) > 4:
            continue
        offsets.append((g.centroid.x-source.centroid.x, g.centroid.y-source.centroid.y))
    if len(offsets) < 50:
        raise ValueError("Insufficient registration controls")
    shift = [round(median(axis), 5) for axis in zip(*offsets)]
    residuals = sorted(math.dist(offset, shift) for offset in offsets)
    p95 = residuals[math.ceil(.95*len(offsets))-1]
    if p95 > .1:
        raise ValueError("No consistent PBF to v8 translation")
    return {"controls": len(offsets), "translationXZ": shift, "controlP95GameUnits": round(p95, 4),
            "controlMedianBefore": round(median(math.hypot(*o) for o in offsets), 4),
            "controlMedianAfter": round(median(residuals), 4)}


def match(polygons, candidates, shift):
    sources = [translate(c[-1], *shift) for c in candidates]
    tree = STRtree(sources)
    pairs = []
    for index, geom in enumerate(polygons):
        for j in tree.query(geom):
            src = sources[j]
            if min(geom.area, src.area) < IOU_MIN * max(geom.area, src.area):
                continue
            distance = geom.centroid.distance(src.centroid)
            if distance > OFFSET_MAX:
                continue
            both = geom.intersection(src).area
            iou = both / (geom.area + src.area - both)
            if iou >= IOU_MIN:
                pairs.append((iou, distance, index, int(j)))
    # Exclude all ambiguous pairs in either direction.
    by_target = Counter(p[2] for p in pairs)
    by_source = Counter(p[3] for p in pairs)
    matches = {}
    for iou, distance, index, j in pairs:
        if by_target[index] != 1 or by_source[j] != 1:
            continue
        kind, oid, part, tags, _ = candidates[j]
        matches[index] = {
            "objectType": kind, "objectId": oid, "part": part,
            "geometryIoU": round(iou, 4), "centroidDistanceGameUnits": round(distance, 4),
            "tags": {k: tags[k] for k in ("building", "building:part", "height", "building:levels", "roof:shape") if k in tags},
        }
    return matches


def infer(item, geom, zones, units):
    tags = item.get("osmMatch", {}).get("tags", {})
    height = parse_height(tags.get("height"))
    if height is not None:
        return height, "tagged-height", "osm-height-tag"
    levels = parse_levels(tags.get("building:levels"))
    if levels is not None:
        return levels * 3.15 + 1, "tagged-levels", "osm-levels-derived"
    special = {"science-museum-main": 23, "sports-center": 20}
    if item["id"] in special:
        return special[item["id"]], "estimated", "landmark-estimate"
    place = geom.representative_point()
    zone = next((k for k, g in zones.items() if g.covers(place)), None)
    kind = tags.get("building")
    # Physical area in m², not area in compressed game units. These are provisional priors.
    area = geom.area / (units * units)
    if zone in ("renmin-park", "kuanzhai", "tianfu-square") or kind in ("house", "roof", "garage", "hut", "shed", "terrace"):
        value = 4.5 if area < 180 else 7.2
    elif zone == "taikoo":
        value = 9.5 if area < 1000 else 12.5
    elif kind in ("apartments", "residential", "dormitory"):
        value = 10 if area < 180 else 19.9 if area < 900 else 26.2
    elif kind in ("hotel", "commercial", "retail", "office") or zone == "chunxi":
        value = min(40, 7.5 + math.sqrt(area)*.45)
    else:
        value = min(26, 4 + math.sqrt(area)*.37)
    return value, "estimated", "footprint-and-district-estimate"


def account_for_parts(buildings, polygons):
    """A mapped envelope and its member volumes can both occur in the tile layer."""
    parts = [i for i, b in enumerate(buildings) if b.get("osmMatch", {}).get("tags", {}).get("building:part")]
    index = STRtree([polygons[i] for i in parts])
    for b, g in zip(buildings, polygons):
        if b.get("osmMatch", {}).get("tags", {}).get("building:part"):
            continue
        ids = sorted(parts[j] for j in index.query(g)
                     if polygons[parts[j]].intersection(g).area >= .90 * polygons[parts[j]].area)
        if len(ids) < 2:
            continue
        coverage = union_all([polygons[i] for i in ids]).intersection(g).area / g.area
        if coverage < .95:
            continue
        b["representedByParts"] = [buildings[i]["id"] for i in ids]
        b["partsCoverage"] = round(coverage, 4)
        if b["height"]["evidence"] == "estimated":
            h = max(buildings[i]["height"]["renderHeightM"] for i in ids)
            b["height"].update(renderHeightM=h, method="constituent-parts-estimate",
                               tier="low" if h < 8 else "mid" if h < 18 else "high")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    base = read(V8 / "manifest.json")
    layers = base["layers"]
    buildings = [item for f in layers["buildings"]["files"] for item in read(V8 / f)]
    polygons = [Polygon(b["outline"], b["holes"]).buffer(0) for b in buildings]
    zones = {i["id"]: Polygon(i["outline"]) for f in ("districts.json", "openSpaces.json") for i in read(V8 / f)}
    candidates, units = raw_buildings()
    alignment = registration(buildings, polygons, candidates)
    matches = match(polygons, candidates, alignment["translationXZ"])
    evidence = Counter()
    for i, (b, geom) in enumerate(zip(buildings, polygons)):
        if i in matches:
            b["osmMatch"] = matches[i]
        h, source, method = infer(b, geom, zones, units)
        h = round(h, 2)
        b["height"] = {"renderHeightM": h, "evidence": source, "method": method,
                       "tier": "low" if h < 8 else "mid" if h < 18 else "high",
                       "measuredGroundTruth": False}
        evidence[source] += 1

    account_for_parts(buildings, polygons)
    hashes = {f: hashlib.sha256((V8 / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
              for spec in layers.values() for f in spec["files"]}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, spec in layers.items():
        if name != "buildings":
            for filename in spec["files"]:
                (OUTPUT / filename).write_bytes((V8 / filename).read_bytes())
    files = []
    for start in range(0, len(buildings), 7000):
        filename = f"buildings-{len(files)+1:02}.json"
        write(OUTPUT / filename, buildings[start:start+7000])
        files.append(filename)
    manifest = {
        "version": 9, "parentVersion": 8, "status": "l1-review",
        "meta": {**base["meta"], "source": "Locked v8 geometry and spatially matched BBBike OSM PBF",
                 "gameUnitsPerGroundMetre": round(units, 9),
                 "heightPolicy": "OSM height unverified, else levels x 3.15 m + 1 m, else low-confidence footprint/context estimate",
                 "surveyedHeightRecords": 0, "rawGeographicCoordinatesIncluded": False},
        "bounds": base["bounds"], "layers": {**layers, "buildings": {"count": len(buildings), "files": files}},
        "buildingHeightEvidence": dict(evidence),
        "osmTagMatch": {"candidateFeatures": len(candidates), "matchedFootprints": len(matches),
                        "registration": alignment, "minIoU": IOU_MIN, "maxCentroidDistanceGameUnits": OFFSET_MAX,
                        "pbfSha256": hashlib.sha256(PBF.read_bytes()).hexdigest()},
        "derivedFromV8Sha256": hashes,
    }
    write(OUTPUT / "manifest.json", manifest)
    print(evidence, manifest["osmTagMatch"], units)


if __name__ == "__main__":
    main()
