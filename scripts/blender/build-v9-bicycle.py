"""Original step-through bicycle. All anchors match the metre-scale courier rig."""
from math import cos, sin, tau
from pathlib import Path
import sys

import bpy
from io_scene_gltf2.io.exp import meshopt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.append(str(ROOT / "work/map-geometry"))
from PIL import Image, ImageDraw
from vehicle_mesh import Shell, anchor

OUT = ROOT / "outputs/v9-garage"
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
meshopt.EXP_FILTER_BITS = 24
atlas = Image.new("RGB", (256,192))
draw = ImageDraw.Draw(atlas)
for i,color in enumerate(("202529","354345","a3adac","b16739","d99256","e9d8b4",
                          "52413a","875944","b84636","efe7ce","567275","61472c")):
    x,y=i%4*64,i//4*64
    rgb=bytes.fromhex(color)
    for j in range(64):
        shade=.83+.15*sin(j*tau/144)+.04*cos(j*tau/63)
        draw.line((x,y+j,x+63,y+j),fill=tuple(min(255,round(c*shade)) for c in rgb))
atlas.save(OUT/"bicycle.png")
material = bpy.data.materials.new("Bicycle enamel and steel")
nodes=material.node_tree
tex=nodes.nodes.new("ShaderNodeTexImage")
tex.image=bpy.data.images.load(str(OUT/"bicycle.png"))
tex.image.pack()
bsdf=nodes.nodes.get("Principled BSDF")
nodes.links.new(tex.outputs["Color"],bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value=.51

rubber, dark, steel, enamel, highlight, cream, leather, grips, red, white, _, chain = range(12)
radius, axle = .326, .55
triangles=0
for name,z in (("rearWheel",-axle),("frontWheel",axle)):
    wheel=Shell(material,name,(0,radius,z))
    def section(profile,n):
        return [[(x,radius+r*sin(t*tau/n),z+r*cos(t*tau/n)) for t in range(n)] for x,r in reversed(profile)]
    wheel.skin(rubber,section([(-.012,.296),(-.026,.309),(-.019,.32),(0,radius),
                               (.019,.32),(.026,.309),(.012,.296)],32),False)
    wheel.skin(steel,section([(-.012,.30),(-.014,.284),(.014,.284),(.012,.30)],32)[::-1],False)
    for i in range(12):
        a=i*tau/12
        wheel.tube(steel,(-.016 if i%2 else .016,radius,z),
                   (0,radius+.289*sin(a),z+.289*cos(a)),.0032,4)
    wheel.tube(dark,(-.045,radius,z),(.045,radius,z),.027,10)
    triangles+=wheel.emit()

body=Shell(material,"frame")
bottom=(0,.395,-.087)
seat=(0,.72,-.229)
head=(0,.694,.364)
body.tube(enamel,bottom,head,.027,10)
body.tube(highlight,(0,.425,-.164),(0,.54,.22),.022,8)
body.tube(enamel,bottom,seat,.021,10)
for sign in [-1,1]:
    hub=(sign*.037,radius,-axle)
    body.tube(enamel,hub,(sign*.02,.61,-.204),.011)
    body.tube(enamel,hub,(sign*.034,.392,-.083),.013)
    body.tube(dark,(sign*.085,.408,-.095),(sign*.085,.338,-.539),.006,5)
    body.tube(steel,(sign*.045,.61,-.30),(sign*.053,.353,-.53),.006,5)
body.tube(steel,seat,(0,.761,-.239),.013,8)
body.fairing(leather,[(.756,-.24,.047,.08),(.772,-.245,.073,.113),(.794,-.239,.066,.10)],12,.7)
body.fairing(enamel,[(.659,-.452,.053,.135),(.672,-.452,.058,.14)],8,.42)
body.tube(red,(0,.654,-.571),(0,.657,-.598),.018,8)
body.tube(steel,(-.04,.395,-.087),(.04,.395,-.087),.068,16)
for z in [-axle,axle]:
    n=18
    body.skin(enamel, [[(w,radius+r*sin(.44+j*2.30/n),z+r*cos(.44+j*2.30/n)) for w,r in
        [(-.039,.344),(-.029,.352),(.029,.352),(.039,.344)]] for j in range(n+1)],False)
triangles+=body.emit()

bars=Shell(material,"steering",(0,.892,.285))
bars.tube(enamel,(0,.65,.397),head,.032,12)
bars.tube(steel,head,(0,.878,.309),.014,8)
for sign,side in [(-1,"left"),(1,"right")]:
    bars.tube(steel,(sign*.045,radius,axle),(sign*.036,.665,.386),.016,8)
    bars.tube(steel,(0,.878,.309),(sign*.155,.892,.19),.014,8)
    bars.tube(grips,(sign*.149,.892,.19),(sign*.245,.892,.19),.018,9)
    bars.tube(dark,(sign*.155,.881,.203),(sign*.227,.878,.23),.006,5)
    anchor(side+"Grip",(sign*.194,0,-.095),bars.node)
bars.tube(dark,(0,.75,.37),(0,.75,.421),.032,12)
bars.tube(white,(0,.75,.419),(0,.75,.425),.024,12)
triangles+=bars.emit()

crank=Shell(material,"crank",bottom)
for sign,side in [(-1,"left"),(1,"right")]:
    x,y,z=sign*.102,bottom[1]+sign*.105,bottom[2]
    crank.tube(steel,(x,bottom[1],z),(x,y,z),.011,8)
    pedal=Shell(material,side+"Pedal",(x,y,z))
    pedal.node.parent=crank.node
    pedal.node.location-=crank.node.location
    pedal.fairing(dark,[(y-.007,z,.040,.028),(y+.008,z,.042,.028)],8,.35)
    triangles+=pedal.emit()
triangles+=crank.emit()
bpy.context.view_layer.update()
pts=[obj.matrix_world @ v.co for obj in bpy.context.scene.objects if obj.type=="MESH" for v in obj.data.vertices]
size=[max(p[i] for p in pts)-min(p[i] for p in pts) for i in (0,2,1)]
print(dict(triangles=triangles,size=size,radius=radius,wheelbase=axle*2),flush=True)
assert triangles<=3500 and abs(size[2]-1.752)<.001 and abs(min(p.z for p in pts))<.001
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"bicycle.blend"),compress=True)
bpy.ops.export_scene.gltf(filepath=str(ROOT/"apps/client/public/assets/models/v9/bicycle.glb"),export_format="GLB",
                          export_yup=True,export_animations=False,export_meshopt_compression_enable=True,
                          export_meshopt_extension="EXT_meshopt_compression",export_copyright="RongchengOnline original bicycle")
