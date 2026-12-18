"""Photo-referenced single-building Taikoo Li module and narrow-lane context."""
import math

import bpy
import numpy as np
from shapely.affinity import affine_transform
from shapely.geometry import box
from shapely.ops import unary_union

from chengdu_visual_modules import Bay

START = (172.25, 45.99)
END = (178.77, 33.19)
LENGTH = math.dist(START, END)
FORWARD = tuple((end-start)/LENGTH for start, end in zip(START, END))
RIGHT = (-FORWARD[1], FORWARD[0])
ORIGIN = (176, 39)

# One standard shop-house module, sized from the frontal and oblique Taikoo
# references. The glass volume is attached behind this bay in emit(), not repeated.
BAYS = (
    (3.28, 1.1, 7.35, 8.5, "tile", 10.8, 5),
)
PROTOTYPE = {
    "name": "Taikoo Li reference shop-house with attached glazed connector",
    "footprintMeters": [4.07, 10.26],
    "heightMeters": 10.8,
    "clearLaneMeters": 6.32,
    "referenceFeatures": ["double-pitched grey tile roof", "ridge and deep eaves", "warm-grey plaster and brick plinth",
        "dark timber grille", "grey-blue glazing", "continuous shopfront", "warm display windows", "small restrained street furniture"],
}
LABELS = ["山岚冰粉", "竹影咖啡", "拾光艺廊"]
TEXT = {
    5: "Chunxi Kitchen", 6: "South Lane Pickup", 10: "Gaiwan Tea",
    13: "Shanlan Desserts", 14: "Bamboo Coffee", 15: "Shiguang Gallery",
}

def world(u, v):
    return (START[0]+RIGHT[0]*u+FORWARD[0]*v, START[1]+RIGHT[1]*u+FORWARD[1]*v)


def plan(left, front, right, back):
    return affine_transform(box(left, front, right, back), (RIGHT[0], FORWARD[0], RIGHT[1], FORWARD[1], *START))


FOOTPRINTS = [plan(*bay[:4]) for bay in BAYS]
PAVING = plan(-7.75, -1.5, 7.8, 14.85).union(plan(-4.5, 14.75, 4.5, 17.3))
REPLACEMENT = unary_union(FOOTPRINTS + [plan(-3.2, -.9, 3.2, 14.35), plan(-5.65, 13.85, 5.65, 22.9)])

FINISHES = {
    "shi-stone": ("8b8982", .91, "pavers"),
    "shi-rim": ("aaa59a", .81, "grain"),
    "shi-tile": ("51575a", .88, "roof"),
    "shi-ridge": ("727779", .80, "roof"),
    "shi-plaster": ("c2bdb1", .90, "grain"),
    "shi-brick": ("777771", .91, "brick"),
    "shi-wood": ("4b443e", .76, "wood"),
    "shi-dark": ("292e31", .4, None),
    "shi-glass": ("87918f", .34, None),
    "shi-glass-back": ("667174", .38, "glass"),
    "shi-copper": ("7e7061", .5, None),
    "shi-warm": ("9c8263", .71, "interior"),
    "shi-green": ("5e6357", .92, "grain"),
    "shi-gold": ("96896b", .88, "grain"),
    "shi-soil": ("514c43", .96, "grain"),
    "shi-shadow": ("77746c", 1, "pavers"),
    "visitor-linen": ("bc9e79", .95, None),
    "visitor-indigo": ("546579", .93, None),
    "visitor-sage": ("75877b", .95, None),
    "visitor-light-skin": ("ce9a7e", .93, None),
    "visitor-deep-skin": ("8d6854", .91, None),
}


def surface_texture(name, pattern, shade, seed):
    """Bake a repeatable surface pattern into an sRGB image for the GLB."""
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
        grain[seam] *= .76
    if pattern == "wood":
        grain += .046*np.sin((xx+2*np.sin(yy*np.pi/64))*np.pi/8)
    if pattern == "roof":
        grain += .066*np.cos(xx*np.pi/8) - .12*(yy % 32 == 0)
    if pattern == "glass":
        # UVs for the whole window run from sill to head rather than repeating per meter.
        grain = .55 + .39*(yy/(size-1)) + .13*np.exp(-((yy-91+.18*xx)/17)**2)
        grain += .04*np.cos(xx*np.pi/size)
    if pattern == "interior":
        grain = .59 + .38*np.exp(-((yy-109)/41)**2) + .04*np.cos(xx*np.pi/28)
    image = bpy.data.images.new(name, width=size, height=size, alpha=False)
    pixels = np.ones((size,size,4), dtype=np.float32)
    tint = np.array([int(shade[i:i+2],16)/255 for i in (0,2,4)])
    pixels[:,:,:3] = np.clip(grain[:,:,None] * tint, .04, 1)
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
            node.image = surface_texture(name, pattern, shade, index)
            links.new(node.outputs["Color"], bsdf.inputs["Base Color"])
        if name == "shi-glass":
            bsdf.inputs["Alpha"].default_value = .28
            bsdf.inputs["Metallic"].default_value = .04
            mat.surface_render_method = "BLENDED"
        if name == "shi-warm":
            links.new(node.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = .20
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
            if obj.data.materials[0].name in ("shi-glass-back", "shi-warm"):
                # Each pane is one quad facing the street, with a single gradated image.
                for index, uv_coord in zip(face.loop_indices, ((0,0),(1,0),(1,1),(0,1))):
                    uv.uv[index].vector = uv_coord
                continue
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
        low = .18 if index == 1 else .51
        bay.panel(at, step*.86, low, 2.48, "shi-warm", .026)
        bay.panel(at, step*.86, low, 2.48, "shi-glass", .152)
        for x in (at-step*.45, at+step*.45):
            bay.beam(x, .078, .18, 2.61, .008, .19, material)
        bay.beam(at, step*.91, 2.50, 2.61, .018, .19, material)
        bay.beam(at, step*.88, 1.93, 1.97, .076, .178, "shi-dark")
        if index != 1:
            bay.beam(at, step*.82, 1.03, 1.10, .038, .132, "shi-wood")
            for offset, height, finish in ((-.27,.35,"shi-rim"),(-.03,.21,"shi-green"),(.19,.27,"shi-copper")):
                bay.beam(at+step*offset, step*.13, 1.10, 1.10+height, .072, .123, finish)
        else:
            bay.beam(at, .052, .18, 2.50, .076, .18, material)
            bay.beam(at-.083, .034, .98, 1.19, .15, .187, "shi-copper")
    reach = .39 if material == "shi-dark" else .52
    bay.beam(width/2, width*.98, 2.78, 2.93, -.095, reach, material)
    bay.beam(width/2, width*.74, 2.75, 2.775, reach-.11, reach-.05, "shi-warm")
    bay.beam(width/2, width*.65, 3.03, 3.44, -.025, .116, "shi-dark")
    bay.sign(signage, label, width/2, 3.235, min(2.8,width*.63), .127, .39)


def upstairs(bay, floors, style):
    width = bay.length
    for height in floors:
        bay.beam(width/2, width*.99, height-.091, height+.054, -.085, .17, "shi-rim")
        ratio = .75 if style == "tile" else .96
        low = height+(.38 if style == "tile" else .08)
        high = height+(2.10 if style == "tile" else 2.91)
        columns = max(4, round(width / (.34 if style == "tile" else .91)))
        step = width*ratio/columns
        for index in range(columns):
            at = width*(1-ratio)/2+(index+.5)*step
            bay.panel(at, step-.018, low, high, "shi-glass-back", .025)
        for index in range(columns+1):
            at = width*(1-ratio)/2+index*step
            bay.beam(at, .058 if style == "tile" else .046, low-.04, high+.04, .045, .142,
                     "shi-wood" if style == "tile" else "shi-dark")
        for y in (low, high, low+(high-low)*.79):
            bay.beam(width/2, width*ratio+.03, y-.022, y+.022, .04, .152,
                     "shi-wood" if style == "tile" else "shi-dark")
        if style == "tile":
            bay.beam(width/2, width*.88, low-.06, low+.025, .02, .295, "shi-brick")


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


def roof(batch, dims, eaves, vertex, *, detailed=True, across=False):
    left, front, right, back = dims[:4]
    length, span = (back-front, right-left) if across else (right-left, back-front)
    pitch = dims[5] - eaves
    def point(a, b, offset=0):
        x, z = (left+(span+.47)*b-.235, back-(length+.30)*a+.15) if across else (
            left+(length+.30)*a-.15, front+(span+.47)*b-.235)
        height = pitch*(min(b, 1-b)*2)**1.28
        lifted_eave = .15*(abs(a-.5)*2)**4*(1-.38*abs(b-.5)*2)
        return vertex(*world(x, z), eaves+height+lifted_eave+offset)
    bands = (0,.17,.50,.83,1)
    for a,b in zip(bands,bands[1:]):
        batch.face("shi-tile",[point(0,a),point(1,a),point(1,b),point(0,b)])
        if detailed:
            repeats = round((length+.30)/.18)
            for index in range(repeats):
                u = (index+.5)/repeats
                rib = .026/(length+.30)
                batch.face("shi-ridge",[point(u-rib,a,.014),point(u,a,.046),
                    point(u,b,.046),point(u-rib,b,.014)])
                batch.face("shi-tile",[point(u,a,.046),point(u+rib,a,.014),
                    point(u+rib,b,.014),point(u,b,.046)])
    batch.face("shi-dark",[point(0,.49,.072),point(1,.49,.072),
        point(1,.51,.072),point(0,.51,.072)])
    for b in (0,1):
        top = [point(0,b),point(1,b)]
        down = [point(1,b,-.145),point(0,b,-.145)]
        batch.face("shi-wood", [*top,*down] if b == 0 else [*down,*top])
    for u in (0,1):
        gable = [point(u,b,-.018) for b in bands]
        batch.face("shi-wood", gable if u == 0 else gable[::-1])
        for a,b in zip(bands,bands[1:]):
            edge = [point(u,a),point(u,b),point(u,b,-.105),point(u,a,-.105)]
            batch.face("shi-ridge", edge if u == 0 else edge[::-1])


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
    root = parent_object("Taikoo L2")
    detail, medium, distant, ground = (Batch() for _ in range(4))
    signs = []
    ground.polygon(PAVING, .079, "shi-stone")
    for left, right in ((-3.04,-2.97),(2.97,3.04)):
        ground.polygon(plan(left,-1.43,right,14.78), .082, "shi-brick")
    paved_edge = plan(-3.4, -.95, 3.4, 14.25).difference(plan(-3.16, -.93, 3.16, 14.23))
    ground.polygon(paved_edge, .083, "shi-rim")
    for index, (dimensions, outline) in enumerate(zip(BAYS, FOOTPRINTS)):
        left, front, right, back, style, top, label = dimensions
        if style == "tile":
            wall_height = top-2.03
            detail.extrude(outline, .08, 3.46, "shi-brick", "shi-rim")
            detail.extrude(outline, 3.46, wall_height, "shi-plaster", "shi-tile")
            detail.extrude(outline.buffer(.064, join_style="mitre"), wall_height-.21, wall_height-.06, "shi-wood", "shi-tile")
            roof(detail, dimensions, wall_height, vertex, across=index in (1,5))
            roof(medium, dimensions, wall_height, vertex, detailed=False, across=index in (1,5))
            roof(distant, dimensions, wall_height, vertex, detailed=False, across=index in (1,5))
        else:
            wall_height = top-.24
            detail.extrude(outline, .08, 3.75, "shi-brick", "shi-rim")
            detail.extrude(outline.buffer(-.24), 3.75, wall_height, "shi-brick", "shi-rim")
            detail.extrude(outline.buffer(.09, join_style="mitre"), wall_height-.12, top, "shi-dark", "shi-rim")
            detail.extrude(outline.buffer(-.42), top-.18, top+.29, "shi-rim", "shi-green")
        medium.extrude(outline, .08, wall_height, "shi-plaster", "shi-rim")
        distant.extrude(outline, .08, wall_height, "shi-plaster", "shi-tile" if style == "tile" else "shi-rim")
        frontage = (world(right, front), world(right, back)) if right < 0 else (world(left,back), world(left,front))
        # Bay normal must face into the pedestrian passage.
        bay = Bay(detail, *frontage)
        if (bay.nx*RIGHT[0]+bay.nz*RIGHT[1]) * (-1 if right < 0 else 1) > 0:
            bay = Bay(detail, *reversed(frontage))
        warm_shop(bay, "shi-wood" if style == "tile" else "shi-dark", label, signs)
        upstairs(bay, (3.77, 7.02) if style == "gallery" else (4.56,), style)
        side = Bay(detail, world(right,back), world(left,back))
        entry = Bay(detail, world(left,front), world(right,front))
        if style == "tile":
            if index in (1,5):
                clay_eave(bay, vertex)
            for face in (side, entry):
                upstairs(face, (4.56,), style)
                clay_eave(face, vertex)
                face.beam(face.length/2, face.length*.85, .55, 2.34, .018, .14, "shi-wood")
                face.panel(face.length/2, face.length*.77, .64, 2.25, "shi-glass-back", .155)
        else:
            for face in (side, entry):
                upstairs(face, (3.77, 7.02), style)
                face.beam(face.length/2, face.length*.85, .55, 2.34, .018, .14, "shi-dark")
                face.panel(face.length/2, face.length*.77, .64, 2.25, "shi-glass-back", .155)
        apron = outline.buffer(.26, quad_segs=2).difference(outline)
        ground.polygon(apron.intersection(PAVING), .085, "shi-shadow")
    # The glazed volume is attached to the rear of the single traced shop-house.
    connector = plan(3.88, 8.46, 7.20, 11.36)
    detail.extrude(connector, .08, 3.18, "shi-brick", "shi-stone")
    detail.extrude(connector.buffer(.055, join_style="mitre"), 3.18, 6.92, "shi-dark", "shi-glass-back")
    detail.extrude(connector.buffer(.10, join_style="mitre"), 6.92, 7.08, "shi-rim", "shi-ridge")
    connector_front = Bay(detail, world(3.88, 11.36), world(3.88, 8.46))
    upstairs(connector_front, (3.75, 5.77), "gallery")
    for facade in (Bay(detail, world(7.20, 8.46), world(7.20, 11.36)),
                   Bay(detail, world(3.88, 8.46), world(7.20, 8.46))):
        upstairs(facade, (3.75, 5.77), "gallery")
    for u, v, color_key in ((-3.06,4.99,"shi-gold"), (3.26,10.6,"shi-green"), (-3.25,12.9,"shi-green")):
        detail.extrude(plan(u-.57,v-.44,u+.57,v+.44), .085, .46, "shi-rim", "shi-soil")
        x, z = world(u, v)
        detail.block(x,z,.46,.14,.13,1.75,"shi-wood")
        for idx,(dx,dz,rise,scale) in enumerate(((-.35,-.19,0,.9),(.38,.14,.28,.82),(.09,-.39,.45,.71),
            (-.28,.36,.43,.66),(.15,.02,.74,.67),(.33,-.34,.70,.52),(-.18,.23,.98,.58))):
            oval_mesh(detail,x+dx,z+dz,1.34+rise*.6,.34*scale,.31*scale,.38*scale,
                      "shi-gold" if idx in (3,5) and color_key == "shi-gold" else "shi-green",9,5)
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
            oval_mesh(detail,x,z,2.06,.58,.58,.11,"shi-rim",10,4)
    for u,v in ((-2.83,7.2),(2.85,.85)):
        detail.extrude(plan(u-.05,v-.05,u+.05,v+.05), .08, 5.32, "shi-dark","shi-dark")
        detail.extrude(plan(u-.23,v-.12,u+.23,v+.12),5.21,5.38,"shi-dark","shi-dark")
        detail.extrude(plan(u-.17,v-.09,u+.17,v+.09),5.18,5.21,"shi-warm","shi-warm")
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
    write_glb(root,destination / "taikoo-street.glb", webp=True)
    root.location = vertex(*ORIGIN, 0)
    return signs
