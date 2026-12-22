"""Run in Blender on the saved city .blend, independently of the builder."""
from collections import Counter
import json

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


deps = bpy.context.evaluated_depsgraph_get()
pieces = [obj for obj in bpy.context.scene.objects
          if obj.type == "MESH" and obj.get("layer") == "04 | Chengdu Museum"]
trees = {obj.active_material.name: BVHTree.FromObject(obj, deps) for obj in pieces}
hits = Counter()


def probe(label, start, end, expected, near, far):
    def point(x, z, y):
        return Vector((x, -z, y))

    ray = point(*end) - point(*start)
    candidates = [(tree.ray_cast(point(*start), ray.normalized(), ray.length)[3], material)
                  for material, tree in trees.items()]
    distance, key = min(((t, name) for t, name in candidates if t is not None),
                        default=(float("inf"), None))
    if not (near <= distance <= far and key in expected):
        raise ValueError(f"{label} from {start}: {key} at {distance}, expected {expected} at {near}..{far}")
    hits[label] += 1


# The same three absolute coordinates used by the city checker. No screen,
# frame or thin cap is allowed in front of the recessed glass.
for z in (3.22, 4.12, 5.28):
    probe("glass", (-18.24, z, 1.05), (-19.41, z, 1.05),
          {"mirror", "smoke", "atrium", "steel", "ink"}, .92, 1.17)
for z in (-4.55, -2.34, -.92, 8.48, 9.52):
    probe("eastScreen", (-18.23, z, 1.35), (-19., z, 1.35),
          {"screen", "dust", "bronze", "fold", "smoke", "mirror", "ink", "sash"}, .085, .41)
for z in (3.24, 4.46, 5.68):
    probe("doors", (-18.24, z, .431), (-19.41, z, .431),
          {"steel", "mirror", "atrium"}, .87, 1.08)
for i in range(10):
    # Independent profiles on both sides of the entry. Allow for the small
    # rotation of the survey polygon relative to the city X axis.
    for z in (3., 5.):
        x = -18.5+.15*(z+5.51)/15.5-(i+.5)*.036
        distance = .23-(i+1)*.0158
        probe("steps", (x, z, .23), (x, z, -.01), {"wornstep"}, distance-.001, distance+.001)
for x in (-22.79, -21.36, -19.92):
    for y in (.47, 1.27, 2.03, 2.73, 3.47, 4.24):
        probe("southFolds", (x, 10.35, y), (x, 9.91, y),
              {"fold", "screen", "bronze", "weathered", "sash"}, .11, .355)
for z in (5.43, 5.99, 6.55, 7.11, 7.67, 8.23, 8.79):
    probe("rooflights", (-20.5, z, 5.), (-20.5, z, 4.51), {"mirror", "steel"}, .22, .38)
for z in (-4.5, 2.8, 4.7, 8.95):
    probe("foundation", (-18.25, z, -.002), (-19., z, -.002),
          {"limestone", "basalt"}, .08, .28)
for i in range(12):
    # Check both the rounded stone tops and the actual contact below the
    # public paving. A cap hanging above the path must fail even at distance.
    u = 12.05 + i*.288
    x, z = -18.5 + .15*u/15.5 + .093, -5.51 + u - .001
    probe("stoneCaps", (x, z, .11), (x, z, 0), {"limestone"}, .051, .054)
    probe("stoneBases", (x, z, 0), (x, z, .012), {"basalt"}, .0055, .0065)
apron = next(obj for obj in bpy.context.scene.objects
             if obj.type == "MESH" and obj.get("layer") == "03 | Streets" and obj.active_material.name == "stone")
street = BVHTree.FromObject(apron, deps)
for x, z in ((-18.17, 3.2), (-18.24, 4.7), (-17.85, 5.1), (-18.22, 8.9)):
    surface = street.ray_cast(Vector((x, -z, .1)), Vector((0, 0, -1)), .1)[0]
    if surface is None or abs(surface.z-.008) > .0002:
        raise ValueError(f"Entry apron at {x}, {z} is missing or disconnected from the first step.")
    hits["apron"] += 1
print(json.dumps({"chengduMuseum": dict(hits), "rays": sum(hits.values())}))
