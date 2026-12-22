"""Export only a locally audited .blend as separate review chunks."""
import hashlib
import json
import struct
from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[2]
source = Path(bpy.data.filepath)
output = source.parent
audit = json.loads((output/"orthographic-audit.json").read_bytes())
manifest = ROOT/"data/processed/chengdu-core-v9/manifest.json"
if (not audit["pass"] or audit["blendSha256"] != hashlib.sha256(source.read_bytes()).hexdigest()
        or audit["manifestSha256"] != hashlib.sha256(manifest.read_bytes()).hexdigest()):
    raise RuntimeError("Recheck saved model and v9 data before export")
chunks = {"terrain": ["01","02","03"], "context": ["04","10"], "tianfu":["05"],
          "museum":["06"], "stadium":["07"], "kuanzhai":["08"], "park":["09"]}
out = output/"models"
out.mkdir(exist_ok=True)
files = {}
detail=bool(audit.get("packedTextures"))
if any(o.type=="MESH" and o.get("layer","").startswith("11 |") for o in bpy.context.scene.objects):
    chunks["chunxi-ifs"]=["11"]
if detail:
    # Blender 5.2 uses 12 shared exponent bits per vector by default. At world
    # offsets of >100 units this collapses fine joinery and entire grass layers.
    # Override the quantizer in this background process only. Check the decoded
    # result independently with node tools/v9-review/check-geometry.mjs.
    from io_scene_gltf2.io.exp import meshopt
    if not hasattr(meshopt,"EXP_FILTER_BITS"):
        raise RuntimeError("Review the installed Blender Meshopt precision controls")
    meshopt.EXP_FILTER_BITS=24
for name, layers in chunks.items():
    bpy.ops.object.select_all(action="DESELECT")
    meshes = [obj for obj in bpy.context.scene.objects if obj.type=="MESH" and obj["layer"][:2] in layers]
    for obj in meshes:
        obj.select_set(True)
        # Thin eaves, sky lights and leaf clusters are single-sided surfaces.
        obj.active_material.use_backface_culling = False
    path = out/(name+".glb")
    bpy.context.view_layer.objects.active=meshes[0]
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True,
                              export_yup=True, export_animations=False, export_extras=True,
                              export_meshopt_compression_enable=True, export_meshopt_extension="EXT_meshopt_compression",
                              export_copyright=bpy.context.scene["attribution"])
    files[name] = {"bytes":path.stat().st_size,"meshes":len(meshes),
                   "triangles":sum(len(m.data.loop_triangles) for m in meshes)}
    if detail:
        with path.open("rb") as handle:
            handle.seek(12)
            length,kind=struct.unpack("<I4s",handle.read(8))
            gltf=json.loads(handle.read(length))
        if kind!=b"JSON" or not gltf.get("images") or any("uri" in image for image in gltf["images"]):
            raise ValueError("Missing or unembedded material images in "+name)
        if "EXT_meshopt_compression" not in gltf["extensionsUsed"]:
            raise ValueError("Expected Meshopt for "+name)
        files[name]["embeddedMaps"]=len(gltf["images"])
        files[name]["normalMappedMaterials"]=sum("normalTexture" in m for m in gltf["materials"])
        if not files[name]["normalMappedMaterials"]:
            raise ValueError("Missing normal maps in "+name)
report = {"chunks":files, "attribution":bpy.context.scene["attribution"],
          "purpose":"Local model inspection, Y up, all origins at Tianfu Square"}
if detail:
    report["meshoptExpBits"]=meshopt.EXP_FILTER_BITS
    build=json.loads((output/"l1-v9-build-report.json").read_bytes())
    views=build["views"]
    if build.get("teaGate") and "stone-gate" in views:
        report["detailRevision"]=2
    report["nearViews"]={name:v for name,v in views.items() if "lens" in v}
(out/"manifest.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
print(report)
