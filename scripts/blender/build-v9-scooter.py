"""V9 original scooter. All dimensions and rig anchors are in game meters."""
import bpy
import sys
from math import cos, sin, pi, tau
from pathlib import Path
from mathutils import Vector
from io_scene_gltf2.io.exp import meshopt

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "work/map-geometry"))
from PIL import Image, ImageDraw

OUT = ROOT / "outputs/v9-courier"
OUT.mkdir(parents=True, exist_ok=True)
MODEL = ROOT / "apps/client/public/assets/models/v9/scooter.glb"
bpy.ops.wm.read_factory_settings(use_empty=True)
meshopt.EXP_FILTER_BITS = 24

# One satin enamel / rubber / leather atlas, shared by the four moving parts.
swatches = ["#1e252b", "#414d50", "#b4c5c4", "#276f6a", "#368f84", "#f5e4c5",
            "#352f2e", "#e6a147", "#be493e", "#fff2c9", "#77969d", "#22393c"]
rubber, graphite, alloy, jade, enamel, ivory, leather, amber, red, light, mirror, piping = range(12)
atlas = Image.new("RGB", (512,384))
draw = ImageDraw.Draw(atlas)
for i, color in enumerate(swatches):
    x, y = (i%4)*128, (i//4)*128
    rgb = bytes.fromhex(color[1:])
    for j in range(128):
        shade = .88 + .14*sin(pi*j/128) + .06*cos(j*pi/128)
        draw.line((x,y+j,x+127,y+j),fill=tuple(min(255,round(c*shade)) for c in rgb))
# Trim on the delivery box and a leaf medallion on its rear.
draw.rounded_rectangle((432,35,464,87),5,fill="#fae8c6")
draw.ellipse((438,46,447,64),fill="#286962")
draw.ellipse((448,52,458,68),fill="#286962")
draw.line((446,58,449,76),fill="#286962",width=2)
atlas.save(OUT/"scooter.png")
mat = bpy.data.materials.new("JadeScooter")
tree = mat.node_tree
texture = tree.nodes.new("ShaderNodeTexImage")
texture.image = bpy.data.images.load(str(OUT/"scooter.png"))
texture.image.pack()
shader = tree.nodes.get("Principled BSDF")
tree.links.new(texture.outputs["Color"],shader.inputs["Base Color"])
shader.inputs["Roughness"].default_value = .47

def blender(v):
    return Vector((v[0],-v[2],v[1]))

def anchor(name, point, parent=None):
    obj = bpy.data.objects.new(name,None)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location = blender(point)
    return obj

class Shell:
    def __init__(self, name, pivot=(0,0,0)):
        self.node = anchor(name,pivot)
        self.pivot = Vector(pivot)
        self.vertices, self.faces, self.uv = [], [], []

    def skin(self, color, rings, cap=True, emblem=False):
        n, start = len(rings[0]), len(self.vertices)
        for row in rings:
            self.vertices.extend(blender(Vector(p)-self.pivot) for p in row)
        def uv(u,v):
            return ((color%4 + (.03+.94*u if emblem else .16)) / 4,
                    1-(color//4 + .08+.84*(1-v))/3)
        # Planar UVs prevent the leaf stretching across the box's flat back.
        def panel_u(s,k):
            if not emblem or k<n*.3125 or k>=n*.6875: return .1
            return .5 - rings[-1][s%n][0]*2.25
        for j in range(len(rings)-1):
            for k in range(n):
                a = start+j*n+k
                b = start+j*n+(k+1)%n
                self.faces.append((a,b,b+n,a+n))
                self.uv.extend(uv(panel_u(s,k),t/(len(rings)-1)) for s,t in
                               [(k,j),(k+1,j),(k+1,j+1),(k,j+1)])
        if cap:
            last = start+(len(rings)-1)*n
            self.faces.extend([tuple(reversed(range(start,start+n))),tuple(range(last,last+n))])
            self.uv.extend([uv(0,.2)]*n+[uv(0,.8)]*n)

    def fairing(self, color, rows, n=12, power=.58, emblem=False):
        # Cross sections from the floor upwards (height, z, half-width, half-length, [x]).
        signed = lambda f: (1 if f>0 else -1)*abs(f)**power
        self.skin(color, [[((x[0] if x else 0)+w*signed(sin(tau*i/n)),y,z+d*signed(cos(tau*i/n)))
                          for i in range(n)] for y,z,w,d,*x in rows],emblem=emblem)

    def tube(self, color, a, b, radius, n=6):
        axis = (Vector(b)-Vector(a)).normalized()
        u = axis.orthogonal().normalized()
        v = axis.cross(u)
        self.skin(color, [[Vector(p)+radius*(u*cos(i*tau/n)+v*sin(i*tau/n))
                           for i in range(n)] for p in (a,b)])

    def emit(self):
        mesh = bpy.data.meshes.new(self.node.name+"Surface")
        mesh.from_pydata(self.vertices,[],self.faces)
        mesh.materials.append(mat)
        mesh.uv_layers.new().uv.foreach_set("vector",[q for pair in self.uv for q in pair])
        for poly in mesh.polygons:
            poly.use_smooth = len(poly.vertices)==4
        mesh.update()
        obj = bpy.data.objects.new(mesh.name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = self.node
        return len(mesh.loop_triangles)

R = .235
axle = .665
def wheel(name,z):
    w = Shell(name,(0,R,z))
    def lathe(profile,n):
        return [[(x,R+r*sin(k*tau/n),z+r*cos(k*tau/n)) for k in range(n)] for x,r in reversed(profile)]
    # The axis of revolution is +X. Each sidewall tapers towards the rim.
    w.skin(rubber,lathe([(-.044,.155),(-.061,.198),(-.035,.23),(0,R),
                         (.035,.23),(.061,.198),(.044,.155)],32),False)
    w.skin(alloy,lathe([(-.044,.155),(-.045,.14),(.045,.14),(.044,.155)],20)[::-1],False)
    for i in range(6):
        t = i*tau/6
        w.tube(graphite,(0,R,z),(0,R+.15*sin(t),z+.15*cos(t)),.018,5)
    w.tube(alloy,(-.068,R,z),(.068,R,z),.06,10)
    w.tube(graphite,(-.082,R,z),(.082,R,z),.033,8)
    return w.emit()

triangles = wheel("rearWheel",-axle)+wheel("frontWheel",axle)
frame = Shell("frame")
# Rubber floorboard, step-through chassis, upswept seat and rear luggage rail.
frame.fairing(jade,[(.192,.065,.142,.31),(.235,.065,.189,.37),(.27,.065,.19,.37)])
frame.fairing(graphite,[(.27,.076,.187,.338),(.29,.076,.182,.333)])
frame.fairing(enamel,[(.207,-.29,.125,.192),(.3,-.298,.17,.20),
                      (.445,-.391,.195,.293),(.525,-.411,.175,.348),(.562,-.36,.151,.292)])
frame.fairing(ivory,[(.497,-.409,.179,.349),(.515,-.41,.18,.351)])
frame.fairing(leather,[(.539,-.251,.143,.202),(.577,-.25,.166,.219),(.62,-.251,.143,.191)])
frame.fairing(graphite,[(.521,-.674,.153,.191),(.566,-.674,.162,.201)],12,.27)
frame.fairing(jade,[(.563,-.685,.176,.175),(.599,-.685,.198,.191),
                    (.84,-.685,.204,.196)],16,.25,True)
frame.fairing(amber,[(.82,-.685,.207,.198),(.842,-.685,.207,.198)],12,.25)
frame.fairing(piping,[(.842,-.685,.215,.204),(.887,-.685,.212,.203),(.899,-.685,.183,.18)],12,.25)
frame.fairing(red,[(.467,-.753,.08,.021),(.524,-.753,.094,.023)],8)
frame.fairing(jade,[(.252,.344,.13,.08),(.358,.394,.202,.09),(.612,.43,.214,.112),
                    (.746,.395,.186,.096),(.767,.394,.14,.071)])
frame.fairing(ivory,[(.625,.431,.217,.111),(.669,.418,.214,.111)])
frame.tube(alloy,(0,.7,.405),(0,.851,.331),.036,8)
for s in (-1,1):
    frame.tube(graphite,(s*.091,R,-axle),(s*.091,.294,-.337),.043)
    frame.tube(alloy,(s*.085,R,axle),(s*.085,.632,.451),.025)
    frame.tube(graphite,(s*.086,R,axle),(s*.086,.404,.574),.036)
    frame.tube(amber,(s*.155,.682,.48),(s*.155,.682,.508),.032)
triangles += frame.emit()

bars = Shell("steering",(0,.842,.331))
bars.fairing(jade,[(.765,.353,.103,.078),(.825,.353,.136,.11),(.897,.353,.098,.082)],10)
bars.tube(graphite,(0,.833,.4),(0,.833,.46),.071,12)
bars.tube(light,(0,.833,.456),(0,.833,.47),.057,12)
for s,side in [(-1,"left"),(1,"right")]:
    bars.tube(graphite,(s*.06,.826,.345),(s*.175,.842,.182),.024)
    bars.tube(rubber,(s*.165,.842,.182),(s*.295,.842,.182),.024)
    bars.tube(alloy,(s*.15,.842,.222),(s*.265,.969,.292),.009,5)
    bars.tube(graphite,(s*.265,.954,.276),(s*.265,.954,.307),.046,8)
    bars.tube(mirror,(s*.265,.954,.27),(s*.265,.954,.279),.039,8)
    anchor(side+"Grip",(s*.225,0,-.149),bars.node)
triangles += bars.emit()

bpy.context.view_layer.update()
pts = [obj.matrix_world @ v.co for obj in bpy.context.scene.objects if obj.type=="MESH" for v in obj.data.vertices]
size = [max(p[i] for p in pts)-min(p[i] for p in pts) for i in (0,2,1)]
audit = dict(scooterTriangles=triangles, scooterSize=size, radius=R, wheelbase=axle*2)
print(audit)
assert triangles <= 3000 and size[0] < .9 and abs(size[1]-1) < .01 and abs(size[2]-1.8) < .001
assert min(p.z for p in pts) > -.001
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"scooter.blend"),compress=True)
bpy.ops.export_scene.gltf(filepath=str(MODEL),export_format="GLB",export_yup=True,export_animations=False,
                          export_meshopt_compression_enable=True,export_meshopt_extension="EXT_meshopt_compression",
                          export_copyright="RongchengOnline original jade scooter")
