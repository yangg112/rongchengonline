"""Export only a locally audited .blend as separate L1 review chunks."""
import hashlib
import json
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
report = {"chunks":files, "attribution":bpy.context.scene["attribution"],
          "purpose":"Local L1 model inspection, Y up, all origins at Tianfu Square"}
(out/"manifest.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
print(report)
