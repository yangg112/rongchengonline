"""Audit the L2 Taikoo Li street frontage in a saved v9 Blender scene.

This check intentionally validates the authored detail scene only. Runtime
streaming uses the two audited v9 blocks, so the independent review GLB is not
registered here and cannot create a duplicate layer in the browser.
"""
from collections import Counter
import json
from math import dist
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "work/map-geometry"))
from shapely import orient_polygons
from shapely.geometry import Point, Polygon

SOURCE = ROOT / "data/processed/chengdu-core-v9"
MANIFEST = json.loads((SOURCE / "manifest.json").read_bytes())
TARGETS = {
    "building-202753130-0-1099",
    "building-202753130-0-1102",
    "building-202753130-0-1104",
    "building-5828451530-0-6",
}
EXPECTED_STYLES = {"tile", "glass", "courtyard"}
checks = Counter()

def verify(name, condition, context=""):
    if not condition:
        raise ValueError(f"Taikoo v9 {name} failed after {checks[name]} checks. {context}")
    checks[name] += 1


def ray(tree, start, end):
    start = Vector((start[0], -start[1], start[2]))
    end = Vector((end[0], -end[1], end[2]))
    delta = end - start
    return tree.ray_cast(start, delta.normalized(), delta.length)[3]

output = Path(bpy.data.filepath).parent
report = json.loads((output / "l1-v9-build-report.json").read_bytes())
rows = report["taikooStreet"]["buildings"]
verify("targetFootprints", len(rows) == len(TARGETS) and {row["id"] for row in rows} == TARGETS)
source = {b["id"]: b for name in MANIFEST["layers"]["buildings"]["files"]
          for b in json.loads((SOURCE / name).read_bytes()) if b["id"] in TARGETS}

layers = Counter()
objects = []
for obj in bpy.context.scene.objects:
    if obj.type != "MESH":
        continue
    layer = str(obj.get("layer", ""))
    if layer.startswith("04 | Taikoo Li "):
        layers[layer] += 1
        objects.append(obj)
shell = "04 | Taikoo Li shell"
frontage = "04 | Taikoo Li shopfronts"
roofs = "04 | Taikoo Li roofs"
verify("meshLayers", {shell, frontage, roofs} == set(layers))
depsgraph = bpy.context.evaluated_depsgraph_get()
trees = {(obj["layer"], obj.active_material.name): BVHTree.FromObject(obj, depsgraph) for obj in objects}

for row in rows:
    key = row["id"]
    record = source[key]
    foot = orient_polygons(Polygon(record["outline"], record.get("holes", [])), exterior_cw=True)
    verify("sourceOutline", foot.equals(Polygon(row["footprint"], record.get("holes", []))), key)
    height = row["estimatedHeightMetres"]
    verify("heightEvidence", record["height"]["evidence"] == row["heightEvidence"] == "estimated"
           and record["height"]["renderHeightM"] == height and 9 <= height <= 13, key)
    verify("facadeTypes", row["style"] in EXPECTED_STYLES and row["storeys"] in (2, 3), key)
    roof = row["roof"]
    verify("roofPitchEvidence", row["style"] == "glass" or (
        roof["tileRibs"] > 0 and roof["eaveProjection"] > 0 and roof["ridgeRun"] > 0), key)
    x, z = row["interiorSamples"][0]
    verify("interiorFootprint", foot.contains(Point(x,z)), key)
    verify("structuralPlinth", ray(trees[(shell, "coalbrick")], (x,z,.060), (x,z,.015)) is not None, key)
    verify("roofOverFootprint", any(ray(tree, (x,z,roof["peak"]+.005), (x,z,roof["peak"]-.35))
           is not None for (layer, _), tree in trees.items() if layer == roofs), key)
    bounds = list(foot.exterior.coords)
    segments = set(zip(bounds,bounds[1:]))
    verify("frontages", row["streetEdges"] and row["storefronts"], key)
    for start,end in row["streetEdges"]:
        verify("registeredFacadeEdge", (tuple(start),tuple(end)) in segments, key)
    for probe in row["storefronts"]:
        start, pane, interior = (tuple(probe[name]) for name in ("walkup","pane","inside"))
        y = probe["sampleHeight"]
        hit = ray(trees[(frontage,"taikoo-clear")], (*start,y), (*interior,y))
        verify("storefrontPane", hit is not None and abs(hit - dist(start,pane)) < .001, key)
        hit = ray(trees[(shell,"coalbrick")], (*start,.034), (*interior,.034))
        verify("storefrontSill", hit is not None and abs(hit - dist(start,pane)) < .001, key)
        verify("outdoorWalkup", not foot.covers(Point(start)) and foot.contains(Point(interior)), key)

# Authored frontage objects carry UVs for the programmatic material layers.
for obj in objects:
    material = obj.active_material
    if material and any(node.type == "TEX_IMAGE" for node in material.node_tree.nodes):
        verify("texturedMeshUV", obj.data.uv_layers.active is not None, obj.name)

# Verify the detail envelope is close to the registered footprint envelope.
mins = Vector((1e9, 1e9, 1e9))
maxs = Vector((-1e9, -1e9, -1e9))
for obj in objects:
    for corner in obj.bound_box:
        point = obj.matrix_world @ Vector(corner)
        mins.x, mins.y, mins.z = min(mins.x, point.x), min(mins.y, point.y), min(mins.z, point.z)
        maxs.x, maxs.y, maxs.z = max(maxs.x, point.x), max(maxs.y, point.y), max(maxs.z, point.z)
footprints = [Polygon(row["footprint"]) for row in rows]
window = [min(f.bounds[0] for f in footprints),min(f.bounds[1] for f in footprints),
          max(f.bounds[2] for f in footprints),max(f.bounds[3] for f in footprints)]
for actual, expected in zip((mins.x,-maxs.y,maxs.x,-mins.y),window):
    verify("envelopeWithinEaves", abs(actual-expected) < .18)

result = {
    "pass": True,
    "scene": Path(bpy.data.filepath).name,
    "targetBuildings": sorted(TARGETS),
    "rows": len(rows),
    "layers": dict(sorted(layers.items())),
    "checks": dict(checks),
    "samples": sum(checks.values()),
    "envelopeXYZ": [list(mins), list(maxs)],
    "styles": sorted({row["style"] for row in rows}),
    "estimatedHeightsMetres": {row["id"]: row["estimatedHeightMetres"] for row in rows},
    "reviewOnly": True,
    "runtimeChunks": ["block-5-2", "block-6-2"],
    "sourceNote": "v9 registered footprints; facade, roof slope and heights are estimated from private visual references",
}
(output / "taikoo-v9-audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
print(json.dumps(result, ensure_ascii=False))
