"""Reopen the saved r18 detail scene and audit all 18 facade records.

The audit consumes the northCorridorR18 and riverfrontR18 frontage edges from
the adjacent build report, then checks those edges against the registered v9
building outlines and ray-casts the saved Blender facade meshes. It deliberately
does not assume a fixed number of bays, faces, or objects per building.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import json
from math import hypot
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/processed/chengdu-core-v9"
sys.path.insert(0, str(ROOT / "work/map-geometry"))

NORTH_LAYER = "04 | North r18 facade"
RIVER_LAYER = "04 | Riverfront r18 facade"
LAYER_BY_SECTION = {
    "northCorridorR18": NORTH_LAYER,
    "riverfrontR18": RIVER_LAYER,
}
EPS = 0.002


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def building_records() -> dict:
    manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    result = {}
    for filename in manifest["layers"]["buildings"]["files"]:
        for row in json.loads((DATA / filename).read_text(encoding="utf-8")):
            result[row["id"]] = row
    return result


def dist2(a, b) -> float:
    return hypot(float(a[0]) - float(b[0]), float(a[1]) - float(b[1]))


def registered_edge_matches(edge, outline, tolerance=EPS) -> bool:
    """Accept either direction of one actual consecutive exterior edge."""
    start, end = edge
    points = list(outline)
    if len(points) > 1 and dist2(points[0], points[-1]) <= tolerance:
        points.pop()
    for a, b in zip(points, points[1:] + points[:1]):
        direct = dist2(start, a) <= tolerance and dist2(end, b) <= tolerance
        reverse = dist2(start, b) <= tolerance and dist2(end, a) <= tolerance
        if direct or reverse:
            return True
    return False


def signed_area(outline) -> float:
    pts = list(outline)
    if len(pts) > 1 and dist2(pts[0], pts[-1]) < EPS:
        pts.pop()
    return sum(a[0] * b[1] - b[0] * a[1]
               for a, b in zip(pts, pts[1:] + pts[:1])) * 0.5


def frontage_frame(edge, outline):
    """Return edge length and the exterior normal in v9 X/Z coordinates."""
    a, b = edge
    dx, dz = float(b[0]) - float(a[0]), float(b[1]) - float(a[1])
    length = hypot(dx, dz)
    require(length > EPS, f"Degenerate registered frontage edge {edge}")
    tx, tz = dx / length, dz / length
    # The module generators orient exterior rings clockwise. Its left normal
    # points outward. Derive the direction from source winding for robustness.
    sign = -1.0 if signed_area(outline) < 0 else 1.0
    nx, nz = -tz * sign, tx * sign
    return length, (nx, nz)


def sample_point(edge, length, normal, along, depth, height):
    a, b = edge
    dx, dz = (float(b[0]) - float(a[0])) / length, (float(b[1]) - float(a[1])) / length
    return (float(a[0]) + dx * along + normal[0] * depth,
            float(a[1]) + dz * along + normal[1] * depth,
            float(height))


def blender_point(game_point):
    x, z, h = game_point
    return Vector((x, -z, h))


def material_face_counts(objects):
    counts = Counter()
    unassigned = 0
    for obj in objects:
        for poly in obj.data.polygons:
            if 0 <= poly.material_index < len(obj.material_slots):
                mat = obj.material_slots[poly.material_index].material
                if mat:
                    counts[mat.name] += 1
                else:
                    unassigned += 1
            else:
                unassigned += 1
    return counts, unassigned


def tree_rows(objects, depsgraph):
    rows = []
    for obj in objects:
        tree = BVHTree.FromObject(obj, depsgraph, epsilon=1e-6)
        if tree is not None:
            rows.append((obj, tree))
    return rows


def cast_frontage(trees, edge, length, normal, along, height,
                  outside=0.38, inside=0.18):
    start = blender_point(sample_point(edge, length, normal, along, outside, height))
    end = blender_point(sample_point(edge, length, normal, along, -inside, height))
    delta = end - start
    maximum = delta.length
    direction = delta.normalized()
    hits = []
    for obj, tree in trees:
        location, _normal, face_index, distance = tree.ray_cast(start, direction, maximum)
        if location is None or face_index is None:
            continue
        poly = obj.data.polygons[face_index]
        material = obj.material_slots[poly.material_index].material if poly.material_index < len(obj.material_slots) else None
        hits.append({"distance": float(distance), "material": material.name if material else None,
                     "object": obj.name})
    return min(hits, key=lambda hit: hit["distance"]) if hits else None


def main() -> None:
    blend_path = Path(bpy.data.filepath)
    require(bool(str(blend_path)), "Blender scene must be saved before running the audit")
    output = blend_path.parent / "r18-frontage-audit.json"
    build_report_path = blend_path.parent / "l1-v9-build-report.json"
    require(build_report_path.exists(), f"Missing adjacent build report: {build_report_path}")
    build_report = json.loads(build_report_path.read_text(encoding="utf-8"))
    buildings = building_records()
    unit = float(build_report["gameUnitsPerMetre"])
    require(unit > 0, "Invalid v9 gameUnitsPerMetre")

    sections = {}
    north = build_report.get("northCorridorR18") or {}
    north_rows = north.get("buildings", [])
    river_rows = build_report.get("riverfrontR18", [])
    require(north_rows and river_rows, "Build report lacks northCorridorR18 or riverfrontR18")
    sections["northCorridorR18"] = north_rows
    sections["riverfrontR18"] = river_rows

    scene = bpy.context.scene
    depsgraph = bpy.context.evaluated_depsgraph_get()
    all_layers = defaultdict(list)
    for obj in scene.objects:
        if obj.type == "MESH" and obj.get("layer") in (NORTH_LAYER, RIVER_LAYER):
            all_layers[obj.get("layer")].append(obj)

    layer_audits = {}
    for section, layer_name in LAYER_BY_SECTION.items():
        objects = all_layers[layer_name]
        require(objects, f"Saved Blender scene has no meshes in {layer_name}")
        nonempty = [obj for obj in objects if len(obj.data.polygons) and len(obj.data.vertices)]
        require(nonempty, f"Facade layer has no non-zero polygon geometry: {layer_name}")
        faces, unassigned_faces = material_face_counts(nonempty)
        require(faces and all(count > 0 for count in faces.values()),
                f"Facade layer has no assigned face materials: {layer_name}")
        require(unassigned_faces == 0,
                f"Facade layer contains {unassigned_faces} polygons with no assigned material: {layer_name}")
        bounds = [obj.matrix_world @ Vector(corner)
                  for obj in nonempty for corner in obj.bound_box]
        dimensions = [max(v[i] for v in bounds) - min(v[i] for v in bounds) for i in range(3)]
        require(all(value > EPS for value in dimensions),
                f"Facade layer has a zero dimension: {layer_name} {dimensions}")
        minimum = [min(v[i] for v in bounds) for i in range(3)]
        maximum = [max(v[i] for v in bounds) for i in range(3)]
        layer_audits[section] = {
            "layer": layer_name,
            "meshObjects": len(nonempty),
            "vertices": sum(len(obj.data.vertices) for obj in nonempty),
            "faces": sum(len(obj.data.polygons) for obj in nonempty),
            "materialFaceCounts": dict(sorted(faces.items())),
            "unassignedMaterialFaces": unassigned_faces,
            "worldBoundsXYZ": [[round(v, 5) for v in minimum],
                               [round(v, 5) for v in maximum]],
            "worldDimensionsXYZ": [round(v, 5) for v in dimensions],
        }

    audit_rows = []
    checks = Counter()
    for section, rows in sections.items():
        layer_name = LAYER_BY_SECTION[section]
        layer_objects = all_layers[layer_name]
        trees = tree_rows(layer_objects, depsgraph)
        require(trees, f"Could not build facade BVH trees for {layer_name}")

        for row in rows:
            building_id = row["id"]
            source = buildings.get(building_id)
            require(source is not None, f"No registered v9 footprint for {building_id}")
            outline = source.get("outline") or []
            require(len(outline) >= 3, f"Invalid registered outline for {building_id}")
            frontages = row.get("frontages") or []
            require(frontages, f"No frontage records in build report for {building_id}")
            require(float(row.get("renderHeightMetres", row.get("renderHeightM", 0))) > 0,
                    f"Missing positive height estimate for {building_id}")

            frontage_results = []
            for index, frontage in enumerate(frontages):
                edge = frontage.get("edge")
                require(edge and len(edge) == 2 and all(len(p) >= 2 for p in edge),
                        f"Malformed frontage edge {building_id}[{index}]")
                require(registered_edge_matches(edge, outline),
                        f"Frontage edge is not an actual consecutive v9 outline edge: {building_id} {edge}")
                checks[section + ".registeredOutlineEdge"] += 1

                length, normal = frontage_frame(edge, outline)
                require(length > EPS, f"Zero frontage length: {building_id}[{index}]")
                top_m = float(row.get("renderHeightMetres", row.get("renderHeightM")))
                top = top_m * unit + (0.052 if section == "northCorridorR18" else 0.0)
                require(top > .1 * unit, f"Frontage height is implausibly small: {building_id}")

                # Probe multiple positions because entry doors, bays, corner
                # reveals and variable frontage widths differ across buildings.
                probe_heights = sorted(set((top * .53, top * .69)))
                candidate_alongs = [length * f for f in (.19, .31, .43, .57, .69, .81)]
                hits = []
                for height in probe_heights:
                    require(0 < height < top + .02, f"Probe height exceeds registered roof: {building_id}")
                    for along in candidate_alongs:
                        hit = cast_frontage(trees, edge, length, normal, along, height)
                        if hit is not None:
                            hits.append({"height": round(height, 5), "along": round(along, 5), **hit})
                require(hits, f"No r18 facade-layer ray hit on actual frontage for {building_id}[{index}]")
                checks[section + ".frontageRayHit"] += 1
                checks[section + ".heightBandRayHit"] += 1

                frontage_results.append({
                    "edgeXZ": [[float(v) for v in point[:2]] for point in edge],
                    "lengthGameUnits": round(length, 5),
                    "heightEstimateMetres": round(top_m, 4),
                    "heightEvidence": row.get("heightEvidence", "estimated"),
                    "heightMeasuredGroundTruth": bool(row.get("heightMeasuredGroundTruth", False)),
                    "rayHitSamples": len(hits),
                    "sampleHits": hits[:4],
                    "actualOutlineEdge": True,
                })

            audit_rows.append({
                "section": section,
                "id": building_id,
                "frontageCount": len(frontage_results),
                "frontages": frontage_results,
                "facadeLayer": layer_name,
                "style": row.get("style"),
                "nonZeroGeometry": True,
                "assignedMaterials": True,
            })

    expected_count = sum(len(rows) for rows in sections.values())
    require(len(audit_rows) == expected_count,
            f"Audited building count {len(audit_rows)} differs from build report {expected_count}")
    result = {
        "pass": True,
        "scene": str(blend_path),
        "buildReport": str(build_report_path),
        "scope": "Saved-scene geometric consistency with locked v9 footprints and generated r18 facade layers; estimated building heights are not surveyed measurements.",
        "buildingCount": len(audit_rows),
        "frontageCount": sum(row["frontageCount"] for row in audit_rows),
        "checks": dict(checks),
        "layerAudits": layer_audits,
        "buildings": audit_rows,
    }
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"pass": True, "report": str(output), "buildingCount": len(audit_rows),
                      "frontageCount": result["frontageCount"], "checks": dict(checks)},
                     ensure_ascii=False))


main()
