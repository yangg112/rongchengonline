"""One meter-scale Taikoo alley commissioned for the V3 street review."""
import math

import bpy
import numpy as np
from shapely.affinity import affine_transform
from shapely.geometry import box
from shapely.ops import unary_union

from chengdu_visual_modules import Bay, tile_roof

START = (172.25, 45.99)
END = (178.77, 33.19)
LENGTH = math.dist(START, END)
FORWARD = tuple((end-start)/LENGTH for start, end in zip(START, END))
RIGHT = (-FORWARD[1], FORWARD[0])
ORIGIN = (176, 39)

# Each repeatable kit bay has its own setback and a passage between the rows.
BAYS = (
    (-7.15, -.8, -3.15, 4.85, "tile", 9.7, 10),
    (-7.30, 5.12, -3.06, 10.02, "tile", 10.1, 13),
    (-7.45, 10.33, -3.50, 14.15, "gallery", 10.8, 15),
    (3.42, -.1, 7.15, 4.75, "gallery", 9.5, 14),
    (3.16, 5.28, 7.45, 10.40, "gallery", 11.6, 15),
    (3.64, 10.78, 7.56, 14.22, "tile", 9.3, 13),
)
LABELS = ["山岚冰粉", "竹影咖啡", "拾光艺廊"]
TEXT = {
    10: "Gaiwan Tea", 13: "Shanlan Desserts", 14: "Bamboo Coffee", 15: "Shiguang Gallery",
}

def world(u, v):
    return (START[0]+RIGHT[0]*u+FORWARD[0]*v, START[1]+RIGHT[1]*u+FORWARD[1]*v)


def plan(left, front, right, back):
    return affine_transform(box(left, front, right, back), (RIGHT[0], FORWARD[0], RIGHT[1], FORWARD[1], *START))


FOOTPRINTS = [plan(*bay[:4]) for bay in BAYS]
PAVING = plan(-7.75, -1.5, 7.8, 14.85).union(plan(-4.5, 14.75, 4.5, 17.3))
REPLACEMENT = unary_union(FOOTPRINTS + [plan(-3.2, -.9, 3.2, 14.35), plan(-5.65, 13.85, 5.65, 22.9)])

FINISHES = {
    "shi-stone": ("aba699", .84, "pavers"),
    "shi-rim": ("c3b7a6", .81, "grain"),
    "shi-tile": ("515c65", .78, "roof"),
    "shi-plaster": ("ded5c7", .87, "grain"),
    "shi-brick": ("777774", .84, "brick"),
    "shi-wood": ("765444", .61, "wood"),
    "shi-dark": ("353c42", .4, None),
    "shi-glass": ("88a8a9", .2, None),
    "shi-glass-back": ("4c6873", .33, None),
    "shi-reflection": ("d4e5e8", .27, None),
    "shi-copper": ("c1976c", .5, None),
    "shi-warm": ("e1ab71", .5, None),
    "shi-green": ("65784c", .92, "grain"),
    "shi-gold": ("b1a260", .88, "grain"),
    "shi-soil": ("534a3b", .96, "grain"),
    "shi-shadow": ("878175", 1, "pavers"),
    "visitor-linen": ("bc9e79", .95, None),
    "visitor-indigo": ("546579", .93, None),
    "visitor-sage": ("75877b", .95, None),
    "visitor-light-skin": ("ce9a7e", .93, None),
    "visitor-deep-skin": ("8d6854", .91, None),
}


def surface_texture(name, pattern, seed):
    """Generate tileable color variation at one repeat per meter."""
    size = 128
    yy, xx = np.indices((size,size))
    random = np.random.default_rng(seed)
    noise = random.normal(0, .018, (size,size))
    grain = .94 + noise*.5 + .012*np.sin(xx*np.pi/16)*np.cos(yy*np.pi/32)
    if pattern in ("brick", "pavers"):
        course = 16 if pattern == "brick" else 64
        length = 32 if pattern == "brick" else 128
        seam = (yy % course < 2) | ((xx + (yy//course % 2)*(length//2)) % length < 2)
        grain += (((xx + yy//course * 11) // (length//2)) % 3 - 1) * .024
        grain[seam] *= .68
    if pattern == "wood":
        grain += .046*np.sin((xx+2*np.sin(yy*np.pi/64))*np.pi/8)
    if pattern == "roof":
        grain += .05*np.cos(xx*np.pi/8) - .12*(yy % 32 == 0)
    image = bpy.data.images.new(name, width=size, height=size, alpha=False)
    pixels = np.ones((size,size,4), dtype=np.float32)
    pixels[:,:,:3] = np.clip(grain[:,:,None], .25, 1)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    # Use the same packed image for all batches with this finish.
    return image


def materials(color):
    out = {}
    for index, (name, (shade, roughness, pattern)) in enumerate(FINISHES.items()):
        mat = bpy.data.materials.new(name)
        mat.diffuse_color = color(shade)
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        bsdf = nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = mat.diffuse_color
        bsdf.inputs["Roughness"].default_value = roughness
        if pattern:
            node = nodes.new("ShaderNodeTexImage")
            # Tints are baked into the packed image so glTF can export the texture directly.
            node.image = surface_texture(name, pattern, index)
            values = np.empty(128*128*4, dtype=np.float32)
            node.image.pixels.foreach_get(values)
            values = values.reshape(-1,4)
            values[:,:3] *= np.array([int(shade[i:i+2],16)/255 for i in (0,2,4)])
            node.image.pixels.foreach_set(values.ravel())
            node.image.pack()
            links.new(node.outputs["Color"], bsdf.inputs["Base Color"])
        if name in ("shi-glass", "shi-reflection"):
            bsdf.inputs["Alpha"].default_value = .35 if name == "shi-glass" else .20
            bsdf.inputs["Metallic"].default_value = .13
            bsdf.inputs["Coat Weight"].default_value = .45
            mat.surface_render_method = "BLENDED"
        if name == "shi-warm":
            bsdf.inputs["Emission Color"].default_value = color("df934e")
            bsdf.inputs["Emission Strength"].default_value = .38
        out[name] = mat
    return out


def uv_project(root):
    for obj in root.children_recursive:
        if obj.type != "MESH":
            continue
        mesh = obj.data
        uv = mesh.uv_layers.new(name="UVMap")
        for face in mesh.polygons:
            normal = face.normal
            for index in face.loop_indices:
                x, y, h = mesh.vertices[mesh.loops[index].vertex_index].co
                z = -y
                s = x*RIGHT[0]+z*RIGHT[1]
                along = x*FORWARD[0]+z*FORWARD[1]
                if abs(normal.z) > .55:
                    uv.uv[index].vector = (s, along)
                elif abs(normal.x*RIGHT[0] - normal.y*RIGHT[1]) > .71:
                    uv.uv[index].vector = (along, h)
                else:
                    uv.uv[index].vector = (s, h)


def warm_shop(bay, material, label, signage):
    width = bay.length
    bay.beam(width/2, width*.94, .18, .39, -.055, .105, "shi-rim")
    for index in range(3):
        step = width/3
        at = (index+.5)*step
        bay.beam(at, step*.87, .41, 2.56, -.038, .043, material)
        bay.panel(at, step*.73, .51, 2.46, "shi-warm", .055)
        bay.panel(at, step*.73, .51, 2.46, "shi-glass", .09)
        bay.beam(at, step*.77, 1.17, 1.235, .03, .126, "shi-dark")
        bay.beam(at, step*.65, 2.26, 2.29, .062, .12, "shi-copper")
        bay.panel(at-step*.13, step*.14, .54, 1.06, "shi-rim", .082)
        bay.panel(at+step*.15, step*.17, .55, .95, "shi-wood", .084)
        bay.beam(at, .04, .50, 2.49, .06, .123, material)
    bay.beam(width/2, width*.98, 2.78, 2.93, -.095, .58, material)
    bay.beam(width/2, width*.86, 2.75, 2.776, .38, .48, "shi-warm")
    bay.beam(width/2, width*.7, 2.97, 3.45, -.025, .085, "shi-dark")
    bay.sign(signage, label, width/2, 3.206, min(2.7,width*.67), .097, .45)


def upstairs(bay, floors, style):
    width = bay.length
    for height in floors:
        bay.beam(width/2, width*.99, height-.175, height+.035, -.085, .32, "shi-rim")
        bay.panel(width/2, width*.92, height+.42, height+2.22,
                  "shi-dark" if style == "tile" else "shi-glass-back", .018)
        bay.panel(width/2, width*.90, height+.44, height+2.17, "shi-glass", .107)
        columns = max(4, round(width / (.31 if style == "tile" else .96)))
        for index in range(columns+1):
            at = width*(.05+.90*index/columns)
            bay.beam(at, .07 if style == "tile" else .047, height+.36, height+2.25, .048, .145,
                     "shi-wood" if style == "tile" else "shi-dark")
        if style == "gallery":
            for index in range(columns):
                offset = width*(.075+.90*(index+.10)/columns)
                bay.panel(offset, width*.38/columns, height+1.35, height+2.17, "shi-reflection", .115)
        bay.beam(width/2, width*.96, height+1.28, height+1.33, .042, .145, "shi-dark")
        if style == "tile":
            bay.panel(width/2, width*.94, height+.08, height+.85, "shi-glass", .44)
            bay.beam(width/2, width*.96, height+.85, height+.90, .37, .483, "shi-wood")


def clay_eave(bay, vertex):
    """A shallow clay canopy with its underside and drip edge in the street composition."""
    width = bay.length
    reach = .77
    inner, outer = 4.30, 3.76
    def point(at, offset, y):
        return vertex(*bay.point(at, offset), y)
    for lower, material in ((0, "shi-tile"), (-.095, "shi-wood")):
        corners = [point(-.12, -.015, inner+lower), point(width+.12, -.015, inner+lower),
                   point(width+.12, reach, outer+lower), point(-.12, reach, outer+lower)]
        bay.batch.face(material, corners if lower else list(reversed(corners)))
    bay.beam(width/2, width+.24, outer-.115, outer+.02, reach-.06, reach+.02, "shi-tile")
    ribs = math.ceil(width/.16)
    for index in range(ribs+1):
        at = -.10+(width+.20)*index/ribs
        bay.batch.face("shi-tile", [point(at-.019, reach, outer+.014), point(at+.019, reach, outer+.014),
                                   point(at+.019, -.015, inner+.014), point(at-.019, -.015, inner+.014)])
    for index in range(6):
        at = width*(index+.5)/6
        bay.beam(at, .095, outer-.20, outer-.08, .24, reach-.05, "shi-wood")


def roof(batch, outline, wall_height, vertex):
    # Use the common curved clay-roof profile, then remap it to the V3 tile material.
    roof_batch = type(batch)()
    tile_roof(roof_batch, outline, wall_height, vertex)
    names = {"roof": "shi-tile", "tile-light": "shi-tile", "wood": "shi-wood", "charcoal": "shi-dark"}
    for material, (points, faces) in roof_batch.data.items():
        vertices, destination = batch.data[names.get(material, "shi-tile")]
        base_index = len(vertices)
        vertices.extend(points)
        destination.extend(tuple(index+base_index for index in polygon) for polygon in faces)


def visitor(batch, oval_mesh, u, v, height, jacket, skin, carrying=False):
    x, z = world(u, v)
    def capsule(at_x, at_z, y, radius, depth, rise, finish):
        oval_mesh(batch, x+at_x, z+at_z, .083+height*y, height*radius, height*depth,
                  height*rise, finish, 7, 4)
    capsule(0, 0, .57, .144, .092, .195, jacket)
    capsule(0, 0, .847, .107, .085, .12, skin)
    capsule(0, -.018, .902, .114, .093, .098, "shi-dark")
    for side in (-1, 1):
        capsule(side*.088, side*.034, .238, .049, .053, .22, "visitor-indigo")
        capsule(side*.092, side*.051, .05, .053, .08, .047, "shi-dark")
        capsule(side*.182, side*.037, .515, .039, .046, .143, jacket)
        capsule(side*.187, side*.08, .412, .035, .044, .052, skin)
    if carrying:
        capsule(0, .075, .62, .102, .062, .126, "visitor-linen")


def emit(Batch, parent_object, color, vertex, oval_mesh, write_glb, destination):
    root = parent_object("Taikoo V3")
    detail, medium, distant, ground = (Batch() for _ in range(4))
    signs = []
    ground.polygon(PAVING, .079, "shi-stone")
    for left, right in ((-3.04,-2.97),(2.97,3.04)):
        ground.polygon(plan(left,-1.43,right,14.78), .082, "shi-dark")
    paved_edge = plan(-3.4, -.95, 3.4, 14.25).difference(plan(-3.16, -.93, 3.16, 14.23))
    ground.polygon(paved_edge, .083, "shi-rim")
    for dimensions, outline in zip(BAYS, FOOTPRINTS):
        left, front, right, back, style, top, label = dimensions
        if style == "tile":
            wall_height = top-1.58
            detail.extrude(outline, .08, wall_height, "shi-plaster", "shi-tile")
            detail.extrude(outline.buffer(.028), .081, .46, "shi-brick", "shi-rim")
            roof(detail, outline, wall_height, vertex)
            roof(medium, outline.simplify(.1), wall_height, vertex)
        else:
            wall_height = top-.24
            detail.extrude(outline, .08, wall_height, "shi-plaster", "shi-rim")
            detail.extrude(outline.buffer(.16), wall_height-.04, top, "shi-dark", "shi-rim")
            detail.extrude(outline.buffer(-.39), top-.18, top+.29, "shi-rim", "shi-green")
        medium.extrude(outline, .08, wall_height, "shi-plaster", "shi-rim")
        distant.extrude(outline, .08, wall_height, "shi-plaster", "shi-tile" if style == "tile" else "shi-rim")
        frontage = (world(right, front), world(right, back)) if right < 0 else (world(left,back), world(left,front))
        # Bay normal must face into the pedestrian passage.
        bay = Bay(detail, *frontage)
        if (bay.nx*RIGHT[0]+bay.nz*RIGHT[1]) * (-1 if right < 0 else 1) > 0:
            bay = Bay(detail, *reversed(frontage))
        warm_shop(bay, "shi-wood" if style == "tile" else "shi-dark", label, signs)
        upstairs(bay, (3.84, 6.4) if style == "gallery" else (4.36,), style)
        side = Bay(detail, world(right,back), world(left,back))
        if style == "tile":
            clay_eave(bay, vertex)
            clay_eave(side, vertex)
            upstairs(side, (4.36,), style)
        else:
            upstairs(side, (3.84, 6.40), style)
        apron = outline.buffer(.26, quad_segs=2).difference(outline)
        ground.polygon(apron.intersection(PAVING), .085, "shi-shadow")
    for u, v, color_key in ((-3.06,4.99,"shi-gold"), (3.26,10.6,"shi-green"), (-3.25,12.9,"shi-green")):
        detail.extrude(plan(u-.57,v-.44,u+.57,v+.44), .085, .46, "shi-rim", "shi-soil")
        x, z = world(u, v)
        detail.block(x,z,.46,.14,.13,1.75,"shi-wood")
        for dx,dz,rise,scale in ((-.21,-.19,0,1),(.22,.14,.28,.86),(.09,-.27,.35,.75),(-.22,.29,.43,.66)):
            oval_mesh(detail,x+dx,z+dz,2.27+rise,.52*scale,.42*scale,.69*scale,color_key,9,5)
    for u,v,scheme in ((-2.49,2.86,"tea"),(2.54,7.53,"coffee")):
        x,z = world(u,v)
        detail.block(x,z,.09,.09,.09,.67,"shi-dark")
        oval_mesh(detail,x,z,.765,.31,.31,.036,"shi-wood",12,4)
        oval_mesh(detail,x+.077,z-.10,.838,.071,.068,.051,"shi-rim",8,4)
        for shift in (-.62,.58):
            place = v+shift
            detail.extrude(plan(u-.18,place-.16,u+.18,place+.16), .43, .49, "shi-wood","shi-wood")
            detail.extrude(plan(u-.18,place-.18,u+.18,place-.14), .46, .80, "shi-wood","shi-wood")
            for xdelta in (-.15,.15):
                for zdelta in (-.12,.12):
                    dot = world(u+xdelta,place+zdelta)
                    detail.block(*dot,.093,.038,.039,.35,"shi-dark")
        if scheme == "coffee":
            detail.block(x,z,.77,.045,.045,1.29,"shi-dark")
            oval_mesh(detail,x,z,2.13,.76,.76,.19,"shi-plaster",10,4)
    for u,v in ((-2.83,7.2),(2.85,.85)):
        detail.extrude(plan(u-.05,v-.05,u+.05,v+.05), .08, 5.32, "shi-dark","shi-dark")
        detail.extrude(plan(u-.23,v-.12,u+.23,v+.12),5.21,5.38,"shi-dark","shi-dark")
        detail.extrude(plan(u-.17,v-.09,u+.17,v+.09),5.18,5.21,"shi-warm","shi-warm")
    for u, v, height, jacket, skin, bag in (
        (-2.33, 7.9, 1.62, "visitor-linen", "visitor-deep-skin", True),
        (-2.12, 6.9, 1.02, "visitor-sage", "visitor-deep-skin", False),
        (2.22, 1.75, 1.48, "visitor-sage", "visitor-light-skin", False),
    ):
        visitor(detail, oval_mesh, u, v, height, jacket, skin, bag)
    mats = materials(color)
    ground.emit(parent_object("Paving",root),ORIGIN,mats)
    levels = (detail, medium, distant)
    for level,batch in enumerate(levels):
        section = parent_object(f"LOD{level}",root)
        batch.emit(section, ORIGIN,mats)
        if level:
            for obj in section.children_recursive:
                obj.hide_render = True
    uv_project(root)
    write_glb(root,destination / "taikoo-street.glb")
    root.location = vertex(*ORIGIN, 0)
    return signs
