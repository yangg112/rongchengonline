"""Check saved r19 riverbank meshes against the actual v9 scene surfaces."""
from collections import defaultdict
import json
from math import dist
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/"work/map-geometry"),str(Path(__file__).parent)]
from shapely import union_all
from shapely.geometry import Polygon
from r19_riverfront_public import LAYER, WINDOW

out = Path(bpy.data.filepath).parent
report = json.loads((out/"l1-v9-build-report.json").read_bytes())["r19RiverfrontPublic"]
region = WINDOW.buffer(12)
min_x,min_z,max_x,max_z = region.bounds
geometry = defaultdict(list)
visible_paving = []
for obj in bpy.context.scene.objects:
    if obj.type != "MESH":
        continue
    group = obj["layer"]
    if group == LAYER:
        category = "details"
    elif group.startswith("02"):
        category = "water"
    elif group.startswith("03"):
        category = "roadAndBridge"
    else:
        continue
    # Meshes emitted by Model use baked coordinates. Read world positions
    # from the saved file anyway so a future object transform is caught.
    vertices = [tuple(obj.matrix_world @ v.co) for v in obj.data.vertices]
    for face in obj.data.polygons:
        points = [vertices[i] for i in face.vertices]
        xs,zs = zip(*[(x,-z) for x,z,_ in points])
        if max(xs)<min_x or min(xs)>max_x or max(zs)<min_z or min(zs)>max_z:
            continue
        poly = Polygon(zip(xs,zs))
        if poly.area <= 1e-9 or not poly.is_valid:
            continue
        geometry[category].append(poly)
        if category == "details" and obj.active_material.name == "paving":
            visible_paving.append(points)

details = union_all(geometry["details"])
if details.is_empty or not visible_paving:
    raise ValueError("No saved r19 bank geometry")
data = ROOT/"data/processed/chengdu-core-v9"
manifest = json.loads((data/"manifest.json").read_bytes())
for filename in manifest["layers"]["buildings"]["files"]:
    for building in json.loads((data/filename).read_bytes()):
        shape = Polygon(building["outline"],building.get("holes",[]))
        if shape.intersects(region):
            geometry["building"].append(shape if shape.is_valid else shape.buffer(0))
overlaps = {key: details.intersection(union_all(geometry[key])).area
            for key in ("water","roadAndBridge","building")}
if any(area > 1e-7 for area in overlaps.values()):
    raise ValueError(f"Saved riverfront meshes intersect mapped surfaces: {overlaps}")

vertices, faces = [], []
for face in visible_paving:
    start = len(vertices)
    vertices.extend(face)
    faces.append(tuple(range(start,len(vertices))))
tree = BVHTree.FromPolygons(vertices,faces)
centres = report["postCentres"] + [row["centre"] for row in report["furniture"]]
heights = [tree.ray_cast(Vector((x,-z,1)),Vector((0,0,-1)))[0] for x,z in centres]
if not centres or any(hit is None or abs(hit.z-report["pavingTop"])>1e-5 for hit in heights):
    misses = [xy for xy,hit in zip(centres,heights) if hit is None or abs(hit.z-report["pavingTop"])>1e-5]
    raise ValueError(f"No paving contact underneath saved riverbank assets: {misses}")
furniture = report["furniture"]
if {row["kind"] for row in furniture} != {"bench","lamp","planter"}:
    raise ValueError("The r19 sample must contain verified seats, lamps and planting")
if max(dist(x["centre"],y["centre"]) for x in furniture for y in furniture) < 20:
    raise ValueError("Check street furniture coverage along the riverbank")
result = {"pass": True, "overlapGameUnitsSquared": overlaps,
          "pavingContacts": {"railPosts": len(report["postCentres"]), "furniture": len(furniture)}}
(out/"r19-riverbank-audit.json").write_text(json.dumps(result, indent=2),encoding="utf-8")
print(json.dumps(result))
