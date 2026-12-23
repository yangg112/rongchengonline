"""Run Blender-only geometry, material and compliance checks for the link module."""
from __future__ import annotations
import json,sys
from pathlib import Path
import bpy
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(Path(__file__).parent))
from taikoo_link_module import build,validate
def main():
    report=ROOT/"work/taikoo-link-module-check.json"
    for arg in sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []:
        if arg.startswith("--report="):report=Path(arg.split("=",1)[1]);report=report if report.is_absolute() else ROOT/report
    bpy.ops.wm.read_factory_settings(use_empty=True);col=bpy.data.collections.new("Taikoo link check");bpy.context.scene.collection.children.link(col);audit=build(col,root=ROOT);result=validate(audit);meshes=[o for o in col.objects if o.type=="MESH"]
    if not meshes or any(not o.data.materials for o in meshes):raise ValueError("Taikoo link mesh/material check failed")
    result.update({"objectCount":len(col.objects),"meshCount":len(meshes),"materialCount":len({s.material.name for o in meshes for s in o.material_slots if s.material}),"privateReferenceUsed":audit["privateReferenceUsed"],"buildingIds":[b["id"] for b in audit["buildings"]]})
    report.parent.mkdir(parents=True,exist_ok=True);report.write_text(json.dumps({"audit":audit,"check":result},ensure_ascii=False,indent=2),encoding="utf8");print(json.dumps(result,ensure_ascii=False))
if __name__=="__main__":main()
