"""Add an isolated East River-front detail study to an existing v9 Blender scene.

Run with Blender 5.2, for example
  blender -b outputs/chengdu-v9-detail-r13north/chengdu-v9-detail.blend \
    -P scripts/blender/build-chengdu-riverfront-r14.py -- \
    --output outputs/chengdu-v9-riverfront-r14/chengdu-v9-riverfront-r14.blend

Only mapped v9 OSM water, path and bridge geometry are used. Heights and
materials for coping, paving and safety rails are visual estimates.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/processed/chengdu-core-v9"
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--deps", type=Path, default=ROOT / "work/map-geometry")
parser.add_argument("--output", type=Path, default=ROOT / "outputs/chengdu-v9-riverfront-r14/chengdu-v9-riverfront-r14.blend")
parser.add_argument("--report", type=Path)
parser.add_argument("--render-dir", type=Path)
parser.add_argument("--no-render", action="store_true")
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
sys.path.insert(0, str((ROOT / args.deps).resolve()))
from shapely import constrained_delaunay_triangles, union_all
from shapely.ops import linemerge
from shapely.geometry import LineString, Point, Polygon, box


# v9 plan coordinates, east = +X and south = +Z. Blender's horizontal Y is -Z.
SCOPE = box(156.0, 79.0, 229.0, 204.0)
WALK_WIDTH = 0.52
RIVER_CLEARANCE = 0.18
BRIDGE_NAMES = {"东门桥", "合江桥", "九眼桥"}
BRIDGE_ROAD_WIDTHS = {"primary": 1.52, "secondary": 1.25, "tertiary": 1.02,
                      "minor": 0.80, "service": 0.53, "path": 0.27}


def read_layer(name):
    spec = json.loads((DATA / "manifest.json").read_bytes())["layers"][name]
    return [item for filename in spec["files"] for item in json.loads((DATA / filename).read_bytes())]


def polygon_parts(geometry):
    if geometry.is_empty:
        return
    if geometry.geom_type == "Polygon":
        yield geometry
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from polygon_parts(part)


def line_parts(geometry):
    if geometry.is_empty:
        return
    if geometry.geom_type == "LineString":
        if len(geometry.coords) >= 2 and geometry.length > 1e-5:
            yield geometry
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from line_parts(part)


def material(name, hex_color, roughness=0.78, metallic=0.0):
    found = bpy.data.materials.get(name)
    if found:
        return found
    color = tuple(int(hex_color[i:i + 2], 16) / 255 for i in (0, 2, 4))
    found = bpy.data.materials.new(name)
    found.diffuse_color = (*color, 1)
    found.use_nodes = True
    shader = next((node for node in found.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
    if shader is None:
        shader = found.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
        output = next((node for node in found.node_tree.nodes if node.type == "OUTPUT_MATERIAL"), None)
        if output is None:
            output = found.node_tree.nodes.new("ShaderNodeOutputMaterial")
        found.node_tree.links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    return found


class MeshBatch:
    """Batch polygon surfaces and simple solid details by material."""
    def __init__(self):
        self.geometry = defaultdict(lambda: ([], []))

    @staticmethod
    def blender_point(x, z, h):
        return (float(x), -float(z), float(h))

    def surface(self, name, geometry, elevation, mat):
        vertices, faces = self.geometry[name, mat]
        for polygon in polygon_parts(geometry):
            for triangle in constrained_delaunay_triangles(polygon).geoms:
                ring = list(triangle.exterior.coords)[:-1]
                if len(ring) < 3:
                    continue
                start = len(vertices)
                vertices.extend(self.blender_point(x, z, elevation) for x, z in ring)
                faces.append(tuple(range(start, len(vertices))))

    def solid(self, name, geometry, bottom, top, mat):
        vertices, faces = self.geometry[name, mat]
        for polygon in polygon_parts(geometry):
            for triangle in constrained_delaunay_triangles(polygon).geoms:
                ring = list(triangle.exterior.coords)[:-1]
                if len(ring) < 3:
                    continue
                start = len(vertices)
                vertices.extend(self.blender_point(x, z, top) for x, z in ring)
                faces.append(tuple(range(start, len(vertices))))
            for ring in (polygon.exterior, *polygon.interiors):
                points = list(ring.coords)
                for a, b in zip(points, points[1:]):
                    start = len(vertices)
                    vertices.extend((self.blender_point(*a, bottom), self.blender_point(*b, bottom),
                                     self.blender_point(*b, top), self.blender_point(*a, top)))
                    faces.append((start, start + 1, start + 2, start + 3))

    def emit(self, collection):
        created = []
        for (name, mat_name), (vertices, faces) in self.geometry.items():
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(vertices, [], faces)
            mat = material(*mat_name)
            mesh.materials.append(mat)
            mesh.update()
            obj = bpy.data.objects.new(name, mesh)
            collection.objects.link(obj)
            obj["source"] = "v9 OSM derived geometry; material/vertical details estimated"
            obj["v9Layer"] = name
            # Keep the module in the shared street collision layer so the
            # runtime exporter can sample its mapped paving and bridge decks.
            obj["layer"] = "03 | Riverfront / " + name
            created.append(obj)
        return created


def read_geometry():
    water = []
    for item in read_layer("waterAreas"):
        poly = Polygon(item["outline"], item.get("holes", []))
        if poly.is_valid and poly.intersects(SCOPE):
            water.append(poly.intersection(SCOPE))
    channel = union_all(water)

    roads = read_layer("roads")
    selected_paths = []
    bridge_roads = []
    for feature in roads:
        name = feature.get("name", "")
        line = LineString(feature["centerline"])
        if not line.intersects(SCOPE):
            continue
        clipped = line.intersection(SCOPE)
        if feature.get("grade") == "bridge" and name in BRIDGE_NAMES:
            bridge_roads.append((feature, line))
        elif (feature.get("sourceClass") == "path" and feature.get("grade") == "surface"
              and clipped.distance(channel) < 3.2 and clipped.length >= 2.0):
            selected_paths.append((feature, clipped))
    return channel, roads, selected_paths, bridge_roads


def rail_from_lines(batch, lines, base, material_name, prefix, spacing=2.45, post_height=0.84):
    post_count = 0
    for part in lines:
        n = max(1, math.ceil(part.length / spacing))
        samples = [part.interpolate(part.length * i / n) for i in range(n + 1)]
        for p in samples:
            post = box(p.x - 0.045, p.y - 0.045, p.x + 0.045, p.y + 0.045)
            batch.solid(prefix + " / posts", post, base, base + post_height,
                        material_name)
            post_count += 1
        for z_offset, thickness in ((0.26, 0.075), (0.75, 0.085)):
            pieces = []
            for a, b in zip(samples, samples[1:]):
                span = LineString([(a.x, a.y), (b.x, b.y)])
                if span.length > 0.02:
                    pieces.append(span.buffer(thickness / 2, cap_style="flat", join_style="round"))
            if pieces:
                batch.solid(prefix + " / rails", union_all(pieces), base + z_offset,
                            base + z_offset + thickness, material_name)
    return post_count


def bridge_axis(roads):
    vectors = []
    for feature, line in roads:
        coords = list(line.coords)
        if len(coords) >= 2:
            dx, dz = coords[-1][0] - coords[0][0], coords[-1][1] - coords[0][1]
            length = math.hypot(dx, dz)
            if length > 1e-5:
                vectors.append((dx / length, dz / length, length))
    if not vectors:
        return None
    reference = max(vectors, key=lambda item: item[2])
    dx = dz = 0.0
    for vx, vz, weight in vectors:
        if vx * reference[0] + vz * reference[1] < 0:
            vx, vz = -vx, -vz
        dx += vx * weight
        dz += vz * weight
    length = math.hypot(dx, dz)
    return (dx / length, dz / length) if length > 1e-8 else None


def bridge_side_lines(surface, roads):
    axis = bridge_axis(roads)
    if axis is None:
        return []
    result = []
    for edge in line_parts(surface.boundary):
        coords = list(edge.coords)
        selected = []
        for a, b in zip(coords, coords[1:]):
            dx, dz = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dz)
            if length < 0.12:
                continue
            alignment = abs((dx / length) * axis[0] + (dz / length) * axis[1])
            if alignment >= 0.62:
                selected.append(LineString([a, b]))
        if selected:
            merged = linemerge(union_all(selected))
            result.extend(part for part in line_parts(merged) if part.length >= 0.75)
    return result


def build():
    channel, roads, paths, bridge_roads = read_geometry()
    if channel.is_empty:
        raise RuntimeError("No v9 water polygon in the East Gate–Hejiang scope")
    if len(paths) < 5:
        raise RuntimeError(f"Expected mapped bank paths, found {len(paths)}")
    if len(bridge_roads) < 4:
        raise RuntimeError(f"Expected mapped bridge carriageways, found {len(bridge_roads)}")

    collection = bpy.data.collections.get("v9 r14 | Dongmen–Hejiang riverfront")
    if collection:
        for obj in list(collection.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(collection)
    collection = bpy.data.collections.new("v9 r14 | Dongmen–Hejiang riverfront")
    bpy.context.scene.collection.children.link(collection)
    collection["source"] = "data/processed/chengdu-core-v9 OSM waterAreas.json and roads.json"
    collection["scope"] = "東门大桥—合江亭—九眼桥 mapped riverfront segment"

    batch = MeshBatch()
    path_union = union_all([line.buffer(WALK_WIDTH / 2, cap_style="flat", join_style="round")
                            for _, line in paths])
    path_union = path_union.difference(channel.buffer(RIVER_CLEARANCE))
    # Keep the mapped walk geometry. Do not bridge gaps or invent an unconnected route.
    batch.surface("Riverwalk | stone paving", path_union, 0.058,
                  ("Riverwalk | warm grey stone", "bcb9b0", 0.84, 0.0))

    # Shallow joints laid across the mapped walk centerlines create readable
    # paving scale while preserving the OSM alignment and an uncluttered route.
    joint_polygons = []
    joint_count = 0
    for _, line in paths:
        distance = 0.68
        while distance < line.length - 0.1:
            p = line.interpolate(distance)
            before = line.interpolate(max(0, distance - 0.08))
            after = line.interpolate(min(line.length, distance + 0.08))
            dx, dz = after.x - before.x, after.y - before.y
            length = max(math.hypot(dx, dz), 1e-8)
            nx, nz = -dz / length, dx / length
            half = WALK_WIDTH / 2
            joint = LineString([(p.x - nx * half, p.y - nz * half),
                                (p.x + nx * half, p.y + nz * half)]).buffer(0.008,
                                                                             cap_style="flat")
            joint_polygons.append(joint.difference(channel.buffer(RIVER_CLEARANCE)))
            distance += 0.68
            joint_count += 1
    if joint_polygons:
        batch.surface("Riverwalk | paving joints", union_all(joint_polygons), 0.060,
                      ("Riverwalk | joint shadow", "938f86", 0.9, 0.0))

    # The mapped shoreline supplies the edge. Only rail/coping sections beside
    # an existing v9 path receive the estimated detail.
    water_edge = channel.boundary
    accessible_edge = water_edge.intersection(path_union.buffer(0.52))
    bank_parts = [part for part in line_parts(accessible_edge) if part.length >= 1.15]
    coping = union_all([part.buffer(0.105, cap_style="flat", join_style="round")
                        for part in bank_parts]).difference(channel)
    if not coping.is_empty:
        batch.solid("Riverbank | cut-stone coping", coping, 0.018, 0.20,
                    ("Riverbank | cut stone", "928f87", 0.72, 0.0))
    rail_posts = rail_from_lines(batch, bank_parts, 0.20,
                                 ("Riverbank | satin metal", "6e7474", 0.36, 0.56),
                                 "Riverbank | edge rails", spacing=2.45, post_height=0.78)

    bridge_groups = defaultdict(list)
    for feature, line in bridge_roads:
        bridge_groups[feature.get("name", "unmarked")].append((feature, line))
    bridge_reports = []
    bridge_rails = 0
    bridge_surfaces = []
    for name in sorted(bridge_groups):
        members = bridge_groups[name]
        width_geom = union_all([line.buffer(BRIDGE_ROAD_WIDTHS.get(feature.get("sourceClass"), 1.0) / 2,
                                            cap_style="flat", join_style="round")
                               for feature, line in members])
        # Base v9 bridge deck top is 0.39 in the L1 scene. This thin upper
        # pavement layer adds a separate material and visible paving scale.
        batch.surface("Bridge | " + name + " wearing course", width_geom, 0.402,
                      ("Bridge | grey aggregate", "8f9291", 0.75, 0.02))
        sides = bridge_side_lines(width_geom, members)
        bridge_rails += rail_from_lines(batch, sides, 0.39,
                                        ("Bridge | satin metal", "737879", 0.34, 0.62),
                                        "Bridge | " + name + " parapets", spacing=1.8,
                                        post_height=0.98)
        bridge_surfaces.append(width_geom)
        bridge_reports.append({"name": name, "roadIds": [feature["id"] for feature, _ in members],
                               "deckArea": round(width_geom.area, 3),
                               "sideRailLines": len(sides),
                               "centerlineSource": "v9 OSM grade=bridge"})

    created = batch.emit(collection)
    for obj in created:
        obj["estimated"] = True
    report = {
        "version": 14,
        "source": "v9 locked OSM-derived plan geometry; © OpenStreetMap contributors, ODbL",
        "scope": "Dongmen Bridge–Hejiang–Jiuyan Bridge riverfront",
        "gameCoordinates": {"origin": "Tianfu Square", "x": "east", "y": "up", "minusZ": "north"},
        "inputFile": "data/processed/chengdu-core-v9/{roads,waterAreas}.json",
        "pathCount": len(paths),
        "pathIds": [feature["id"] for feature, _ in paths],
        "pathDetails": [{"id": feature["id"], "name": feature.get("name"),
                         "length": round(line.length, 3),
                         "distanceToMappedWater": round(line.distance(channel), 3)}
                        for feature, line in paths],
        "pathLength": round(sum(line.length for _, line in paths), 3),
        "walkablePavingArea": round(path_union.area, 3),
        "pavingJointCount": joint_count,
        "mappedWaterPolygons": sum(1 for p in read_layer("waterAreas")
                                    if Polygon(p["outline"], p.get("holes", [])).intersects(SCOPE)),
        "bankEdgeLength": round(sum(part.length for part in bank_parts), 3),
        "riverRailPosts": rail_posts,
        "bridgeCount": len(bridge_reports),
        "bridgeRailPosts": bridge_rails,
        "bridges": bridge_reports,
        "createdObjects": [obj.name for obj in created],
        "heightAndMaterialPolicy": "coping, rail and paving elevations/material choices are estimates, not survey data",
        "status": "isolated Blender review module; not connected to runtime exporter",
    }
    collection["report"] = json.dumps(report, ensure_ascii=False)
    collection["featureCount"] = len(paths) + len(bridge_roads)
    collection["v9GeometryLocked"] = True
    return report


def look_at(camera, target):
    camera.rotation_euler = (Vector(target) - camera.location).to_track_quat("-Z", "Y").to_euler()


def render_review(folder):
    folder.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    old_camera = scene.camera
    old_res = (scene.render.resolution_x, scene.render.resolution_y,
               scene.render.resolution_percentage)
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1320
    scene.render.resolution_y = 930
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    # Overall river/bridge geometry view. Keep the full mapped walk corridor in frame.
    cam_data = bpy.data.cameras.new("Riverfront | orthographic audit")
    cam = bpy.data.objects.new("Riverfront | orthographic audit", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = (192.5, -141.5, 146.0)
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 149.0
    look_at(cam, (192.5, -141.5, 0.0))
    scene.camera = cam
    scene.render.filepath = str(folder / "v9-r14-riverfront-plan.png")
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.data.cameras.remove(cam_data)

    # Detail frame at the Hejiang confluence, using the same locked game geometry.
    cam_data = bpy.data.cameras.new("Riverfront | Hejiang perspective audit")
    cam = bpy.data.objects.new("Riverfront | Hejiang perspective audit", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = (204.0, -184.0, 18.0)
    cam_data.lens = 48
    look_at(cam, (177.0, -156.0, 0.4))
    scene.camera = cam
    scene.render.filepath = str(folder / "v9-r14-hejiang-perspective.png")
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.data.cameras.remove(cam_data)
    scene.camera = old_camera
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = old_res


def main():
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    report = build()
    report_path = args.report or output.with_suffix(".json")
    if not report_path.is_absolute():
        report_path = ROOT / report_path
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.render_dir and not args.no_render:
        render_dir = args.render_dir if args.render_dir.is_absolute() else ROOT / args.render_dir
        render_review(render_dir)
    bpy.ops.wm.save_as_mainfile(filepath=str(output))
    print("RIVERFRONT_REPORT=" + json.dumps(report, ensure_ascii=False))
    print("RIVERFRONT_BLEND=" + str(output))


if __name__ == "__main__":
    main()
