"""Build a full-scale exterior study on the approved v8 Taikoo Li footprints.

The review asset is generated outside public/. Attach a private street photo to
the review cameras with --photo. It is never packed or exported as a material.
Run with Blender using -- --deps work/map-geometry --output outputs/taikoo-exterior.
"""
import argparse
import hashlib
import json
import math
import sys
from importlib import import_module
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
FOCAL = "building-202753130-0-1101"
ADJACENT = ("building-202753130-0-1103", "building-202753130-0-1099",
            "building-202753130-0-1096", "building-202753130-0-1097")
PATH_ID = "road-1002873020-0-24"
# v8 grid to approximate ground metres. Correct Web Mercator's latitude-dependent
# scale locally, retaining angles and applying the same factor in both axes.
METRES_PER_UNIT = 2 * math.pi * 6378137 * math.cos(math.radians(31)) / (2**14 * 4096 * .05)


def frame(line):
    sx, sz = line[1]
    dx, dz = line[0][0] - sx, line[0][1] - sz
    length = math.hypot(dx, dz)
    fx, fz = dx / length, dz / length

    def to_local(point):
        x, z = point[0] - sx, point[1] - sz
        # Local +Z goes back toward the start so the registered map is not mirrored.
        return (x * -fz + z * fx) * METRES_PER_UNIT, 57 - (x * fx + z * fz) * METRES_PER_UNIT
    return to_local


def read_reference(base, Polygon):
    manifest, hashes, layers = base.read_layers()
    locked = json.loads((ROOT / "apps/client/public/assets/models/v8/slice.json").read_text(encoding="utf-8"))
    if hashes != locked["sourceSha256"]:
        raise ValueError("Taikoo study needs the approved v8 layer snapshots")
    path = next(road["centerline"] for road in layers["roads"] if road["id"] == PATH_ID)
    convert = frame(path)
    buildings = {f["id"]: f for f in layers["buildings"] if f["id"] in (FOCAL, *ADJACENT)}
    footprints = {key: Polygon([convert(p) for p in feature["outline"]],
                               [[convert(p) for p in ring] for ring in feature["holes"]])
                  for key, feature in buildings.items()}
    return manifest["meta"]["attribution"], footprints, [convert(p) for p in path]


FINISHES = {
    "granite": ("858684", .88, "stone"), "roof": ("52595d", .77, "tile"),
    "tile-tip": ("62686b", .81, "tile"), "brick": ("666867", .91, "brick"),
    "plaster": ("c1bfb7", .84, "grain"), "wood": ("675043", .82, "wood"),
    "trim": ("434542", .54, "grain"), "floor": ("928577", .79, "stone"),
    "interior": ("7d715e", .90, "grain"), "display": ("a99a86", .70, "grain"),
    "glass": ("9eb5bb", .26, "glass"), "rail": ("a5bbc0", .19, "glass"),
    "roof-recess": ("777c7d", .78, "stone"),
    "light": ("e2bc8b", .69, None), "reveal": ("897f72", .66, "stone"),
    "context-wall": ("777775", .89, None), "context-roof": ("5c6467", .86, None),
}


def surfaces(base, np):
    out = {}
    yy, xx = np.indices((256, 256))
    for index, (name, (shade, roughness, kind)) in enumerate(FINISHES.items()):
        material = bpy.data.materials.new(name)
        material.diffuse_color = base.color(shade)
        tree = material.node_tree
        shader = tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = material.diffuse_color
        shader.inputs["Roughness"].default_value = roughness
        if kind:
            rng = np.random.default_rng(index + 17)
            tone = .95 + rng.normal(0, .022, xx.shape)
            if kind == "tile":
                tone += .11 * np.cos(xx * math.tau / 32) - .1 * (yy % 64 < 3)
            elif kind in ("brick", "stone"):
                course, width = (32, 128) if kind == "brick" else (128, 128)
                tone -= .19 * ((yy % course < 2) | ((xx + yy // course % 2 * 64) % width < 2))
                tint = rng.uniform(-.085, .085, (8, 4))
                tone += tint[yy // course, ((xx + yy // course % 2 * 64) % 256) // width]
            elif kind == "wood":
                tone += .085 * np.sin((xx + np.sin(yy / 23)) * .18)
            elif kind == "glass":
                tone += .26 * yy / 255 - .16 * np.exp(-((yy - 115 - .23 * xx) / 25) ** 2)
            pixels = np.ones((*xx.shape, 4), dtype=np.float32)
            tint = np.array([int(shade[i:i+2], 16) / 255 for i in (0, 2, 4)])
            rgb = np.clip(tone[:, :, None] * tint, 0, 1)
            pixels[:, :, :3] = np.where(rgb > .04045, ((rgb + .055) / 1.055) ** 2.4, rgb / 12.92)
            image = bpy.data.images.new(f"Baked {name}", width=256, height=256, alpha=False)
            image.pixels.foreach_set(pixels.ravel())
            image.update()
            image.pack()
            texture = tree.nodes.new("ShaderNodeTexImage")
            texture.image = image
            tree.links.new(texture.outputs["Color"], shader.inputs["Base Color"])
        if name in ("glass", "rail"):
            shader.inputs["Alpha"].default_value = .31 if name == "glass" else .24
            material.surface_render_method = "BLENDED"
        if name == "light":
            shader.inputs["Emission Color"].default_value = base.color(shade)
            shader.inputs["Emission Strength"].default_value = .9
        out[name] = material
    return out


def apply_pbr_roof(material, directory):
    """Use the licensed neutral-grey roof set in a review build."""
    directory = Path(directory)
    files = {
        "diffuse": directory / "grey_roof_01_diff_1k.jpg",
        "roughness": directory / "grey_roof_01_rough_1k.jpg",
        "normal": directory / "grey_roof_01_nor_gl_1k.jpg",
        "ao": directory / "grey_roof_01_ao_1k.jpg",
    }
    missing = [str(path) for path in files.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError("Missing Poly Haven roof maps: " + ", ".join(missing))

    tree = material.node_tree
    nodes, links = tree.nodes, tree.links
    shader = nodes.get("Principled BSDF")
    if shader is None:
        raise RuntimeError("Roof material has no Principled BSDF")
    for node in list(nodes):
        if node.type == "TEX_IMAGE":
            nodes.remove(node)

    def image_node(name, path, *, non_color):
        image = bpy.data.images.load(str(path.resolve()), check_existing=True)
        image.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
        image.pack()
        node = nodes.new("ShaderNodeTexImage")
        node.name = name
        node.label = name
        node.image = image
        return node

    diffuse = image_node("Poly Haven grey roof diffuse", files["diffuse"], non_color=False)
    rough = image_node("Poly Haven grey roof roughness", files["roughness"], non_color=True)
    normal = image_node("Poly Haven grey roof normal GL", files["normal"], non_color=True)
    ao = image_node("Poly Haven grey roof ambient occlusion", files["ao"], non_color=True)
    links.new(diffuse.outputs["Color"], shader.inputs["Base Color"])
    links.new(rough.outputs["Color"], shader.inputs["Roughness"])
    normal_map = nodes.new("ShaderNodeNormalMap")
    normal_map.inputs["Strength"].default_value = .35
    links.new(normal.outputs["Color"], normal_map.inputs["Color"])
    links.new(normal_map.outputs["Normal"], shader.inputs["Normal"])
    gltf_name = "glTF Material Output"
    settings_group = bpy.data.node_groups.get(gltf_name)
    if settings_group is None:
        settings_group = bpy.data.node_groups.new(gltf_name, "ShaderNodeTree")
        settings_group.interface.new_socket("Occlusion", socket_type="NodeSocketFloat")
        settings_group.interface.new_socket("Thickness", socket_type="NodeSocketFloat").default_value = 0.0
        settings_group.interface.new_socket("Dispersion", socket_type="NodeSocketFloat").default_value = 0.0
        settings_group.interface.new_socket("Iridescence Factor", socket_type="NodeSocketFloat").default_value = 0.0
        settings_group.interface.new_socket("Iridescence Thickness Minimum", socket_type="NodeSocketFloat").default_value = 100.0
        settings_group.nodes.new("NodeGroupInput")
    gltf_output = nodes.new("ShaderNodeGroup")
    gltf_output.node_tree = settings_group
    gltf_output.label = "glTF material output"
    links.new(ao.outputs["Color"], gltf_output.inputs["Occlusion"])
    material["textureSource"] = "Poly Haven grey_roof_01, CC0, 1K maps"


def apply_uv(root):
    for obj in root.children_recursive:
        if obj.type != "MESH":
            continue
        mesh = obj.data
        uv = mesh.uv_layers.active or mesh.uv_layers.new()
        for polygon in mesh.polygons:
            for index in polygon.loop_indices:
                x, y, z = mesh.vertices[mesh.loops[index].vertex_index].co
                if abs(polygon.normal.z) > .55:
                    coords = (y / 1.82, x / 1.48) if obj.name.startswith(("roof", "tile-tip")) else (x/1.38, y/1.38)
                else:
                    along = x if abs(polygon.normal.y) > abs(polygon.normal.x) else y
                    coords = (along / 1.25, z / .64)
                    if mesh.materials[0].name in ("glass", "rail"):
                        coords = (along / 8, z / 6)
                uv.uv[index].vector = coords


def glazing(bay, step, ground):
    count = max(2, round(bay.length / step))
    for i in range(count):
        pitch = bay.length / count
        x = pitch * (i + .5)
        if ground:
            corner = i in (0, count-1)
            pier = i % 4 == 0 or corner
            bay.panel(x, pitch-(.30 if pier else .12), .23, 3.52, "glass", -.21)
            bay.beam(x, pitch-.44, .24, .34, -.64, -.22, "granite")
            if pier:
                bay.beam(i*pitch+.10, .23 if corner else .17, .22, 3.62, -.32, .03, "reveal")
            if i % 4 != 1:
                bay.beam(x, pitch*.61, 1.01, 1.09, -1.18, -.59, "wood")
                for shift, size in ((-.25, .42), (.18, .28)):
                    bay.beam(x+shift*pitch, pitch*.18, 1.09, 1.09+size, -.96, -.79, "display")
            else:
                bay.beam(x, .038, .24, 3.53, -.245, -.169, "trim")
                bay.beam(x-.1, .028, 1.01, 1.22, -.17, -.12, "display")
            bay.beam(x, pitch*.74, 3.43, 3.48, -1.55, -.68, "light")
            if i % 4 == 1:
                # Recessed door groups break the long bay cadence.
                bay.beam(x, pitch*.77, 3.0, 3.27, -.225, -.116, "wood")
        else:
            bay.panel(x, pitch-.075, 4.48, 6.98, "glass", -1.46)
        offset = -.19 if ground else -1.44
        bay.beam(i*pitch, .074, .26 if ground else 4.44, 3.58 if ground else 7.01,
                 offset-.04, offset+.04, "trim")


def facade_model(batch, base, Bay, footprint):
    # The street-facing edge is the westernmost long edge in the v8 path frame.
    ring = list(footprint.exterior.coords)
    a, b = min(zip(ring, ring[1:]), key=lambda edge: sum(p[0] for p in edge))
    if a[1] < b[1]:
        a, b = b, a
    frontage = Bay(batch, a, b)
    x0, y0, x1, y1 = footprint.bounds
    batch.extrude(footprint, 0, .22, "brick", "floor")
    batch.extrude(footprint.buffer(-2.25, join_style="mitre"), .22, 7.18, "interior", "plaster")
    batch.extrude(footprint, 3.85, 4.32, "trim", "granite")
    for p, q in zip(ring, ring[1:]):
        if {a, b} == {p, q}:
            continue
        normal_order = (p, q) if footprint.exterior.is_ccw else (q, p)
        side = Bay(batch, *normal_order)
        side.beam(side.length/2, side.length, .22, 3.92, -.25, 0, "brick")
        side.beam(side.length/2, side.length, 4.32, 7.17, -.48, -.25, "plaster")
    glazing(frontage, 2.42, True)
    glazing(frontage, 1.42, False)
    # Continuous stone fascia, repeated bays and a recessed second-floor gallery.
    for width, low, high, near, far, finish in (
        (1, 3.55, 3.83, -.31, .07, "plaster"), (1.01, 3.83, 3.89, -.22, .12, "trim"),
        (1, 3.92, 4.32, -.26, .05, "wood"), (1, 4.31, 4.4, -.21, .095, "trim"),
        (.98, 5.4, 5.45, -.14, -.05, "trim"), (.99, 6.99, 7.14, -1.52, -1.38, "wood"),
    ):
        frontage.beam(frontage.length/2, frontage.length*width, low, high, near, far, finish)
    for i in range(1, round(frontage.length / .17)):
        at = i * .17
        frontage.beam(at, .047, 3.95, 4.31, .05, .105, "trim")
    sections = round(frontage.length / 1.7)
    for i in range(sections):
        pitch = frontage.length / sections
        frontage.panel((i+.5)*pitch, pitch-.035, 4.4, 5.4, "rail", -.102)
        frontage.beam(i*pitch, .034, 4.36, 5.42, -.15, -.055, "trim")
    for i in range(round(frontage.length / .24)):
        frontage.beam((i+.5)*.24, .053, 6.15, 7.25, -1.29, -1.17, "wood")
    # Recessed upper wall, projecting clay eave, ridge, and real tile relief.
    x0 -= 1.34
    x1 += .71
    y0 -= .84
    y1 += .84
    ridge = (x0+x1)*.5
    peak = 10.95

    def point(x, y, ylift=0):
        grade = max(0, 1-abs(x-ridge)/((x1-x0)*.5))
        return base.blender_point(x, y, 7.19+(peak-7.19)*grade**1.27+ylift)

    # The aerial shows a lighter rectangular region on the far half of No. 26.
    # Its edges are partly text-obscured. Model a provisional inset here and keep
    # its roof type, depth and side walls out of any fidelity or accuracy claim.
    recess_x0, recess_x1 = (x0+(x1-x0)*ratio for ratio in (.56, .89))
    recess_y0, recess_y1 = (y0+(y1-y0)*ratio for ratio in (.23, .79))
    roof_bands = sorted([x0+(ridge-x0)*i/9 for i in range(10)]
                        + [ridge+(x1-ridge)*i/9 for i in range(1, 10)] + [recess_x0, recess_x1])
    for xa, xb in zip(roof_bands, roof_bands[1:]):
        inset = recess_x0 <= xa and xb <= recess_x1
        spans = ((y0, recess_y0), (recess_y1, y1)) if inset else ((y0, y1),)
        for ya, yb in spans:
            batch.face("roof", [point(xa,yb),point(xb,yb),point(xb,ya),point(xa,ya)])
        batch.face("wood", [point(xa,y0,-.24),point(xb,y0,-.24),point(xb,y1,-.24),point(xa,y1,-.24)])
        for y in (y0, y1):
            f = [point(xa,y),point(xb,y),point(xb,y,-.23),point(xa,y,-.23)]
            batch.face("trim", f if y == y0 else f[::-1])
        if xa == x0 or xb == x1:
            x = x0 if xa == x0 else x1
            f = [point(x,y0),point(x,y1),point(x,y1,-.24),point(x,y0,-.24)]
            batch.face("trim", f if xa == x0 else f[::-1])
        for i in range(round((y1-y0)/.22)):
            y = y0 + (i+.5)*.22
            if inset and recess_y0-.046 < y < recess_y1+.046:
                continue
            for dy0, dy1, h0, h1 in ((-.046, 0, .012, .071),(0, .046, .071, .012)):
                batch.face("tile-tip", [point(xa,y+dy1,h1),point(xb,y+dy1,h1),
                                        point(xb,y+dy0,h0),point(xa,y+dy0,h0)])
        if inset:
            for y in (recess_y0, recess_y1):
                corners = [point(xa,y,.11),point(xb,y,.11),
                           base.blender_point(xb,y,7.68),base.blender_point(xa,y,7.68)]
                batch.face("trim", corners if y == recess_y0 else corners[::-1])
    for x in (recess_x0, recess_x1):
        corners = [point(x,recess_y1,.11),point(x,recess_y0,.11),
                   base.blender_point(x,recess_y0,7.68),base.blender_point(x,recess_y1,7.68)]
        batch.face("trim", corners if x == recess_x0 else corners[::-1])
    batch.face("roof-recess", [base.blender_point(x,y,7.68) for x,y in
        ((recess_x0,recess_y1),(recess_x1,recess_y1),(recess_x1,recess_y0),(recess_x0,recess_y0))])
    batch.face("trim", [point(ridge-.12,y1,.12),point(ridge+.12,y1,.12),
                         point(ridge+.12,y0,.12),point(ridge-.12,y0,.12)])
    for y in (y0+.84, y1-.84):
        for xa, xb in zip(roof_bands, roof_bands[1:]):
            if xa < x0+1.34 or xb > x1-.71:
                continue
            a0, b0 = base.blender_point(xa,y,7.17), base.blender_point(xb,y,7.17)
            face = [a0, b0, point(xb,y,-.23), point(xa,y,-.23)]
            batch.face("wood", face if y == y0+.84 else face[::-1])
    return {"ridgeApproxMetres": peak, "balconyFloorMetres": 4.32, "eaveApproxMetres": 7.19,
            "streetFaceLengthMetres": round(frontage.length, 2)}


def camera(name, eye, look, scene, *, ortho=None, photo=None):
    data = bpy.data.cameras.new(name)
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = eye
    obj.rotation_euler = (Vector(look) - obj.location).to_track_quat("-Z", "Y").to_euler()
    if ortho:
        data.type, data.ortho_scale = "ORTHO", ortho
    else:
        data.lens = 37
    if photo:
        background = data.background_images.new()
        background.image = bpy.data.images.load(str(photo.resolve()), check_existing=True)
        background.alpha = .55
        background.frame_method = "FIT"
        data.show_background_images = True
    scene.camera = obj
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deps", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--photo", type=Path)
    parser.add_argument("--pbr-roof-dir", type=Path)
    options = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    out = options.output.resolve()
    if not out.is_relative_to(ROOT / "outputs"):
        parser.error("Review outputs must stay in the ignored outputs/ directory")
    sys.path[:0] = [str(options.deps.resolve()), str(Path(__file__).resolve().parent)]
    import numpy as np
    from shapely.geometry import LineString, Polygon, box
    from chengdu_visual_modules import Bay
    base = import_module("build-chengdu-slice")
    # Functions in the route generator resolve Shapely helpers at module level.
    base.triangulate = import_module("shapely").constrained_delaunay_triangles
    base.orient = import_module("shapely.geometry.polygon").orient
    attribution, shapes, centerline = read_reference(base, Polygon)
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    root = base.parent_object("Taikoo exterior study")
    mats = surfaces(base, np)
    if options.pbr_roof_dir:
        apply_pbr_roof(mats["roof"], options.pbr_roof_dir)
    building = base.Batch()
    report = facade_model(building, base, Bay, shapes[FOCAL])
    building.emit(base.parent_object("No. 26 • exterior study", root), (0, 0), mats)
    apply_uv(root)
    base.write_glb(root, out / "taikoo-exterior-study.glb", webp=True)
    context = base.Batch()
    for key, polygon in shapes.items():
        if key != FOCAL:
            context.extrude(polygon, 0, 7.10, "context-wall", "context-roof")
    corridor = LineString(centerline)
    ground = base.Batch()
    ground.polygon(box(-42,-67,53,45).difference(shapes[FOCAL]), -.016, "granite")
    ground.polygon(corridor.intersection(box(-42,-67,53,45)).buffer(.033, cap_style="flat"),
                   -.01, "trim")
    context_root = base.parent_object("Mapped context • indicative height", root)
    context.emit(context_root, (0, 0), mats)
    ground.emit(base.parent_object("Street surface", root), (0, 0), mats)
    apply_uv(root)
    world = bpy.data.worlds.new("Neutral daylight")
    world.node_tree.nodes.get("Background").inputs[0].default_value = (.76, .86, .96, 1)
    world.node_tree.nodes.get("Background").inputs[1].default_value = .65
    scene.world = world
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy, sun.angle = 2.0, math.radians(15)
    sunlight = bpy.data.objects.new("Sun", sun)
    bpy.context.collection.objects.link(sunlight)
    sunlight.rotation_euler = Vector((.77, .19, -.67)).to_track_quat("-Z", "Y").to_euler()

    # Plan review uses the same metro-scale footprints as the textured model.
    top = camera("Plan overlap", (8, 10, 90), (8, 10, 0), scene, ortho=90)
    close = camera("Exterior detail", (-36, -15, 9.3), (16, 0, 4.85), scene, photo=options.photo)
    street = camera("Street eye level", (-.55, -27, 1.72), (2.7, 16, 4.65), scene, photo=options.photo)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.render.resolution_x, scene.render.resolution_y = 1280, 840
    scene.render.image_settings.file_format = "PNG"
    for viewpoint, filename in ((close, "26-exterior"), (street, "26-street"), (top, "26-plan")):
        for obj in context_root.children_recursive:
            obj.hide_render = viewpoint == close
        scene.camera = viewpoint
        scene.render.filepath = str(out / (filename + ".png"))
        bpy.ops.render.render(write_still=True)
    scene.camera = close
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "taikoo-exterior-study.blend"))
    minimum, maximum = shapes[FOCAL].bounds[:2], shapes[FOCAL].bounds[2:]
    report.update({"attribution": attribution, "buildingLayerId": FOCAL, "pathLayerId": PATH_ID,
                   "geometryBasis": "approved v8 footprint; photo-derived exterior ratios are provisional",
                   "pbrRoof": "Poly Haven grey_roof_01 CC0 1K maps" if options.pbr_roof_dir else "generated procedural maps",
                   "groundMetresPerGameUnit": METRES_PER_UNIT,
                   "footprintBoundMetres": [round(b-a,2) for a,b in zip(minimum,maximum)],
                   "centrelineClearanceMetres": round(corridor.distance(shapes[FOCAL]),2),
                   "contextFootprints": ADJACENT,
                   "planCamera": {"centreMetres": [8, -10], "widthMetres": 90, "pixels": [1280, 840]},
                   "footprintPlan": {key: list(shape.exterior.coords) for key, shape in shapes.items()},
                   "pathPlan": centerline,
                   "streetNarrowestMeasuredMetres": round(min(shapes[FOCAL].distance(shapes[other])
                       for other in ADJACENT if shapes[other].centroid.x < 0), 2),
                   "modelSha256": hashlib.sha256((out / "taikoo-exterior-study.glb").read_bytes()).hexdigest()})
    (out / "study.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
