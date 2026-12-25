"""Verify the visible grade and paving in the saved north corridor model."""

import json
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

out = Path(bpy.data.filepath).parent
build = json.loads((out/"l1-v9-build-report.json").read_bytes())
graphs = []
deps = bpy.context.evaluated_depsgraph_get()
for obj in bpy.context.scene.objects:
    if (obj.type == "MESH" and obj["layer"][:2] in ("01", "03", "05", "06")):
        graphs.append((obj, BVHTree.FromObject(obj,deps), obj.matrix_world.inverted()))


def floor(x,z):
    origin = Vector((x,-z,.1))
    hits = []
    for obj, tree, inv in graphs:
        hit, normal, _, _ = tree.ray_cast(inv @ origin,inv.to_3x3() @ Vector((0,0,-1)))
        if hit is not None:
            hits.append(((obj.matrix_world @ hit).z, normal.z, obj["layer"], obj.active_material.name))
    return max(hits)


max_drop = 0
for x in (-.91,-.45,0,.45,.91):
    # Five paths across the core at close spacing, including the old cliff
    # at the junction with the arterial. Read geometry, not the nav grid.
    heights = []
    for j in range(181):
        z = -6.6-j*.01
        y, normal, layer, material = floor(x,z)
        assert normal>.985 and .0198<=y<=.0672, (x,z,y,layer,material)
        heights.append(y)
    assert abs(heights[0]-.067)<.0002
    assert abs(heights[-1]-.020)<.0002
    max_drop = max(max_drop,*(abs(p-q) for p,q in zip(heights,heights[1:])))
    assert max_drop<.0025, (x,max_drop)
    assert all(q<=p+.0003 for p,q in zip(heights,heights[1:])), (x,heights)

assert abs(floor(2.0,-7.35)[0]-.067)<.0002
assert abs(floor(-2.0,-7.35)[0]-.067)<.0002
inlay = build["scienceForecourtInlay"]
for x,z,material in [(-.54,-18.0,"basalt"),(.1,-19.22,"basalt"),(.1,-19.00,"paving")]:
    y,_,layer,actual = floor(x,z)
    assert abs(y-inlay["height"])<.0002 and actual==material and layer.startswith("06"), (x,z,y,layer,actual)
report = {"pass":True,"crossSections":5,"samples":905,
          "maxRiseOrDropPerLocalCentimetre":round(max_drop,7),"scienceInlay":inlay}
(out/"r21-north-access-audit.json").write_text(json.dumps(report,indent=2),encoding="utf8")
print(report)
