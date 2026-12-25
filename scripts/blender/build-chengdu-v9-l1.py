"""Chengdu v9 L1. Run in Blender 5.2 with -- --deps work/map-geometry."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import math
from math import cos, pi, sin, tau
from pathlib import Path
import random
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/processed/chengdu-core-v9"
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--deps", type=Path, default=ROOT/"work/map-geometry")
parser.add_argument("--output", type=Path)
parser.add_argument("--detail", action="store_true", help="Build the separate architectural review scene")
parser.add_argument("--draft", action="store_true")
parser.add_argument("--entry-review", action="store_true", help="Keep all audit cameras but render only the plan and entrance")
parser.add_argument("--no-render", action="store_true", help="Save the review scene and cameras without rendering previews")
parser.add_argument("--views", nargs="+")
args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
sys.path[:0] = [str(ROOT/args.deps),str(Path(__file__).parent)]
from shapely import STRtree, constrained_delaunay_triangles, orient_polygons, prepare, union_all
from shapely.geometry import LineString, Point, Polygon, box
from shapely.affinity import rotate, scale, translate
from east_bridge_approaches import BRIDGE_IDS, build_east_bridge_approaches

OUT = ROOT/(args.output or ("outputs/chengdu-v9-detail-r2" if args.detail else "outputs/chengdu-v9-l1"))
OUT.mkdir(parents=True, exist_ok=True)
MANIFEST = json.loads((DATA/"manifest.json").read_bytes())
UNIT = MANIFEST["meta"]["gameUnitsPerGroundMetre"]
RNG = random.Random(901)
ROAD_WIDTHS = {"minor": .80, "service": .53, "path": .27, "primary": 1.52,
               "trunk": 1.55, "motorway": 1.6, "tertiary": 1.02, "secondary": 1.25}
COLORS = {
    "board": "dfdcd3", "paving": "d9d3c4", "stone": "c3bcaf", "inlay": "aa9f93",
    "porcelain": "f0eadc", "limestone": "d6c6b4", "warm": "e7d7c2", "clay": "b6795a",
    "shadow": "54595c", "timber": "735342", "copper": "b08248", "bronze": "b4946a",
    "glass": "77979a", "skylight": "a8c4c5", "metal": "c1c7c9", "rib": "ececea",
    "tiles": "555f64", "slate": "697174", "ridge": "8b9291", "coal": "464e51",
    "primary": "858989", "street": "a5a5a0", "path": "ece1c8", "bridge": "a0a19e",
    "river": "70a5ae", "pond": "689e9c", "lawn": "a5b78c", "moss": "82966d",
    "sage": "9cae7d", "cedar": "657f68", "celadon": "819e7a", "fern": "738d63",
    "gold": "bfad70", "bloom": "c58c6e", "pool": "4d8185",
    "low": "ece5d8", "mid": "e3d7c6", "high": "c2cdd0", "terrace": "d3cabc",
    "distant-low": "dadbd8", "distant-mid": "d1d2d0", "distant-high": "bec3c4",
}


def layer(name):
    return [i for f in MANIFEST["layers"][name]["files"] for i in json.loads((DATA/f).read_bytes())]


def shape(item):
    g = Polygon(item["outline"], item.get("holes", []))
    return g if g.is_valid else g.buffer(0)


def parts(g):
    if g.is_empty:
        return
    if g.geom_type == "Polygon":
        yield g
    elif hasattr(g, "geoms"):
        for component in g.geoms:
            yield from parts(component)


def ellipse(x, z, rx, rz, n=64):
    return Polygon([(x+rx*cos(tau*i/n), z+rz*sin(tau*i/n)) for i in range(n)])


def mat_for(key):
    c = COLORS[key]
    rgb = tuple(((int(c[i:i+2], 16)/255+.055)/1.055)**2.4 for i in (0, 2, 4))
    m = bpy.data.materials.new(key)
    m.diffuse_color = (*rgb, 1)
    shader = m.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = m.diffuse_color
    shader.inputs["Roughness"].default_value = .32 if key in ("glass", "skylight", "pond", "river") else .82
    return m


class Model:
    # Batch by neighbourhood and material, keep editable, named landmark collections.
    def __init__(self):
        self.group = "01 | Base"
        self.mesh = defaultdict(lambda: ([], []))
        self.stats = Counter()
        self.roots = []

    def face(self, key, pts):
        vertices, faces = self.mesh[self.group, key]
        start = len(vertices)
        vertices.extend((x, -z, h) for x, z, h in pts)
        faces.append(tuple(range(start, len(vertices))))

    def flat(self, g, height, key):
        for p in parts(g):
            for tri in constrained_delaunay_triangles(p).geoms:
                ring = tri.exterior
                pts = list(ring.coords)[:-1]
                if ring.is_ccw:
                    pts.reverse()
                self.face(key, [(x, z, height(x, z) if callable(height) else height) for x, z in pts])

    def solid(self, g, base, top, key, roof=None, *, top_cut=None):
        self.flat(g if top_cut is None else g.difference(top_cut), top, roof or key)
        for p in parts(orient_polygons(g, exterior_cw=True)):
            for ring in (p.exterior, *p.interiors):
                pts = list(ring.coords)
                for a, b in zip(pts, pts[1:]):
                    self.face(key, [(*a, base), (*b, base), (*b, top), (*a, top)])

    def seat_trees(self):
        # Follow the finished ground, including plazas, lawns, pavement and
        # raised planting beds. Only terrain tops participate, never leaves.
        terrain = {"board","paving","lawn","moss","stone","path","street","primary","bridge",
                   "sidewalk","limestone","wornstep","basalt","floor","gravel","sill","timber"}
        vertices, faces = [], []
        for (group,key),(vs,fs) in self.mesh.items():
            if key not in terrain or group[:2] in ("02","04","10"):
                continue
            for f in fs:
                a,b,c = (vs[i] for i in f[:3])
                if (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]) <= 1e-10:
                    continue
                if max(vs[i][2] for i in f) > .62:
                    continue
                first=len(vertices)
                vertices.extend(vs[i] for i in f)
                faces.append(tuple(range(first,len(vertices))))
        bvh = BVHTree.FromPolygons(vertices,faces)
        down = Vector((0,0,-1))
        planted = []
        for group,x,z,old,radius,slices in self.roots:
            casts=[bvh.ray_cast(Vector((x+dx,-z-dz,old+.12)),down)[0]
                   for dx,dz in [(0,0),(radius,0),(-radius,0),(0,radius),(0,-radius)]]
            supports=[point.z for point in casts if point is not None]
            if not supports:
                raise ValueError(f"Tree has no terrain beneath it at {(x,z)}")
            # Set the root below the lowest contact around the flare, so it
            # remains seated even where a tree straddles a pavement seam.
            support=min(supports)
            y=support-.008
            for vs,start,end in slices:
                for i in range(start,end):
                    a,b,h=vs[i]
                    vs[i]=(a,b,h+y-old)
            planted.append([group[:2],round(x,5),round(z,5),round(y,6),round(support,6),round(old,6)])
        report["treeContacts"]=planted

    def emit(self):
        mats = {k: mat_for(k) for k in COLORS}
        if args.detail:
            detail.materials(mats)
            finish_ifs_materials(mats)
        groups = {}
        for (group, key), (verts, faces) in self.mesh.items():
            if group not in groups:
                groups[group] = bpy.data.collections.new(group)
                bpy.context.scene.collection.children.link(groups[group])
            mesh = bpy.data.meshes.new(group+" / "+key)
            mesh.from_pydata(verts, [], faces)
            mesh.materials.append(mats[key])
            mesh.update()
            if args.detail:
                detail.uv(mesh, key)
            obj = bpy.data.objects.new(mesh.name, mesh)
            groups[group].objects.link(obj)
            obj["layer"] = group
            self.stats[group] += sum(len(f)-2 for f in faces)
        self.mesh.clear()


model = Model()
flat, solid, face = model.flat, model.solid, model.face
districts = {b["id"]: shape(b) for b in layer("districts")+layer("openSpaces")}
park, oldtown, plaza = (districts[n] for n in ("renmin-park", "kuanzhai", "tianfu-square"))
# Keep a wider, evidence-backed near field around the playable axis. The
# previous 16-unit band left the first row of surrounding buildings as blank
# massing blocks, which is exactly what the in-game camera sees beside the
# museum forecourt.
axis = box(-21, -83, 29, 14)
near = union_all([axis.buffer(27), oldtown.buffer(14), park.buffer(14)])
east_river_route = LineString([(147,31),(164,38),(169.26,43.43),(172,67),(181,91),
                               (175,109),(166,129),(161,152),(172.02,157.53),
                               (188.4,164.34),(207.2,171.24),(216.2,175.49),
                               (222.8,183.14),(205.15,196.29)])
if args.detail:
    # Keep the established west district and detail only the east corridor.
    # Detail corridor follows registered streets from IFS through Taikoo Li to
    # Dongmen Bridge and the Hejiangting riverfront. It only selects existing
    # v9 geometry and never replaces the OSM centre lines.
    # Continue the audited ride corridor through the registered Taikoo Li
    # side lane. The last points reuse the Taikoo Li frontage trace, so nearby
    # ordinary footprints receive the same facade-band treatment instead of
    # remaining blank white context masses.
    east_route = LineString([(21,0),(71,0),(102,0),(125,10),(135,23),(147,31),(164,38),
                             (167.88,45.12),(169.27,43.43),(170.84,40.4),
                             (171.92,37.55),(173.2,36.1),(176.4,32.4),(180.0,29.5)])
    near = union_all([near, east_route.buffer(14), box(120,9,162,43),east_river_route.buffer(9)])
    # The actual RPhone approach bends south of the arterial and forks at
    # the shopping district. These sampled rides drive facade LOD only.
    # They never draw a new street or move the underlying v9 footprints.
    approaches = union_all([
        LineString([(37,9),(52,17),(65,23),(75,24.8),(90,26),(99,26),(108,24),
                    (118,27),(125.4,31.5),(134.55,28.77)]),
        LineString([(108,24),(114,24.3),(119,19.6),(124.29,22.23)]),
    ])
    ride_fronts = approaches.buffer(9.5)
    prepare(ride_fronts)
green = [shape(i) for i in layer("parks")]
waters = [shape(i) for i in layer("waterAreas")]
buildings = [(b, shape(b)) for b in layer("buildings")]
lookup = {b["id"]: (b, g) for b, g in buildings}
report = {"source": MANIFEST["meta"]["attribution"], "localOrigin": "tianfu",
          "gameUnitsPerMetre": UNIT, "sourceHeightEvidence": MANIFEST["buildingHeightEvidence"],
          "estimatedDetails": ["roof pitches and openings", "plaza materials, canopies and planting",
                               "museum rear annex and skylight", "tree distribution", "road widths and bridge clearance"]}
BASE = .067


def paint_crossings(main, feeders, paths, region):
    """Estimated markings on existing at-grade corridors, in local plan units."""
    # The v9 primary corridor is ~15.6 m wide. Use only unambiguous road
    # segments. Exclude shared junctions, overlapping carriageways and bridges.
    road_index = STRtree([g for g,_ in main]+feeders)
    walk_index = STRtree(paths)
    stripes, dashes, crossings = [], [], []
    prepare(region)
    def tangent(line,p):
        t=line.project(p)
        a=line.interpolate(max(0,t-.16))
        b=line.interpolate(t+.16)
        length=max(a.distance(b),1e-6)
        return (b.x-a.x)/length,(b.y-a.y)/length
    for index,(road,width) in enumerate(main):
        junctions, avoid = [], []
        for i in road_index.query(road,predicate="dwithin",distance=width):
            if i==index: continue
            other=road_index.geometries[i]
            avoid.append(other.buffer(.83,quad_segs=3))
            shared=road.intersection(other)
            for p in getattr(shared,"geoms",[shared]):
                if p.geom_type!="Point" or p.is_empty: continue
                ax,az=tangent(road,p)
                bx,bz=tangent(other,p)
                if abs(ax*bz-az*bx)>.48: junctions.append(p)
        for i in walk_index.query(road,predicate="intersects"):
            walk=walk_index.geometries[i]
            hits=road.intersection(walk)
            for p in getattr(hits,"geoms",[hits]):
                if p.geom_type!="Point" or p.is_empty: continue
                if not any(.89<j.distance(p)<2.5 for j in junctions): continue
                if any(p.distance(q)<.62 for q in crossings): continue
                dx,dz=tangent(road,p)
                ax,az=tangent(walk,p)
                if abs(dx*az-dz*ax)<.89: continue
                bars=[]
                for k in range(-6,7):
                    x,z=p.x-k*.115*dz,p.y+k*.115*dx
                    bars.append(LineString([(x-.18*dx,z-.18*dz),(x+.18*dx,z+.18*dz)])
                                .buffer(.024,cap_style="flat"))
                strip=union_all(bars)
                if not region.covers(strip) or not road.buffer(width/2).covers(strip): continue
                stripes.append(strip)
                crossings.append(p)
                avoid.append(p.buffer(1.02))
        clear=road.buffer(width/2-.08,cap_style="flat").difference(union_all(avoid))
        prepare(clear)
        for offset in (-.34,0,.34):
            line=road.offset_curve(offset)
            for k in range(int(line.length/.65)):
                a,b=line.interpolate(k*.65+.14),line.interpolate(k*.65+.44)
                if a.distance(b)>.303: continue
                mark=LineString([a,b]).buffer(.007,cap_style="flat")
                if clear.covers(mark) and region.covers(mark): dashes.append(mark)
    paint=union_all(stripes+dashes)
    flat(paint,.0202,"roadpaint")
    report["markings"]={"crossings":len(crossings),"dashes":len(dashes),
                        "estimated":True,"atGradeOnly":True}


def landscape():
    model.group = "01 | Terrain"
    b = MANIFEST["bounds"]
    ground = box(b["minX"]-4, b["minZ"]-4, b["maxX"]+4, b["maxZ"]+4)
    solid(ground.difference(detail.pit) if args.detail else ground, -8, 0, "stone", "board")
    for g in green:
        flat(g, .012, "lawn")
    for space in districts["science-forecourt"], plaza, oldtown:
        flat(space.difference(detail.pit) if args.detail else space, .021, "paving")
    model.group = "02 | Water"
    # The reference polygons carry both banks. Only bridge actual gaps using centreline data.
    water = union_all(waters)
    flat(water, .007 if args.detail else .038, "river")
    gap = water.buffer(.45)
    for b in layer("rivers"):
        ln = LineString(b["centerline"])
        missing = ln.difference(gap)
        if not missing.is_empty:
            flat(missing.buffer(b["width"]*.25).difference(water), .006 if args.detail else .034, "river")
    model.group = "03 | Streets"
    counts = Counter()
    masks = []
    ground_sections = defaultdict(list)
    sidewalk_candidates=[]
    main,feeders,paths,bridges=[],[],[],[]
    widths = ROAD_WIDTHS
    road_features=layer("roads")
    east_water=water.intersection(east_river_route.buffer(16)) if args.detail else Polygon()
    for b in road_features:
        line = LineString(b["centerline"])
        kind = b["sourceClass"]
        key = {"arterial": "primary", "secondary": "street", "lane": "street"}[b["class"]]
        if kind == "path":
            key = "path"
        surface = line.buffer(widths[kind]/2, quad_segs=3, join_style="round")
        if args.detail and line.intersects(near):
            if b["grade"]=="bridge":
                bridges.append(surface)
            elif b["grade"]=="surface":
                if key=="primary": main.append((line,widths[kind]))
                elif key=="path": paths.append(line)
                else: feeders.append(line)
        if args.detail and surface.intersects(detail.pit):
            # The east well intersects the end of a mapped pedestrian path.
            flat(surface.difference(detail.pit),.043,key)
            flat(surface.intersection(detail.pit),-.616,key)
        elif args.detail and b["grade"] == "bridge" and park.covers(line):
            detail.footbridge(line)
        elif args.detail and b["id"] in BRIDGE_IDS:
            pass  # Replaced together with the matching approach grade below.
        elif b["grade"] == "bridge":
            solid(surface, .11, .39, "bridge")
        elif args.detail:
            # In the new playable river corridor, the water polygon wins at
            # grade. The tagged bridge slabs are constructed separately.
            if surface.intersects(east_water):
                surface=surface.difference(east_water)
            ground_sections[key].append(surface)
            if b["grade"]=="surface" and key=="primary" and line.intersects(near):
                sidewalk_candidates.append(surface.buffer(.16,quad_segs=3))
        else:
            flat(surface, {"path": .043, "street": .048, "primary": .052}[key], key)
        if line.intersects(near):
            masks.append(surface)
        counts[b["class"]] += 1
        counts["bridges"] += int(b["grade"] == "bridge")
    if args.detail:
        deck = Polygon()
        for key,height in (("primary",.020),("street",.019),("path",.024)):
            footprint=union_all(ground_sections[key])
            solid(footprint.difference(deck),-.012,height,"curb",key)
            deck=deck.union(footprint)
        frontage=union_all([g for b,g in buildings if g.intersects(near)])
        paint_crossings(main,feeders,paths,near.difference(union_all([*bridges,water,frontage,plaza,park,
                                                                     oldtown,districts["science-forecourt"]])))
        walks=union_all(sidewalk_candidates).intersection(near).difference(
            union_all([deck,water,frontage,detail.pit,detail.north_access.sidewalk_cut]))
        solid(walks,-.012,.034,"curb","sidewalk")
        bridge_frontage=union_all([g for _,g in buildings if g.intersects(east_river_route.buffer(12))])
        report["eastBridgeApproaches"]=build_east_bridge_approaches(model,road_features,widths,water,bridge_frontage)
        from plaza_approach import build_approach
        report["plazaApproaches"]=build_approach(model,plaza,deck,water,frontage,detail.north_access)
        report["groundRevision"]=1
        report["streetContact"]={"roadTops":{"path":.024,"primary":.020,"street":.019},
                                 "roadBottom":-.012,"sidewalkArea":round(walks.area,2)}
    report.update(roads=dict(counts), roadFeatures=sum(counts.values())-counts["bridges"],
                  widthEstimatesGameUnits=widths, waterAreas=len(waters), rivers=len(layer("rivers")), parks=len(green))
    return masks


def foliage(x, z, radius, h, key):
    # Uneven lobes and staggered tapered rings keep a soft silhouette at model scale.
    phase = RNG.random()*pi
    n = 7
    prev = None
    for y, spread in ((-.77, .39), (-.3, .92), (.32, .94), (.77, .53), (1, 0)):
        ring = []
        for j in range(n):
            r = radius*spread*RNG.uniform(.82, 1.16)
            a = phase+j*tau/n
            ring.append((x+cos(a)*r, z-sin(a)*r, h+radius*y))
        if prev:
            for j in range(n):
                pts = [prev[j-1], prev[j], ring[j]]
                if spread:
                    pts.append(ring[j-1])
                face(key, pts)
        phase += .18
        prev = ring


def tree(x, z, size, base=BASE):
    if args.detail:
        return detail.tree(x,z,size,base)
    key = RNG.choice(["sage", "fern", "cedar", "celadon", "fern", "cedar"])
    solid(ellipse(x, z, .07*size, .07*size, 5), base, base+.7*size, "timber")
    for dx, dz, r, y in [(0, 0, .45, .87), (.2, -.17, .28, .68), (-.23, .13, .32, .70)]:
        foliage(x+dx*size, z+dz*size, r*size, base+y*size, key)


def grove(region, spacing, size, avoid):
    # Staggered sampling is used exclusively for estimated vegetation inside mapped green space.
    if region.is_empty:
        return 0
    x0, z0, x1, z1 = region.bounds
    tree_count = 0
    for i in range(math.ceil((x1-x0)/spacing)):
        for j in range(math.ceil((z1-z0)/spacing)):
            x, z = x0+(i+RNG.random()*.94)*spacing, z0+(j+RNG.random()*.94)*spacing
            p = Point(x, z)
            if region.covers(p) and len(avoid.query(p, predicate="dwithin", distance=.18)) == 0:
                tree(x, z, size*RNG.uniform(.65, 1.35), .017)
                tree_count += 1
    return tree_count


def band(g, width, top, color):
    flat(g.difference(g.buffer(-width)), top, color)


def steps():
    # Paired inward spirals, an east glazed canopy and a central bronze medallion.
    model.group = "05 | Tianfu Square"
    flat(plaza, BASE, "paving")
    h = BASE+.006
    for i in range(-10, 11):
        flat(box(i-.009, -7.62, i+.009, 9.9), h, "stone")
    for i in range(-7, 10):
        flat(box(-10.5, i-.009, 10.5, i+.009), h, "stone")
    disk = ellipse(0, .18, 7.1, 7.1, 128)
    left = ellipse(-4.42, .18, 3.25, 3.25, 96)
    right = ellipse(4.42, -.18, 3.25, 3.25, 96)
    curve = (disk.intersection(box(-10, 0, 10, 10)).union(right)).difference(left)
    flat(curve, h+.006, "inlay")
    flat(left, h+.007, "stone")
    # Follow the central curved paving with closely spaced flush stone joints.
    for i in range(1, 15):
        u = ellipse(0,.18,.5*i,.5*i,128)
        flat(u.difference(u.buffer(-.016)).intersection(curve), h+.009, "stone")
    for j in range(36):
        a = tau*j/36
        spoke = LineString([(0,0),(7.2*cos(a),7.2*sin(a))])
        flat(spoke.buffer(.008).intersection(curve), h+.009, "stone")
    for sign in (-1, 1):
        x, z = 4.42*sign, -.18*sign
        for j in range(4):
            ring = ellipse(x, z, 2.78-.27*j, 2.78-.27*j)
            solid(ring, h, h+.024+j*.027, "stone" if j%2 else "limestone")
        solid(ellipse(x, z, 1.72, 1.72), h+.10, .22, "shadow", "pool")
        if sign > 0:
            for j in range(48):
                a, b = j*tau/48, (j+1)*tau/48
                face("metal" if j%4==0 else "skylight",
                     [(x+r*cos(t), z-r*sin(t), y) for r,t,y in
                      [(2.69,a,.19),(2.69,b,.19),(1.52,b,.47),(1.52,a,.47)]])
        else:
            for j in range(4):
                band(ellipse(x,z,.79+j*.21,.79+j*.21),.036,.23,"metal")
        solid(ellipse(x, z, .5, .5), .21, .28, "bronze")
        solid(ellipse(x, z, .17, .17), .28, .96, "copper")
        for j in range(8):
            solid(ellipse(x, z, .19, .19, 24), .36+.08*j,.382+.08*j, "bronze")
        for j in range(22):
            a=tau*j/22
            u,v=x+2.91*cos(a),z+2.91*sin(a)
            p=Point(u,v)
            if abs(v)>.35 and (v*sign>0 or abs(u)>5):
                solid(p.buffer(.039,quad_segs=3),.082,.16,"stone")
        for j in range(16):
            u=sign*(2.18+.51*j)
            solid(box(u-.23,-7.21,u+.23,-6.96),.17,.34,"glass","metal")
            solid(box(u-.025,-7.19,u+.025,-6.89),.17,.35,"bronze")
        for end in (-1,1):
            # Clipped turf parterres around the two arcs.
            q = box(5.5, 1.0, 9.65, 6.24)
            q = scale(q, sign, end, origin=(0, 0)).difference(disk.buffer(.22)).difference(left.union(right).buffer(.14))
            solid(q, h, .145, "stone", "moss")
            band(q, .15, .153, "bloom")
            solid(box(min(2.1*sign,10.6*sign), 7.58 if end>0 else -7.39,
                      max(2.1*sign,10.6*sign), 8.59 if end>0 else -6.72), h, .17, "stone", "moss")
        solid(box(min(10.82*sign,14.35*sign),-5.9,max(10.82*sign,14.35*sign),7.33),h,.125,"stone","moss")
        for i in range(13):
            for offset in [11.55,13.35]:
                tree(sign*offset, -5.35+i, RNG.uniform(.88,1.34),.12)
    for i, key in enumerate(["bronze", "porcelain", "copper"]):
        r = .87-i*.22
        solid(ellipse(0,0,r,r), h+.025*i,h+.025*i+.029,key)
    for b,g in buildings:
        if plaza.covers(g.representative_point()) and g.centroid.y > 8:
            solid(g, .05, .41, "glass", "metal")
    for j in range(9):
        y=-11.56+j*.38
        for x in (-13.71,13.43):
            flat(box(x-.69,y,x+.69,y+.19),.057,"porcelain")
    for j in range(35):
        x=-15+j*.88
        for z in (-8.53,-10.93):
            flat(box(x,z-.018*x,x+.47,z+.035-.018*x),.056,"paving")
    report["plazaMotifs"] = "paired wells, glazed east canopy and four clipped lawns, local image interpretation"

def museum():
    model.group = "06 | Science Museum"
    b, outline = lookup["science-museum-main"]
    height = b["height"]["renderHeightM"]*UNIT
    # The v8 'T' is the hall. The satellite also resolves a shallow U around its north side.
    annex = Polygon([(-6.45,-25.32),(-6.55,-32.96),(4.75,-33.14),(4.9,-25.35),
                     (3.61,-25.33),(3.49,-30.83),(-4.82,-30.70),(-4.82,-25.33)])
    solid(annex, .05, height*.65, "limestone", "ridge")
    band(annex, .055, height*.65+.01, "porcelain")
    base = outline.difference(box(-4.44, -30.62, 3.17, -25.44))
    solid(base, .05, height*.78, "warm", "slate")
    band(base,.07,height*.78+.01,"rib")
    solid(box(-4.44,-30.62,3.17,-25.44),.09,height*.4,"stone","moss")
    solid(box(-2.50,-30.84,1.0,-25.39),.09,height*.8,"glass")
    for x in (-4.06, 1.43, 2.42):
        for j in range(4):
            tree(x,-29.8+1.1*j,.6,height*.40)
    # South portico, recessed glazing, base courses, cornice and stone upper fascia.
    for lo, hi, z in [(-7.6,-4.05,-22.66),(-3.95,2.86,-22.30),(2.89,6.39,-22.84)]:
        for h in (.43,1.01):
            solid(box(lo,z-.25,hi,z+.011),h,h+.46,"glass")
            for j in range(int((hi-lo)/.2)):
                x=lo+.2*j
                solid(box(x,z-.04,x+.018,z+.024),h,h+.46,"timber")
        for h in (.35,.95,1.46,1.67):
            solid(box(lo-.04,z-.29,hi+.04,z+.05),h,h+.06,"porcelain")
        for j in range(1,6):
            x=lo+j*(hi-lo)/6
            solid(box(x-.09,z-.58,x+.09,z+.031),1.68,1.90,"limestone","stone")
    for j in range(20):
        x0 = -2.5 + j*.175
        x1 = x0+.175
        def arc(x):
            return height*(.8+.2*math.sqrt(max(0,1-((x+.75)/1.75)**2)))
        face("glass" if j%5 else "metal",
             [(x0,-25.38,arc(x0)),(x1,-25.38,arc(x1)),(x1,-30.87,arc(x1)),(x0,-30.87,arc(x0))])
        for i in range(1,12):
            z = -25.39-i*.45
            face("metal", [(x0,z,arc(x0)+.012),(x1,z,arc(x1)+.012),
                           (x1,z-.026,arc(x1)+.012),(x0,z-.026,arc(x0)+.012)])
        for z in (-25.38,-30.87):
            face("glass",[(x0,z,1.18),(x1,z,1.18),(x1,z,arc(x1)),(x0,z,arc(x0))])
    for i in range(17):
        x = -6.9+i*.78
        z = -22.61-.017*x if abs(x+.65)>3.4 else -22.28-.017*x
        solid(box(x-.08,z-.16,x+.08,z+.03),.09,height*.72,"clay")
    for j in range(3):
        solid(box(-4.0+.11*j,-22.72,2.81-.11*j,-21.5-.18*j),.055,.093+.04*j,"limestone")
    solid(box(-4.15,-22.83,2.88,-22.1),height*.71,height*.8,"warm","slate")
    for j in range(6):
        for k in range(3):
            x,z=-3.45+j,-21.55+k
            flat(box(x,z,x+.91,z+.91),.079,"porcelain")
    for x in (-4.92,3.81):
        solid(box(x-.64,-22.27,x+.64,-17.6),.06,.13,"stone","moss")
        for j in range(5):
            tree(x,-21.9+j*.91,.76,.13)
    for x in (-8.6,7.5):
        for k in range(14):
            tree(x, -31.8+k*1.13, .92)
    report["museum"] = {"mainHeightEstimateM":round(height/UNIT, 1), "additionalWingAreaGameUnits2":round(annex.area,2)}


def stadium():
    model.group = "07 | Sports Centre"
    b, g = lookup["sports-center"]
    H = b["height"]["renderHeightM"]*UNIT
    # Follow the registered perimeter. Derive inner opening from the visible east/west roof depths.
    x,z = g.centroid.coords[0]
    n = 152
    out = [g.exterior.interpolate(i/n, normalized=True).coords[0] for i in range(n)]
    opening = [(x+(a-x)*.65,z+(d-z)*.82) for a,d in out]
    inner = Polygon(opening)
    solid(g.difference(inner),.05,H*.68,"stone")
    flat(inner,.066,"limestone")
    for j in range(7):
        s = inner.buffer(-.18*j)
        solid(s.difference(s.buffer(-.19)),.07, .85-j*.12, "slate" if j%2 else "ridge")
    def vertex(i, t, y):
        i %= n
        a,d=out[i]
        u,v=opening[i]
        return (a+(u-a)*t, d+(v-d)*t, y*H)
    for i in range(n):
        for (t0,y0),(t1,y1),key in zip([(0,.68),(0,.99),(.06,1),(.83,.89),(1,.86)],
                                         [(0,.99),(.06,1),(.83,.89),(1,.86),(1,.65)],
                                         ["metal","porcelain","rib","metal","shadow"]):
            quad = [vertex(i,t0,y0),vertex(i,t1,y1),vertex(i+1,t1,y1),vertex(i+1,t0,y0)]
            face(key,quad)
        a,d=out[i]
        if i%2==0:
            rib = LineString([out[i],opening[i]])
            for t in (.08,.28,.48,.68,.86):
                p,q = rib.interpolate(t,normalized=True),rib.interpolate(t+.135,normalized=True)
                flat(LineString([p,q]).buffer(.022,cap_style="flat"),lambda xx,zz: H*(1.028-.143*rib.project(Point(xx,zz),normalized=True)),"ridge")
            solid(ellipse(a,d,.053,.053,6),.05,H*.85,"porcelain")
    # Outer apron and structural rhythm follow the same fitted perimeter.
    band(g.buffer(.57),.17,.076,"stone")
    for i in range(0,n,4):
        a,d=out[i]
        u,v=(a-x)*1.043+x,(d-z)*1.043+z
        solid(LineString([(a,d),(u,v)]).buffer(.055),.063,.22,"limestone")
    for k in range(-5,6):
        flat(box(x+k-.009,z-5.6,x+k+.009,z+5.6),.07,"stone")
    band(box(x-4.95,z-5.6,x+4.95,z+5.6),.045,.071,"stone")
    report["stadium"] = {"outerSamples":n, "ribs":n//2, "roofHeightEstimateM":H/UNIT,
                         "openAreaFraction":round(inner.area/g.area,3)}


def pitched(g, top, courtyard, building_id=None):
    """Clip gables to each source polygon, align their ridges with the longer wall."""
    if args.detail:
        return detail.courtyard(g,top,courtyard,building_id)
    for piece in parts(g):
        rect = list(piece.minimum_rotated_rectangle.exterior.coords)
        p,q = max(zip(rect,rect[1:]), key=lambda edge:math.dist(*edge))
        theta=math.degrees(math.atan2(q[1]-p[1],q[0]-p[0]))
        c=piece.centroid
        local=rotate(piece,-theta,origin=c)
        a,b,d,e=local.bounds
        hollow = courtyard and d-a>2.6 and e-b>2.3 and local.area>8
        if hollow:
            opening=box(a+(d-a)*.29,b+(e-b)*.29,d-(d-a)*.29,e-(e-b)*.29)
            if local.contains(opening):
                local=local.difference(opening)
                report["courtyards"]+=1
                tx,tz=rotate(opening.centroid,theta,origin=c).coords[0]
                tree(tx,tz,.81,.015)
        def world(polygon):
            return rotate(polygon,theta,origin=c)
        rise = min(.29,top*.35)
        wall = top-rise
        solid(world(local), .052,wall,"warm","shadow")
        border=world(local).buffer(.012,join_style="mitre")
        solid(border,.052,.116,"ridge")
        for ring in (local.exterior,*local.interiors):
            coords=list(ring.coords)
            for u,v in zip(coords,coords[1:]):
                if math.dist(u,v)<.69:
                    continue
                segment=LineString([u,v])
                bays=max(1,round(segment.length/.48))
                for i in range(bays):
                    center=segment.interpolate((i+.5)/bays,normalized=True)
                    window=scale(segment, .66/bays,.66/bays,origin=segment.centroid)
                    window=translate(window,center.x-segment.centroid.x,center.y-segment.centroid.y)
                    solid(world(window.buffer(.016, cap_style="flat")),.13,wall-.027,"timber")
                    solid(world(center.buffer(.022,quad_segs=2)),.13,wall,"bronze")
        over=local.buffer(.053,join_style="mitre")
        solid(world(over),wall,wall+.038,"timber","tiles")
        count=max(1,round((e-b)/1.22))
        span=(e-b+.106)/count
        for j in range(count):
            start=b-.053+j*span
            mid=start+span*.5
            end=start+span
            roofkey=RNG.choice(["tiles","slate","coal"])
            for lo,hi in ((start,mid),(mid,end)):
                gable=over.intersection(box(a-1,lo,d+1,hi))
                for piece2 in parts(gable):
                    for tri in constrained_delaunay_triangles(piece2).geoms:
                        pts=list(orient_polygons(tri,exterior_cw=True).exterior.coords)[:-1]
                        face(roofkey,[(x,z,wall+.04+(rise-.04)*max(0,1-abs(h-mid)*2/span))
                                      for (x,z),(_,h) in zip(list(world(Polygon(pts)).exterior.coords),pts)])
                    for r in (piece2.exterior,*piece2.interiors):
                        coords=list(r.coords)
                        for u,v in zip(coords,coords[1:]):
                            if abs(u[1]-v[1]) < .001:
                                continue
                            uv=list(world(LineString([u,v])).coords)
                            face(roofkey,[(*uv[0],wall),(*uv[1],wall),
                                          (*uv[1],wall+.04+(rise-.04)*(1-abs(v[1]-mid)*2/span)),
                                          (*uv[0],wall+.04+(rise-.04)*(1-abs(u[1]-mid)*2/span))])
            cap=over.intersection(box(a-1,mid-.026,d+1,mid+.026))
            solid(world(cap),top-.012,top+.028,"ridge")
            for piece3 in parts(cap):
                x0,_,x1,_=piece3.bounds
                for x in (x0,x1):
                    solid(world(box(x-.022,mid-.03,x+.022,mid+.03)),top+.01,top+.084,"coal")
            # Slim seams delineate tiled roof runs without using aerial imagery.
            for k in range(1,math.ceil((d-a)/.22)):
                u=a+k*.22
                for s in (-1,1):
                    ridge=LineString([(u,mid),(u,mid+s*span*.5)])
                    if over.covers(ridge):
                        l,r=world(ridge).coords
                        line=LineString([l,r])
                        flat(line.buffer(.0055,cap_style="flat"),
                             lambda x,z:top+.009-(rise-.04)*line.project(Point(x,z),normalized=True),
                             "ridge")
            report["ridges"]+=1


def city():
    counts = Counter()
    evidence = Counter()
    report.update(courtyards=0,ridges=0)
    facade_area=box(-54,-75,61,30)
    if args.detail:
        facade_area=facade_area.union(east_route.buffer(10)).union(box(108,9,158,39)).union(east_river_route.buffer(5))
    facade_group=[(b["id"],g) for b,g in buildings if (g.intersects(facade_area)
                  or (args.detail and ride_fronts.intersects(g)))
                  and "representedByParts" not in b]
    facade_index=STRtree([g for _,g in facade_group])
    facade_heights=[lookup[key][0]["height"]["renderHeightM"]*UNIT+.052 for key,_ in facade_group]
    facades=[]
    outer_stairs=[]
    for b, g in buildings:
        h = b["height"]
        top = h["renderHeightM"]*UNIT+.052
        p = g.representative_point()
        if "representedByParts" in b:
            counts["envelopesRepresentedByParts"]+=1
            continue
        if b["id"] in ("science-museum-main","sports-center") or (args.detail and
                b["id"] in (detail.CHENGDU_MUSEUM,*detail.LIBRARY_TOWERS,*detail.LIBRARY_PARTS)):
            counts["civic"]+=1
            continue
        if args.detail and b["id"] in detail.FORECOURT_CORE:
            counts["civic"]+=1
            continue
        if plaza.covers(p):
            counts["plazaFeatures"]+=1
            continue
        if args.detail and b["id"] in NEIGHBOR_PARTS:
            counts["museumNeighbors"]+=1
            continue
        if args.detail and b["id"] in THEATRE_PARTS:
            counts["theatreParts"]+=1
            continue
        if args.detail and b["id"] in IFS_PARTS:
            counts["ifsParts"]+=1
            continue
        if args.detail and b["id"] in TAIKOO_BUILDINGS:
            taikoo_building(detail,b["id"],g,top,lookup)
            counts["taikooFrontages"]+=1
            continue
        if args.detail and b["id"] in R17_BUILDINGS:
            build_backstreet(detail,b["id"],g,top,lookup)
            counts["taikooBackstreet"]+=1
            continue
        if args.detail and b["id"] in TOWERS:
            south_elevation(detail,b["id"],g,top)
            counts["southTowers"]+=1
            continue
        if args.detail and b["id"]=="building-210411053-0-0":
            # The mapped building:part=roof wraps the curved tower as a thin
            # overhang. Extruding it to ground level hid the entire facade.
            model.group="04 | South skyline"
            solid(g,top-.34,top,"steel","rib")
            counts["southRoof"]+=1
            continue
        if args.detail and b["id"]=="building-15319059862-0-0":
            south_podium(detail,g,top)
            counts["southPodium"]+=1
            continue
        if oldtown.covers(p) or park.covers(p):
            row = oldtown.covers(p)
            model.group = "08 | Kuan Zhai" if row else "09 | People's Park"
            pitched(g,top,row,b["id"])
            counts["kuanzhai" if row else "renmin-park"]+=1
            continue
        on_approach=args.detail and ride_fronts.intersects(g)
        north_front=args.detail and b["id"] in NORTH_IDS
        if not near.intersects(g) and not on_approach and not north_front:
            model.group="04 | Distant context"
            solid(g.simplify(.14,preserve_topology=True),-.006 if args.detail else .01,top,"distant-"+h["tier"])
            counts["context"]+=1
            continue
        model.group="04 | Neighbourhood / "+h["evidence"]
        evidence[h["evidence"]]+=1
        counts["nearby"]+=1
        if b.get("osmMatch",{}).get("tags",{}).get("building:part") == "steps":
            if args.detail and b["id"] in detail.MUSEUM_OUTER_IDS:
                outer_stairs.append((b["id"],g))
                continue
            x0,z0,x1,z1=g.bounds
            # The four exterior flights used to have 14 half-metre risers and
            # the generic building collision class. Give each tread its own surface.
            count=math.ceil(h["renderHeightM"]/.18) if args.detail else 14
            for j in range(count):
                strip = g.intersection(box(x0-1,z0+(z1-z0)*j/count,x1+1,z0+(z1-z0)*(j+1)/count))
                solid(strip,-.004,.052+(top-.052)*(count-j)/count,"limestone",
                      "wornstep" if args.detail else ("stone" if j%2 else "terrace"))
            continue
        # Keep each base polygon intact. Setbacks are provisional, never written to v9 footprints.
        terrace = g.buffer(-.24, join_style="mitre") if top>2.9 else None
        if args.detail and (b["id"] in WALK_FRONTS or b["id"] in NEIGHBOR_IDS or north_front):
            # No artificial setback across the registered shop wall.
            terrace=None
        if terrace is not None and terrace.area>g.area*.42:
            solid(g,-.006 if args.detail else .02,top*.25,"terrace","limestone")
            solid(terrace,top*.25,top,h["tier"],"porcelain")
            band(terrace,.076,top+.013,"stone")
        else:
            solid(g,-.006 if args.detail else .02,top,h["tier"],"porcelain")
            if g.area>4:
                band(g,.08,top+.012,"terrace")
        # R18 neighbour pass adds a restrained road-facing facade to registered
        # shells visible beside the two audited lanes. It is decorative only.
        r18_record = None
        if args.detail:
            r18_record = add_r18_neighbor(detail, b, g, top, terrace)
            if r18_record is not None:
                report.setdefault("r18NeighbourFacadeCount", 0)
                report["r18NeighbourFacadeCount"] += 1
        if args.detail and r18_record is None and not north_front and b["id"] not in NEIGHBOR_IDS and b["id"] not in R18_BUILDINGS and ((facade_area.covers(p) and top>=.84 and g.area>=.55)
                            or (on_approach and top>=.45 and g.area>=.18)):
            def exposed(x,z,upper):
                # A podium and tower can overlap in plan. Only neighbours
                # reaching this storey band can hide its entire elevation.
                sample=Point(x,z)
                return not any(facade_group[i][0]!=b["id"] and facade_heights[i]>=upper-.003
                               for i in facade_index.query(sample,predicate="within"))
            if terrace is not None and terrace.area>g.area*.42:
                bays=(detail.tianfu_frontage(g,-.006,top*.25,exposed,on_approach) or 0)
                bays+=detail.tianfu_frontage(terrace,top*.25,top,exposed) or 0
            else:
                bays=detail.tianfu_frontage(g,-.006,top,exposed,on_approach) or 0
            if bays:
                facades.append({"id":b["id"],"heightEvidence":h["evidence"],"bays":bays})
    report["assignedFootprints"]=dict(counts)
    report["neighbourhoodEvidence"]=dict(evidence)
    assert sum(counts.values()) == len(buildings)
    if args.detail:
        report["tianfuFrontages"]={"bounds":facade_area.bounds,"buildings":facades,
                                   "facadeEvidence":"estimated, traced footprints and existing v9 height classes"}
        detail.plaza()
        detail.museum_outer_stairs(outer_stairs)
        detail.museum_forecourt_core()
        detail.museum()
        detail.stadium()
        detail.chengdu_museum()
        detail.sichuan_library()
        grand_theatre(detail)
        museum_neighbors(detail)
        chunxi_ifs(detail)
        pedestrian_street(detail,layer("roads"))
        build_neighbors(detail)
        build_chunxi_north(detail)
        build_north_paving(detail,layer("roads"))
        # r18 overlays are decorative facade layers only. Existing footprint
        # shells remain the collision authority and the exporter excludes both
        # layers from navigation geometry.
        build_north_corridor(detail)
        build_north_public(detail)
        for b_id in sorted(RIVERFRONT_BUILDINGS):
            item, plan = lookup[b_id]
            build_riverfront(detail, b_id, plan,
                             item["height"]["renderHeightM"]*UNIT+.052, lookup)
        build_riverfront_public(detail, layer("rivers"), waters, layer("roads"), ROAD_WIDTHS, buildings)
    else:
        steps()
        museum()
        stadium()


def planting(roads):
    avoid = STRtree(roads + waters + [g for b,g in buildings if near.intersects(g)])
    model.group = "09 | People's Park"
    # Keep both mapped lakes, including islands and mapped paths.
    for g in waters:
        if g.intersects(park):
            flat(g,.041,"pond")
            band(g,.09,.042,"pool")
    if args.detail:
        tea_walk=next(r for r in layer("roads") if r["id"]=="road-2779410900-0-139")
        detail.lake(avoid,LineString(tea_walk["centerline"]),union_all([g for g in waters if g.intersects(park)]))
        avoid = STRtree(avoid.geometries.tolist()+detail.clearings)
    report["parkTreesEstimated"]=grove(park.buffer(-.26), .94, 1.15, avoid)
    model.group = "08 | Kuan Zhai"
    report["alleyTreesEstimated"]=grove(oldtown, 1.42, .77, avoid)
    model.group = "10 | Green belts"
    mask=union_all([park,oldtown,plaza,box(-9,-34,8,-21)])
    for g in green:
        if g.intersects(near):
            grove(g.intersection(near).difference(mask),1.45,.85,avoid)
    # Plant the verges of primary surface roads only where mapped space allows.
    report["avenueTreesEstimated"]=0
    for road in layer("roads"):
        if road["class"]!="arterial" or road["grade"]!="surface":
            continue
        ln=LineString(road["centerline"])
        if not ln.intersects(near):
            continue
        for side in (-1,1):
            edge=ln.offset_curve(side*1.16)
            if edge.is_empty:
                continue
            for j in range(int(edge.length/1.42)):
                p=edge.interpolate(.7+j*1.42)
                if near.contains(p) and not mask.contains(p) and not len(avoid.query(p,predicate="dwithin",distance=.28)):
                    tree(p.x,p.y,.79)
                    report["avenueTreesEstimated"]+=1
    for x in (-16.7,16.3):
        for j in range(43):
            z=-43+j*1.33
            if not len(avoid.query(Point(x,z),predicate="dwithin",distance=.21)):
                tree(x,z,.78)


VIEWS = {
    # x, z, orthographic width, camera azimuth from south, elevation, output size
    "city-overview": (17.5,-37.5,1070,0,65, (3000,2700)),
    "four-zone-overview": (-54,-31,211,-8,59,(2600,1880)),
    "tianfu-science-sports": (4,-33,90,0,65,(1500,1650)),
    "tianfu": (-.35,-.4,39, -7,73, (2048,1360)),
    "museum": (-.65,-24.7,22,-15,39,(2000,1300)),
    "stadium": (12.8,-64,36,24,45,(2000,1400)),
    "kuanzhai": (-114.5,-68.75,48,-21,48,(2160,1320)),
    "park": (-74.6,4.8,57,-22,51,(2160,1420)),
    "city-plan": (17.5,-37.5,1000,0,90,(4000,3840)),
    "orthographic": (-53,-32,200,0,90,(4000,2800)),
}


def setup():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.refresh_devices()
    if any(d.type=="OPTIX" for d in prefs.devices):
        prefs.compute_device_type="OPTIX"
        for d in prefs.devices:
            d.use=d.type=="OPTIX"
        scene.cycles.device="GPU"
    scene.cycles.samples=3 if args.draft else 16
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=2
    scene.cycles.use_fast_gi=True
    scene.cycles.ao_bounces=1
    scene.world=bpy.data.worlds.new("Diffuse skylight")
    if not scene.world.node_tree:
        scene.world.use_nodes=True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value=(.69,.78,.91,1)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value=.70
    scene.world.light_settings.ao_factor=.8
    scene.world.light_settings.distance=2
    scene.view_settings.view_transform="AgX"
    scene.view_settings.look="AgX - Medium High Contrast"
    scene.view_settings.exposure=.1
    sun=bpy.data.lights.new("Soft morning light","SUN")
    sun.energy=2.78
    sun.angle=math.radians(13)
    sun.color=(1,.906,.792)
    light=bpy.data.objects.new(sun.name,sun)
    scene.collection.objects.link(light)
    light.rotation_euler=Vector((.85,.42,-1.13)).to_track_quat("-Z","Y").to_euler()
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGB"
    scene.render.resolution_percentage=45 if args.draft else 100
    scene["attribution"]=report["source"]
    scene["height_notes"]="All heights unverified. See v9 evidence and build report."
    report["lighting"]={"engine":"Cycles","samples":scene.cycles.samples,
                        "sunAngleDegrees":13,"fastGI":"ambient occlusion after first bounce"}
    if args.detail:
        detail.lighting(scene,light,args.draft)
    return scene


def render(scene):
    report["views"]={}
    cameras={}
    for name,(x,z,width,az,el,res) in VIEWS.items():
        data=bpy.data.cameras.new(name)
        data.type="ORTHO"
        data.ortho_scale=width*max(1,res[1]/res[0])
        data.clip_start=.05
        data.clip_end=4000
        cam=bpy.data.objects.new("Review | "+name,data)
        scene.collection.objects.link(cam)
        cameras[name]=cam
        target=Vector((x,-z,.1))
        a,e=math.radians(az),math.radians(el)
        cam.location=target+Vector((sin(a)*cos(e),-cos(a)*cos(e),sin(e)))*max(80,width*1.3)
        cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler() if el<90 else (0,0,0)
        if args.detail and name in detail.near_views:
            eye,look,lens=detail.near_views[name]
            cam.location=(eye[0],-eye[1],eye[2])
            cam.rotation_euler=(Vector((look[0],-look[1],look[2]))-cam.location).to_track_quat("-Z","Y").to_euler()
            data.type="PERSP"
            data.lens=lens
            data.clip_start=.018
        if args.views and name not in args.views:
            continue
        scene.camera=cam
        scene.render.resolution_x,scene.render.resolution_y=res
        scene.render.filepath=str(OUT/("l1-v9-"+name+".png"))
        report["views"][name]={"targetXZ":[x,z],"width":width,"elevation":el,"azimuth":az,
                               "pixels":[int(v*scene.render.resolution_percentage/100) for v in res]}
        if data.type=="PERSP":
            report["views"][name]={"eye":eye,"look":look,"lens":lens,"pixels":report["views"][name]["pixels"]}
        if not args.no_render and (not args.entry_review or name in ("orthographic", "portico")):
            bpy.ops.render.render(write_still=True)
    scene.camera=cameras["four-zone-overview"]
    scene.render.resolution_x,scene.render.resolution_y=VIEWS["four-zone-overview"][-1]
    scene.render.filepath="//l1-v9-four-zone-overview.png"
    for area in bpy.context.screen.areas if bpy.context.screen else []:
        if area.type=="VIEW_3D":
            view=area.spaces.active
            view.clip_end=4000
            view.region_3d.view_perspective="CAMERA"
            view.shading.color_type="MATERIAL"
            view.shading.show_cavity=True
            view.overlay.show_overlays=False
    report["triangles"]=dict(model.stats)
    if not args.draft and not args.views:
        if args.detail:
            for image in bpy.data.images:
                if image.source=="FILE" and image.filepath:
                    image.pack()
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/("chengdu-v9-detail.blend" if args.detail else "chengdu-v9-l1.blend")),compress=True)
    filename = "preview-report.json" if args.views or args.draft else "l1-v9-build-report.json"
    (OUT/filename).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")


if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if args.detail:
        sys.path.insert(0,str(Path(__file__).parent))
        from chengdu_architecture import Architecture
        from tianfu_details import TOWERS, south_elevation, south_podium
        from grand_theatre import THEATRE_PARTS, grand_theatre
        from museum_neighbors import NEIGHBOR_PARTS, museum_neighbors
        from chunxi_street import WALK_FRONTS, pedestrian_street
        from chunxi_neighbors import NEIGHBOR_IDS, build_neighbors
        from chunxi_north import NORTH_IDS, build_chunxi_north
        from chunxi_north_paving import build_north_paving
        from taikoo_v9 import BUILDINGS as TAIKOO_BUILDINGS, taikoo_building
        from taikoo_r17_backstreet import R17_BUILDINGS, build_backstreet
        from north_r18 import R18_BUILDINGS, R18_VIEW, build_north_corridor
        from r18_north_public import build_north_public
        from riverfront_r18 import RIVERFRONT_BUILDINGS, build_riverfront
        from r19_riverfront_public import build_riverfront_public
        from r18_neighbours import add_neighbor as add_r18_neighbor
        from chunxi_ifs import IFS_COLORS, IFS_PARTS, chunxi_ifs, finish_ifs_materials, ifs_cameras
        detail=Architecture(ROOT,model,UNIT,lookup,plaza,report,COLORS,VIEWS)
        COLORS.update(IFS_COLORS)
        ifs_cameras(detail,VIEWS)
        COLORS["taikoo-clear"] = "74878b"
        VIEWS["taikoo-v9-plan"] = (169.4,41.4,14.5,0,90,(1440,1240))
        VIEWS["taikoo-v9-walk"] = (169.4,41.4,11.0,0,20,(1440,960))
        detail.near_views["taikoo-v9-walk"] = ((168.52,44.85,.34),(171.11,40.28,.55),31)
        VIEWS["grand-theatre"]=(21,-15,18,-48,12,(1700,1000))
        detail.near_views["grand-theatre"]=((10.5,-6.05,.63),(21.0,-15.0,1.74),36)
        # r18 fixed camera is installed by build_north_corridor and rendered
        # through the same saved scene for a street-level evidence frame.
        VIEWS[R18_VIEW["key"]] = R18_VIEW["ortho"]
    roads=landscape()
    city()
    planting(roads)
    if args.detail:
        model.seat_trees()
    model.emit()
    render(setup())
