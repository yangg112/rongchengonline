"""Shared metre-scale mesh tools for the original v9 vehicles."""
import bpy
from math import cos, sin, tau
from mathutils import Vector

def blender(v):
    return Vector((v[0],-v[2],v[1]))

def anchor(name, point, parent=None):
    obj = bpy.data.objects.new(name,None)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location = blender(point)
    return obj

class Shell:
    def __init__(self, material, name, pivot=(0,0,0)):
        self.material = material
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
        mesh.materials.append(self.material)
        mesh.uv_layers.new().uv.foreach_set("vector",[q for pair in self.uv for q in pair])
        for poly in mesh.polygons:
            poly.use_smooth = len(poly.vertices)==4
        mesh.update()
        obj = bpy.data.objects.new(mesh.name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = self.node
        return len(mesh.loop_triangles)
