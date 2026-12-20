"""Check the saved scene against v9, independently of the generator's feature counters."""
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"work/map-geometry"))
from shapely.geometry import Polygon, LineString

DATA = ROOT/"data/processed/chengdu-core-v9"
OUT = Path(bpy.data.filepath).parent
manifest = json.loads((DATA/"manifest.json").read_bytes())
scene = bpy.context.scene
depsgraph = bpy.context.evaluated_depsgraph_get()
groups = defaultdict(list)
for obj in scene.objects:
    if obj.type == "MESH":
        if obj.data.uv_layers or not obj.active_material:
            raise ValueError("Expect procedural L1 materials with no image UVs")
        if not all(math.isfinite(c) for pt in obj.bound_box for c in pt):
            raise ValueError(obj.name)
        group = obj["layer"][:2]
        probe = (BVHTree.FromObject(obj, depsgraph), obj.matrix_world.inverted())
        groups[group].append(probe)
        # Do not let tree crowns, pond edges, or stone plinths satisfy a roof check.
        if group in ("08", "09") and obj.active_material.name in ("tiles", "slate", "coal"):
            groups[group+"-roof"].append(probe)
if any(image.source == "FILE" and image.filepath for image in bpy.data.images):
    raise ValueError("Unexpected image in review model")


def layer(name):
    return [b for f in manifest["layers"][name]["files"] for b in json.loads((DATA/f).read_bytes())]


def hit(group, x, z, floor=0):
    origin = Vector((x, -z, 55))
    for tree, inv in groups[group]:
        p = tree.ray_cast(inv @ origin, inv.to_3x3() @ Vector((0,0,-1)))[0]
        if p is not None and p.z >= floor:
            return True
    return False


def geom(item):
    return Polygon(item["outline"], item["holes"]).buffer(0)


checks = {}
def count(name, values):
    outcome = list(values)
    checks[name] = {"hits": sum(outcome), "samples": len(outcome)}
    if not outcome or not all(outcome):
        print("MISMATCH", name, checks[name], [i for i,v in enumerate(outcome) if not v][:10])


def samples(items, group):
    for b in items:
        line = LineString(b["centerline"])
        for i in range(1, 10):
            p = line.interpolate(i/10, normalized=True)
            yield hit(group, p.x, p.y)


count("roadCentreline", samples(layer("roads"), "03"))
count("elevatedSegments", (hit("03", *LineString(b["centerline"]).interpolate(.5, normalized=True).coords[0], .30)
                           for b in layer("roads") if b["grade"] == "bridge"))
count("riverCentreline", samples(layer("rivers"), "02"))
count("bridgeDeck", (hit("03", *b["position"], .30) for b in layer("bridges")))
count("waterPolygons", (hit("02", *geom(b).representative_point().coords[0]) for b in layer("waterAreas")))
count("parkPolygons", (hit("01", *geom(b).representative_point().coords[0], .010) for b in layer("parks")))
footprints = {b["id"]: geom(b) for b in layer("buildings")}
areas = {b["id"]: geom(b) for b in layer("districts")+layer("openSpaces")}
for area, group in [("kuanzhai","08"),("renmin-park","09")]:
    probes = []
    for g in footprints.values():
        if areas[area].covers(g.representative_point()):
            probes.extend(hit(group+"-roof",*g.exterior.interpolate(t/10,normalized=True).coords[0],.20)
                          for t in range(1,10))
    count(area+"Roof", probes)
for label, group, p in [("sports-centre","07",footprints["sports-center"]),
                        ("museum","06",footprints["science-museum-main"]),
                        ("plaza","05",areas["tianfu-square"])]:
    edge = p.buffer(-.10).exterior
    count(label, (hit(group,*edge.interpolate(i/128, normalized=True).coords[0], .06) for i in range(128)))

# Verify that actual camera projection is north-up and coincides with the intended review frame.
views = json.loads((OUT/"l1-v9-build-report.json").read_bytes())["views"]
errors = []
for view in ("orthographic", "city-plan"):
    v = views[view]
    camera = scene.objects["Review | "+view]
    cx, cz = v["targetXZ"]
    w, h = v["pixels"]
    scene.render.resolution_x, scene.render.resolution_y = w,h
    for b in layer("landmarks"):
        x,z = b["position"]
        projected = world_to_camera_view(scene,camera,Vector((x,-z,0)))
        errors.append(math.dist((projected.x*w, (1-projected.y)*h),
                                (w/2+(x-cx)*w/v["width"],h/2+(z-cz)*w/v["width"])))
result = {"rayHits":checks, "maxCameraRegistrationErrorPx":round(max(errors),5),
          "blendSha256":hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
          "manifestSha256":hashlib.sha256((DATA/"manifest.json").read_bytes()).hexdigest(),
          "source":"v9 model consistency only; no independent survey or image accuracy inferred"}
result["pass"] = max(errors)<.1 and all(row["hits"]==row["samples"]>0 for row in checks.values())
print(json.dumps(result,indent=2))
(OUT/"orthographic-audit.json").write_text(json.dumps(result,indent=2), encoding="utf8")
if not result["pass"]:
    raise ValueError("Check the mismatched samples before exporting")
