"""Reopen the saved north Chunxi model and audit its registered facades and paving."""
from collections import Counter
from math import hypot
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "work/map-geometry"))
from shapely import orient_polygons
from shapely.geometry import Point, Polygon

output = Path(bpy.data.filepath).parent
report = json.loads((output / "l1-v9-build-report.json").read_bytes())
data = ROOT / "data/processed/chengdu-core-v9"
sources = json.loads((data / "manifest.json").read_bytes())
unit = sources["meta"]["gameUnitsPerGroundMetre"]


def records(layer):
    return {
        item["id"]: item
        for name in sources["layers"][layer]["files"]
        for item in json.loads((data / name).read_bytes())
    }


front = "04 | Chunxi North facade"
shell = "04 | Chunxi North shell"
paving = "03 | Chunxi north pavement"
insets = "04 | Chunxi north insets"
bases = "04 | Chunxi north street furniture bases"
fittings = "04 | Chunxi north street furniture"
layers = (front, shell, paving, insets, bases, fittings)
deps = bpy.context.evaluated_depsgraph_get()
objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH" and (
    obj.get("layer") in layers or obj.get("layer", "").startswith("04 | Neighbourhood / ")
)]
trees = [(obj["layer"], obj.active_material.name, BVHTree.FromObject(obj, deps)) for obj in objects]
checks = Counter()


def verify(name, result, context=""):
    if not result:
        raise ValueError(f"Chunxi North {name} failed after {checks[name]} checks. {context}")
    checks[name] += 1


def cast(start, end, layer, materials=None):
    start, end = (Vector((x, -z, y)) for x, z, y in (start, end))
    delta = end - start
    distance = delta.length
    direction = delta.normalized()
    return min((hit for group, material, tree in trees
                if group == layer and (not materials or material in materials)
                and (hit := tree.ray_cast(start, direction, distance)[3]) is not None), default=None)


def probe(name, start, end, layer, materials, expected, tolerance=.001):
    hit = cast(start, end, layer, materials)
    verify(name, hit is not None and abs(hit - expected) < tolerance,
           f"Ray {start} → {end} hit at {hit}, expected {expected} ± {tolerance} in {layer}.")


summary = report["chunxiNorth"]
src_buildings = records("buildings")
window_module = {"ribbon": (.59, "chunxi-green"), "brick": (.52, "ifs-blue"),
                 "reveal": (.56, "smoke"), "tower": (.44, "ifs-pane")}
verify("registeredBuildings", len(summary["rows"]) == 8)
verify("registeredFacades", summary["registeredFacades"] == 15)
verify("registeredShopBays", summary["shopBays"] == 45)
verify("reportedUpperWindows", summary["upperWindows"] == 482)
for row in summary["rows"]:
    source = src_buildings[row["id"]]
    foot = orient_polygons(Polygon(source["outline"], source.get("holes", [])), exterior_cw=True)
    verify("heightEvidence", source["height"]["evidence"] == row["heightEvidence"] and
           source["height"]["renderHeightM"] == row["heightM"] and "representedByParts" not in source, row["id"])
    outline = list(foot.exterior.coords)
    edges = set(zip(outline, outline[1:]))
    for facade in row["facades"]:
        x, z = facade["startXZ"]
        a, b = facade["endXZ"]
        verify("v9PlanEdge", ((x, z), (a, b)) in edges, row["id"])
        length = hypot(a - x, b - z)
        dx, dz = (a - x) / length, (b - z) / length

        def point(u, d, y):
            return x + dx * u + dz * d, z + dz * u - dx * d, y

        mid = length * .5
        verify("exteriorFace", foot.covers(Point(point(mid, .015, 0)[:2])) and
               not foot.covers(Point(point(mid, -.015, 0)[:2])), row["id"])
        top = row["heightM"] * unit + .052
        verify("v9Height", abs(top - facade["roofV9"]) < 1e-9, row["id"])
        # Probe the roof independently of the facade mesh and its parapet.
        hit = cast(point(mid, .13, top + .024), point(mid, .13, top - .006),
                   "04 | Neighbourhood / " + row["heightEvidence"], {"porcelain", "terrace"})
        verify("roofOnFootprint", hit is not None and .011 < hit < .026, row["id"])

        style = row["style"]
        module, pane = window_module[style]
        rows = max(2, round((top - .442 - .09) / (.325 if style == "tower" else .35)))
        bays = max(2, round(length / module))
        row_pitch, bay_pitch = (top - .442 - .046) / rows, (length - .048) / bays
        for j in range(rows):
            for i in range(bays):
                u = .024 + (i + .25) * bay_pitch
                y = .442 + (j + .55) * row_pitch
                expected = "ifs-deep" if style == "tower" and (i + j * 2) % 7 == 0 else pane
                probe("upperWindowPane", point(u, -.09, y), point(u, .01, y), front, {expected}, .077)

        shops = max(1, round(length / 1.18))
        pitch = (length - .068) / shops
        for i in range(shops):
            centre = .034 + (i + .25) * pitch
            probe("shopPane", point(centre, -.11, .17), point(centre, .01, .17),
                  front, {"chunxi-display"}, .064)
            probe("collisionSill", point(centre, -.11, .034), point(centre, .01, .034),
                  shell, {"basalt"}, .055)
            if i % 3 == 1:
                probe("awning", point(centre, -.10, .52), point(centre, -.10, .40), front, {"glass"}, .074)
            verify("clearBelowOverhang", cast(point(centre, -.10, .20), point(centre, -.10, .001), shell) is None,
                   row["id"])
verify("windowAndShopProbeCounts", checks["upperWindowPane"] == summary["upperWindows"] and
       checks["shopPane"] == summary["shopBays"] and checks["collisionSill"] == summary["shopBays"])

street = report["chunxiNorthPaving"]
src_roads = records("roads")
for road in street["roadIds"]:
    verify("registeredRoad", road in src_roads, road)
for item in street["streetFurniture"]:
    x, z = item["xz"]
    y = item["footing"]
    probe("furnitureFooting", (x, z, y + .016), (x, z, y - .006), bases, None, .016)
    probe("pavementBelowFooting", (x, z, .073), (x, z, .010), paving, {"limestone"}, .042)

for layer in layers:
    layer_objects = [obj for obj in objects if obj.get("layer") == layer]
    verify("localMeshBounds", bool(layer_objects) and all(
        102 <= v[0] <= 134 and -10 <= -v[1] <= 22 and -.05 <= v[2] < 6
        for obj in layer_objects for v in obj.bound_box), layer)
    verify("texturedMeshUV", all(obj.data.uv_layers for obj in layer_objects if
           any(n.type == "TEX_IMAGE" for n in obj.active_material.node_tree.nodes)), layer)

for obj in objects:
    if obj.get("layer") != insets:
        continue
    for face in obj.data.polygons:
        x, negz, y = face.center
        probe("seatedPavingInset", (x, -negz, y + .002), (x, -negz, y - .005),
              paving, {"limestone"}, y + .002 - .031)

result = {"pass": True, "checks": dict(checks), "samples": sum(checks.values()),
          "scope": "Saved mesh consistency with v9 and the modeled facade, without independent survey claims."}
(output / "chunxi-north-audit.json").write_text(json.dumps(result, indent=2), encoding="utf8")
print(json.dumps(result))
