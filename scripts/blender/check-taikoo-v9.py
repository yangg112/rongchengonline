"""Audit the L2 Taikoo Li street frontage in a saved v9 Blender scene.

This check intentionally validates the authored detail scene only. Runtime
streaming uses the two audited v9 blocks, so the independent review GLB is not
registered here and cannot create a duplicate layer in the browser.
"""
from collections import Counter
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
TARGETS = {
    "building-202753130-0-1099",
    "building-202753130-0-1102",
    "building-202753130-0-1104",
    "building-5828451530-0-6",
}
EXPECTED_STYLES = {"tile", "glass", "courtyard"}

def fail(message):
    raise ValueError("Taikoo v9 audit failed: " + message)

output = Path(bpy.data.filepath).parent
build_report = output / "l1-v9-build-report.json"
if not build_report.exists():
    fail(f"missing build report {build_report}")
report = json.loads(build_report.read_text(encoding="utf8"))
street = report.get("taikooStreet")
if not street:
    fail("saved scene has no taikooStreet report")
rows = street.get("buildings", [])
if {row.get("id") for row in rows} != TARGETS:
    fail(f"target set mismatch: {[row.get('id') for row in rows]}")
if len(rows) != 4:
    fail(f"expected four authored frontages, got {len(rows)}")

layers = Counter()
objects = []
for obj in bpy.context.scene.objects:
    if obj.type != "MESH":
        continue
    layer = str(obj.get("layer", ""))
    if layer.startswith("04 | Taikoo Li "):
        layers[layer] += 1
        objects.append(obj)
if not objects:
    fail("no Taikoo Li mesh layers in saved scene")
required_layers = {"04 | Taikoo Li shell", "04 | Taikoo Li shopfronts", "04 | Taikoo Li roofs"}
if not required_layers.issubset(layers):
    fail(f"missing authored layers: {sorted(required_layers - set(layers))}")

for row in rows:
    key = row["id"]
    if row.get("source") != "v9 footprint and private visual reference, facade details estimated":
        fail(f"unexpected evidence declaration for {key}")
    if row.get("style") not in EXPECTED_STYLES:
        fail(f"unexpected style {row.get('style')} for {key}")
    height = float(row.get("estimatedHeightMetres", 0))
    if not (9.0 <= height <= 13.0):
        fail(f"Taikoo Li height outside 9-13m range: {key}={height}")
    roof = row.get("roof") or {}
    if row["style"] != "glass" and roof.get("tileRibs", 0) <= 0:
        fail(f"pitched roof has no tile ribs: {key}")
    if row["style"] != "glass" and roof.get("eaveProjection", 0) <= 0:
        fail(f"pitched roof has no eave projection: {key}")
    if len(row.get("streetEdges", [])) == 0 or len(row.get("storefronts", [])) == 0:
        fail(f"frontage/shop probes missing: {key}")

# Authored frontage objects carry UVs for the programmatic material layers.
textured_without_uv = []
for obj in objects:
    material = obj.active_material
    if material and any(node.type == "TEX_IMAGE" for node in material.node_tree.nodes):
        if not obj.data.uv_layers:
            textured_without_uv.append(obj.name)
if textured_without_uv:
    fail("textured meshes without UVs: " + ", ".join(textured_without_uv[:8]))

# Verify the detail envelope is close to the registered footprint envelope.
mins = Vector((1e9, 1e9, 1e9))
maxs = Vector((-1e9, -1e9, -1e9))
for obj in objects:
    for corner in obj.bound_box:
        point = obj.matrix_world @ Vector(corner)
        mins.x, mins.y, mins.z = min(mins.x, point.x), min(mins.y, point.y), min(mins.z, point.z)
        maxs.x, maxs.y, maxs.z = max(maxs.x, point.x), max(maxs.y, point.y), max(maxs.z, point.z)
if mins.x > 175.0 or maxs.x < 164.0 or -maxs.y > 48.0 or -mins.y < 36.0:
    fail(f"unexpected Taikoo detail envelope: {list(mins)}..{list(maxs)}")

result = {
    "pass": True,
    "scene": str(Path(bpy.data.filepath).resolve().relative_to(ROOT)).replace("\\", "/"),
    "targetBuildings": sorted(TARGETS),
    "rows": len(rows),
    "layers": dict(sorted(layers.items())),
    "envelopeXYZ": [list(mins), list(maxs)],
    "styles": sorted({row["style"] for row in rows}),
    "estimatedHeightsMetres": {row["id"]: row["estimatedHeightMetres"] for row in rows},
    "reviewOnly": True,
    "runtimeChunks": ["block-5-2", "block-6-2"],
    "sourceNote": "v9 registered footprints; facade, roof slope and heights are estimated from private visual references",
}
(output / "taikoo-v9-audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
print(json.dumps(result, ensure_ascii=False))
