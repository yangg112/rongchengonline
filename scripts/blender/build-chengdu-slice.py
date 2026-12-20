"""Build the approved v8 route in Blender, using game X/Z on the ground plane."""
import argparse
import hashlib
import heapq
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/processed/chengdu-core-v8"
LOCKED_COMMIT = "2e7af4d199e0b06ea596119377fbd8cbbae455b5"
PALETTE = {
    "ground": "b0a89a", "stone": "c6bbab", "curb": "ece1cf", "road": "525a60",
    "line": "eee6cc", "gold": "c39e62", "water": "619f9d", "green": "819769",
    "leaf": "657d55", "wood": "6f5343", "charcoal": "30383e", "roof": "515960",
    "cream": "dbcdb7", "brick": "aa7d67", "sage": "93a798", "grey": "a1a5a0",
    "glass": "5f8990", "glass-light": "93bcb8", "rust": "ac5545", "teal": "436f64",
    "white": "f4e8d5", "skin": "eab584", "jacket": "db8b4c", "denim": "415362",
    "paving-shadow": "a9a092", "road-shadow": "485158",
}
ROUTE = [(-3, 28), (0, 0), (8, -13), (12, -37), (18, -57), (24, -49),
         (19, -12), (39, -10), (65, -9), (90, -5), (111, 5),
         (125, 19), (137, 26), (153, 36), (174, 46), (183, 55)]
ZONES = [
    ("tianfu", (-30, -83, 42, 35)),
    ("shudu", (42, -31, 101, 29)),
    ("chunxi", (101, -21, 151, 66)),
    ("taikoo", (151, -8, 203, 84)),
]
LABELS = ["天府广场", "四川科技馆", "成都体育中心", "春熙路", "太古里",
          "春熙小食铺", "南街签收点", "老成都火锅", "串串香", "冰粉铺",
          "盖碗茶馆", "采耳", "熊猫周边"]


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deps", type=Path, required=True)
    parser.add_argument("--assets", type=Path, default=ROOT / "apps/client/public/assets/models/v8")
    parser.add_argument("--review", type=Path, default=ROOT / "outputs/chengdu-v8-slice")
    parser.add_argument("--actors-only", action="store_true")
    parser.add_argument("--scale-only", action="store_true")
    parser.add_argument("--taikoo-only", action="store_true")
    opts = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    opts.assets = ROOT / opts.assets
    opts.review = ROOT / opts.review
    opts.deps = ROOT / opts.deps
    return opts


def read_layers():
    manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    hashes = {}
    layers = {}
    for name, layer in manifest["layers"].items():
        layers[name] = []
        for filename in layer["files"]:
            payload = (DATA / filename).read_bytes()
            hashes[filename] = hashlib.sha256(payload).hexdigest()
            layers[name].extend(json.loads(payload))
    return manifest, hashes, layers


def color(hex_value):
    channels = [int(hex_value[index:index + 2], 16) / 255 for index in (0, 2, 4)]
    return tuple(((c + .055) / 1.055) ** 2.4 if c > .04045 else c / 12.92 for c in channels) + (1,)


def materials():
    out = {}
    for key, value in PALETTE.items():
        mat = bpy.data.materials.new(key)
        mat.diffuse_color = color(value)
        node = mat.node_tree.nodes.get("Principled BSDF")
        node.inputs["Base Color"].default_value = mat.diffuse_color
        node.inputs["Roughness"].default_value = .38 if key.startswith("glass") else .85
        out[key] = mat
    return out


def blender_point(x, z, height):
    return (x, -z, height)


class Batch:
    def __init__(self):
        self.data = defaultdict(lambda: ([], []))

    def face(self, material, vertices):
        points, faces = self.data[material]
        faces.append(tuple(range(len(points), len(points) + len(vertices))))
        points.extend(vertices)

    def polygon(self, geometry, height, material):
        for item in polygons(geometry):
            for tri in triangulate(item).geoms:
                coords = list(orient(tri, sign=-1).exterior.coords)[:-1]
                self.face(material, [blender_point(x, z, height) for x, z in coords])

    def wall(self, start, end, bottom, top, material):
        ax, az = start
        bx, bz = end
        self.face(material, [blender_point(ax, az, bottom), blender_point(bx, bz, bottom),
                             blender_point(bx, bz, top), blender_point(ax, az, top)])

    def extrude(self, geometry, bottom, top, wall_mat, roof_mat):
        self.polygon(geometry, top, roof_mat)
        for polygon in polygons(geometry):
            polygon = orient(polygon, sign=1)
            for ring in (polygon.exterior, *polygon.interiors):
                coords = list(ring.coords)
                for start, end in zip(coords, coords[1:]):
                    self.wall(end, start, bottom, top, wall_mat)

    def block(self, x, z, base, width, depth, height, material):
        self.extrude(box(x-width/2, z-depth/2, x+width/2, z+depth/2),
                     base, base+height, material, material)

    def emit(self, parent, origin, mats):
        for key, (points, faces) in self.data.items():
            if not faces:
                continue
            mesh = bpy.data.meshes.new(key)
            mesh.from_pydata([(x-origin[0], y+origin[1], h) for x, y, h in points], [], faces)
            mesh.materials.append(mats[key])
            mesh.update()
            obj = bpy.data.objects.new(key, mesh)
            bpy.context.collection.objects.link(obj)
            obj.parent = parent


def polygons(geometry):
    if geometry.is_empty:
        return
    if geometry.geom_type == "Polygon":
        yield geometry
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from polygons(part)


def polygon(item):
    return Polygon(item["outline"], item.get("holes", []))


def parent_object(name, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    return obj


def rounded(outline, amount):
    return outline.buffer(amount, quad_segs=4).buffer(-amount, quad_segs=4)


def markings(batch, path, road_polygon):
    for distance in range(3, int(path.length) - 2, 5):
        line = substring(path, distance, distance + 1.9)
        batch.polygon(line.buffer(.045, cap_style="flat").intersection(road_polygon), .044, "line")


def zebra(batch, path, distance, width):
    if path.length < distance + 1:
        return
    center = path.interpolate(distance)
    a, b = (path.interpolate(distance - .5), path.interpolate(distance + .5))
    dx, dz = b.x-a.x, b.y-a.y
    length = math.hypot(dx, dz)
    if not length:
        return
    tx, tz = dx/length, dz/length
    for index in range(-2, 3):
        offset = index * width / 5
        x, z = center.x-tz*offset, center.y+tx*offset
        stripe = LineString([(x-tx*.6, z-tz*.6), (x+tx*.6, z+tz*.6)])
        batch.polygon(stripe.buffer(width*.053, cap_style="flat"), .047, "line")


def facade(batch, shape, height, store, label_rows, signs):
    ring = list(orient(shape).exterior.coords)
    edges = [(math.dist(a, b), a, b) for a, b in zip(ring, ring[1:]) if math.dist(a, b) > 2.5]
    edges.sort(key=lambda edge: route_line.distance(LineString(edge[1:]).centroid))
    for index, (length, a, b) in enumerate(edges[:5]):
        facade_edge(batch, length, a, b, height, store if index == 0 else None, label_rows, signs)


def facade_edge(batch, length, a, b, height, store, label_rows, signs):
    tx, tz = (b[0]-a[0])/length, (b[1]-a[1])/length
    nx, nz = tz, -tx

    def strip(at, y, width, tall, material, offset=.035):
        x, z = a[0]+tx*at+nx*offset, a[1]+tz*at+nz*offset
        batch.wall((x+tx*width/2, z+tz*width/2), (x-tx*width/2, z-tz*width/2),
                   y, y+tall, material)

    count = min(14, max(2, int(length/1.35)))
    strip(length*.5, .12, length*.98, .21, "curb")
    strip(length*.5, height-.14, length*.98, .13, "curb")
    for floor in range(1, min(9, int((height-.10)/1.26))):
        for col in range(count):
            at = (col+.5)*length/count
            width = min(1.3, length/count*.78)
            y = floor*1.26+.32
            strip(at, y, width, .78, "glass")
            strip(at-width*.26, y+.06, .05, .66, "glass-light", .064)
            strip(at, y-.04, width+.08, .06, "cream", .069)
    if store:
        for col in range(count):
            at = (col+.5)*length/count
            strip(at, .32, length/count*.83, 1.54, "charcoal")
            strip(at, .40, length/count*.69, 1.36, "glass-light", .066)
            strip(at, .43, .045, 1.22, "cream", .10)
        at = length*.5
        x, z = a[0]+tx*at+nx*.41, a[1]+tz*at+nz*.41
        beam = LineString([(x-tx*length*.46, z-tz*length*.46), (x+tx*length*.46, z+tz*length*.46)])
        batch.extrude(beam.buffer(.46, cap_style="flat"), 2.1, 2.24, store, store)
        if label_rows:
            signs.append([round(x, 2), round(z, 2), 2.62, round(math.atan2(nx, nz), 5),
                          round(min(length*.68, 5.2), 2), label_rows.pop(0)])


def ellipse(x, z, sx, sz):
    return Polygon([(x+sx*math.cos(i*math.tau/48), z+sz*math.sin(i*math.tau/48)) for i in range(48)])


def oval_mesh(batch, x, z, y, sx, sz, sy, material, sides=8, rings=5):
    def point(r, col):
        pitch = r*math.pi/rings
        spin = col*math.tau/sides
        return blender_point(x+sx*math.sin(pitch)*math.cos(spin), z+sz*math.sin(pitch)*math.sin(spin),
                             y+sy*math.cos(pitch))
    for ring in range(rings):
        for col in range(sides):
            a, b = point(ring,col), point(ring,col+1)
            c, d = point(ring+1,col+1), point(ring+1,col)
            batch.face(material, [a,d,c] if ring == 0 else [a,d,b] if ring == rings-1 else [a,d,c,b])


def tree(batch, x, z):
    batch.extrude(Point(x,z).buffer(.13, quad_segs=2), 0, 2.1, "wood", "wood")
    for dx, dz, y, r in [(0,0,2.6,.85), (.53,.21,2.35,.59), (-.48,-.2,2.35,.62)]:
        oval_mesh(batch, x+dx, z+dz, y, r, r*.85, r*1.1, "leaf" if dx else "green", 7, 4)


def emit_trees(placements, parent, origin, mats):
    if not placements:
        return
    prototype = Batch()
    tree(prototype, 0, 0)
    x, z = placements[0]
    before = set(parent.children)
    prototype.emit(parent, (0, 0), mats)
    templates = [obj for obj in parent.children if obj not in before]
    for template in templates:
        template.location = blender_point(x-origin[0], z-origin[1], 0)
        for x, z in placements[1:]:
            instance = template.copy()
            bpy.context.collection.objects.link(instance)
            instance.location = blender_point(x-origin[0], z-origin[1], 0)


def other_streets(batch, path, road_shape, built, trees):
    for length in range(7, int(path.length)-4, 13):
        p = path.interpolate(length)
        q = path.interpolate(length+1)
        dx,dz = q.x-p.x,q.y-p.y
        if math.hypot(dx,dz) < .1:
            continue
        d = math.hypot(dx,dz)
        x,z = p.x-dz/d*2.5,p.y+dx/d*2.5
        if road_shape.covers(Point(x,z)) or built.distance(Point(x,z)) < .7:
            continue
        if (length // 13) % 2:
            trees.append((x,z))
        else:
            batch.block(x,z,0,.13,.13,3.1,"charcoal")
            batch.block(x,z,3.1,.46,.28,.13,"gold")


def write_glb(root, file, *, webp=False):
    bpy.ops.object.select_all(action="DESELECT")
    root.select_set(True)
    for obj in root.children_recursive:
        obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(file), export_format="GLB", use_selection=True,
                              export_meshopt_compression_enable=True, export_meshopt_extension="EXT_meshopt_compression",
                              export_gpu_instances=True, export_animations=False, export_yup=True,
                              export_image_format="WEBP" if webp else "AUTO")


def zone_geometry(zone, bounds, layers, mats, target, street=None):
    region = box(*bounds)
    origin = (region.centroid.x, region.centroid.y)
    root = parent_object(zone)
    detail, medium, distant, base = Batch(), Batch(), Batch(), Batch()
    trees = []
    base.polygon(region, -.045, "ground")
    paths = []
    for feature in layers["roads"]:
        raw = LineString(feature["centerline"])
        if not raw.intersects(region):
            continue
        paths.append((feature, raw))
    surface = unary_union([line.buffer(f["width"]/2, cap_style="flat", join_style="round")
                           for f,line in paths if f["grade"] == "surface"]).intersection(region)
    walk = unary_union([line.buffer(f["width"]/2+.75, cap_style="flat", join_style="round")
                        for f,line in paths if f["grade"] == "surface"]).intersection(region)
    curb = surface.buffer(.125, quad_segs=3).intersection(walk).difference(surface)
    base.polygon(walk.difference(surface), .055, "stone")
    base.polygon(curb, .073, "curb")
    base.polygon(surface, .026, "road")
    if zone in ("chunxi", "taikoo"):
        pedestrian = unary_union([line.buffer(f["width"]/2+.24, cap_style="flat")
                                  for f,line in paths if f.get("sourceClass") in ("pedestrian", "footway", "path")
                                  and f["grade"] == "surface"]).intersection(region)
        motor = unary_union([line.buffer(f["width"]/2+.14, cap_style="flat")
                             for f,line in paths if f["class"] != "lane"]).intersection(region)
        alleys = pedestrian.difference(motor)
        if zone == "taikoo":
            stone_corridor = box(158,16,185,50)
            stone_lanes = unary_union([line.buffer(f["width"]/2, cap_style="flat")
                                      for f,line in paths if f["class"] == "lane" and f["grade"] == "surface"])
            alleys = alleys.union(stone_lanes.intersection(stone_corridor).difference(motor))
        base.polygon(alleys, .048, "granite")
        art.paving(detail, alleys, .067, .74, .51, limit=2800)
        art.paving(detail, walk.difference(surface).intersection(route_line.buffer(12)), .064, .81, .54, limit=2100)
    else:
        alleys = Polygon()
    roads = []
    square_shape = next(polygon(f) for f in layers["openSpaces"] if f["id"] == "tianfu-square")
    marked_surface = surface.difference(square_shape)
    for feature, line in paths:
        clipped = line.intersection(region)
        for part in lines(clipped):
            roads.append(list(part.coords))
            if feature["class"] == "arterial":
                markings(detail, part, marked_surface)
                if part.length > 15 and not square_shape.intersects(part.interpolate(3.7)):
                    zebra(detail, part, 3.7, feature["width"])
            if feature["grade"] == "bridge":
                base.polygon(part.buffer(feature["width"]/2, cap_style="flat").intersection(region), .086, "road")
    water = unary_union([polygon(f).intersection(region) for f in layers["waterAreas"]
                         if polygon(f).intersects(region)])
    green = unary_union([polygon(f).intersection(region) for f in layers["parks"]
                         if polygon(f).intersects(region)]).difference(walk.union(water))
    base.polygon(green, .012, "green")
    if not water.is_empty:
        base.polygon(rounded(water, .72).intersection(region), .005, "water")
        base.polygon(water.buffer(.55, quad_segs=4).difference(water).intersection(region).difference(walk),
                     .015, "stone")
    open_spaces = []
    for feature in layers["openSpaces"]:
        shape = polygon(feature)
        if not region.covers(shape.representative_point()):
            continue
        open_spaces.append(list(shape.exterior.coords))
        base.polygon(shape, .065, "stone")
        if feature["id"] == "tianfu-square":
            art.plaza_art(detail, shape, ellipse, trees, blender_point)
    blocks = [polygon(f).intersection(region) for f in layers["blocks"] if polygon(f).intersects(region)]
    base.polygon(unary_union(blocks).difference(walk.union(green).union(water)).difference(
        unary_union([Polygon(shape) for shape in open_spaces])), -.018, "stone")
    buildings, shapes, signs, ortho = [], [], [], []
    commercial = [list(range(5, 10)), list(range(10, 13))]
    label_queue = commercial[0][:] if zone == "chunxi" else commercial[1][:] if zone == "taikoo" else []
    plaza = unary_union([Polygon(outline) for outline in open_spaces])
    candidates = []
    for feature in layers["buildings"]:
        shape = polygon(feature)
        if not region.covers(shape.representative_point()) or shape.area < .85:
            continue
        if street and shape.intersects(street.REPLACEMENT):
            pieces = polygons(shape.difference(street.REPLACEMENT.buffer(.07)))
            for index, piece in enumerate(pieces):
                if piece.area >= 2:
                    candidates.append(({**feature, "id": f"{feature['id']}-adjacent-{index}"}, piece, False))
            continue
        landmark = feature["id"] in {"science-museum-main","sports-center"}
        if not landmark and plaza.covers(shape.representative_point()):
            continue
        candidates.append((feature, shape, landmark))
    # Tiles occasionally return overlapping pieces for OSM building parts.
    # Keep the outer volume and model any required height steps explicitly.
    selected = []
    from shapely.strtree import STRtree
    index = STRtree([shape for _, shape, _ in candidates])
    for i, (feature, shape, landmark) in enumerate(candidates):
        if not landmark and any(
            j != i and (candidates[j][1].area > shape.area or
                        (candidates[j][1].area == shape.area and j < i))
            and shape.intersection(candidates[j][1]).area > shape.area * .82
            for j in index.query(shape, predicate="intersects")
        ):
            continue
        selected.append((feature, shape, landmark))
    obstacles = unary_union([shape for _,shape,_ in selected])
    frontage_line = route_line.union(LineString([(167.5,20.8),(173,24),(176,34),(172,45)])) if zone == "taikoo" else route_line
    for feature, shape, landmark in sorted(selected, key=lambda item: route_line.distance(item[1])):
        dist = route_line.distance(shape)
        if dist > 29 and shape.area < 20:
            continue
        if not landmark and shape.area < 2.0 and dist > 9:
            continue
        palette = ("cream","sage","grey","brick")
        shade = palette[int(hashlib.md5(feature["id"].encode()).hexdigest()[-3:],16)%len(palette)]
        height = min(17, max(2.9, 2.15 + math.sqrt(shape.area)*.63))
        exact = landmark or dist < 9
        near_shape = shape if exact else shape.simplify(.26, preserve_topology=True)
        buildings.append({"id": feature["id"], "outline": list(near_shape.exterior.coords),
                          "holes": [list(ring.coords) for ring in near_shape.interiors]})
        shapes.append(near_shape)
        ortho.append((shape, near_shape, exact))
        if feature["id"] == "sports-center":
            art.stadium(detail, shape)
            medium.extrude(shape.difference(shape.buffer(-2.6)), 0, 2.2, "cream", "stone")
            distant.extrude(shape.difference(shape.buffer(-2.6)), 0, 2.0, "cream", "stone")
            continue
        if feature["id"] == "science-museum-main":
            height = 5.7
            art.science_museum(detail, shape, height)
            signs.append([-.44,-22.06,5.37,0,4.8,1])
        elif feature["id"] == "building-178768220-0-12":
            # The registered aerial shows a low entrance canopy on the plaza axis.
            # Retain its perimeter and use a stylized roof height.
            height = .72
            detail.extrude(near_shape, .02, height, "stone", "grey")
            detail.extrude(near_shape.buffer(-.52), height, 1.05, "grey", "glass")
        elif zone in ("chunxi", "taikoo") and frontage_line.distance(shape) < 24 and shape.area > 3:
            style, height = art.weighted_style(feature["id"], shape, zone)
            shade = {"timber": "cream", "glass": "glass", "retail": shade}[style]
            detail.extrude(near_shape, 0, height, shade, "granite" if style == "glass" else "roof")
            seed = int(hashlib.md5(feature["id"].encode()).hexdigest()[-3:], 16)
            if style == "timber":
                art.tile_roof(detail, near_shape, height, blender_point)
                art.tile_roof(medium, near_shape, height, blender_point, ribs=False)
            if style == "retail" and shape.area >= 140:
                upper = near_shape.buffer(-.9).simplify(.15, preserve_topology=True)
                for crown in polygons(upper):
                    if crown.area > 18:
                        top = height+min(7.5,math.sqrt(crown.area)*.51)
                        detail.extrude(crown, height-.02, top, "glass", "granite")
                        for a,b in zip(list(orient(crown).exterior.coords),list(orient(crown).exterior.coords)[1:]):
                            if math.dist(a,b)>1.25:
                                art.curtain_wall(art.Bay(detail,a,b), top, "glass-light", height+.13)
                        medium.extrude(crown, height-.02, top, "glass", "granite")
                        distant.extrude(crown, height-.02, top, "glass", "granite")
            art.street_facades(detail, near_shape, height, style, frontage_line.distance(shape) < 13,
                               obstacles, frontage_line, signs, label_queue, seed)
        else:
            detail.extrude(near_shape, 0, height, shade, "roof")
            if dist < 25 and shape.area > 8:
                facade(detail, near_shape, height, None, label_queue, signs)
        medium.extrude(shape if exact else shape.simplify(.45), 0, height, shade, "roof")
        if exact or shape.area >= 10:
            distant.extrude(shape if landmark else shape.simplify(.75), 0, height, shade, "roof")
    built = unary_union(shapes)
    contact = built.buffer(.18, quad_segs=2).difference(built).intersection(region)
    base.polygon(contact.difference(surface.union(water)), .057, "paving-shadow")
    from shapely.affinity import translate
    shade = unary_union([translate(shape, xoff=1.2, yoff=-.8).buffer(.23, quad_segs=3)
                         for shape in shapes if shape.area > 12])
    base.polygon(shade.intersection(surface).difference(built.union(alleys).union(square_shape)), .033, "road-shadow")
    prop_points = {
        "tianfu": [(-11.7,6.5,"bench"),(11.8,6.5,"bench"),(13,4.5,"bin")],
        "chunxi": [(143,46.15,"bench"),(144.3,46.15,"bin"),(145.35,46.4,"lamp"),(139.2,44.5,"lamp"),
                   (145.22,47.72,"bike"),(146.24,48.16,"bike")],
        "taikoo": [(170,23,"tea"),(176.6,24,"bench"),(176.1,24.8,"bin"),(176.55,21.2,"lamp")],
    }
    from shapely.ops import nearest_points
    occupied = Polygon()
    for x,z,kind in prop_points.get(zone, []):
        point = Point(x,z)
        radius = {"tea": .76, "bench": .62, "bike": .48, "lamp": .16, "bin": .22}[kind]
        allowed = region.buffer(-radius).difference(unary_union([
            built.buffer(radius), surface.buffer(radius), water.buffer(radius),
            route_line.buffer(radius+.9), occupied.buffer(radius+.12),
        ]))
        if allowed.is_empty or allowed.distance(point) > 2.65:
            continue
        placement = nearest_points(allowed, point)[0]
        occupied = occupied.union(placement.buffer(radius))
        if kind == "bike":
            art.bicycle(detail, placement.x, placement.y, blender_point)
        else:
            art.terrace_props(detail, placement.x, placement.y, kind, oval_mesh)
    for f,line in paths:
        if f["class"] == "arterial":
            for path in lines(line.intersection(region)):
                other_streets(detail,path,surface,built,trees)
    anchors = {"tianfu": [(-9,7,0),(20.9,-54,2)],
               "chunxi": [(126,24.1,3)], "taikoo":[(171.3,47.9,4)]}
    for x,z,row in anchors.get(zone, []):
        detail.block(x,z,0,.12,.12,2.75,"charcoal")
        signs.append([x,z+.09,2.76,0,2.8,row])
    if zone == "chunxi":
        # Face the south sidewalk with an original panda silhouette.
        panda_wall = min(shapes, key=lambda shape: shape.distance(Point(145.08,28.72)))
        p = panda_wall.exterior.interpolate(panda_wall.exterior.project(Point(142.28,37.22)))
        nx, nz = -.5145, .8575
        x,z = p.x+nx*.43,p.y+nz*.43
        for dx,dz,y,sx,sz,sy,mat in [
            (0,0,5.8,.90,.40,1.05,"white"),(.13,.1,6.92,.72,.40,.64,"white"),
            (-.42,.1,7.35,.22,.19,.23,"charcoal"),(.60,.1,7.35,.22,.19,.23,"charcoal"),
            (-.13,.47,7.0,.15,.07,.19,"charcoal"),(.39,.47,7.0,.15,.07,.19,"charcoal"),
            (.14,.50,6.76,.12,.06,.09,"charcoal"),(-.75,.04,6.08,.24,.24,.64,"charcoal"),
            (.86,.04,6.39,.22,.23,.65,"charcoal"),(-.41,.04,4.96,.27,.23,.44,"charcoal"),
            (.40,.04,5.00,.27,.23,.44,"charcoal")]:
            oval_mesh(detail,x+dx*nz+dz*nx,z-dx*nx+dz*nz,y,sx,sz,sy,mat,10,6)
    base.emit(parent_object("ground",root),origin,mats)
    for level,batch in enumerate((detail,medium,distant)):
        section = parent_object(f"LOD{level}",root)
        batch.emit(section,origin,mats)
        if level == 0:
            emit_trees(trees,section,origin,mats)
    write_glb(root, target / f"{zone}.glb")
    root.location = blender_point(*origin, 0)
    for obj in root.children:
        obj.hide_render = obj.name.startswith(("LOD1","LOD2"))
        if obj.hide_render:
            for child in obj.children_recursive:
                child.hide_render = True
    if street:
        for index, shape in enumerate(street.FOOTPRINTS):
            buildings.append({"id": f"taikoo-v3-{index+1}", "outline": list(shape.exterior.coords), "holes": []})
        signs = [sign for sign in signs if not street.PAVING.covers(Point(sign[0],sign[1]))]
        street_signs = street.emit(Batch, parent_object, color, blender_point, oval_mesh, write_glb, target)
        signs.extend(street_signs)
    result = {"id": zone, "bounds": bounds, "origin": origin, "buildings": buildings,
            "water": [{"outline": list(w.exterior.coords), "holes": [list(r.coords) for r in w.interiors]}
                      for w in polygons(water)], "roads": roads, "signs": signs}, ortho
    if street:
        result[0]["street"] = {"file": "taikoo-street.glb", "origin": street.ORIGIN,
                               "bounds": street.PAVING.bounds, "centerline": [street.START, street.END],
                               "signs": street_signs}
        result[0]["streetPrototype"] = street.PROTOTYPE
    return result


def lines(geometry):
    if geometry.geom_type == "LineString" and not geometry.is_empty:
        yield geometry
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from lines(part)


def export_actor(name, mats, out, review, body):
    root = parent_object(name)
    for key, pivot, batch in body:
        bone = parent_object(key, root)
        bone.location = blender_point(pivot[0],pivot[1],0)
        batch.emit(bone, pivot[:2], mats)
        for child in bone.children:
            child.location.z = -pivot[2]
    bpy.context.view_layer.update()
    # Bake meter-scale dimensions into the meshes and animation pivot translations.
    dimensions = {"rider": (.46, None, 1.4), "scooter": (None, 1.8, 1.0)}[name]
    meshes = [obj for obj in root.children_recursive if obj.type == "MESH"]
    points = [obj.matrix_world @ vertex.co for obj in meshes for vertex in obj.data.vertices]
    lower = Vector(tuple(min(p[i] for p in points) for i in range(3)))
    upper = Vector(tuple(max(p[i] for p in points) for i in range(3)))
    factors = Vector(tuple(size / (upper[i] - lower[i]) if size else dimensions[2] / (upper.z - lower.z)
                           for i, size in enumerate(dimensions)))
    origin = Vector(((lower.x+upper.x)/2, (lower.y+upper.y)/2, lower.z))
    def in_meters(point):
        return Vector(tuple(value * factor for value, factor in zip(point, factors)))

    for bone in root.children:
        bone.location = in_meters(bone.location - origin)
        for child in bone.children:
            child.location = in_meters(child.location)
            for vertex in child.data.vertices:
                vertex.co = in_meters(vertex.co)
            child.data.update()
    triangles = sum(len(p.vertices) - 2 for obj in root.children_recursive if obj.type == "MESH"
                    for p in obj.data.polygons)
    write_glb(root, out / f"{name}.glb")
    root.hide_render = True
    for child in root.children_recursive:
        child.hide_render = True
    return triangles


def rider(mats, out, review):
    body, left, right, left_arm, right_arm = (Batch() for _ in range(5))
    def oval(batch,x,z,y,sx,sz,sy,mat):
        oval_mesh(batch,x,z,y,sx,sz,sy,mat,8,5)
    oval(body,0,0,1.02,.255,.16,.31,"jacket")
    oval(body,0,.015,.78,.22,.126,.14,"denim")
    oval(body,0,.015,1.45,.252,.207,.24,"skin")
    oval(body,0,-.008,1.575,.279,.238,.19,"teal")
    oval(body,0,.125,1.61,.242,.14,.05,"charcoal")
    oval(body,0,-.186,1.571,.154,.068,.047,"white")
    for x in [-.096,.096]:
        oval(body,x,.197,1.47,.024,.016,.031,"charcoal")
    oval(body,0,.21,1.405,.037,.022,.038,"skin")
    body.block(0,-.192,.87,.38,.235,.42,"rust")
    body.block(0,-.195,1.263,.396,.252,.038,"honey")
    body.block(0,-.319,1.02,.24,.025,.055,"white")
    for x in (-.142,.142):
        body.block(x,-.323,.896,.025,.015,.37,"charcoal")
        body.block(x,.146,.901,.031,.023,.255,"charcoal")
    for sign, leg, arm in [(-1,left,left_arm),(1,right,right_arm)]:
        x = sign*.13
        oval(leg,x,0,.48,.095,.106,.26,"denim")
        oval(leg,x,.027,.20,.078,.081,.17,"denim")
        oval(leg,x,.075,.085,.091,.152,.07,"charcoal")
        xx = sign*.278
        oval(arm,xx,.005,1.048,.090,.084,.18,"jacket")
        oval(arm,xx,.011,.864,.064,.069,.101,"jacket")
        oval(arm,xx,.016,.767,.065,.057,.067,"skin")
    return export_actor("rider",mats,out,review,[
        ("body",(0,0,0),body),("leftLeg",(-.13,0,.74),left),("rightLeg",(.13,0,.74),right),
        ("leftArm",(-.24,0,1.24),left_arm),("rightArm",(.24,0,1.24),right_arm)])


def scooter(mats, out, review, articulated=False):
    model = Batch()
    wheels=[]
    for z in [-.49,.48]:
        wheel=Batch() if articulated else model
        wheels.append(wheel)
        oval_mesh(wheel,0,z,.225,.087,.225,.225,"charcoal",12,6)
        oval_mesh(wheel,0,z,.225,.092,.123,.123,"grey",10,5)
        for x in (-.105,.105):
            oval_mesh(wheel,x,z,.225,.019,.055,.055,"charcoal",8,4)
    oval_mesh(model,0,-.24,.39,.218,.43,.15,"teal",10,6)
    oval_mesh(model,0,.38,.47,.166,.19,.283,"teal",10,6)
    model.block(0,.01,.27,.33,.59,.09,"charcoal")
    oval_mesh(model,0,-.24,.68,.194,.274,.067,"charcoal",10,5)
    cockpit=Batch() if articulated else model
    column_z=.20 if articulated else .40
    if articulated:
        # Rear-swept steering column brings the grips within the rider's reach.
        ring=lambda z,y:[blender_point(x,z+dz,y) for x,dz in [(-.036,-.035),(.036,-.035),(.036,.035),(-.036,.035)]]
        low,high=ring(.37,.61),ring(column_z,1.075)
        for i in range(4): model.face("grey",[low[i-1],low[i],high[i],high[i-1]])
        model.face("grey",high)
    else:
        model.block(0,.37,.62,.063,.059,.42,"grey")
    cockpit.block(0,column_z,1.05,.59,.067,.06,"charcoal")
    model.block(0,-.56,.61,.39,.35,.30,"rust")
    model.block(0,-.56,.895,.41,.365,.042,"charcoal")
    model.block(0,-.736,.78,.21,.024,.047,"white")
    for x in [-.262,.262]:
        cockpit.block(x,column_z-.005,1.09,.032,.038,.135,"grey")
        oval_mesh(cockpit,x,column_z-.005,1.25,.069,.035,.056,"glass",8,4)
    oval_mesh(model,0,.545,.62,.124,.035,.072,"white",8,4)
    oval_mesh(model,0,-.65,.46,.087,.023,.044,"rust",8,4)
    model.block(0,-.681,.373,.114,.019,.034,"white")
    body=[("frame",(0,0,0),model)]
    if articulated:
        body += [("rearWheel",(0,-.49,.225),wheels[0]),("frontWheel",(0,.48,.225),wheels[1]),
                 ("steering",(0,column_z,1.06),cockpit)]
    return export_actor("scooter",mats,out,review,body)


def scale_references(mats, out):
    destination = out / "scale"
    destination.mkdir(exist_ok=True)
    door = Batch()
    for x in (-.93, .93):
        door.block(x, 0, 0, .15, .3, 2.8, "wood")
    door.block(0, 0, 2.62, 1.84, .3, .18, "wood")
    door.block(0, -.045, .03, 1.73, .12, 2.58, "glass")
    door.block(0, .024, .03, .047, .048, 2.59, "charcoal")
    taikoo = Batch()
    plot = box(-4,-3.3,4,3.3)
    taikoo.extrude(plot, 0, 7.6, "cream", "roof")
    taikoo.extrude(plot, 0, .42, "granite", "granite")
    art.tile_roof(taikoo, plot, 7.6, blender_point)
    bay = art.Bay(taikoo, (4,3.3), (-4,3.3))
    art.timber_front(bay, 7.6, True)
    art.shop_windows(bay, 4, "timber")
    max_height = max(point[2] for vertices, _ in taikoo.data.values() for point in vertices)
    for vertices, _ in taikoo.data.values():
        vertices[:] = [(x, y, h * 10 / max_height) for x, y, h in vertices]
    commercial = Batch()
    commercial.extrude(box(-6,-4.8,6,4.8), 0, 22, "cream", "granite")
    commercial.extrude(box(-5,-4.4,5,4.4), 22, 25, "glass", "granite")
    for edge in [((6,4.8),(-6,4.8)), ((-6,4.8),(-6,-4.8))]:
        bay = art.Bay(commercial, *edge)
        art.curtain_wall(bay, 22, "charcoal", 3.05)
        art.shop_windows(bay, 5, "retail")
    road = Batch()
    road.block(0, 0, 0, 14, 64, .16, "road")
    for z in range(-30, 31, 5):
        road.block(0, z, .16, .11, 2.1, .003, "line")
    for x in (-6.78, 6.78):
        road.block(x, 0, .16, .10, 64, .003, "line")
    for name, batch in (("door", door), ("taikoo", taikoo), ("commercial", commercial), ("road", road)):
        root = parent_object(name)
        batch.emit(root, (0,0), mats)
        bpy.context.view_layer.update()
        vertices = [vertex.co for obj in root.children for vertex in obj.data.vertices]
        offset = Vector(((min(v.x for v in vertices) + max(v.x for v in vertices))/2,
                         (min(v.y for v in vertices) + max(v.y for v in vertices))/2, 0))
        for obj in root.children:
            for vertex in obj.data.vertices:
                vertex.co -= offset
            obj.data.update()
        write_glb(root, destination / f"{name}.glb")


def skyline(mats, out):
    root = parent_object("tower339")
    batch = Batch()
    batch.extrude(ellipse(0,0,1.3,1.3),0,30,"grey","grey")
    batch.extrude(ellipse(0,0,3.5,3.5),25.2,27.1,"rust","curb")
    batch.extrude(ellipse(0,0,.37,.37),27.1,39,"grey","grey")
    batch.extrude(ellipse(0,0,.17,.17),39,45,"rust","white")
    batch.emit(root,(0,0),mats)
    write_glb(root,out/"tower339.glb")
    root.location = blender_point(310.62,-35.05,0)


def render_review(out):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.display.shading.background_type = "WORLD"
    scene.world = bpy.data.worlds.new("sky")
    scene.world.color = (.18,.25,.30)
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"
    center = (86.5,.5)
    camera_data = bpy.data.cameras.new("review")
    camera = bpy.data.objects.new("review",camera_data)
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    camera_data.clip_end = 650
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 233
    camera.location = blender_point(*center, 200)
    camera.rotation_euler = (0,0,0)
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1147
    scene.render.filepath = str(out/"blender-ortho.png")
    bpy.ops.render.render(write_still=True)
    camera_data.type = "PERSP"
    camera_data.angle = math.radians(51)
    scene.render.resolution_x = 1300
    scene.render.resolution_y = 800
    for name, eye, look in [
        ("plaza", (.1,11.1,5.5),(0,-12,1.7)),
        ("chunxi", (145,50,3.8),(142,37.8,4.0)),
        ("taikoo", (168.5,20.8,2.8),(177,34,2.3)),
    ]:
        camera.location = blender_point(*eye)
        camera.rotation_euler = (Vector(blender_point(*look))-camera.location).to_track_quat("-Z","Y").to_euler()
        scene.render.filepath = str(out/f"blender-{name}.png")
        bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"chengdu-v8-slice.blend"))


def render_taikoo_review(out, street):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.color_type = "MATERIAL"
    shading.show_shadows = True
    shading.show_cavity = True
    shading.background_type = "WORLD"
    scene.world = bpy.data.worlds.new("Taikoo review background")
    scene.world.color = (.23,.29,.32)
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 960
    data = bpy.data.cameras.new("Taikoo review camera")
    camera = bpy.data.objects.new("Taikoo review camera", data)
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    data.type = "ORTHO"
    data.ortho_scale = 27
    center = Vector(blender_point(*street.ORIGIN,0))
    camera.location = center + Vector((0,0,48))
    camera.rotation_euler = (0,0,0)
    scene.render.filepath = str(out/"taikoo-blender-ortho.png")
    bpy.ops.render.render(write_still=True)
    camera.location = Vector(blender_point(*street.world(14,22),26))
    camera.rotation_euler = (center + Vector((0,0,3)) - camera.location).to_track_quat("-Z","Y").to_euler()
    scene.render.filepath = str(out/"taikoo-blender-roofs.png")
    bpy.ops.render.render(write_still=True)


def checked_route(zones):
    """Find a continuous walkable line through the required stops."""
    from functools import lru_cache
    from shapely.prepared import prep

    footprint = prep(unary_union([box(*region["bounds"]) for region in zones]))
    solids = prep(unary_union([polygon(item) for region in zones
                              for item in region["buildings"] + region["water"]]).buffer(.38))
    step = .5

    @lru_cache(maxsize=None)
    def free(x, z):
        point = Point(x*step, z*step)
        return footprint.covers(point) and not solids.covers(point)

    def path(a, b):
        queue, visited, origin = [(math.dist(a,b), 0, a)], {a: 0}, {}
        xmin, xmax = min(a[0],b[0])-110, max(a[0],b[0])+110
        zmin, zmax = min(a[1],b[1])-110, max(a[1],b[1])+110
        while queue:
            _, distance, current = heapq.heappop(queue)
            if distance != visited[current]:
                continue
            if current == b:
                result = [b]
                while result[-1] != a:
                    result.append(origin[result[-1]])
                return [(x*step,z*step) for x,z in reversed(result)]
            x,z = current
            for dx,dz in [(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]:
                nx,nz = neighbor = x+dx,z+dz
                if not (xmin < nx < xmax and zmin < nz < zmax and free(nx,nz)):
                    continue
                if dx and dz and not (free(nx,z) and free(x,nz)):
                    continue
                cost = distance + math.hypot(dx,dz)
                if cost < visited.get(neighbor, math.inf):
                    visited[neighbor] = cost
                    origin[neighbor] = current
                    heapq.heappush(queue,(cost+math.dist(neighbor,b),cost,neighbor))
        raise ValueError(f"No walkable route between {a} and {b}")

    anchors = [(2,25), (0,4), (0,-18), (20,-54), (24,-49), (19,-12),
               (48,-10), (90,-5), (119,18), (126,23), (134,37),
               (151,35), (153,37), (172,46.5)]
    grid = [(round(x/step),round(z/step)) for x,z in anchors]
    for point in grid:
        if not free(*point):
            raise ValueError(f"Blocked route anchor {point}")
    result = []
    for start,end in zip(grid,grid[1:]):
        result.extend(path(start,end)[:-1])
    return [*result, anchors[-1]]


def main():
    global Polygon, Point, LineString, box, orient, unary_union, substring, triangulate, route_line, art
    opts = arguments()
    sys.path.insert(0, str(opts.deps))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from shapely import constrained_delaunay_triangles as triangulate
    from shapely.geometry import LineString, Point, Polygon, box
    from shapely.geometry.polygon import orient
    from shapely.ops import substring, unary_union
    import chengdu_visual_modules as art
    import taikoo_street
    PALETTE.update(art.PALETTE)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    opts.assets.mkdir(parents=True,exist_ok=True)
    opts.review.mkdir(parents=True,exist_ok=True)
    if opts.actors_only:
        mats = materials()
        triangles = {"rider": rider(mats, opts.assets, opts.review),
                     "scooter": scooter(mats, opts.assets, opts.review)}
        assert triangles["rider"] <= 2000 and triangles["scooter"] <= 3000, triangles
        print(triangles)
        return
    if opts.scale_only:
        scale_references(materials(), opts.assets)
        return
    manifest, hashes, layers = read_layers()
    route_line = LineString(ROUTE)
    mats = materials()
    if opts.taikoo_only:
        runtime_file = opts.assets / "slice.json"
        runtime = json.loads(runtime_file.read_text(encoding="utf-8"))
        assert runtime["sourceSha256"] == hashes, "The approved v8 source has changed"
        name, bounds = ZONES[-1]
        zone, _ = zone_geometry(name, bounds, layers, mats, opts.assets, taikoo_street)
        runtime["zones"][-1] = zone
        runtime["route"] = checked_route(runtime["zones"])
        runtime["labels"] = LABELS + taikoo_street.LABELS
        runtime["signSubtitles"] = taikoo_street.TEXT
        runtime["visualVersion"] = 5
        runtime_file.write_text(json.dumps(runtime, ensure_ascii=False, separators=(",",":")), encoding="utf-8")
        render_taikoo_review(opts.review, taikoo_street)
        return
    zones, measurements = [], []
    for name, bounds in ZONES:
        zone, orthographic = zone_geometry(name,bounds,layers,mats,opts.assets, taikoo_street if name == "taikoo" else None)
        zones.append(zone)
        measurements.extend(orthographic)
    triangles = {"rider": rider(mats,opts.assets,opts.review), "scooter": scooter(mats,opts.assets,opts.review)}
    assert triangles["rider"] <= 2000 and triangles["scooter"] <= 3000, triangles
    skyline(mats,opts.assets)
    module_dir = opts.assets/"modules"
    module_dir.mkdir(exist_ok=True)
    art.export_modules(Batch, parent_object, mats, write_glb, module_dir, blender_point)
    walkable = checked_route(zones)
    runtime = {"visualVersion": 5, "sourceCommit": LOCKED_COMMIT, "sourceSha256": hashes, "attribution": manifest["meta"]["attribution"],
               "labels": LABELS + taikoo_street.LABELS, "signSubtitles": taikoo_street.TEXT,
               "zones": zones, "route": walkable, "triangles": triangles}
    (opts.assets/"slice.json").write_text(json.dumps(runtime,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    exact = [source.hausdorff_distance(model) for source,model,is_exact in measurements if is_exact]
    simplified = [source.hausdorff_distance(model) for source,model,is_exact in measurements if not is_exact]
    (opts.review/"geometry-check.json").write_text(json.dumps({
        "generatedBuildings": len(measurements), "exactFootprints": len(exact),
        "maxExactDeviationGameUnits": max(exact, default=0),
        "maxSimplifiedDeviationGameUnits": max(simplified, default=0),
        "walkableRouteLengthGameUnits": round(LineString(walkable).length,1),
        "triangles": triangles,
    },indent=2),encoding="utf-8")
    render_review(opts.review)


if __name__ == "__main__":
    main()
