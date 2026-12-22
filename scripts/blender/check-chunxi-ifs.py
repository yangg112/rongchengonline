"""Reopen the finished scene and check IFS and the south pedestrian lane."""
from collections import Counter
import json
from math import hypot
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


scene = bpy.context.scene
deps = bpy.context.evaluated_depsgraph_get()
pieces = [o for o in scene.objects if o.type == "MESH" and o.get("layer","").startswith("11 |")]
street_paving = [o for o in scene.objects if o.type == "MESH" and o.get("layer")=="03 | Streets"
                 and o.active_material.name=="stone"]
trees = [(o["layer"],o.active_material.name,BVHTree.FromObject(o,deps)) for o in pieces+street_paving]
report = json.loads((Path(bpy.data.filepath).parent/"l1-v9-build-report.json").read_bytes())
reference = report["chunxiIFS"]
unit = report["gameUnitsPerMetre"]
hits = Counter()

def check(name, result):
    if not result:
        raise ValueError("IFS check failed: "+name)
    hits[name] += 1

def cast(start, end, section=None, materials=None):
    start,end=(Vector((x,-z,y)) for x,z,y in (start,end))
    path=end-start
    distances=[]
    for layer, key, tree in trees:
        if (section and layer!=section) or (materials and key not in materials):
            continue
        distance=tree.ray_cast(start,path.normalized(),path.length)[3]
        if distance is not None:
            distances.append(distance)
    return min(distances,default=float("inf"))

def probe(label, start, end, section, materials, expected, tolerance=.002):
    distance=cast(start,end,section,materials)
    if abs(distance-expected)>tolerance:
        raise ValueError(f"{label} from {start} toward {end}: {distance:.5f}, "
                         f"expected {expected:.5f} +/- {tolerance:.5f} in {section} {materials}")
    hits[label]+=1

def baseline(start,end):
    ax,az=start
    bx,bz=end
    span=hypot(bx-ax,bz-az)
    dx,dz=(bx-ax)/span,(bz-az)/span
    def local(u,d,y):
        return (ax+dx*u+dz*d,az+dz*u-dx*d,y)
    return local,span

for tower, height in zip(reference["towers"],(248,248,188,198),strict=True):
    x,z=tower["centreXZ"]
    expected=height*unit
    distance=cast((x,z,expected+.45),(x,z,expected-.31),"11 | Chunxi IFS")
    check("towerRoof",.44<distance<.76)

local,span=baseline(*reference["frontage"])
check("registeredFrontage",17.3<span<17.5)

for u in (4.66,7.72,11.31,16.55):
    distance=cast(local(u,-.5,2.12),local(u,.12,2.12),"11 | Chunxi IFS",{"ifs-opal","ifs-pane"})
    check("projectingBay",.18<distance<.4)
for u in (1.25,6.18,9.14,12.02,14.74):
    distance=cast(local(u,-1.6,.14),local(u,-1.6,-.01),"11 | IFS forecourt")
    check("seatedForecourt",.10<distance<.13)
    distance=cast(local(u,.6,2.11),local(u,.6,1.99),"11 | IFS shell")
    check("podiumDeck",.05<distance<.09)
for material in ("ifs-light","ifs-warm"):
    shader=bpy.data.materials[material].node_tree.nodes["Principled BSDF"]
    check("emissiveStorefront",shader.inputs["Emission Strength"].default_value>0)

# Probe the solid collision layer separately from the decorative glazing.
# A missing shell must fail even if the shop windows still render normally.
for u,depth in [(2.8,.262),(6.8,.291),(9.5,.237),(11.8,.268),(14.6,.289),(20.6,.173)]:
    probe("storeCollision",local(u,-.5,.17),local(u,0,.17),"11 | IFS shell",None,.5-depth)
for u in (15.916,18.231,19.79,21.97):
    for height in (.015,.51,1.026):
        probe("column",local(u,-.55,height),local(u,-.41,height),
              "11 | IFS shell",{"ifs-silver"},.097,.003)
    probe("supportedCanopy",local(u,-.411,.98),local(u,-.411,1.12),
          "11 | Chunxi IFS",{"steel","seam"},.062 if u<18.34 else .04)
for u in (16.49,16.88):
    # Walk the actual tread tops, from the forecourt to the upper landing.
    probe("lowerLanding",local(u,-.96,.12),local(u,-.96,0),
          "11 | IFS forecourt",{"stone"},.086)
    for j in range(25):
        d=-.9074+j*.0372
        probe("escalatorTread",local(u,d,.52),local(u,d,0),
              "11 | IFS forecourt",{"wornstep"},.52-(.051+.017*j))
    probe("upperLanding",local(u,.016,.52),local(u,.016,.4),
          "11 | Chunxi IFS",{"steel"},.059)

# Fixed v9 control edges, independent of the generator's chosen vertex indices.
# These are game coordinates, not an assertion of surveyed facade dimensions.
fronts=[
    ((120.75,20.59),(119.05,19.64),2),
    ((124.45,23.44),(118.75,20.19),7),
    ((129.15,26.04),(124.45,23.44),6),
    ((121.25,18.89),(129.8,23.64),10),
]
lit=report["chunxiStreet"].get("retailPanels")
hidden=2 if lit else 0
check("registeredBays",report["chunxiStreet"]["bays"]==sum(n for _,_,n in fronts)-hidden)
returns=[
    ((120.95,17.94),(121.25,18.89),1),
    ((129.8,23.64),(130.9,22.99),1),
    ((130.9,22.99),(131.4,23.79),1),
    ((131.4,23.79),(133.65,19.84),5),
    ((129.45,26.89),(129.15,26.04),1),
    ((127.3,30.74),(129.45,26.89),4),
]
if lit:
    fronts.extend(returns)
for start,end,count in fronts:
    wall,length=baseline(start,end)
    for i in range(count):
        u=length*(i+.5)/count
        if count==7 and i>=count-hidden:
            check("noHiddenCanopy",cast(wall(u,-.14,.45),wall(u,-.14,.36),
                  "11 | Chunxi IFS",{"atrium"})==float("inf"))
            continue
        probe("shopCanopy",wall(u,-.14,.45),wall(u,-.14,.36),
              "11 | Chunxi IFS",{"atrium"},.038)
        pane=length*i/count+.105
        probe("warmWindow",wall(pane,-.17,.18),wall(pane,.01,.18),
              "11 | Chunxi IFS",{"chunxi-retail" if lit else "ifs-warm"},.123)
        if lit:
            probe("glassFront",wall(pane,-.17,.18),wall(pane,.01,.18),
                  "11 | Chunxi IFS",{"chunxi-display"},.057)
            probe("shopSill",wall(pane,-.17,.048),wall(pane,.01,.048),
                  "11 | IFS shell",{"basalt"},.056)
    if count in (7,6,10):
        if report.get("chunxiReturns"):
            u=length*{7:.515,6:.786,10:.848}[count]
            probe("mountedPrint",wall(u,-.32,.8),wall(u,.01,.8),
                  "11 | Chunxi IFS",{"chunxi-print"},.169)
        for side in (-1,1):
            u=length*.23
            probe("bladeSign",wall(u+side*.10,-.184,.93),wall(u,-.184,.93),
                  "11 | Chunxi IFS",{"rail","cedarwood"},.077)

axis,length=baseline((118.35,18.89),(132.85,27.09))
for j in range(15):
    u=1.25+j
    probe("pedestrianStone",axis(u,0,.15),axis(u,0,0),"03 | Streets",{"stone"},.122)
for offset in (-.16,0,.16):
    check("unobstructedLane",cast(axis(.8,offset,.095),axis(length-.8,offset,.095))==float("inf"))
if report.get("chunxiReturns"):
    corners=report["chunxiReturns"]
    check("shopCorners",corners["bays"]==13 and corners["elevations"]==6)
    neighbors=report["chunxiNeighbors"]["buildings"]
    check("shopNeighbors",len({b["id"] for b in neighbors})==8
          and sum(b["facades"] for b in neighbors)==47 and sum(b["shops"] for b in neighbors)==31)
    counts={"chunxi-display":2*(38-hidden),"chunxi-print":3,"chunxi-contact":None}
    if lit:
        counts["chunxi-retail"]=108
    for key,n in counts.items():
        meshes=[o.data for o in pieces if o.active_material.name==key]
        check("panels-"+key,meshes and (n is None or sum(len(m.polygons) for m in meshes)==n))
        if key!="chunxi-display":
            check("mapped-"+key,all(m.uv_layers.active for m in meshes))
    furniture=report["chunxiPublic"]["items"]
    check("streetFurniture",len(furniture)==15)
    for item in furniture:
        x,z=item["xz"]
        top={"lamp":.127,"sign":.308,"treeBed":.076,"planter":.076}[item["item"]]
        probe("base-"+item["item"],(x,z,.4),(x,z,0),"11 | IFS forecourt",None,.4-top)
        probe("pavementBelow",(x,z,.10),(x,z,0),"03 | Streets",{"stone"},.072)
print(json.dumps({"chunxiIFS":dict(hits),"checks":sum(hits.values()),
                  "triangles":sum(len(o.data.loop_triangles) for o in pieces)}))
