"""Check the saved scene against v9, independently of the generator's feature counters."""
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"work/map-geometry"))
from shapely.geometry import Polygon, LineString
from shapely import union_all

DATA = ROOT/"data/processed/chengdu-core-v9"
OUT = Path(bpy.data.filepath).parent
manifest = json.loads((DATA/"manifest.json").read_bytes())
scene = bpy.context.scene
depsgraph = bpy.context.evaluated_depsgraph_get()
groups = defaultdict(list)
detail = Path(bpy.data.filepath).name == "chengdu-v9-detail.blend"
build = json.loads((OUT/"l1-v9-build-report.json").read_bytes())
textures = {}
if detail:
    surface_dir = ROOT/"outputs/chengdu-v9-detail/surfaces"
    roof_dir = ROOT/"assets-kit/materials/polyhaven/grey_roof_01"
    surfaces=["ashlar","flag","brick","ceramic","pale","apron","wood","water","asphalt","foliage","zinc","lawn"]
    if "plazaDeck" in build:
        surfaces.extend(("ashlar-inlay","ashlar-border"))
    allowed = [surface_dir/(key+"-"+role+".jpg") for role in ("base","rough","normal") for key in surfaces]
    if "chunxiPublic" in build:
        allowed.append(surface_dir/"chunxi-prints.jpg")
    if build.get("chunxiContact"):
        allowed.append(surface_dir/"chunxi-contact.png")
    if build.get("chunxiStreet",{}).get("retailPanels"):
        allowed.append(surface_dir/"chunxi-retail.jpg")
    allowed += [surface_dir/"spray.png"] + [roof_dir/("grey_roof_01_"+role+"_1k.jpg") for role in ("diff","nor_gl","rough")]
    for image in bpy.data.images:
        if image.source != "FILE" or not image.filepath:
            continue
        path = Path(bpy.path.abspath(image.filepath)).resolve()
        if path not in allowed or not image.packed_file or image.packed_file.data != path.read_bytes():
            raise ValueError("Unapproved or stale texture "+image.name)
        textures[path.name]=hashlib.sha256(image.packed_file.data).hexdigest()
    if len(textures)!=len(allowed):
        raise ValueError("Missing expected surface maps")
for obj in scene.objects:
    if obj.type == "MESH":
        if not obj.active_material or (not detail and obj.data.uv_layers):
            raise ValueError("Unexpected mesh material or UV state")
        if detail:
            nodes=obj.active_material.node_tree.nodes
            maps=[n for n in nodes if n.type=="TEX_IMAGE"]
            if maps and (not obj.data.uv_layers or not nodes.get("Principled BSDF").inputs["Base Color"].is_linked):
                raise ValueError("Missing surface UV or base color link "+obj.name)
        if not all(math.isfinite(c) for pt in obj.bound_box for c in pt):
            raise ValueError(obj.name)
        group = obj["layer"][:2]
        probe = (BVHTree.FromObject(obj, depsgraph), obj.matrix_world.inverted())
        groups[group].append(probe)
        # Do not let tree crowns, pond edges, or stone plinths satisfy a roof check.
        if group in ("08", "09") and obj.active_material.name in ("tiles", "slate", "coal"):
            groups[group+"-roof"].append(probe)
if not detail and any(image.source == "FILE" and image.filepath for image in bpy.data.images):
    raise ValueError("Unexpected image in review model")


def layer(name):
    return [b for f in manifest["layers"][name]["files"] for b in json.loads((DATA/f).read_bytes())]


def hit(group, x, z, floor=0):
    origin = Vector((x, -z, 55))
    for tree, inv in groups[group]:
        p = tree.ray_cast(inv @ origin, inv.to_3x3() @ Vector((0,0,-1)))[0]
        if p is not None and p.z >= floor:
            return True
    return False


def geom(item):
    return Polygon(item["outline"], item["holes"]).buffer(0)


checks = {}
def count(name, values):
    outcome = list(values)
    checks[name] = {"hits": sum(outcome), "samples": len(outcome)}
    if not outcome or not all(outcome):
        print("MISMATCH", name, checks[name], [i for i,v in enumerate(outcome) if not v][:10])


def samples(items, group):
    for b in items:
        line = LineString(b["centerline"])
        for i in range(1, 10):
            p = line.interpolate(i/10, normalized=True)
            # One v9 path terminates inside the eastern sunken court, below the plaza surface.
            lowered = detail and b["id"]=="road-6364915670-0-11" and math.hypot(p.x-4.42,p.y+.18)<2.69
            yield hit(group, p.x, p.y, -.62 if lowered else 0)


count("roadCentreline", samples(layer("roads"), "03"))
count("elevatedSegments", (hit("03", *LineString(b["centerline"]).interpolate(.5, normalized=True).coords[0], .30)
                           for b in layer("roads") if b["grade"] == "bridge"))
count("riverCentreline", samples(layer("rivers"), "02"))
count("bridgeDeck", (hit("03", *b["position"], .30) for b in layer("bridges")))
count("waterPolygons", (hit("02", *geom(b).representative_point().coords[0]) for b in layer("waterAreas")))
count("parkPolygons", (hit("01", *geom(b).representative_point().coords[0], .010) for b in layer("parks")))
footprints = {b["id"]: geom(b) for b in layer("buildings")}
areas = {b["id"]: geom(b) for b in layer("districts")+layer("openSpaces")}
for area, group in [("kuanzhai","08"),("renmin-park","09")]:
    probes = []
    for g in footprints.values():
        if areas[area].covers(g.representative_point()):
            probes.extend(hit(group+"-roof",*g.exterior.interpolate(t/10,normalized=True).coords[0],.20)
                          for t in range(1,10))
    count(area+"Roof", probes)
north_access = Polygon(build["plazaNorthAccess"]["outline"]) if "plazaNorthAccess" in build else Polygon()
for label, group, p in [("sports-centre","07",footprints["sports-center"]),
                        ("museum","06",footprints["science-museum-main"]),
                        ("plaza","05",areas["tianfu-square"])]:
    edge = p.buffer(-.10).exterior
    probes = [edge.interpolate(i/128, normalized=True) for i in range(128)]
    count(label, (hit(group,*q.coords[0], .019 if label=="plaza" and north_access.covers(q) else .06)
                  for q in probes))

if deck:=build.get("plazaDeck"):
    def faces(layer):
        return [(obj,face) for obj in scene.objects if obj.type=="MESH" and obj["layer"]==layer
                for face in obj.data.polygons]
    horizontal=defaultdict(float)
    y=deck["height"]
    for obj,face in faces("05 | Tianfu Square"):
        if face.normal.z>.99 and all(abs(obj.data.vertices[i].co.z-y)<1e-6 for i in face.vertices):
            horizontal[obj.active_material.name]+=face.area
    count("flushPlazaDeck",(all(horizontal[name]>.05 for name in deck["surfaces"]),
                          abs(sum(horizontal[name] for name in deck["surfaces"])-deck["area"])<.001,
                          not any(o.active_material.name=="seam" for o,_ in faces("05 | Tianfu Square"))))
    frontage=faces("04 | Tianfu facade")
    count("tianfuFrontages",(len(build["tianfuFrontages"]["buildings"])>0,len(frontage)>0,
                            all(abs(f.normal.z)<.0001 and f.area>0 for _,f in frontage)))
if build.get("fountainStudy"):
    # Target the actual saved metal shells and glazing, not a feature count.
    def material_probe(material,x,z,y,eps):
        ray=Vector((x,-z,y+eps))
        return any(tree.ray_cast(inv @ ray,inv.to_3x3() @ Vector((0,0,-1)),eps*2)[0] is not None
                   for tree,inv in plaza_probes[material])
    plaza_probes=defaultdict(list)
    for obj in scene.objects:
        if obj.type=="MESH" and obj["layer"][:2]=="05":
            plaza_probes[obj.active_material.name].append((BVHTree.FromObject(obj,depsgraph),obj.matrix_world.inverted()))
    count("plazaDishShells",(material_probe("verdigris",x+.33,z+.034,y,.01)
           for x,z,y in ((4.42,-.18,.2693),(4.42,-.18,.8273),(-4.42,.18,.7772))))
    count("plazaOpposingCanopies",(material_probe("glass",4.42+s*1.67,-.174,-.293,.01) for s in (-1,1)))
    count("plazaBronzeCentre",(material_probe("gilt",.05,.05,.221,.002),))
if build.get("groundRevision")==1:
    road_faces=defaultdict(list)
    bark_faces=defaultdict(list)
    for obj in scene.objects:
        if obj.type!="MESH": continue
        group,material=obj["layer"][:2],obj.active_material.name
        if group=="03" and material in ("primary","street","path","sidewalk","curb"):
            road_faces[material].append(obj)
        if material=="bark": bark_faces[group].append(BVHTree.FromObject(obj,depsgraph))
    count("surfaceMeshes",(bool(road_faces[key]) for key in ("primary","street","path","sidewalk","curb")))
    curbs=[v.co.z for obj in road_faces["curb"] for v in obj.data.vertices]
    count("roadFoundation", (min(curbs)<-.0119, max(curbs)>.03))
    if build.get("markings"):
        count("noFloatingPlazaStripes", (not hit("05",s*13.52,-11.43+j*.38,.05)
                                          for s in (-1,1) for j in range(9)))
        # Test the saved paint triangles against only the underlying asphalt.
        # A sidewalk, a crossing overlay or a bridge cannot satisfy this ray.
        asphalt=BVHTree.FromObject(road_faces["primary"][0],depsgraph)
        down=Vector((0,0,-1))
        def seated_mark(center):
            point=asphalt.ray_cast(center+Vector((0,0,.005)),down,.01)[0]
            return point is not None and .0001 < center.z-point.z < .0003
        count("seatedPaint",(seated_mark(face.center) for obj in scene.objects if obj.type=="MESH"
                             and obj.active_material.name=="roadpaint" for face in obj.data.polygons))
    if build.get("plazaApproaches"):
        aprons=[BVHTree.FromObject(obj,depsgraph) for obj in scene.objects
                if obj.type=="MESH" and obj["layer"]=="03 | Tianfu Square approaches"
                and obj.active_material.name=="sidewalk"]
        def plaza_grade(x):
            edge=10+(13.2-x)*.20/26.55
            points=[(edge+d,max((p.z for tree in aprons
                      if (p:=tree.ray_cast(Vector((x,-edge-d,.16)),Vector((0,0,-1)),.17)[0]) is not None),
                      default=-1)) for d in (.075,.126)]
            return .046<points[1][1]<points[0][1]<.067
        count("plazaSouthApproachSlope",(plaza_grade(x) for x in (.54,1.44,4.14,6.84,8.64,11.34)))
    def rooted(record):
        group,x,z,base,support,_=record
        origin=Vector((x,-z,base-.015))
        hits=[mesh.ray_cast(origin,Vector((0,0,1)),.040)[0] for mesh in bark_faces[group]]
        return base < support and any(h is not None and abs(h.z-base)<.003 for h in hits)
    count("seatedTreeRoots",(rooted(t) for t in build["treeContacts"]))
if build.get("entryRevision")==3:
    def entry_height(x,z,ceiling=.5):
        ray=Vector((x,-z,ceiling))
        traces=[tree.ray_cast(inv @ ray,inv.to_3x3() @ Vector((0,0,-1)))[0] for tree,inv in groups["06"]]
        return max((point.z for point in traces if point is not None),default=-1)
    count("museumNineTreads",(abs(entry_height(x,-21.61-.081*j)-(.066+.014*j))<.002
                               for x in (-3.29,-.54,2.19) for j in range(9)))
    count("museumColumnPlinth",(entry_height(-2.96,-22.258)>.35,))
    # Check the pedestrian envelope above the paving, below overhanging tree crowns.
    count("museumSideAisles",(abs(entry_height(x,-16.7-i*.1,.30)-.052)<.004
                               for x in (3.55,-4.75) for i in range(45)))
    count("museumEntryLanding",(abs(entry_height(x,-22.57)-.178)<.003 for x in (-3.29,-.54,2.19)))
if outer:=build.get("museumOuterStairs"):
    stair_top=[o for o in scene.objects if o.type=="MESH" and o["layer"]=="04 | Museum outer stairs"
               and o.active_material.name=="wornstep"]
    outline=union_all([footprints[key] for key in outer["partIds"]])
    allowed=outline.union(LineString(outer["westJoint"]).buffer(.06,cap_style="flat")).buffer(1e-5)
    count("museumOuterFootprint",(
        len(stair_top)==1, 0<outer["jointFillArea"]<.07,
        abs(sum(p.area for o in stair_top for p in o.data.polygons)-outline.area-outer["jointFillArea"])<.0001,
        all(allowed.covers(Polygon([(o.data.vertices[i].co.x,-o.data.vertices[i].co.y) for i in p.vertices]))
            for o in stair_top for p in o.data.polygons)))
    tread_trees=[BVHTree.FromObject(o,depsgraph) for o in stair_top]
    def stair_height(x,z):
        points=[tree.ray_cast(Vector((x,-z,1)),Vector((0,0,-1)))[0] for tree in tread_trees]
        return max((p.z for p in points if p is not None),default=-1)
    def crosses_joint(a,b,z):
        heights=[stair_height(a+(b-a)*i/100,z) for i in range(101)]
        return min(heights)>outer["grade"] and max(abs(q-p) for p,q in zip(heights,heights[1:]))<=outer["rise"]+.0001
    count("museumOuterJoints",(crosses_joint(*section) for section in outer["crossings"]))
    count("museumOuterRisers",(
        len({round(o.data.vertices[p.vertices[0]].co.z,5) for o in stair_top for p in o.data.polygons})
        ==outer["treads"],))
street_checks = {}
if "streetProbes" in build:
    def nearest_hit(group, ray):
        origin, end = [Vector((x,-z,y)) for x,z,y in ray]
        direction = end-origin
        distance = direction.length
        hits = [tree.ray_cast(inv @ origin, inv.to_3x3() @ direction.normalized(), distance)[3]
                for tree, inv in groups[group]]
        return min((v for v in hits if v is not None),default=None)

    ids = {row["id"] for row in build["streetFrontages"]}
    types = {row["type"] for row in build["streetFrontages"]}
    if len(ids)!=8 or len(types)!=4:
        raise ValueError("Incomplete row of street frontages")
    for row in build["streetProbes"]["doorDepths"]:
        hit_at = nearest_hit("08",row["ray"])
        if hit_at is None or abs(hit_at-(.096+row["depth"]-.003))>.006:
            raise ValueError("Door recess is missing or obstructed: "+row["id"]+f" at {hit_at}")
        street_checks[row["id"]] = round(hit_at-.096,5)
    gates=build["streetProbes"]["gateClearance"]
    if len(street_checks)!=4 or len(gates)!=6 or any(nearest_hit("09",probe) is not None for probe in gates):
        raise ValueError("Missing recesses or obstructed tea gate")
    street_checks["unobstructedGateRays"] = len(gates)

    if "sichuanLibraryExterior" in build:
        # A legacy OSM part formerly occluded the complete glazed entrance.
        count("libraryEntrance", (nearest_hit("04",[(x,-12.12,.50),(x,-13.08,.50)]) is None
                                   and nearest_hit("04",[(x,-13.08,.50),(x,-13.25,.50)]) is not None
                                   for x in (-24.,-23.72,-23.34)))
    if "chengduMuseumExterior" in build:
        # Inspect the opening and its recessed glass, not just the outer box.
        count("bronzePortal", (nearest_hit("04",[(-18.24,z,1.05),(-19.16,z,1.05)]) is None
                               and nearest_hit("04",[(-19.16,z,1.05),(-19.41,z,1.05)]) is not None
                               for z in (3.22,4.12,5.28)))
    if "museumSouthElevation" in build:
        # Independent plan samples. Every punched light must have a real
        # reveal at head and mid-height. A flat wall with a painted texture
        # or a pane placed in front of the stone fails these probes.
        centre = (-3.62,-2.95,-2.28,-1.61,-.94,-.14,.53,1.20,1.87,2.54)
        windows = [((a+b)*.5,-22.40-.017*(a+b)*.5,2.076) for a,b in zip(centre,centre[1:])]
        for x in (-6.315,-5.645,-4.975,3.895,4.565,5.235):
            z = -22.7 if x < 0 else -22.83-.0337*(x-2.86)
            windows.extend((x,z,y) for y in (.223,.83,1.437,2.076))
        def pane_recess(x,z,y):
            dist=nearest_hit("06",[(x,z+.10,y),(x,z-.20,y)])
            return dist is not None and .158<dist<.172
        count("museumSouthWindows",(pane_recess(x,z,y+h) for x,z,y in windows for h in (.186,.365)))
        count("museumGlassDoors",(nearest_hit("06",[(x,-22.06,.285),(x,-22.852,.285)]) is None
                                  and nearest_hit("06",[(x,-22.852,.285),(x,-22.931,.285)]) is not None
                                  for x in ((a+b)*.5+.064 for a,b in zip(centre,centre[1:]))))
        count("museumCapitals",(nearest_hit("06",[(x+.106,-22.08,1.809),(x+.106,-22.53,1.809)]) is not None
                                and nearest_hit("06",[(x+.106,-22.08,1.477),(x+.106,-22.53,1.477)]) is None
                                for x in centre))
    if build.get("museumGroundContact"):
        # Test the actual footing material a few centimetres above the paving.
        # A roof hit, an intersecting stair or a slab running beneath a gap
        # must not pass this horizontal probe of each visible wall face.
        basalt=[BVHTree.FromObject(o,depsgraph) for o in scene.objects
                if o.type=="MESH" and o["layer"][:2]=="06" and o.active_material.name=="basalt"]
        def footing(x,z,dx,dz):
            start=Vector((x+dx,-z-dz,.057))
            end=Vector((x-dx,-z+dz,.057))
            return any(tree.ray_cast(start,(end-start).normalized(),(end-start).length)[0] is not None
                       for tree in basalt)
        piers=((-6.998,-22.390),(-4.244,-22.101),(3.164,-22.227),(5.918,-22.610))
        count("museumPylonFeet",(footing(x+dx,z,0,.005)
                                  for x,z in piers for dx in (-.21,0,.21)))
        count("museumPylonReturns",(footing(x+sign*.344,z-.108,.012,0)
                                     for x,z in piers for sign in (-1,1)))
        count("museumWingSkirts",(footing(x,z,0,.012) for x,z in (
            (-6.315,-22.688),(-5.645,-22.688),(-4.975,-22.688),
            (3.895,-22.853),(4.565,-22.875),(5.235,-22.898))))
        count("museumFrontApproach",(abs(entry_height(x,-12.23+.046*j,.12)-(.052-.00275*j))<.001
                                      for x in (-4.74,3.69) for j in range(1,10)))
        count("museumRearApproach",(abs(entry_height(x,z,.12)-.052)<.001 for x,z in (
            (-3.51,-17.42),(-1.32,-17.12),(.57,-17.15),(-5.75,-22.6),(4.58,-22.65))))
    if "grandTheatre" in build:
        # Probe the saved roof and recesses independently of generated face counts.
        unit = manifest["meta"]["gameUnitsPerGroundMetre"]
        def theatre_height(x, z):
            distance = nearest_hit("04", [(x, z, 5), (x, z, 0)])
            return 5 - distance if distance is not None else 0

        def pitched_south(x):
            rise = [theatre_height(x, z) for z in (-13.60, -13.91, -14.33, -14.66)]
            return all(v > u for u, v in zip([30 * unit, *rise], rise)) and rise[-1] < 38 * unit

        def theatre_recess(x):
            depth = nearest_hit("04", [(x, -12.8, 1.42), (x, -14.1, 1.42)])
            if depth is None:
                return 0
            # Interpolate along the slanted south facade between its OSM corners.
            return depth - (13.31 - 12.8 + .25 * (x - 17.5) / 9.90)

        count("theatreCap", (abs(theatre_height(x, z) - (38 * unit + .055)) < .001
                             for x, z in ((20, -15.45), (22, -16), (25, -16))))
        count("theatreSlope", (pitched_south(x) for x in (19.4, 20.6, 21.6, 22.9, 24.9)))
        count("theatreGlass", (.26 < theatre_recess(x) < .32 for x in (17.89, 17.96, 18.05, 26.81)))
        count("theatreScreen", (.06 < theatre_recess(x) < .15 for x in (18.58, 19.76, 20.67, 21.57)))

    if "museumNorthWing" in build:
        wing=build["museumNorthWing"]
        def recessed(ray):
            dist=nearest_hit("06",ray)
            return dist is not None and abs(dist-.045-wing["recess"])<.002
        count("museumNorthWindows",(recessed(ray) for ray in wing["windowRays"]))
    if "stadiumEntry" in build:
        entry=build["stadiumEntry"]
        x,start,door=entry["centre"],entry["start"],entry["door"]
        def floor_matches(u,z,height):
            dist=nearest_hit("07",[(u,z,.31),(u,z,0)])
            return dist is not None and abs(.31-dist-height)<.002
        count("stadiumTreads",(
            floor_matches(x+dx,start-(j+.5)*entry["going"],entry["base"]+(j+1)*entry["rise"])
            for dx in (-.64,0,.64) for j in range(entry["treads"])))
        count("stadiumLanding",(floor_matches(x+dx,door+.1,entry["base"]+entry["rise"]*entry["treads"])
                                for dx in (-.64,0,.64)))
        count("stadiumClosedDoors",(nearest_hit("07",[(x+dx,door+.095,.31),(x+dx,door-.08,.31)]) is not None
                                    for dx in (-.66,0,.66)))
        if "pairedBays" in entry:
            unit=manifest["meta"]["gameUnitsPerGroundMetre"]
            level=entry["base"]+entry["rise"]*entry["treads"]
            def pull_in_reach(px):
                def hit(h):
                    y=level+h*unit
                    return nearest_hit("07",[(px,door+.03,y),(px,door+.011,y)]) is not None
                return hit(.8) and hit(1.04) and hit(1.28) and not hit(1.45)
            count("stadiumPulls",(pull_in_reach(x+(j-5.5)*.43+side*.145*unit)
                                  for j in range(entry["pairedBays"]) for side in (-1,1)))

# Verify that actual camera projection is north-up and coincides with the intended review frame.
views = build["views"]
errors = []
for view in ("orthographic", "city-plan"):
    v = views[view]
    camera = scene.objects["Review | "+view]
    cx, cz = v["targetXZ"]
    w, h = v["pixels"]
    scene.render.resolution_x, scene.render.resolution_y = w,h
    for b in layer("landmarks"):
        x,z = b["position"]
        projected = world_to_camera_view(scene,camera,Vector((x,-z,0)))
        errors.append(math.dist((projected.x*w, (1-projected.y)*h),
                                (w/2+(x-cx)*w/v["width"],h/2+(z-cz)*w/v["width"])))
result = {"rayHits":checks, "packedTextures":textures, "maxCameraRegistrationErrorPx":round(max(errors),5),
          "blendSha256":hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
          "manifestSha256":hashlib.sha256((DATA/"manifest.json").read_bytes()).hexdigest(),
          "source":"v9 model consistency only; no independent survey or image accuracy inferred"}
if street_checks:
    result["streetDetails"] = street_checks
result["pass"] = max(errors)<.1 and all(row["hits"]==row["samples"]>0 for row in checks.values())
print(json.dumps(result,indent=2))
(OUT/"orthographic-audit.json").write_text(json.dumps(result,indent=2), encoding="utf8")
if not result["pass"]:
    raise ValueError("Check the mismatched samples before exporting")
