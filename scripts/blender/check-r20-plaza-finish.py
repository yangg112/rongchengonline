"""Check the reconstructed public finishes in the saved Tianfu blend."""
from collections import Counter
from math import hypot
from pathlib import Path
import json
import sys

import bpy

CURRENT = Path(bpy.data.filepath).resolve().parent
sys.path.insert(0,str(Path(__file__).resolve().parent))
from tianfu_plaza_finish import LAYER

build = json.loads((CURRENT/"l1-v9-build-report.json").read_bytes())
counts = Counter()
objects = [o for o in bpy.context.scene.objects if o.type=="MESH" and o.get("layer")==LAYER]
area = 0.

for obj in objects:
    mat = obj.active_material.name
    for face in obj.data.polygons:
        vertices = [obj.matrix_world @ obj.data.vertices[i].co for i in face.vertices]
        x,y,z = face.center
        east = hypot(x-4.42,y-.18)
        west = hypot(x+4.42,y+.18)
        if face.area <= 1e-9:
            raise ValueError(f"Degenerate face in {obj.name}: {face.index}")
        if mat.startswith("tianfu-glass-"):
            assert all(.69 < hypot(v.x-4.42,v.y-.18) < 2.37 and -.608 < v.z < -.23 for v in vertices)
            assert face.normal.z>.70, (obj.name,face.index,face.normal[:])
            counts["glassPanes"] += 1
            area += face.area
        if hypot(x,y) < .71 and mat in ("tianfu-enamel","tianfu-oxide","steel"):
            assert all(hypot(v.x,v.y)<.705 and .163 < v.z < .230 for v in vertices)
            assert face.normal.z>0
            counts["medallion"+mat] += 1
        if east < 2.64 and z < -.17:
            assert all(hypot(v.x-4.42,v.y-.18)<2.65 for v in vertices)
            if mat=="weathered":
                assert face.normal.x*(4.42-x)+face.normal.y*(.18-y)>0
                counts["galleryLintels"] += 1
        if 2.41 < west < 2.50 and mat=="ink":
            assert all(.1454<v.z<.1456 for v in vertices)
            counts["drainSlots"] += 1
        if abs(x)>2.05 and (7.53 < -y < 8.62 or -7.42 < -y < -6.68):
            # The fins are on the old planter footprint; no new solids extend
            # past its toe except the two-centimetre face profile.
            assert all(2.097 < abs(v.x) < 10.603 and .066 < v.z < .131 for v in vertices)
            if mat=="limestone" and face.normal.z>.99:
                counts["copingTopFaces"] += 1
        if abs(x) > 10.30 and z>.3:
            stem = min((-5.6+j*1.84 for j in range(7)),key=lambda t:abs(t+y))
            assert all(hypot(abs(v.x)-10.395,-v.y-stem)<.08 for v in vertices)
            if mat=="patina" and all(v.z>.850 for v in vertices):
                counts["lampCapTri"] += int(face.normal.z>.99)

assert counts["glassPanes"] == 416 and area>5
assert counts["medalliontianfu-enamel"] == 108*7
assert counts["medalliontianfu-oxide"] == 4*22
assert counts["medallionsteel"] == 108+4*26*2
assert counts["galleryLintels"] == 64
assert counts["drainSlots"] == 144
assert counts["copingTopFaces"] == 224
assert counts["lampCapTri"] == 14*6
assert build["plazaDeck"]["height"] == .067

info = {"pass":True,"objects":len(objects),"glazingArea":round(area,5),"samples":dict(counts)}
(CURRENT/"r20-plaza-finish-audit.json").write_text(json.dumps(info,indent=2),encoding="utf-8")
print(info)
