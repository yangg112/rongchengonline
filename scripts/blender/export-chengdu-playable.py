"""Export the audited v9 districts for the single-player runtime."""
from array import array
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import shutil
import struct
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).parent), str(ROOT/"work/map-geometry")]
from tianfu_plaza_finish import LAYER as TIANFU_FINISH_LAYER
ground_only = "--ground-only" in sys.argv

source = Path(bpy.data.filepath)
report = json.loads((source.parent / "orthographic-audit.json").read_bytes())
data = ROOT / "data/processed/chengdu-core-v9"
metadata = data / "manifest.json"
grounded = report.get("rayHits", {}).get("seatedTreeRoots", {})
if (not report["pass"] or not report.get("streetDetails")
    or not grounded.get("samples") or grounded["hits"] != grounded["samples"]
    or hashlib.sha256(source.read_bytes()).hexdigest() != report["blendSha256"]
    or hashlib.sha256(metadata.read_bytes()).hexdigest() != report["manifestSha256"]):
    raise ValueError("The saved v9 street model and ground contacts must pass review before runtime export.")
model_info = json.loads(metadata.read_bytes())
args = [item for item in sys.argv[sys.argv.index("--")+1:] if item!="--ground-only"] if "--" in sys.argv else []
out = ROOT / (args[0] if args else "outputs/v9-r11-road" if ground_only else "apps/client/public/assets/models/v9")
if ground_only and out.resolve().is_relative_to((ROOT/"apps/client/public").resolve()):
    raise ValueError("Road review needs a local output directory, outside the client public tree")
out.mkdir(parents=True, exist_ok=True)
review = json.loads((source.parent / "models/manifest.json").read_bytes())
if review.get("detailRevision") != 2:
    raise ValueError("Missing the approved detail GLBs")
landmarks = {"05": "tianfu", "06": "museum", "07": "stadium", "08": "kuanzhai", "09": "park",
             "11": "chunxi-ifs"}
scale = model_info["meta"]["gameUnitsPerGroundMetre"]
bounds = [-141, -87, 168, 48]
west, north, east, south = bounds
step = .06
width, height = math.ceil((east - west) / step), math.ceil((south - north) / step)
# Keep the existing grid and save coordinates. The southeast tile overlaps it
# at Taikoo Li, and is only sampled at full resolution along the east corridor.
se_bounds = [145.02, 27, 215.04, 169.02]
se_w, se_n, se_e, se_s = se_bounds
southeast = {"bounds":se_bounds,"cell":step,
             "columns":round((se_e-se_w)/step),"rows":round((se_s-se_n)/step)}
ds_w, ds_n, ds_e, ds_s = ds_bounds = [167.04, 162, 230.04, 205.02]
downstream = {"bounds":ds_bounds,"cell":step,
              "columns":round((ds_e-ds_w)/step),"rows":round((ds_s-ds_n)/step)}
map_bounds = [west,north,ds_e,ds_s]
margin = 19
clip = (west-margin, north-margin, east+margin, south+margin)
se_clip = (se_w-margin, se_n-margin, se_e+margin, se_s+margin)
ds_clip = (ds_w-margin, ds_n-margin, ds_e+margin, ds_s+margin)
nav_verts, nav_faces, face_info = [], [], []
tiles = defaultdict(list)
expected = {}

def overlaps(xs, zs, bounds):
    a,b,c,d = bounds
    return max(xs)>=a and min(xs)<=c and max(zs)>=b and min(zs)<=d

def layer(name):
    return [item for f in model_info["layers"][name]["files"] for item in json.loads((data/f).read_bytes())]

def save_crop(obj, polygons, tag):
    if not polygons:
        return
    uv = obj.data.uv_layers.active
    verts, faces, coords = [], [], []
    for idx in polygons:
        p = obj.data.polygons[idx]
        start = len(verts)
        for loop in p.loop_indices:
            verts.append(obj.data.vertices[obj.data.loops[loop].vertex_index].co[:])
            if uv:
                coords.append(uv.uv[loop].vector[:])
        faces.append(tuple(range(start,len(verts))))
    mesh = bpy.data.meshes.new(f"{tag} / {obj.active_material.name}")
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(obj.active_material)
    obj.active_material.use_backface_culling = False
    if uv:
        mesh.uv_layers.new(name="UVMap").uv.foreach_set("vector", [v for uv in coords for v in uv])
    mesh.update()
    patch = bpy.data.objects.new(mesh.name,mesh)
    patch.matrix_world = obj.matrix_world
    bpy.context.scene.collection.objects.link(patch)
    tiles[tag].append(patch)

skip = {"spray", "foliage", "cedar", "celadon", "fern", "gold", "cotton", "sand", "roadpaint"}
for obj in list(bpy.context.scene.objects):
    if obj.type != "MESH" or (ground_only and obj["layer"][:2] not in ("01","02","03")):
        continue
    category = obj["layer"][:2]
    material = obj.active_material.name
    crop = defaultdict(list)
    for p in obj.data.polygons:
        points = [obj.data.vertices[i].co[:] for i in p.vertices]
        xs, zs = [v[0] for v in points],[-v[1] for v in points]
        if not any(overlaps(xs,zs,b) for b in (clip,se_clip,ds_clip)):
            continue
        if category in ("01","02","03"):
            crop["ground"].append(p.index)
        if category in ("04","10"):
            # Tile by face centre. Bounds in the manifest account for overhangs.
            tx = math.floor((sum(xs)/len(xs)-clip[0])/55)
            tz = math.floor((sum(zs)/len(zs)-clip[1])/51)
            crop[f"block-{tx}-{tz}"].append(p.index)
        # Keep the IFS solid footprint and forecourt. Fins, projecting shops,
        # the arcade and rooftop garden do not define street elevation.
        navigable_geometry = (obj["layer"] not in ("04 | Tianfu facade","04 | Museum trim",
                              "04 | Chunxi North facade", "04 | Chunxi north insets",
                              "04 | Chunxi north street furniture","04 | Taikoo Li shopfronts",
                              "04 | Taikoo Li roofs","04 | Taikoo Li r17 backstreet",
                              "04 | Taikoo Li r17 roofs","04 | North r18 facade",
                              "04 | Riverfront r18 facade", "04 | R18 neighbour facade",
                              "04 | Riverfront r19 public", TIANFU_FINISH_LAYER,
                              "03 | Jiuyan parapet trim")
                              and obj["layer"]!="11 | Chunxi IFS")
        if (not ground_only and material not in skip and navigable_geometry
            and any(overlaps(xs,zs,b) for b in (bounds,se_bounds,ds_bounds))):
            start=len(nav_verts)
            nav_verts.extend(points)
            nav_faces.append(tuple(range(start,len(nav_verts))))
            face_info.append((category,material,obj["layer"]))
    for tag, polygons in crop.items():
        save_crop(obj,polygons,tag)

# Preserve the audited collision surfaces. Only the rendered markings and
# asphalt albedo change, after the walkable geometry has been collected.
from chengdu_road_finish import finish_roads
review_roads = out if ground_only else source.parent/"road-review"
review_roads.mkdir(exist_ok=True)
finish_roads(tiles["ground"], layer, bounds, review_roads, scale)


def share_materials(out, expected):
    # Preserve Meshopt streams. Emit just one copy of each image across tiles.
    surfaces=out/"surfaces"
    surfaces.mkdir(exist_ok=True)
    used_images=set()
    for name,chunk in expected.items():
        path=out/(name+".glb")
        original=path.read_bytes()
        header_size=struct.unpack_from("<I",original,12)[0]
        gltf=json.loads(original[20:20+header_size])
        old=memoryview(original)[28+header_size:]
        views=gltf["bufferViews"]
        freed=set()
        for image in gltf.get("images",[]):
            index=image.pop("bufferView")
            view=views[index]
            assert view["buffer"]==0 and not view.get("extensions")
            image_start=view.get("byteOffset",0)
            image_bytes=old[image_start:image_start+view["byteLength"]]
            extension={"image/jpeg":"jpg","image/png":"png"}[image.pop("mimeType")]
            name_hash=hashlib.sha256(image_bytes).hexdigest()[:24]+"."+extension
            if name_hash not in used_images:
                (surfaces/name_hash).write_bytes(image_bytes)
                used_images.add(name_hash)
            freed.add(index)
            image["uri"]="surfaces/"+name_hash
        if not freed:
            continue
        binary=bytearray()
        def copy_range(value):
            if value["buffer"]!=0:
                return
            start=value.get("byteOffset",0)
            binary.extend(bytes((-len(binary))%4))
            value["byteOffset"]=len(binary)
            binary.extend(old[start:start+value["byteLength"]])
        for index,view in enumerate(views):
            if index in freed:
                views[index]={"buffer":0,"byteOffset":0,"byteLength":1}
                continue
            copy_range(view)
            if "EXT_meshopt_compression" in view.get("extensions",{}):
                copy_range(view["extensions"]["EXT_meshopt_compression"])
        gltf["buffers"][0]["byteLength"]=len(binary)
        binary.extend(bytes((-len(binary))%4))
        packed=json.dumps(gltf,separators=(",",":")).encode()
        packed+=b" "*((-len(packed))%4)
        total=28+len(packed)+len(binary)
        path.write_bytes(struct.pack("<4sII",b"glTF",2,total)+struct.pack("<I4s",len(packed),b"JSON")+packed
                         +struct.pack("<I4s",len(binary),b"BIN\x00")+binary)
        chunk["bytes"]=total
    return surfaces, used_images


from io_scene_gltf2.io.exp import meshopt
meshopt.EXP_FILTER_BITS=24
for name, patches in sorted(tiles.items()):
    bpy.ops.object.select_all(action="DESELECT")
    xyz=[tuple(point) for obj in patches for point in obj.bound_box]
    for obj in patches:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=patches[0]
    path=out/(name+".glb")
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,
                             export_yup=True,export_animations=False,
                             export_meshopt_compression_enable=True, export_meshopt_extension="EXT_meshopt_compression",
                             export_copyright=model_info["meta"]["attribution"])
    expected[name]={"bounds":[min(v[0] for v in xyz),-max(v[1] for v in xyz),
                               max(v[0] for v in xyz),-min(v[1] for v in xyz)],
                    "bytes":path.stat().st_size, "meshes":len(patches),
                    "triangles":sum(len(p.data.loop_triangles) for p in patches)}
print("Runtime terrain and context exported", flush=True)
if ground_only:
    # Local review mode. No runtime manifest or navigation grid is written.
    surfaces,images=share_materials(out,expected)
    (out/"ground-patch.json").write_text(json.dumps({
        "chunks":expected,"images":{f:(surfaces/f).stat().st_size for f in sorted(images)}
    },indent=2),encoding="utf8")
    sys.exit(0)
for name in landmarks.values():
    src=source.parent / "models" / (name+".glb")
    summary=review["chunks"][name]
    if src.stat().st_size != summary["bytes"]:
        raise ValueError("Unexpected landmark asset size: "+name)
    shutil.copyfile(src,out/src.name)
    # Use the actual Blender mesh envelope for distance streaming.
    group=next(k for k,v in landmarks.items() if v==name)
    points=[p for o in bpy.context.scene.objects if o.type=="MESH" and o.get("layer","")[:2]==group for p in o.bound_box]
    expected[name]={**{key:value for key,value in summary.items() if key!="embeddedMaps"},
                    "textureMaps":summary["embeddedMaps"],"bounds":[min(p[0] for p in points),-max(p[1] for p in points),
                                         max(p[0] for p in points),-min(p[1] for p in points)]}

print("Sampling walkable surfaces from audited Blender geometry", flush=True)
tree = BVHTree.FromPolygons(nav_verts,nav_faces)
del nav_verts,nav_faces
vertical,origin=Vector((0,0,-1)),Vector((0,0,12))
street=json.loads((source.parent/"l1-v9-build-report.json").read_bytes())
stadium_entry=street["stadiumEntry"]
entry_west,entry_north,entry_east,entry_south=stadium_entry["navBounds"]
entry_ceiling=stadium_entry["sampleCeiling"]
gate_a,gate_b=street["streetProbes"]["gateClearance"][1]
gate_x,gate_z=(gate_a[0]+gate_b[0])*.5,(gate_a[1]+gate_b[1])*.5
gate_len=math.hypot(gate_b[0]-gate_a[0],gate_b[1]-gate_a[1])
gate_dx,gate_dz=(gate_b[0]-gate_a[0])/gate_len,(gate_b[1]-gate_a[1])/gate_len
floor_names = {"board","lawn","paving","inlay","stone","path","street","primary","bridge","limestone",
               "porcelain","wornstep","dust","floor","gravel","sill","seam","basalt","warm","slate","sidewalk",
               "plaza-inlay","plaza-border","Riverwalk | warm grey stone",
               "Bridge | grey aggregate"}
void=-32768
def sample_grid(x0,z0,spacing,cols,rows):
    result=array("h")
    for row in range(rows):
        z=z0+(row+.5)*spacing
        origin.y=-z
        for col in range(cols):
            x=x0+(col+.5)*spacing
            origin.x=x
            # Sample below the gate sign or the portico, never behind the
            # glass doors. Posts and columns remain real collision surfaces.
            portico=-3.86<x<2.79 and -22.805<z<-22.1
            origin.z=.5 if portico else 12
            if -19.1<x<-18.20 and 2.10<z<5.60:
                origin.z=.44
            if entry_west<x<entry_east and entry_north<z<entry_south:
                origin.z=entry_ceiling
            if abs(x-gate_x)<.46 and abs(z-gate_z)<.24:
                a,b=x-gate_x,z-gate_z
                if abs(a*gate_dx+b*gate_dz)<.37 and abs(a*gate_dz-b*gate_dx)<.10:
                    origin.z=.219
            point,normal,index,_=tree.ray_cast(origin,vertical)
            level=void
            if index is not None:
                cat,material,layer_name=face_info[index]
                tread=(cat=="04" or layer_name=="11 | IFS forecourt") and material=="wornstep"
                max_y=.88 if tread else .405 if cat=="03" else .182 if cat=="06" else .135
                bridge_deck = material=="Bridge | grey aggregate"
                max_y=.405 if bridge_deck else max_y
                if (normal.z>.55 and -.055<=point.z<=max_y and material in floor_names
                    and (tread or cat not in ("02","04","10","11") or layer_name=="11 | IFS forecourt")):
                    level=round(point.z*1000)
            result.append(level)
    return result

values=sample_grid(west,north,step,width,height)
east_values=sample_grid(se_w,se_n,step,southeast["columns"],southeast["rows"])
downstream_values=sample_grid(ds_w,ds_n,step,downstream["columns"],downstream["rows"])
# Keep the city grid compact. Only the science museum needs sub-tread samples.
entry={"bounds":[-6,-23,5,-11],"cell":.0125,"columns":880,"rows":960}
if street.get("entryRevision")!=3:
    raise ValueError("Build and check the museum steps and side aisles before export")
entry_values=sample_grid(*entry["bounds"][:2],entry["cell"],entry["columns"],entry["rows"])

# Check the delivery stops and the south gate approach against the same grid.
stadium_approach=[round(v,5) for v in stadium_entry["approach"]]
start=[1.2,6.2]
stops=[{"position":[1.2,4.0],"name":"中轴小食铺"},
       {"position":[1.2,.8],"name":"广场签收点"},
       {"position":[1.2,-2.2],"name":"中轴茶座"}]
def cell(p):
    return int((p[1]-north)/step)*width + int((p[0]-west)/step)

# A pole may fit between all four vertical samples of the city grid.
# Reserve its actual footing cell, never the overhead pendant span.
for item in street.get("chunxiPublic",{}).get("items",[]):
    if item["item"]=="lamp":
        values[cell(item["xz"])]=void

for item in street.get("chunxiNorthPaving",{}).get("streetFurniture",[]):
    if item["kind"] in ("lamp","wayfinder"):
        values[cell(item["xz"])]=void

from collections import deque
from itertools import groupby

def find_approach(pos, radius):
    """Choose clear pavement near the surveyed anchor, not a facade or planter."""
    i=cell(pos)
    c,r=i%width,i//width
    n=math.ceil(radius/step)
    candidates=[]
    for dx in range(-n,n+1):
        for dz in range(-n,n+1):
            col,row=c+dx,r+dz
            if not (1<=col<width-1 and 1<=row<height-1):
                continue
            index=row*width+col
            samples=[values[index+dc+dr*width] for dc in (-1,0,1) for dr in (-1,0,1)]
            if void in samples or max(samples)-min(samples)>25:
                continue
            x,z=west+(col+.5)*step,north+(row+.5)*step
            d=(x-pos[0])**2+(z-pos[1])**2
            if d<=radius**2:
                candidates.append((d,(round(x,5),round(z,5))))
    if not candidates:
        raise ValueError(f"No clear public approach near {pos}")
    return list(min(candidates)[1])

# The historic district label falls inside a podium. Use the registered
# pedestrian centreline and the public gap in the IFS forecourt tree beds.
approaches={k:find_approach(p,.36) for k,p in street["chunxiStreet"]["approaches"].items()}
museum_approach=find_approach((-17.8,4.9),.65)
east_approaches={"taikoo":[169.27,43.43],"dongmen":[182.50,91.00],"hejiangting":[172.02,157.53]}
downstream_approaches={"jiuyanqiao":[214.0,190.0]}
def check_approach(label,position,grid,data):
    x,z=position
    w,n,_,_=grid["bounds"]
    for dx,dz in ((0,0),(-.028,0),(.028,0),(0,-.028),(0,.028)):
        c,r=math.floor((x+dx-w)/step),math.floor((z+dz-n)/step)
        if not (0<=c<grid["columns"] and 0<=r<grid["rows"] and data[r*grid["columns"]+c]!=void):
            raise ValueError(f"Blocked approach: {label} {(x,z)}")
for label,position in east_approaches.items():
    check_approach(label,position,southeast,east_values)
for label,position in downstream_approaches.items():
    check_approach(label,position,downstream,downstream_values)
start_idx=cell(start)
targets={cell(s["position"]) for s in stops}
targets.update(cell(p) for p in (stadium_approach,museum_approach,*approaches.values()))
if any(values[i]==void for i in targets|{start_idx}):
    raise ValueError("Spawn, stop or stadium approach blocked: "+str([(i,values[i]) for i in targets|{start_idx}]))
seen={start_idx}
queue=deque([start_idx])
while queue and targets-seen:
    i=queue.popleft()
    for j in (i-1 if i%width else -1, i+1 if (i+1)%width else -1,i-width,i+width):
        if 0<=j<len(values) and j not in seen and values[j]!=void and abs(values[j]-values[i])<=55:
            queue.append(j)
            seen.add(j)
if targets-seen:
    raise ValueError("Unreachable stop or landmark approach: "+str(targets-seen))

values.extend(entry_values)
values.extend(east_values)
values.extend(downstream_values)
if len(values)>16_000_000:
    raise ValueError("Runtime navigation exceeds the browser sample limit")
with (out/"navigation.bin").open("wb") as handle:
    for value,group in groupby(values):
        run=sum(1 for _ in group)
        while run>65535:
            handle.write(struct.pack("<Hh",65535,value))
            run-=65535
        handle.write(struct.pack("<Hh",run,value))

def svg_path(line,closed=False):
    return "M"+" ".join(f"{x:.2f},{z:.2f}" for x,z in line)+("Z" if closed else "")
map_parts=[f'<svg xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="none" viewBox="{west} {north} {ds_e-west} {ds_s-north}">',
           f'<rect x="{west}" y="{north}" width="{ds_e-west}" height="{ds_s-north}" fill="#f0efe6"/>']
for group,color in [("parks","#bcd3b4"),("waterAreas","#9bc9d4"),("openSpaces","#f9efd8"),("buildings","#c9c5b8")]:
    d=[]
    for b in layer(group):
        o=b["outline"]
        if not overlaps([p[0] for p in o],[p[1] for p in o],map_bounds): continue
        d.append(svg_path(o,True)+"".join(svg_path(h,True) for h in b.get("holes",[])))
    map_parts.append(f'<path d="{"".join(d)}" fill="{color}" fill-rule="evenodd"/>')
roads=layer("roads")
for size,kind,color in [(.21,"lane","#fdfcf5"),(.49,"secondary","#fffaf1"),(.84,"arterial","#fff7e4")]:
    lines=[b["centerline"] for b in roads if b["class"]==kind]
    d="".join(svg_path(p) for p in lines if overlaps([v[0] for v in p],[v[1] for v in p],map_bounds))
    if kind!="lane":
        map_parts.append(f'<path d="{d}" fill="none" stroke="#a4aba0" stroke-width="{size+.16:.2f}" stroke-linejoin="round"/>')
    map_parts.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{size}" stroke-linejoin="round"/>')
# Keep the RPhone close view aligned with Architecture.plaza, including the
# three unwalkable centres and four planted corners. No image underlay.
map_parts.append('''<g id="plaza">
<path d="M-9.65 -6.24H9.65V6.24H-9.65Z" fill="#b8d3b0"/>
<path d="M-10 0H10" stroke="#f4eddc" stroke-width="2"/>
<circle cy=".18" r="7.32" fill="#f4eddc"/>
<g fill="#ebe3d1" stroke="#d1c6af" stroke-width=".055">
<circle cy=".18" r="7.1"/><circle cx="-4.42" cy=".18" r="3.18"/>
<circle cx="4.42" cy="-.18" r="3.18"/></g>
<g fill="none" stroke="#fffaf0" stroke-width=".105">
<circle cy=".18" r="6.8"/><path d="M0 -7V7 M-7 0H7"/></g>
<circle cx="-4.42" cy=".18" r="2.52" fill="#95cbd1" stroke="#6cabad" stroke-width=".09"/>
<circle cx="4.42" cy="-.18" r="2.69" fill="#bac9ca" stroke="#978f80" stroke-width=".12"/>
<circle cx="4.42" cy="-.18" r="2.15" fill="none" stroke="#eef3ef" stroke-width=".36"/>
<circle r=".89" fill="#88bdc8" stroke="#588e9b" stroke-width=".07"/>
<circle r=".62" fill="#d9b36f"/>
</g>''')
# Draw the public walk and steps over the broad OSM land-use polygon.
# Reuse the same forecourt polygons and stair extents as the playable scene.
court=stadium_entry["forecourt"]
map_parts.append('<g id="stadium-south">')
for p in court["paving"]:
    map_parts.append(f'<path d="{svg_path(p,True)}" fill="#e7e2d7"/>')
map_parts.append(f'<path d="{svg_path(court["walk"],True)}" fill="#fffaf1"/>')
for x,z,w,h in court["beds"]:
    map_parts.append(f'<ellipse cx="{x}" cy="{z}" rx="{w}" ry="{h}" fill="#a4c69f"/>')
map_parts.append(f'<rect x="{entry_west}" y="{entry_north}" width="{stadium_entry["width"]}" '
                 f'height="{entry_south-entry_north:.3f}" fill="#d2cdc3"/>')
for j in range(stadium_entry["treads"]+1):
    z=entry_south-j*stadium_entry["going"]
    map_parts.append(f'<path d="M{entry_west} {z:.3f}H{entry_east}" stroke="#9c988f" stroke-width=".042"/>')
map_parts.append('</g></svg>')
(out/"map.svg").write_text("".join(map_parts),encoding="utf8")

surfaces,used_images=share_materials(out,expected)
(out/"runtime.json").write_text(json.dumps({
    "revision": 2, "scale":scale,"bounds":bounds,"rows":height,"columns":width,"cell":step,
    "entry":entry,"southeast":southeast,"downstream":downstream,
    "start":start,"stops":stops,"stadiumApproach":stadium_approach,
    "museumApproach":museum_approach,
    "chunxiApproaches":approaches,
    "southeastApproaches":east_approaches,
    "downstreamApproaches":downstream_approaches,
    "stadiumSteps":[round(v,5) for v in (entry_west,entry_north,entry_east,stadium_approach[1])],
    "chunks":expected,"attribution":model_info["meta"]["attribution"],
    "modelEvidence":"v9 registered footprints, rooted streets, Chengdu Museum frontage and neighbors, Chunxi IFS exterior with estimated facade details",
    "textureBytes":sum((surfaces/f).stat().st_size for f in used_images)
},ensure_ascii=False,indent=2),encoding="utf8")
print("Runtime asset bytes:",sum(m["bytes"] for m in expected.values()),"nav bytes:",(out/"navigation.bin").stat().st_size)
