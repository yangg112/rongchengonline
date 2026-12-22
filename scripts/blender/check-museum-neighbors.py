"""Reopen the v9 city blend and probe the museum's southern and western neighbours."""
from collections import Counter
import json

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


deps = bpy.context.evaluated_depsgraph_get()
layers = {"04 | Museum neighbors", "04 | Museum trim", "03 | Streets"}
trees = [(o["layer"], o.active_material.name, BVHTree.FromObject(o, deps))
         for o in bpy.context.scene.objects if o.type == "MESH" and o.get("layer") in layers]
hits = Counter()


def first(label, origin, direction, lo, hi, expected, selected=layers):
    x, z, y = origin
    found = []
    for layer, key, tree in trees:
        if layer in selected:
            _, _, _, distance = tree.ray_cast(Vector((x, -z, y)), Vector(direction), hi+.001)
            if distance is not None:
                found.append((distance, key))
    distance, key = min(found, default=(float("inf"), None))
    if not lo <= distance <= hi or key not in expected:
        raise ValueError(f"{label} at {origin}: got {key} at {distance:.4f}, expected {expected} at {lo}..{hi}")
    hits[label] += 1


down = (0, 0, -1)
up = (0, 0, 1)
walls = {"04 | Museum neighbors"}
trim = {"04 | Museum trim"}
for x in (-16.95, -15.75, -14.55):
    for z in (14.83, 15.89, 17.12, 18.34):
        # OSM min_height=25, height=40 m. Allow the thin soffit trim only.
        first("bridgeUnderside", (x, z, .2), up, 2.219, 2.236, {"coal", "rail"})
        first("bridgeRoof", (x, z, 4.0), down, .104, .109, {"felt"}, trim)
    for i in range(13):
        # Unbroken stone on the route to the southern carriageway.
        first("underpass", (x, 12.55+.57*i, .37), down, .345, .348, {"sidewalk", "stone"})

for z in (14.9, 16.85, 18.47):
    for sign in (-1, 1):
        first("podiumFeet", (-15.75, z, -.002), (sign, 0, 0), 2.06, 2.27, {"smoke"}, walls)
        first("podiumFront", (-15.75, z, 1.08), (sign, 0, 0), 2.02, 2.27,
              {"ink", "smoke", "sill", "mirror", "limestone", "cladding"}, trim)

for x, top in ((-19.65, 14.6), (-11.8, 17.52)):
    first("towerHeight", (x, 16.6, top), down, .15, .17, {"felt"}, walls)
for z in (5.47, 6.13, 7.43, 8.19):
    first("pitchedRoof", (-34.79, z, 10), down, .39, .71, {"tiles", "sill"}, trim)
for z in (5.9, 6.74, 7.58):
    first("canopySupport", (-32.7, z, -.001), (-1, 0, 0), .09, .093, {"steel"}, walls)
    first("canopy", (-33., z, .09), up, .51, .72, {"mirror"}, trim)
print(json.dumps({"museumNeighbors": dict(hits), "rays": sum(hits.values())}))
