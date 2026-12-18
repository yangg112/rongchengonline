"""Build the L1 Chengdu core massing sandbox from the locked v8 game-coordinate layers."""
import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/processed/chengdu-core-v8"
CORE = (-190, -210, 245, 245)
PALETTE = {
    "low": (0.69, 0.72, 0.72, 1),
    "mid": (0.56, 0.65, 0.69, 1),
    "high": (0.77, 0.72, 0.62, 1),
    "landmark": (0.73, 0.49, 0.39, 1),
    "road": (0.20, 0.24, 0.26, 1),
    "water": (0.31, 0.57, 0.61, 1),
    "park": (0.42, 0.55, 0.43, 1),
    "plaza": (0.75, 0.74, 0.67, 1),
    "axis": (0.77, 0.58, 0.37, 1),
}


def args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--deps", type=Path, required=True)
    parser.add_argument("--review", type=Path, default=ROOT / "outputs/chengdu-v8-slice-v3")
    opts = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    opts.deps = ROOT / opts.deps
    opts.review = ROOT / opts.review
    return opts


def load_layers():
    manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf8"))
    layers = {}
    for name, meta in manifest["layers"].items():
        layers[name] = []
        for filename in meta["files"]:
            layers[name].extend(json.loads((DATA / filename).read_text(encoding="utf8")))
    return manifest, layers


def material(name):
    result = bpy.data.materials.new("massing-" + name)
    result.diffuse_color = PALETTE[name]
    result.use_nodes = True
    shader = result.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = PALETTE[name]
    shader.inputs["Roughness"].default_value = .88
    return result


def point(x, z, y):
    return (x, -z, y)


class MeshBatch:
    def __init__(self):
        self.data = defaultdict(lambda: ([], []))

    def face(self, name, vertices):
        vertices_out, faces = self.data[name]
        start = len(vertices_out)
        vertices_out.extend(vertices)
        faces.append(tuple(range(start, start + len(vertices))))

    def polygon(self, name, polygon, y):
        triangulated = TRIANGULATE(polygon)
        triangles = getattr(triangulated, "geoms", [triangulated])
        for triangle in triangles:
            if not polygon.covers(triangle.representative_point()):
                continue
            coords = list(triangle.exterior.coords)[:-1]
            self.face(name, [point(x, z, y) for x, z in coords])

    def extrude(self, name, polygon, bottom, top):
        self.polygon(name, polygon, top)
        coords = list(polygon.exterior.coords)
        for start, end in zip(coords, coords[1:]):
            self.face(name, [point(*start, bottom), point(*end, bottom), point(*end, top), point(*start, top)])

    def emit(self, root, materials):
        counts = {}
        for name, (vertices, faces) in self.data.items():
            if not faces:
                continue
            mesh = bpy.data.meshes.new("massing-" + name)
            mesh.from_pydata(vertices, [], faces)
            mesh.materials.append(materials[name])
            mesh.update()
            object_ = bpy.data.objects.new("massing-" + name, mesh)
            root.objects.link(object_)
            counts[name] = len(mesh.polygons)
        return counts


def in_core(feature, bounds=CORE):
    xs = [item[0] for item in feature["outline"]]
    zs = [item[1] for item in feature["outline"]]
    return not (max(xs) < bounds[0] or min(xs) > bounds[2] or max(zs) < bounds[1] or min(zs) > bounds[3])


def clean_polygon(item):
    from shapely.geometry import Polygon
    polygon = Polygon(item["outline"])
    if not polygon.is_valid:
        polygon = polygon.buffer(0)
    return polygon.simplify(.25, preserve_topology=True)


def height_for(item, polygon):
    x, z = polygon.representative_point().coords[0]
    area = polygon.area
    if item["id"] in {"science-museum-main", "sports-center"}:
        return 29 if item["id"] == "science-museum-main" else 23
    if x > 150 and z > -18:
        return min(13, max(8.5, 8.5 + math.sqrt(area) * .25))
    if x > 92 and z > -45:
        return min(38, max(18, 17 + math.sqrt(area) * .48))
    if -45 < x < 48 and -80 < z < 56:
        return min(27, max(11, 10 + math.sqrt(area) * .42))
    return min(22, max(6, 5.2 + math.sqrt(area) * .34))


def category(height, landmark=False):
    if landmark:
        return "landmark"
    if height >= 28:
        return "high"
    if height >= 13:
        return "mid"
    return "low"


def build(opts):
    global TRIANGULATE
    sys.path.insert(0, str(opts.deps))
    from shapely import constrained_delaunay_triangles as TRIANGULATE
    from shapely.geometry import LineString, Polygon, box
    from shapely.ops import unary_union

    manifest, layers = load_layers()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    opts.review.mkdir(parents=True, exist_ok=True)
    materials = {name: material(name) for name in PALETTE}
    root = bpy.data.collections.new("L1 Chengdu core massing")
    bpy.context.scene.collection.children.link(root)
    batch = MeshBatch()
    region = box(*CORE)

    parks = []
    for item in layers["parks"]:
        if not in_core(item):
            continue
        shape = clean_polygon(item).intersection(region)
        if shape.is_empty:
            continue
        for part in getattr(shape, "geoms", [shape]):
            if part.area > .8:
                batch.polygon("park", part, .03)
                parks.append(part)
    for item in layers["waterAreas"]:
        if not in_core(item):
            continue
        shape = clean_polygon(item).intersection(region)
        for part in getattr(shape, "geoms", [shape]):
            if part.area > .4:
                batch.polygon("water", part, .008)

    roads = 0
    road_shapes = []
    for item in layers["roads"]:
        line = LineString(item["centerline"]).intersection(region)
        if line.is_empty or item.get("grade") not in ("surface", "bridge"):
            continue
        if item.get("class") not in ("arterial", "secondary", "tertiary"):
            continue
        for section in getattr(line, "geoms", [line]):
            shape = section.buffer(item["width"] / 2, cap_style=2, join_style=2)
            if not shape.is_empty:
                batch.polygon("road", shape, .015 if item.get("grade") == "surface" else .11)
                road_shapes.append(shape)
                roads += 1
    road_union = unary_union(road_shapes).buffer(.28) if road_shapes else None

    buildings = 0
    counts = defaultdict(int)
    open_spaces = []
    for item in layers["openSpaces"]:
        if not in_core(item):
            continue
        shape = clean_polygon(item).intersection(region)
        for part in getattr(shape, "geoms", [shape]):
            if part.area > .8:
                batch.polygon("plaza", part, .08)
                open_spaces.append(part)

    for item in layers["buildings"]:
        if not in_core(item):
            continue
        shape = clean_polygon(item).intersection(region)
        for part in getattr(shape, "geoms", [shape]):
            if road_union is not None:
                part = part.difference(road_union)
            for piece in getattr(part, "geoms", [part]):
                if piece.area < .8:
                    continue
                height = height_for(item, piece)
                kind = category(height, item["id"] in {"science-museum-main", "sports-center"})
                batch.extrude(kind, piece, .08, height)
                buildings += 1
                counts[kind] += 1

    object_counts = batch.emit(root, materials)
    root_obj = bpy.data.objects.new("L1-city-massing", None)
    bpy.context.collection.objects.link(root_obj)
    for child in root.objects:
        child.parent = root_obj

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "WORLD"
    scene.display.shading.curvature_ridge_factor = 1.25
    scene.display.shading.curvature_valley_factor = 1.1
    scene.display.shading.background_type = "WORLD"
    scene.world = bpy.data.worlds.new("L1 sky")
    scene.world.color = (.28, .34, .38)
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1000
    camera_data = bpy.data.cameras.new("L1 review camera")
    camera = bpy.data.objects.new("L1 review camera", camera_data)
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 470
    camera.location = point(27, -15, 360)
    camera.rotation_euler = (0, 0, 0)
    scene.render.filepath = str(opts.review / "l1-city-massing-overview.png")
    bpy.ops.render.render(write_still=True)
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 90
    # Oblique street-proportion view keeps the road corridor and height tiers readable.
    camera.location = point(39, 52, 58)
    target = Vector(point(39, -8, 7.5))
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x = 1400
    scene.render.resolution_y = 860
    scene.render.filepath = str(opts.review / "l1-city-massing-street.png")
    bpy.ops.render.render(write_still=True)

    glb_path = opts.review / "l1-city-massing.glb"
    bpy.ops.object.select_all(action="DESELECT")
    root_obj.select_set(True)
    for child in root_obj.children_recursive:
        child.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(glb_path), export_format="GLB", use_selection=True,
                              export_meshopt_compression_enable=True, export_meshopt_extension="EXT_meshopt_compression",
                              export_gpu_instances=True, export_animations=False, export_yup=True)
    report = {
        "sourceCommit": manifest["meta"]["attribution"],
        "coreBounds": CORE,
        "buildings": buildings,
        "buildingTiers": dict(counts),
        "roads": roads,
        "parks": len(parks),
        "materials": list(object_counts),
        "glbBytes": glb_path.stat().st_size,
        "camera": {"overview": "orthographic 470m", "street": "perspective 52mm"},
        "next": "Replace L1 masses by L2 Taikoo, Chunxi and Tianfu modules after visual review.",
    }
    (opts.review / "l1-city-massing.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")


if __name__ == "__main__":
    opts = args()
    build(opts)
