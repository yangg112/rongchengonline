"""Architectural detail pass over the registered v9 scene. Plan coordinates are X, Z, height."""
import json
import math
from math import sin, cos, pi, tau
import random

import bpy
import numpy as np
from mathutils import Vector
from shapely import constrained_delaunay_triangles, orient_polygons, union_all
from shapely.geometry import Point, LineString, Polygon, box
from shapely.affinity import rotate, translate
from shapely.ops import nearest_points

from science_facade import south_elevation, EAVES as MUSEUM_EAVES, FOUNDATION as MUSEUM_BASE
from tianfu_details import east_gallery, fountain, lamp, medallion, west_pool_edge, south_canopy
from tianfu_plaza_finish import add_finishes
from plaza_approach import DECK_LEVEL, NORTH_CORE, NORTH_CURB, NORTH_RUN, NorthAccess
from chengdu_street_details import FRONTAGES, Frontage, tea_gate, tea_table


def oval(x,z,r,n=72):
    return Point(x,z).buffer(r,quad_segs=n//4)


def polys(g):
    if g.is_empty:
        return
    if g.geom_type == "Polygon":
        yield g
    elif hasattr(g, "geoms"):
        for part in g.geoms:
            yield from polys(part)


# Physical repeat size in ground metres. The two roof materials use Poly Haven's CC0 texture.
SURFACES = {
    "paving":("ashlar",6), "path":("flag",4), "limestone":("pale",5), "stone":("apron",6),
    "chunxi-tile":("apron",3.4),
    "plaza-inlay":("ashlar-inlay",6), "plaza-border":("ashlar-border",6),
    "coalbrick":("brick",1.85), "gallery":("ceramic",2.5), "timber":("wood",2.1),
    "pond":("water",8), "pool":("water",4), "primary":("asphalt",6), "bridge":("asphalt",6),
    "tiles":("roof",3.35), "slate":("roof",3.6), "rib":("zinc",4),
    "lawn":("lawn",6), "moss":("lawn",5), "garden":("foliage",2),
    "wornstep":("apron",3.5), "darkwood":("wood",2.5), "stucco":("pale",6),
    "basalt":("asphalt",3.2), "street":("asphalt",5.8), "board":("flag",5.0),
    "sidewalk":("flag",3.8), "curb":("pale",3.5),
    "low":("ceramic",3.2), "mid":("pale",4.6), "terrace":("apron",4.6),
}
PALETTE = {
    "verdigris":"7c9687","smoke":"354e65","ginkgo":"e8b94f","azalea":"a22e39",
    "tianfu-glass-shade":"385552", "tianfu-glass-mid":"4f6e6b", "tianfu-glass-light":"6e8a85",
    "tianfu-enamel":"c2a154", "tianfu-oxide":"a44738",
    "granite":"894e48","granitejoint":"ab786c","screen":"655448","fold":"99714e",
    "atrium":"5d7885","canopy":"38716f",
    "coalbrick":"625f5a", "gallery":"ceb183", "sash":"453b32", "sill":"d6caba",
    "portico":"b57968", "redstone":"975641", "ink":"20282b", "mirror":"405866",
    "letter":"ac4636", "rail":"554c42", "basalt":"434649", "brass":"c89a45",
    "gilt":"edc66e", "patina":"3d5c50", "cedarwood":"5e402c", "garden":"506432",
    "pine":"39472b", "olive":"7e924b", "leaf":"627844", "jade":"455e37",
    "cotton":"ded4b0", "cerise":"973e2d", "amber":"dfad65", "pooltile":"316a70",
    "steel":"adb0ac", "gravel":"908a78", "shutter":"5f696f", "lacquer":"684231",
    "petal":"bb7352", "lavender":"a4849b", "bark":"5d5141", "sand":"c8b797",
    "canoe":"779499", "teal":"4e8079", "ochre":"bf9053", "leaflight":"96a854",
    "dust":"b1ac9e","floor":"85817b","felt":"545754","seam":"798389",
    "reed":"a98b5d","plume":"d7c39d","cladding":"d3c5a8","frit":"495758",
    "weathered":"9a7253","truss":"e6d8ba",
    "darkwood":"352c23","wornstep":"bab2a2","stucco":"d0c7b4","laneglass":"46534d",
    "bamboo":"b69860","wicker":"86714b","sidewalk":"cfc9ba","curb":"b0ab9e","roadpaint":"ece7d9",
    "plaza-inlay":"aaa69d","plaza-border":"b4aea3",
}


class Architecture:
    STADIUM_ENTRY_X = 12.85
    STADIUM_STEP_WIDTH = 4.9
    MUSEUM_OUTER_IDS = frozenset((
        "building-10621357600-0-1", "building-10621357600-0-2",
        "building-15326785730-0-0", "building-15326785730-0-1",
        "building-4986502480-0-1",
    ))
    # Four sections across the old joints, clear of the central buildings.
    MUSEUM_OUTER_CROSSINGS = ((-2.70,-3.80,-12.72), (1.80,2.75,-12.72),
                              (-3.78,-2.84,-16.60), (2.68,1.63,-16.60))
    MUSEUM_OUTER_WEST_JOINT = ((-4.25,-17.36),(-2.30,-15.56))
    FORECOURT_CORE = ("building-13038624022-0-0", "building-10621357600-0-0")
    CHENGDU_MUSEUM = "building-9296664432-0-0"
    LIBRARY_TOWERS = ("building-15350540840-0-0", "building-15350540840-0-1")
    LIBRARY_PARTS = frozenset(("building-4300592792-0-0",
        "building-15350540960-0-1","building-15350542580-0-1","building-15350542720-0-0",
        "building-15350540920-0-0","building-15350540920-0-1",
        "building-15350540930-0-0","building-15350540930-0-1",
        "building-15350542540-0-0","building-15350542760-0-4",
        "building-15350542772-0-0","building-15350542872-0-0","building-15350542902-0-0",
        "building-15350542940-0-0","building-15350542940-0-1",
        "building-15350543140-0-0","building-15350543140-0-1",
        "building-210618850-0-0","building-210618850-0-1",
        "building-210618860-0-0","building-210618860-0-1","building-210618893-0-0"))

    def __init__(self,root,model,unit,lookup,square,report,colors,views):
        self.model=model
        self.face,self.flat,self.solid=model.face,model.flat,model.solid
        self.u,self.lookup,self.square=unit,lookup,square
        self.north_access=NorthAccess(square)
        self.files=root/"outputs/chengdu-v9-detail/surfaces"
        self.roof=root/"assets-kit/materials/polyhaven/grey_roof_01"
        self.pit=oval(4.42,-.18,2.69,128)
        self.rng=random.Random(912)
        self.clearings=[]
        self.stats={"courts":0,"lakeBoats":0,"arches":0,"museumColumns":0,"stadiumStruts":0}
        self.report=report
        report["streetFrontages"]=[]
        report["teaSets"]=0
        report["streetProbes"]={"doorDepths":[], "gateClearance":[]}
        report["architecture"]=self.stats
        colors.update(PALETTE, spray="597833")
        views.update({
            "chengdu-museum":(-18.4,2.2,19,65,15,(1920,1080)),
            "chengdu-museum-door":(-18.5,4.5,7,75,10,(1920,1080)),
            "portico":(-.58,-22.45,15.9,-7,8,(2100,980)),
            "sunken":(4.42,-.18,7.5,30,29,(1960,1250)),
            "lakeside":(-69.2,9.15,10.4,14,29,(1900,1250)),
            "lane":(-112.1,-62.7,8.7,-47,27,(1900,1250)),
            "rim":(13.2,-52.9,17,15,19,(1920,1120)),
            "north-wing":(-.85,-29.8,18,195,16,(1440,900)),
            "stone-gate":(-121.5,-68.2,3,0,10,(1800,1150)),
            "tea-gate":(-68.8,8.1,3,0,10,(1800,1150))
        })
        self.near_views={
            "chengdu-museum":((-9.75,11.4,.45),(-18.9,3.8,2.0),21),
            "chengdu-museum-door":((-15.4,10.0,.24),(-18.92,6.42,1.47),20),
            "portico":((-.61,-15.36,.885),(-.58,-22.42,1.72),17),
            "sunken":((6.86,2.57,1.85),(4.42,-.18,.06),26),
            "lane":((-119.268,-66.562,.221),(-122.829,-68.385,.40),24),
            "lakeside":((-67.29,11.09,.573),(-68.42,7.87,.45),24),
            "rim":((9.01,-45.905,.243),(12.465,-52.777,1.02),29),
            "north-wing":((7.6,-40.1,2.85),(-.85,-29.8,1.03),34),
        }

    def materials(self,mats):
        def load(path,space):
            img=bpy.data.images.load(str(path),check_existing=True)
            img.colorspace_settings.name=space
            return img
        for key,m in mats.items():
            tree=m.node_tree
            shader=tree.nodes.get("Principled BSDF")
            if key in ("chunxi-display","taikoo-clear"):
                shader.inputs["Alpha"].default_value=.21 if key=="taikoo-clear" else .19
                shader.inputs["Roughness"].default_value=.09
                shader.inputs["Metallic"].default_value=.61
                m.surface_render_method="BLENDED"
                continue
            if key=="chunxi-contact":
                tex=tree.nodes.new("ShaderNodeTexImage")
                tex.image=load(self.files/"chunxi-contact.png","sRGB")
                tree.links.new(tex.outputs["Color"],shader.inputs["Base Color"])
                tree.links.new(tex.outputs["Alpha"],shader.inputs["Alpha"])
                shader.inputs["Specular IOR Level"].default_value=0
                m.surface_render_method="BLENDED"
                continue
            if key in ("chunxi-print","chunxi-retail"):
                tex=tree.nodes.new("ShaderNodeTexImage")
                tex.image=load(self.files/("chunxi-prints.jpg" if key=="chunxi-print" else "chunxi-retail.jpg"),"sRGB")
                tree.links.new(tex.outputs["Color"],shader.inputs["Base Color"])
                tree.links.new(tex.outputs["Color"],shader.inputs["Emission Color"])
                shader.inputs["Emission Strength"].default_value=.31 if key=="chunxi-print" else .85
                shader.inputs["Roughness"].default_value=.35
                continue
            if key in ["gilt","brass","bronze","steel","rail","metal","patina","copper","screen","fold","verdigris"]:
                shader.inputs["Metallic"].default_value=.65
                shader.inputs["Roughness"].default_value=.27
            if key in ("tianfu-enamel","tianfu-oxide"):
                shader.inputs["Metallic"].default_value=.22
                shader.inputs["Roughness"].default_value=.38
            if key in ["skylight","glass","mirror","pooltile","atrium","canopy","smoke"] or key.startswith("tianfu-glass-"):
                shader.inputs["Metallic"].default_value=.43
                shader.inputs["Roughness"].default_value=.18
                shader.inputs["Coat Weight"].default_value=.35
            if key in ["pond","pool"]:
                shader.inputs["Metallic"].default_value=.42
                shader.inputs["Coat Weight"].default_value=.49
                shader.inputs["Coat Roughness"].default_value=.12
            if key=="amber":
                shader.inputs["Emission Color"].default_value=(1,.46,.13,1)
                shader.inputs["Emission Strength"].default_value=.56
            if key=="spray":
                tex=tree.nodes.new("ShaderNodeTexImage")
                tex.image=load(self.files/"spray.png","sRGB")
                tex.location=(-790,360)
                tree.links.new(tex.outputs["Color"],shader.inputs["Base Color"])
                cutout=tree.nodes.new("ShaderNodeMath")
                cutout.operation="GREATER_THAN"
                cutout.inputs[1].default_value=.43
                cutout.location=(-435,60)
                tree.links.new(tex.outputs["Alpha"],cutout.inputs[0])
                tree.links.new(cutout.outputs[0],shader.inputs["Alpha"])
                shader.inputs["Roughness"].default_value=.76
                shader.inputs["Specular IOR Level"].default_value=.1
                shader.inputs["Emission Color"].default_value=(.019,.028,.011,1)
                shader.inputs["Emission Strength"].default_value=.5
            if key not in SURFACES:
                continue
            surface,_=SURFACES[key]
            for i,(role,socket) in enumerate([("base","Base Color"),("rough","Roughness"),("normal","Normal")]):
                if surface=="roof":
                    code={"base":"diff","rough":"rough","normal":"nor_gl"}[role]
                    path=self.roof/f"grey_roof_01_{code}_1k.jpg"
                else:
                    path=self.files/f"{surface}-{role}.jpg"
                tex=tree.nodes.new("ShaderNodeTexImage")
                tex.image=load(path,"sRGB" if i==0 else "Non-Color")
                tex.location=(-850,460-375*i)
                output=tex.outputs["Color"]
                if role=="normal":
                    normal=tree.nodes.new("ShaderNodeNormalMap")
                    normal.location=(-450,-220)
                    normal.inputs["Strength"].default_value=.64 if surface!="roof" else .94
                    tree.links.new(output,normal.inputs["Color"])
                    output=normal.outputs["Normal"]
                tree.links.new(output,shader.inputs[socket])

    def uv(self,mesh,key):
        if key=="chunxi-contact":
            axis=self.chunxi_axis
            uv=mesh.uv_layers.new(name="Contact")
            values=[]
            for loop in mesh.loops:
                x,y,_=mesh.vertices[loop.vertex_index].co
                u=(x-axis.x)*axis.dx-(y+axis.z)*axis.dz
                d=(x-axis.x)*axis.dz+(y+axis.z)*axis.dx
                values.extend([u/axis.length,.5+d/3])
            uv.data.foreach_set("uv",np.array(values,dtype=np.float32))
            return
        if key=="chunxi-retail":
            regions=json.loads((self.files/"chunxi-retail.json").read_bytes())
            uv=mesh.uv_layers.new(name="Retail")
            assert len(self.retail)==len(mesh.polygons)
            coords=[]
            for region in self.retail:
                l,b,r,t=regions[region]
                coords.extend([l,b,r,b,r,t,l,t])
            uv.data.foreach_set("uv",np.array(coords,dtype=np.float32))
            return
        if key=="chunxi-print":
            # One quad per mounted panel, in the same order as its atlas index.
            uv=mesh.uv_layers.new(name="StreetArt")
            assert len(self.prints)==len(mesh.polygons)
            coords=[]
            for i in self.prints:
                l,r=(i+.004)/3,(i+.996)/3
                coords.extend([l,.003,r,.003,r,.997,l,.997])
            uv.data.foreach_set("uv",np.array(coords,dtype=np.float32))
            return
        if key=="spray":
            uv=mesh.uv_layers.new(name="Foliage")
            coords=np.tile(np.array([0,0,1,0,1,1,0,1],np.float32),len(mesh.polygons))
            uv.data.foreach_set("uv",coords)
            return
        if key not in SURFACES:
            return
        # Per-face wall projection and slope-aligned roof UVs. Blender Y is north.
        # The museum's cladding is small ceramic mosaic, not metre-wide stone.
        size=(1.25 if key=="gallery" and mesh.name.startswith("06 |") else SURFACES[key][1])*self.u
        uv=mesh.uv_layers.new(name="Surface")
        xyz=np.empty(len(mesh.vertices)*3,dtype=np.float32)
        mesh.vertices.foreach_get("co",xyz)
        idx=np.empty(len(mesh.loops),dtype=np.int32)
        mesh.loops.foreach_get("vertex_index",idx)
        xyz=xyz.reshape((-1,3))[idx]
        ns=np.empty(len(mesh.polygons)*3,dtype=np.float32)
        counts=np.empty(len(mesh.polygons),dtype=np.int32)
        mesh.polygons.foreach_get("normal",ns)
        mesh.polygons.foreach_get("loop_total",counts)
        ns=np.repeat(ns.reshape((-1,3)),counts,axis=0)
        axis=np.argmax(np.abs(ns),axis=1)
        z=xyz[:,2]
        uvdata=np.column_stack([np.where(axis==0,xyz[:,1],xyz[:,0]),np.where(axis==2,xyz[:,1],z)])
        if key=="chunxi-tile":
            # Align joints with the south pedestrian strip instead of world north.
            u=np.array([14.50,-8.20])/math.hypot(14.50,8.20)
            uvdata=xyz[:,:2]@np.array([[u[0],-u[1]],[u[1],u[0]]])
        if key in ("tiles","slate"):
            mask=(ns[:,2]>.4)&(ns[:,2]<.9999)
            n=ns[mask]
            tangent=np.column_stack([-n[:,1],n[:,0],np.zeros(len(n))])
            tangent/=np.maximum(1e-7,np.linalg.norm(tangent,axis=1)[:,None])
            uvdata[mask,0]=(xyz[mask]*tangent).sum(axis=1)
            uvdata[mask,1]=(xyz[mask]*np.cross(n,tangent)).sum(axis=1)
        uv.data.foreach_set("uv",(uvdata/size).astype(np.float32).ravel())

    def lighting(self,scene,light,draft):
        scene.cycles.samples=4 if draft else 24
        scene.cycles.max_bounces=4
        scene.cycles.ao_bounces=2
        scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value=.77
        scene.world.node_tree.nodes["Background"].inputs["Color"].default_value=(.68,.79,1,1)
        light.data.energy=3.25
        light.data.angle=math.radians(5.8)
        light.data.color=(1,.874,.721)
        scene.view_settings.exposure=.18
        tree=scene.world.node_tree
        sky=tree.nodes.new("ShaderNodeTexSky")
        sky.sun_elevation=math.radians(40)
        sky.sun_rotation=math.radians(112)
        sky.sun_disc=False
        env=tree.nodes.new("ShaderNodeBackground")
        env.inputs["Strength"].default_value=.29
        link=tree.links.new
        link(sky.outputs[0],env.inputs[0])
        paths=tree.nodes.new("ShaderNodeLightPath")
        mix=tree.nodes.new("ShaderNodeMixShader")
        link(paths.outputs["Is Camera Ray"],mix.inputs[0])
        link(tree.nodes["Background"].outputs[0],mix.inputs[1])
        link(env.outputs[0],mix.inputs[2])
        link(mix.outputs[0],tree.nodes.get("World Output").inputs[0])
        self.report["lighting"].update(samples=scene.cycles.samples,sunAngleDegrees=5.8,fastGI="AO after two bounces")

    def block(self,x,z,w,d,y,h,key,roof=None):
        self.solid(box(x-w*.5,z-d*.5,x+w*.5,z+d*.5),y,h,key,roof)

    def rod(self,a,b,r,key,n=6,end=None):
        a,b=Vector(a),Vector(b)
        v=(b-a).normalized()
        d=v.cross(Vector((0,0,1)) if abs(v.z)<.9 else Vector((0,1,0))).normalized()
        e=v.cross(d)
        ring=[d*cos(j*tau/n)+e*sin(j*tau/n) for j in range(n)]
        p=[tuple(a+k*r) for k in ring]
        q=[tuple(b+k*(r if end is None else end)) for k in ring]
        for j in range(n):
            self.face(key,[p[j-1],q[j-1],q[j],p[j]])
        self.face(key,q[::-1])
        self.face(key,p)

    def circle(self,x,z,r,y,h,key,n=64):
        self.solid(oval(x,z,r,n),y,h,key)

    def rim(self,x,z,r,w,y,h,key,n=96):
        self.solid(oval(x,z,r,n).difference(oval(x,z,r-w,n)),y,h,key)

    def band(self,g,w,y,key):
        self.flat(g.difference(g.buffer(-w)),y,key)

    def arch_ring(self,x,z,r,h,R,H,key,n=128):
        for j in range(n):
            a,b=j*tau/n,(j+1)*tau/n
            self.face(key,[(x+s*cos(t),z+s*sin(t),y) for t,s,y in [(a,r,h),(b,r,h),(b,R,H),(a,R,H)]])

    def museum(self):
        self.model.group="06 | Science Museum"
        b,g=self.lookup["science-museum-main"]
        H=b["height"]["renderHeightM"]*self.u
        annex=Polygon([(-6.45,-25.32),(-6.55,-32.96),(4.75,-33.14),(4.9,-25.35),
                       (3.61,-25.33),(3.49,-30.83),(-4.82,-30.70),(-4.82,-25.33)])
        # Keep the main court open, and pull the entrance back behind the columns.
        recess=box(-3.93,-23.05,2.84,-22.05)
        void=box(-4.44,-30.62,3.17,-25.44)
        front=g.intersection(box(-9,-25.41,7,-21))
        self.solid(g.difference(front).difference(void),MUSEUM_BASE,1.988,"gallery","felt")
        south_elevation(self,front,recess)
        self.museum_north_wing(annex)
        self.solid(void,MUSEUM_BASE,.39,"stone","moss")
        self.block(-.75,-28.11,3.5,5.52,.38,1.61,"mirror")
        for x in (-4.06,-3.04,1.58,2.64):
            for j in range(4):
                self.tree(x,-29.8+1.1*j,.55,.39)
        def arch(x):
            return 1.60+(H-1.60)*math.sqrt(max(0,1-((x+.75)/1.75)**2))
        for j in range(30):
            x0=-2.5+j*3.5/30
            x1=x0+3.5/30
            for k in range(16):
                z=-25.36-k*.345
                self.face("glass" if (j+k)%7 else "skylight",[(x0,z,arch(x0)),(x1,z,arch(x1)),
                        (x1,z-.345,arch(x1)),(x0,z-.345,arch(x0))])
                self.rod((x0,z,arch(x0)+.003),(x1,z,arch(x1)+.003),.012 if k%4 else .026,"steel",4)
            self.rod((x0,-25.36,arch(x0)),(x0,-30.88,arch(x0)),.011,"steel",4)
            for z in (-25.36,-30.88):
                self.face("glass",[(x0,z,1.58),(x1,z,1.58),(x1,z,arch(x1)),(x0,z,arch(x0))])
        # The OFL Noto Sans SC lettering stands proud of the cornice. The
        # frame is braced onto the roof, with daylight below each letter.
        for i,glyph in enumerate(json.loads((self.files/"museum-name.json").read_bytes())):
            shape=Polygon()
            for path in glyph:
                shape=shape.symmetric_difference(Polygon(path).buffer(0))
            centre=-.54+(i-2)*.746
            def letter(u,v,z):
                return (centre+.564*(u-.5),z,MUSEUM_EAVES+.202+.564*v)
            for p in polys(shape):
                for tri in constrained_delaunay_triangles(p).geoms:
                    pts=list(tri.exterior.coords)[:-1]
                    for z in (-22.21,-22.186):
                        self.face("letter",[letter(u,v,z) for u,v in pts])
                for ring in (p.exterior,*p.interiors):
                    for (u,v),(a,c) in zip(ring.coords,list(ring.coords)[1:]):
                        self.face("letter",[letter(u,v,-22.21),letter(a,c,-22.21),
                                            letter(a,c,-22.186),letter(u,v,-22.186)])
            for s in (-1,1):
                x=centre+s*.193
                self.block(x,-22.229,.013,.014,2.713,3.28,"rail")
                self.rod((x,-22.23,3.193),(x,-22.583,2.654),.007,"rail",4)
                self.block(x,-22.39,.018,.342,2.707,2.725,"rail")
        for y in (2.916,3.105,3.266):
            self.block(-.54,-22.216,3.538,.015,y,y+.009,"rail")
        self.museum_approach()
        for x in (-8.6,7.5):
            for k in range(14):
                self.tree(x, -31.8+k*1.13,.92,.04)
        self.report["museum"]={"mainHeightEstimateM":round(MUSEUM_EAVES/self.u,1),
                               "v9AtriumEstimateM":b["height"]["renderHeightM"],
                               "additionalWingAreaGameUnits2":round(annex.area,2)}

    def museum_north_wing(self, annex):
        """Fit a low U-shaped wing to the existing overhead trace."""
        west, nw, ne, east = list(annex.exterior.coords)[:4]
        cuts = []
        probes = []
        for a,b,count in ((west,nw,13),(nw,ne,19),(ne,east,13)):
            dx,dz=b[0]-a[0],b[1]-a[1]
            length=math.hypot(dx,dz)
            nx,nz=-dz/length,dx/length
            if annex.covers(Point((a[0]+b[0])*.5+.02*nx,(a[1]+b[1])*.5+.02*nz)):
                nx,nz=-nx,-nz

            def shape(left,right,front,back):
                return Polygon([(a[0]+dx*t+nx*d,a[1]+dz*t+nz*d)
                                for t,d in ((left,front),(right,front),(right,back),(left,back))])

            self.solid(shape(.005,.995,-.014,.024),1.34,1.367,"sill")
            for j in range(count):
                left,right=(j+.16)/count,(j+.84)/count
                cuts.append(shape(left,right,.02,-.088))
                for low,high in ((.245,.457),(.641,.853),(1.036,1.248)):
                    t=(left+right)*.5
                    probes.append([(a[0]+dx*t+nx*d,a[1]+dz*t+nz*d,low+.09) for d in (.045,-.105)])
                    self.solid(shape(left,right,-.082,-.089),low,high,"mirror")
                    self.solid(shape(left,right,.019,-.089),low-.020,low,"sill")
                    for f in (.33,.67):
                        t=left+(right-left)*f
                        self.solid(shape(t-.004/length,t+.004/length,-.076,-.089),low,high,"sash")
                    self.solid(shape(left,right,-.075,-.085),low+.139,low+.149,"sash")
        cut_wall=annex.difference(union_all(cuts))
        self.solid(annex,-.008,.198,"gallery")
        self.solid(annex.buffer(.022,join_style="mitre"),-.008,.129,"basalt")
        y=.198
        for low,high in ((.245,.457),(.641,.853),(1.036,1.248)):
            self.solid(annex,y,low,"gallery")
            self.solid(cut_wall,low,high,"gallery")
            y=high
        self.solid(annex,y,1.43,"gallery","felt")
        for i in range(2):
            self.solid(annex.buffer(.05-i*.025).difference(annex.buffer(-.04)),1.43+i*.045,1.475+i*.045,
                       "redstone" if i else "sill")
        # Standing seams stay on the traced U; the central glass vault is unchanged.
        for z in (-32.71,-32.31,-31.91,-31.51,-31.11):
            strip=annex.buffer(-.075).intersection(box(-7,z-.008,6,z+.008))
            self.solid(strip,1.43,1.438,"seam")
        self.report["museumNorthWing"]={"windowRays":probes,"recess":.082}
        self.report["estimatedDetails"].append("Museum north wing base trim, rear window bays and standing seams")

    def museum_approach(self):
        # Refer to the dark stone steps and broad contrasting bands visible in
        # the front photograph. Side finishes and plantings are estimates.
        grade=.052
        # Join the two side walks to both flanking window walls and the back
        # of the stair ring. Its centre notch reaches z=-16.91, considerably
        # further south than the upper corners of the stair outlines.
        lanes=(-4.74,3.69)
        walk=union_all([box(-5.85,-22.98,4.14,-16.84),
                        box(-7.78,-23.19,6.52,-22.02),
                        box(-4.30,-12.12,3.24,-11.79),
                        *(box(x-.665,-17.63,x+.665,-11.79) for x in lanes)])
        # The pavement sits up to 53 cm above the adjoining terrain. Bring
        # every exposed edge down in short courses, and ease the two service
        # paths into the street with inset slopes between the stone shoulders.
        ramp_top,ramp_foot=-12.23,-11.77
        half=.26
        cuts=union_all([box(x-half,ramp_top,x+half,-11.5) for x in lanes])
        # Dark stone strips in the front references form a broad grid aligned
        # with the portico. Partition the existing paving at the same level,
        # retaining the positions of the risers, beds and side approaches.
        inlay=union_all([
            *(box(x-.063,-21.59,x+.063,-17.49) for x in (-3.81,-2.24,-.54,1.16,2.73)),
            *(box(-4.32,z-.063,3.18,z+.063) for z in (-21.47,-20.74,-19.22,-17.68)),
        ]).intersection(walk.difference(cuts))
        for distance,height in ((.15,.017),(.075,.035)):
            edge=walk.buffer(distance,join_style="mitre").difference(cuts)
            self.solid(edge,-.006,height,"stone","wornstep")
        top=walk.difference(cuts)
        self.solid(top,-.006,grade,"stone","paving", top_cut=inlay)
        self.flat(inlay,grade,"basalt")
        for x in lanes:
            ramp=box(x-half,ramp_top,x+half,ramp_foot)
            def ramp_height(px,z):
                return grade-(grade-.0245)*(z-ramp_top)/(ramp_foot-ramp_top)
            self.flat(ramp,ramp_height,"paving")
            # Close the exposed downstand without a paper-thin floating lip.
            self.face("stone",[(x-half,ramp_foot,-.006),(x+half,ramp_foot,-.006),
                              (x+half,ramp_foot,.0245),(x-half,ramp_foot,.0245)])
            for s in (-1,1):
                self.block(x+s*.286,-14.71,.045,5.54,grade,grade+.001,"wornstep")
        self.report["scienceForecourtInlay"]={"height":grade,"surfaceArea":round(inlay.area,5),
                                              "longitudinalBands":5,"transverseBands":4}
        # Nine continuous treads, 14.4 cm rise. End at the same level as
        # the colonnade. A supported landing closes the old gap under the door.
        for j in range(9):
            z=-21.61-.081*j
            y=grade+.014*(j+1)
            self.block(-.54,z,6.99,.082,.002,y,"basalt")
            self.block(-.54,z+.034,6.985,.012,y,y+.001,"wornstep")
            for i in range(18):
                self.block(-3.86+i*.39,z,.0013,.064,y,y+.0006,"seam")
        # One supported slab from the ninth step to the glass line. Two
        # overlapping coplanar floors used to leave a notch under the piers.
        self.solid(box(-3.93,-23.05,2.84,-22.299),MUSEUM_BASE,.178,"basalt","floor")
        for s in (-1,1):
            for j in range(9):
                y=grade+.014*(j+1)
                self.block(-.54+3.51*s,-21.61-.081*j,.056,.082,0,y+.021,"wornstep")
        # Keep the two service lanes clear. The slab bottoms are below the
        # existing ground and the beds have coping, soil and individual plants.
        for x in (-5.35,3.925):
            half_width=.139 if x<0 else .095
            bed=box(x-half_width,-22.09,x+half_width,-18.31)
            inner=bed.buffer(-.022,join_style="mitre")
            rim=bed.buffer(.008,join_style="mitre").difference(inner)
            self.solid(bed,-.008,.075,"stone","moss")
            self.solid(rim,.074,.092,"coalbrick","wornstep")
            for j in range(1,10):
                z=-22.09+j*.378
                seam=box(x-half_width-.01,z-.001,x+half_width+.01,z+.001)
                self.flat(rim.intersection(seam),.0925,"seam")
            for j in range(5):
                self.tree(x,-21.84+j*.823,.62,.082)
            for k in range(41):
                self.shrub(x+.064*sin(k*2.09),-21.99+.088*k,.085,.059+.022*cos(k*1.34))
            for z in (-18.55,-20.23,-21.94):
                q=x+(.15 if x<0 else -.109)
                self.circle(q,z,.012,grade,.137,"ink",10)
                self.circle(q,z,.013,.121,.135,"amber",10)
                self.circle(q,z,.015,.135,.141,"rail",10)
        # Stone dado, recessed glass and vertical reveals follow the two
        # existing OSM wing edges at the sides of the entrance.
        for a,b,side in [((4.15,-15.26),(4.0,-20.16),-1),((-5.7,-15.46),(-5.75,-16.36),1),
                         ((-5.95,-16.86),(-6.05,-19.26),1)]:
            def edge(t,offset):
                return (a[0]+(b[0]-a[0])*t+side*offset,a[1]+(b[1]-a[1])*t)
            def panel(lo,hi,base,top,depth,mat):
                p=Polygon([edge(lo,-.015),edge(hi,-.015),edge(hi,depth),edge(lo,depth)])
                self.solid(p,base,top,mat)
            panel(0,1,-.003,.12,.016,"basalt")
            panel(0,1,.112,.133,.024,"stone")
            panel(0,1,.12,.432,.010,"gallery")
            panel(0,1,.427,.451,.022,"wornstep")
            n=round(abs(a[1]-b[1])/.46)
            for i in range(n):
                panel((i+.12)/n,(i+.88)/n,.156,.378,.013,"mirror")
                for k in (.12,.36,.64,.88):
                    panel((i+k)/n,(i+k+.022)/n,.15,.383,.021,"sash")
                panel((i+.07)/n,(i+.95)/n,.14,.162,.028,"sill")
                panel((i+.12)/n,(i+.90)/n,.32,.327,.02,"sash")
                panel((i+.01)/n,(i+.055)/n,.111,.433,.025,"sill")
        # The flanking wings have overlapping lower parts in v9. Their upper
        # storeys remain visible above the low volumes seen from the stairs.
        for a,b,sign,top in [
                ((4.7,-15.26),(4.65,-17.11),-1,1.68),
                ((4.55,-15.76),(4.55,-16.66),-1,1.51),
                ((4.75,-17.11),(4.65,-19.56),-1,1.51),
                ((-5.85,-14.96),(-5.9,-16.86),1,1.68),
                ((-5.7,-15.46),(-5.75,-16.36),1,1.68),
                ((-5.95,-16.86),(-6.05,-19.26),1,1.68)]:
            def pt(t,y,depth):
                return a[0]+(b[0]-a[0])*t+sign*depth,a[1]+(b[1]-a[1])*t,y
            def strip(l,r,y,h,d,material):
                self.face(material,[pt(l,y,d),pt(r,y,d),pt(r,h,d),pt(l,h,d)])
            bays=round(math.dist(a,b)/.43)
            for j in range(3):
                y=.529+j*(top-.83)/2
                for k in range(bays):
                    l,r=(k+.16)/bays,(k+.84)/bays
                    strip(l,r,y,y+.201,.018,"mirror")
                    strip(l-.012,r+.012,y-.022,y,.025,"sill")
                    strip(l,r,y+.138,y+.146,.021,"steel")
                    strip((l+r)/2-.002,(l+r)/2+.002,y,y+.201,.023,"steel")
            strip(0,1,top-.083,top-.052,.013,"seam")
            strip(0,1,top-.052,top,.016,"sill")
        self.report["entryRevision"]=3
        self.report["museumGroundContact"]={"footing":MUSEUM_BASE,"apron":grade,
                                           "ramps":len(lanes),"pylons":4}
        self.report["estimatedDetails"].append("Museum foundation stones and service path grade transitions")
        self.report["estimatedDetails"].append("Museum forecourt step spacing, flanking windows, tree beds and trim")

    def museum_outer_stairs(self, pieces):
        if {key for key,_ in pieces} != self.MUSEUM_OUTER_IDS:
            raise ValueError("Expected all five v9 museum stair outlines")
        self.model.group="04 | Museum outer stairs"
        source=union_all([g for _,g in pieces])
        # Seal only the narrow rounding gap between the two western rings.
        # The source data, outside perimeter and central occupied area stay fixed.
        joint=LineString(self.MUSEUM_OUTER_WEST_JOINT).buffer(.06,cap_style="flat")
        perimeter=Polygon([(-4.15,-11.81),(3.15,-11.91),(3.05,-17.51),(-4.25,-17.36)])
        core=union_all([self.lookup[key][1] for key in
                        ("building-13038624022-0-0","building-10621357600-0-0")])
        filler=source.buffer(.04,join_style="mitre").buffer(-.04,join_style="mitre")
        filler=filler.intersection(joint).intersection(perimeter).difference(core)
        footprint=source.union(filler)
        # Offset a single outer perimeter so all five pieces agree on height.
        # Keep the mapped outer footprint, with a low rise estimated from the
        # front photographs and a separate treatment for the central podium.
        grade,going,rise,treads=.052,.055,.0085,14
        inner=footprint
        for j in range(treads):
            next_inner=footprint.intersection(perimeter.buffer(-(j+1)*going,join_style="mitre"))
            # Emit only the exposed riser toward the lower tread. Outer edges
            # against the unchanged building footprints are closed separately.
            height=grade+rise*(j+1)
            lower=-.006 if not j else height-rise
            ring=inner.difference(next_inner) if j<treads-1 else inner
            self.flat(ring,height,"wornstep")
            for p in polys(orient_polygons(inner,exterior_cw=True)):
                for edge in (p.exterior,*p.interiors):
                    for a,b in zip(edge.coords,edge.coords[1:]):
                        self.face("basalt",[(*a,lower),(*b,lower),(*b,height),(*a,height)])
            inner=next_inner
        self.report["museumOuterStairs"]={
            "partIds":sorted(self.MUSEUM_OUTER_IDS),
            "treads":treads,"going":going,"rise":rise,"grade":grade,
            "jointFillArea":round(footprint.area-source.area,6),
            "westJoint":self.MUSEUM_OUTER_WEST_JOINT,"crossings":self.MUSEUM_OUTER_CROSSINGS,
        }
        self.report["estimatedDetails"].append("Museum outer stair risers and nosing heights; v9 plan retained")

    def museum_forecourt_core(self):
        # The overhead trace distinguishes a central stone podium from the
        # surrounding steps. Model its courses, coping and recessed panels as
        # an exterior structure only. The 8.1 m tag belongs to the compound.
        self.model.group="04 | Science forecourt podium"
        # Join the two survey parts before insetting the cap. Separate insets
        # left a trench and an impossible double railing across the middle.
        g=union_all([self.lookup[key][1] for key in self.FORECOURT_CORE])
        top=.335
        self.solid(g,-.006,.184,"granite","stone")
        inner=g.buffer(-.045,join_style="mitre")
        self.solid(inner,.177,top-.014,"granite","stone")
        self.solid(g.buffer(-.026,join_style="mitre"),top-.018,top,"granitejoint","stone")
        self.solid(g.difference(g.buffer(-.02)),-.003,.079,"wornstep")
        # The red stone facing, fine joints and two horizontal rails are
        # visible from the square. Keep the raised centre free of portraits.
        for p in polys(inner):
            for a,b in zip(p.exterior.coords,list(p.exterior.coords)[1:]):
                line=LineString([a,b])
                n=max(1,round(line.length/.137))
                for j in range(1,n):
                    q=line.interpolate(j/n,normalized=True)
                    self.rod((q.x,q.y,.184),(q.x,q.y,top-.014),.0016,"granitejoint",4)
                for y in (.238,.291,top+.044,top+.091):
                    self.rod((*a,y),(*b,y),.0014 if y<top else .003,"granitejoint" if y<top else "steel",5)
                for j in range(0,n,2):
                    q=line.interpolate(j/n,normalized=True)
                    self.rod((q.x,q.y,top),(q.x,q.y,top+.093),.0032,"steel",5)
        # Omit the portrait sculpture. A low planted terrace preserves the
        # opening towards the colonnade without leaving a tall empty pedestal.
        for w,d,lo,hi,material in [
                (1.12,.97,top,.375,"granitejoint"),(1.04,.91,.375,.411,"granite"),
                (.94,.84,.411,.441,"limestone"),(.88,.78,.441,.449,"moss")]:
            self.block(-.55,-13.97,w,d,lo,hi,material)
        for i in range(-4,5):
            for j in range(-3,4):
                self.shrub(-.55+.095*i,-13.97+.1*j,.449,.069+.013*cos(i+j))
        for sign in (-1,1):
            for i in range(11):
                self.shrub(-.55+sign*(.67+i*.132),-13.49,top,.083+.018*cos(1.3*i))
        self.report["estimatedDetails"].append("Forecourt red stone courses, handrails and low planting in lieu of portrait sculpture")

    def chengdu_museum(self):
        from chengdu_museum import chengdu_museum
        chengdu_museum(self)

    def sichuan_library(self):
        """Two stone volumes, deep roof caps and a recessed glazed connector."""
        self.model.group="04 | Sichuan Library"
        _,envelope=self.lookup["building-4300592792-0-0"]
        towers=[self.lookup[key][1] for key in self.LIBRARY_TOWERS]
        foundation=union_all([envelope,*towers])
        self.solid(foundation,-.006,.124,"stone","limestone")
        bridge=LineString([p.centroid for p in towers]).buffer(1.19,cap_style="flat").intersection(foundation)
        self.solid(bridge,.12,2.59,"atrium","felt")
        for part in polys(bridge):
            for a,b in zip(part.exterior.coords,list(part.exterior.coords)[1:]):
                edge=LineString([a,b])
                for i in range(int(edge.length/.15)):
                    x,z=edge.interpolate((i+.5)*.15).coords[0]
                    self.block(x,z,.018,.03,.15,2.59,"steel")
        # Shared glass lobby faces the square across the road. The small
        # overlapping v9 parts here describe one doorway and stair assembly.
        cx=-23.66
        self.block(cx,-14.16,2.15,1.94,.122,2.59,"atrium")
        for i in range(-5,6):
            self.block(cx+i*.18,-13.18,.012,.024,.594,2.59,"ink")
        for j in range(11):
            self.block(cx,-13.18,1.94,.026,.591+j*.197,.602+j*.197,"ink")
        for j in range(14):
            self.block(cx,-12.32-j*.052,1.205,.053,.12,.124+.016*(j+1),"basalt","wornstep")
        self.block(cx,-13.101,1.46,.21,.12,.348,"basalt","stone")
        for side in (-1,1):
            for j in range(4):
                y=.14+.069*j
                x=cx+side*.602
                self.rod((x,-12.32-j*.221,y),(x,-12.32-j*.221,y+.099),.006,"steel")
            self.rod((x,-12.32,.239),(x,-12.983,.446),.008,"steel")
        for i in range(8):
            x=cx+(i-3.5)*.134
            self.block(x,-13.159,.127,.041,.348,.601,"mirror")
            self.block(x+.06,-13.126,.009,.024,.348,.601,"steel")
            self.block(x+.038*(-1 if i%2 else 1),-13.126,.005,.018,.432,.511,"steel")
        self.block(cx,-12.985,1.57,.47,.61,.638,"ink")
        self.block(cx,-12.75,1.57,.02,.629,.644,"steel")
        for g in towers:
            side=1 if g.centroid.x>cx else -1
            wall=g.buffer(-.22,join_style="mitre")
            wall=wall.intersection(box(cx+.936,-22,-17,-11) if side>0 else box(-30,-22,cx-.936,-11))
            self.solid(wall,.112,2.84,"limestone","shadow")
            for a,b in zip(wall.exterior.coords,list(wall.exterior.coords)[1:]):
                line=LineString([a,b])
                if line.length<.47:
                    continue
                az,bz=a[1],b[1]
                if abs(bz-az)>.70 and line.length>3.8:
                    continue
                dx,dz=(b[0]-a[0])/line.length,(b[1]-a[1])/line.length
                nx,nz=-dz,dx
                center=line.interpolate(.5,normalized=True)
                if wall.covers(Point(center.x+nx*.02,center.y+nz*.02)):
                    nx,nz=-nx,-nz
                def u(t,offset,y):
                    return a[0]+dx*t+nx*offset,a[1]+dz*t+nz*offset,y
                self.face("atrium",[u(0,.006,.236),u(line.length,.006,.236),u(line.length,.006,2.73),u(0,.006,2.73)])
                for k in range(1,7):
                    y=.21+k*.34
                    self.face("shadow",[u(0,.012,y),u(line.length,.012,y),u(line.length,.012,y+.032),u(0,.012,y+.032)])
                n=round(line.length/.165)
                for k in range(n):
                    t=(k+.5)*line.length/n
                    strip=Polygon([u(t+a,b,0)[:2] for a,b in ((-.021,.003),(.021,.003),(.021,.103),(-.021,.103))])
                    self.solid(strip,.158,2.82,"limestone")
            self.solid(wall.buffer(-.113,join_style="mitre"),2.835,3.18,"ink")
            for level in range(4):
                cap=g.buffer(.036+level*.096,join_style="mitre")
                y=2.925+.091*level
                self.solid(cap,y,y+.038,"ink","coal")
                self.flat(cap,y-.001,"ink")
                self.solid(cap.difference(cap.buffer(-.02)),y+.037,y+.047,"seam")
        self.report["sichuanLibraryExterior"]={"source":"v9 composite footprint and local library photos; elevation inferred",
            "towerFootprints":self.LIBRARY_TOWERS,"consolidatedOverlappingParts":len(self.LIBRARY_PARTS)}

    def plaza(self):
        self.model.group="05 | Tianfu Square"
        h=DECK_LEVEL
        disk=oval(0,.18,7.1,192)
        left=oval(-4.42,.18,3.18,144)
        right=oval(4.42,-.18,3.18,144)
        # Partition a single flush deck. The repeating stone joints are sampled
        # in the texture mip chain, with no separate radial triangles to shimmer.
        deck=self.square.difference(self.pit)
        # The two sweeps meet at the centre of the paired courts. Intersect
        # their common tangent with the outer disc, with no straight mid-line.
        arc=oval(-3.55,.145,3.55,192)
        reverse=oval(3.55,-.145,3.55,192)
        half=Polygon([(-10,.408),(10,-.408),(10,11),(-10,11)])
        dark=disk.intersection(half).union(reverse).difference(arc).intersection(deck)
        border=union_all([s.difference(s.buffer(-.035)) for s in (dark,disk,left,right)]).intersection(deck)
        regions={"plaza-border":border, "plaza-inlay":dark.difference(border).difference(left),
                 "stone":left.intersection(deck).difference(border)}
        regions["paving"]=deck.difference(union_all(list(regions.values())))
        assert abs(sum(g.area for g in regions.values())-deck.area)<1e-7
        north=self.north_access
        for key,shape in regions.items():
            self.flat(shape.difference(north.patch),h,key)
        self.report["plazaDeck"]={"height":h,"regions":len(regions),"area":round(deck.difference(north.patch).area,5),
                                  "radialGeometry":False,"surfaces":list(regions)}
        self.model.group="05 | Tianfu north access"
        for patch in north.plane_parts():
            for key,region in regions.items():
                self.flat(patch.intersection(region),north.height,key)
        self.report["plazaNorthAccess"]={"outline":list(north.patch.exterior.coords),
                                          "toe":NORTH_CURB,"run":NORTH_RUN,"clearWidth":NORTH_CORE*2}
        self.model.group="05 | Tianfu Square"
        x,z=4.42,-.18
        self.circle(x,z,2.692,-.79,-.618,"paving",128)
        self.rim(x,z,2.696,.021,-.62,.072,"redstone",128)
        self.rim(x,z,2.627,.036,-.612,-.191,"mirror",128)
        for r,y in [(2.605,-.18),(2.604,-.145),(2.615,.052),(2.63,.178)]:
            self.rim(x,z,r,.022,y,y+.017,"brass" if y<0 else "patina",128)
        for i in range(100):
            a=tau*i/100
            u,v=x+2.581*cos(a),z+2.581*sin(a)
            self.circle(u,v,.012,-.617,-.184,"steel",8)
            if not i%4:
                self.circle(u,v,.034,-.617,-.17,"sill",8)
            if not i%2:
                self.circle(x+2.62*cos(a),z+2.62*sin(a),.01,.056,.18,"rail",6)
        east_gallery(self,x,z)
        fountain(self,x,z,-.484,True)
        x,z=-4.42,.18
        self.circle(x,z,2.52,h,.083,"basalt",144)
        self.circle(x,z,2.475,.083,.102,"patina",144)
        self.circle(x,z,2.423,.102,.106,"pool",144)
        self.rim(x,z,2.49,.068,.097,.132,"basalt",144)
        self.rim(x,z,2.49,.069,.132,.143,"patina",144)
        self.rim(x,z,1.17,.038,.106,.145,"patina",96)
        self.circle(x,z,.335,.106,.145,"basalt")
        west_pool_edge(self,x,z)
        fountain(self,x,z,.145,False)
        medallion(self)
        for sign in (-1,1):
            for end in (-1,1):
                q=box(min(5.5*sign,9.65*sign),min(end*1.0,end*6.24),
                      max(5.5*sign,9.65*sign),max(end*1.0,end*6.24))
                q=q.difference(disk.buffer(.22)).difference(left.union(right).buffer(.14))
                self.solid(q,h,.133,"stone","moss")
                self.solid(q.difference(q.buffer(-.155)),.133,.172,"garden")
                self.band(q,.072,.175,"azalea")
                self.band(q.buffer(-.072),.061,.175,"ginkgo")
                # Keep planting on the actual curved perimeter.
                for panel in polys(q.buffer(-.088)):
                    path=panel.exterior
                    for i in range(round(path.length/.055)):
                        pt=path.interpolate(i*.055)
                        for k in range(3):
                            y=.178+.008*sin(2.41*i+k)
                            u,v=pt.x+.031*cos(1.42*i+2*k),pt.y+.03*sin(1.42*i+2*k)
                            self.face("ginkgo" if (k+i//15)%3 else "azalea",
                                [(u-.022,v,y),(u,v+.016,y+.014),(u+.022,v,y),(u,v-.018,y+.007)])
                # Bronze rail along the grass, with a round boss in each bay.
                z=end*6.23
                for j in range(26):
                    u=sign*(5.56+j*.157)
                    self.block(u,z,.009,.009,.14,.235,"patina")
                    if j!=25:
                        for y in (.182,.221):
                            self.block(u+sign*.0785,z,.157,.006,y,y+.004,"patina")
                        mid=u+sign*.0785
                        self.rod((mid,z-.006,.201),(mid,z+.006,.201),.016,"brass",12)
                        for d in (-1,1):
                            self.block(mid+.043*d,z,.006,.005,.182,.221,"patina")
                # The side of the grass bed is a stone retaining edge.
                row=8.085 if end>0 else -7.055
                depth=1.01 if end>0 else .67
                self.block(sign*6.35,row,8.5,depth,h,.122,"stone")
                self.block(sign*6.35,row,8.46,depth-.04,.122,.17,"garden","moss")
                # Break up both hedgerow edges into low staggered flower
                # heads. Keep openings and their navigation surfaces clear.
                for j in range(186):
                    u=sign*(2.16+j*.045)
                    for s in (-1,1):
                        for k in range(3):
                            x=u+.016*sin(j*4.83+k)
                            z=row+s*(depth*.5-.043-.036*k+.009*cos(j*1.392))
                            y=.173+.009*cos(j*2.65+k)
                            key="ginkgo" if (j//15+k)%5==0 else "azalea" if (j+k)%3 else "leaf"
                            self.face(key,[(x-.028,z,.17),(x,z+.022,y+.016),
                                           (x+.027,z,.17),(x,z-.02,y+.011)])
            for j in range(16):
                u=sign*(2.18+.51*j)
                self.block(u,-7.09,.49,.25,.17,.34,"glass")
                self.block(u,-7.09,.5,.273,.335,.353,"steel")
                self.block(u,-7.09,.025,.29,.124,.36,"rail")
            self.block(sign*12.585,.715,3.53,13.23,h,.125,"moss")
            for i in range(13):
                for offset in [11.55,13.35]:
                    self.tree(sign*offset,-5.35+i,self.rng.uniform(.88,1.34),.12)
            # Pedestrian crossings are part of the street mesh. Do not add
            # separate elevated white slabs in the plaza landmark chunk.
            for j in range(7):
                self.circle(sign*10.395,-5.6+j*1.84,.024,h,.8,"rail",10)
                self.circle(sign*10.395,-5.6+j*1.84,.062,.79,.827,"cotton",12)
        for b,g in self.lookup.values():
            if self.square.covers(g.representative_point()) and g.centroid.y>8:
                south_canopy(self,g,h)
        add_finishes(self,h)
        self.report["plazaMotifs"]="East twin dishes and split crescent canopies, single west bowl, convex centre"
        self.report["estimatedDetails"].append("R7 plaza fountain height, patinated metal, gallery roof, planting and lamp bays based on exterior photos")

    def tianfu_frontage(self, footprint, base, top, exposed, street_level=False):
        """Detail exterior elevations over the traced outline and existing height."""
        # A game elevation estimated from the local references and footprint
        # proportions. The same tint family is kept across the whole elevation.
        floor=.37
        count=min(48,max(1 if street_level else 2,round((top-base)/floor)))
        step=(top-base-.11)/count
        if step<.2:
            return None
        tall=top-base>2.8
        bays=0
        self.model.group="04 | Tianfu facade"
        for polygon in polys(orient_polygons(footprint, exterior_cw=True)):
            for (ax,az),(bx,bz) in zip(polygon.exterior.coords,polygon.exterior.coords[1:]):
                dx,dz=bx-ax,bz-az
                length=math.hypot(dx,dz)
                if length<.46:
                    continue
                if not exposed((ax+bx)/2-dz/length*.022,(az+bz)/2+dx/length*.022,top):
                    continue
                n=max(1,round(length/(.31 if tall else .37)))
                width=length/n
                bays+=n
                def panel(l,r,low,high,offset,mat):
                    def p(s,h):
                        return ax+dx*s-dz/length*offset, az+dz*s+dx/length*offset,h
                    self.face(mat,[p(l,low),p(r,low),p(r,high),p(l,high)])
                panel(.005,.995,base+.012,base+.098,.005,"basalt")
                panel(.005,.995,top-.105,top-.016,.008,"sill")
                # Use the actual street-facing edge and floor pitch. Keep all
                # reveals shallow in the narrow alleys used by the cycle route.
                lobby=street_level and length>=.78 and step>=.295
                if lobby:
                    y=base+step+.066
                    skin="bronze" if n%3==0 else "sash" if n%3==1 else "rail"
                    panel(.001,.999,base+.045,y,.008,skin)
                    panel(.005,.995,y-.046,y-.039,.012,"steel")
                    for j in range(n):
                        a,b=(j+.07)/n,(j+.93)/n
                        centre=(a+b)*.5
                        door=j==n//2 or (n>9 and j%7==2)
                        sill=base+(.049 if door else .087)
                        panel(a,b,sill,y-.056,.011,"atrium" if door else "smoke")
                        panel(centre-.004/length,centre+.004/length,sill,y-.056,.013,"steel")
                        if door:
                            for hand in (-.026,.026):
                                k=centre+hand/length
                                panel(k-.003/length,k+.003/length,sill+.068,sill+.151,.016,"brass")
                        else:
                            panel(a,b,sill-.018,sill,.013,"sill")
                        if j%3==0:
                            panel(j/n,(j+.055)/n,base+.041,y-.004,.018,"limestone")
                for j in range(n):
                    a,b=(j+.10)/n,(j+.90)/n
                    for i in range(1 if lobby else 0,count):
                        y=base+.085+i*step
                        low,high=y+step*(.16 if i==0 else .24),y+step*.87
                        panel(a,b,low,high,.0035,"mirror" if tall and (i+j)%4 else "laneglass")
                        center=(a+b)*.5
                        panel(center-.006/length,center+.006/length,low,high,.0051,"rail")
                        if not tall:
                            panel(a,b,low-.008,low+.006,.008,"sill")
                    if tall:
                        panel((j+.012)/n,(j+.105)/n,base+.098,top-.105,.0055,"sill")
                if width>=.22 and length>=.9:
                    y=base+.085+step
                    panel(.015,.985,y-.025,y+.011,.010,"steel" if tall else "sill")
        return bays

    def stadium(self):
        self.model.group="07 | Sports Centre"
        b,g=self.lookup["sports-center"]
        H=b["height"]["renderHeightM"]*self.u
        x,z=g.centroid.coords[0]
        n=304
        out=[g.exterior.interpolate(i/n,normalized=True).coords[0] for i in range(n)]
        inner=Polygon([(x+(a-x)*.638,z+(d-z)*.815) for a,d in out])
        def pt(i,t,y):
            a,d=out[i%n]
            return (a+(x-a)*.362*t,d+(z-d)*.185*t,H*y)
        # Pale infill visible in the supplied overhead reference, no historic football pitch.
        self.flat(g,.065,"stone")
        ring=g.buffer(.71)
        # Open the trim where the approach meets the public steps.
        cx=self.STADIUM_ENTRY_X
        gap=self.STADIUM_STEP_WIDTH/2
        self.flat(ring.difference(ring.buffer(-.2)).difference(box(cx-gap,-53.40,cx+gap,-51.65)),
                  .068,"limestone")
        self.band(inner.buffer(-.23),.36,.068,"dust")
        for j in range(8):
            s=inner.buffer(-.057*j)
            self.solid(s.difference(s.buffer(-.068)),.067,.48-.054*j,"floor" if j%2 else "basalt")
        for j in range(4):
            s=inner.buffer(-.48-.045*j)
            self.band(s,.017,.070,"gravel")
        profile=[(.69,.04),(.69,.315),(.27,.52),(.142,.54),(.142,.606),(.142,.62),(.142,.694),
                 (.167,.697),(.167,.741),(.142,.743),(.142,.858),(.142,.878),(.142,.893),
                 (-.053,.895),(-.053,.943),(.075,.953),(.864,1.024),(1,1.017),(1,.97),(.831,.953),
                 (.831,.73),(1.18,.29),(1.18,.16)]
        materials=["mirror","basalt","sill","cladding","sill","cladding","sill","frit",
                   "shadow","cladding","sill","sill","gravel","steel","rib","rib","seam","steel",
                   "shadow","ink","shutter","floor"]
        for j in range(n):
            for k,mat in enumerate(materials):
                a,c=profile[k:k+2]
                self.face(mat,[pt(j,*a),pt(j+1,*a),pt(j+1,*c),pt(j,*c)])
            self.rod(pt(j,.863,1.028),pt(j+1,.863,1.028),.026,"steel",5)
            self.rod(pt(j,-.053,.937),pt(j+1,-.053,.937),.012,"sill",5)
            self.rod(pt(j,.113,.711),pt(j,.113,.747),.022,"truss",4)
            self.rod(pt(j,.681,.035),pt(j,.681,.316),.016,"steel",4)
            for ring in (.16,.27):
                self.rod(pt(j,.68,ring),pt(j+1,.68,ring),.01,"steel",4)
            if j%4==0:
                self.stats["stadiumStruts"]+=1
                # Inclined supports turn vertical at the concourse. Keep the light slot visible.
                self.rod(pt(j,.56,.028),pt(j,.088,.542),.102,"truss",4,.085)
                self.rod(pt(j,.088,.526),pt(j,.088,.896),.088,"truss",4,.067)
                self.rod(pt(j,.57,.063),pt(j,.43,.248),.086,"cladding",4)
                self.rod(pt(j,.025,.948),pt(j,.872,1.037),.042,"porcelain",4)
                self.rod(pt(j,.008,.865),pt(j,.855,.977),.035,"steel",4)
                self.rod(pt(j,.51,.05),pt(j,.808,.507),.056,"basalt",4)
            else:
                self.rod(pt(j,.116,.966),pt(j,.85,1.032),.011,"seam",4)
            if j%19==0:
                self.rod(pt(j,.55,.037),pt(j,1.09,.037),.031,"seam",4)
        self.band(box(x-4.12,z-7.42,x+4.12,z+7.42),.027,.072,"floor")
        self.flat(box(x-.013,z-7.42,x+.013,z+7.42),.074,"seam")
        self.forecourt(g)
        self.report["stadium"]={"ribs":n//4,"roofHeightEstimateM":20,"openAreaFraction":round(inner.area/g.area,3)}

    def forecourt(self,outline):
        # Recessed bronze entrance and grasses from the south apron reference.
        # Exact gate span, planter outlines and lighting positions are interpretive.
        zone=box(7.65,-54.0,19.95,-43.49)
        self.clearings.append(zone)
        # The aerial trace shows a straight south walk west of the gate
        # centre, on one side of the planting beds. Keep its branch open.
        path=union_all([box(9.76,-51.50,10.86,-43.49),
                        box(9.76,-51.82,15.27,-50.73),
                        box(12.18,-50.73,13.52,-48.51)]).intersection(zone)
        self.solid(zone.difference(outline.union(path)),-.006,.026,"floor","paving")
        self.flat(path.difference(outline),.026,"stone")
        self.stadium_entry_portico()
        for x,z in ((9.42,-49.73),(8.94,-45.29),(11.16,-50.47),(15.02,-49.5),
                    (15.96,-47.79),(17.25,-50.74),(18.26,-47.89)):
            self.block(x,z,.042,.042,.024,.617,"rail")
            self.block(x,z,.074,.074,.022,.104,"basalt")
            self.block(x,z,.068,.068,.361,.55,"cotton")
            self.block(x,z,.08,.08,.552,.592,"rail")
            for dx in (-.033,.033):
                for dz in (-.033,.033):
                    self.block(x+dx,z+dz,.008,.008,.36,.57,"ink")
            self.block(x,z,.076,.076,.444,.454,"ink")
        rng=random.Random(91)
        beds=[(8.4,-47.98,.46,.39),(11.55,-48.37,.41,.86),(14.93,-46.5,1.53,.66),
              (17.13,-49.15,1.04,.54),(16.93,-46.76,.77,.36),(8.8,-50.93,.66,.32)]
        self.report["stadiumEntry"]["forecourt"]={
            "walk":list(path.exterior.coords),"beds":beds,
            "paving":[list(p.exterior.coords) for p in polys(zone.difference(outline))]}
        for x,z,w,d in beds:
            bed=scale_oval(x,z,w,d)
            self.solid(bed,.026,.048,"floor","moss")
            self.band(bed,.045,.05,"sill")
            for j in range(int(190*w*d)):
                a,r=rng.random()*tau,rng.uniform(.06,.88)**.5
                u,v=x+cos(a)*w*r,z+sin(a)*d*r
                h=rng.uniform(.088,.194)*(1.2-.52*r)
                for i in range(7):
                    b=i*tau/7+rng.random()
                    dx,dz=cos(b)*.043,sin(b)*.043
                    m=(u+dx*.41,v+dz*.41,.048+h*.6)
                    end=(u+1.2*dx,v+1.2*dz,.048+h)
                    self.face("reed" if i%3 else "ochre",[(u,v,.043),(m[0]+dz*.157,m[1]-dx*.157,m[2]),
                              end,(m[0]-dz*.157,m[1]+dx*.157,m[2])])
                    if i%4==0:
                        self.rod(end,(u+dx*1.8,v+dz*1.8,.102+h),.006,"plume",4,.001)

    def stadium_entry_portico(self):
        # Keep the rim intact. Build the exterior steps to a closed set of
        # doors, with a low continuous fascia tucked under the existing shell.
        x, width = self.STADIUM_ENTRY_X, self.STADIUM_STEP_WIDTH
        start, door = -51.91, -52.85
        going,rise,count=.095,.013,7
        base=.026
        landing=base+count*rise
        for j in range(count):
            z=start-j*going
            y=base+(j+1)*rise
            self.solid(box(x-width/2,z-going,x+width/2,z),-.006,y,"limestone","wornstep")
            self.block(x,z-.009,width-.012,.012,y,y+.001,"basalt")
        head=start-count*going
        self.solid(box(x-2.92,door-.40,x+2.92,head),-.006,landing,"limestone","paving")
        self.block(x,door-.13,5.62,.26,landing,.687,"mirror")
        self.block(x,door+.03,5.79,.31,.687,.742,"weathered")
        self.block(x,door+.192,5.82,.032,.704,.751,"sill")
        self.block(x,door+.175,5.79,.015,.685,.702,"rail")
        for side in (-1,1):
            px=x+side*2.60
            self.block(px,door+.03,.117,.23,-.006,.705,"weathered")
            self.block(px,door+.05,.143,.248,.091,.129,"basalt")
        # The structural bays span ~4.4 m. Fit human-scale paired leaves
        # between glazed sidelights, measured up from the finished landing.
        u=self.u
        head_y=landing+2.60*u
        bays,pitch=12,.43
        for j in range(bays+1):
            px=x+(j-bays/2)*pitch
            self.block(px,door+.006,.012,.016,landing,.687,"steel")
        for y in (head_y,.535):
            self.block(x,door+.005,5.61,.012,y,y+.012,"steel")
        for j in range(bays):
            px=x+(j-(bays-1)/2)*pitch
            self.block(px,door+.005,.420,.011,landing,landing+.16*u,"basalt")
            self.block(px,door+.011,2.32*u,.012,head_y-.012,head_y+.002,"rail")
            self.block(px,door+.008,.005,.010,landing,head_y-.012,"steel")
            for side in (-1,1):
                jamb=px+side*1.1*u
                self.block(jamb,door+.007,.009,.015,landing,head_y-.012,"steel")
                self.block(px+side*.55*u,door+.008,.099,.008,landing+.06*u,landing+.21*u,"steel")
                for h in (1.32,1.42):
                    self.block(px+side*1.09*u,door+.001,.197,.002,landing+h*u,landing+(h+.045)*u,"frit")
                a=px+side*.145*u
                self.rod((a,door+.014,landing+.75*u),(a,door+.014,landing+1.33*u),.0024,"steel",8)
                for h in (.8,1.28):
                    self.rod((a,door,landing+h*u),(a,door+.014,landing+h*u),.002,"steel")
        self.report["stadiumEntry"]={"centre":x,"width":width,"start":start,"door":door,
                                    "going":going,"rise":rise,"treads":count,"base":base,
                                    "navBounds":[x-width/2,door+.035,x+width/2,start],
                                    "sampleCeiling":.31,"approach":[x+pitch/2,start+.20],"pairedBays":bays}
        self.report["estimatedDetails"].append("Sports centre forecourt materials, south door divisions and step dimensions")

    def tree(self,x,z,size,base,*,terrain=True,rng=None):
        rng=rng or self.rng
        size*=rng.uniform(.79,1.13)
        group=self.model.group
        previous={key:len(vs) for (layer,key),(vs,_) in self.model.mesh.items() if layer==group}
        self.rod((x,z,base),(x+.05*size,z,base+.72*size),.058*size,"bark",6,.028*size)
        phase=rng.random()*tau
        color=rng.choice(["leaf","olive","jade","pine","garden","garden"])
        for j in range(6):
            angle=phase+j*tau/5
            u=x+cos(angle)*.267*size if j<5 else x
            v=z+sin(angle)*.267*size if j<5 else z
            y=base+size*(rng.uniform(.63,1.05) if j<5 else 1.19)
            r=size*rng.uniform(.223,.362)
            if j<5:
                self.rod((x+.02*size,z,base+.36*size),(u,v,y),.026*size,"bark",4,.007*size)
            # Overlapping alpha-tested botanical sprays break the silhouette in all viewing directions.
            for layer in range(11):
                t=angle+layer*2.4+rng.uniform(-.34,.34)
                a=Vector((cos(t),sin(t),0))
                b=Vector((-sin(t),cos(t),0))
                tilt=rng.uniform(-.8,1.51)
                m=Vector((u,v,y))+b*(rng.uniform(.32,.84)*r)+Vector((0,0,rng.uniform(-.74,.73)*r))
                q=Vector((0,0,sin(tilt)))-b*cos(tilt)
                scale=rng.uniform(.46,.79)
                self.face("spray",[tuple(m+(a*i+q*k)*r*scale) for i,k in [(-1,-1),(1,-1),(1,1),(-1,1)]])
            r*=.53
            prev=None
            for k,(h,factor) in enumerate([(-.91,.2),(-.33,.91),(.38,1),(.93,.43)]):
                pts=[]
                for t in range(7):
                    a=t*tau/7+angle+.335*k
                    rad=r*factor*rng.uniform(.77,1.21)
                    pts.append((u+cos(a)*rad,v-sin(a)*rad,y+r*(h+rng.uniform(-.2,.2))))
                if prev:
                    for i in range(7):
                        key="garden" if rng.random()<.45 else color
                        self.face(key,[prev[i-1],prev[i],pts[i],pts[i-1]])
                else:
                    self.face("pine",pts[::-1])
                prev=pts
            self.face("garden",pts)
        if not terrain:  # Raised roof gardens are anchored to their own planting beds.
            return
        self.model.roots.append((group,x,z,base,.057*size,[(vs,previous.get(key,0),len(vs))
            for (layer,key),(vs,_) in self.model.mesh.items() if layer==group and len(vs)>previous.get(key,0)]))

    def lantern(self,x,z,y,scale=1):
        if scale!=1:
            self.rod((x,z,y),(x,z,y-.034*scale),.004*scale,"rail",6)
            center=y-.068*scale
            for j in range(7):
                a,b=(j/7-.5)*pi,((j+1)/7-.5)*pi
                self.rod((x,z,center+.038*sin(a)*scale),(x,z,center+.038*sin(b)*scale),
                         (.019+.016*cos(a))*scale,"cerise",14,(.019+.016*cos(b))*scale)
            for t in (-1,1):
                self.circle(x,z,.015*scale,center+t*.038*scale,center+(t*.038+.007)*scale,"brass",12)
            self.rod((x,z,center-.038*scale),(x,z,center-.072*scale),.004*scale,"ochre",5)
            return
        self.rod((x,z,y),(x,z,y-.043),.003,"rail",5)
        y-=.082
        self.circle(x,z,.024,y-.05,y+.049,"brass",10)
        for j in range(6):
            a,b=(j-3)*pi/6,(j-2)*pi/6
            self.rod((x,z,y+.043*sin(a)),(x,z,y+.043*sin(b)),
                     .021+.016*cos(a),"cerise",12,.021+.016*cos(b))
        self.circle(x,z,.005,y-.082,y-.045,"ochre",6)

    def lettering(self,name,position,material,reverse=False):
        for i,glyph in enumerate(json.loads((self.files/(name+".json")).read_bytes())):
            poly=Polygon()
            for ring in glyph:
                poly=poly.symmetric_difference(Polygon(ring).buffer(0))
            for p in polys(poly):
                for tri in constrained_delaunay_triangles(p).geoms:
                    coords=list(tri.exterior.coords)[:-1]
                    if reverse:
                        coords.reverse()
                    self.face(material,[position(x+i,y) for x,y in coords])

    def eaves(self,p,center,wide,base,rise,depth,lift,tiles,outer,inner):
        # A shallow, concave tile slope with pitched sides and a lifted ridge.
        def surface(t,v,offset=0):
            sweep=abs(t*2)**4
            half=outer if v>=0 else -inner
            grade=abs(v)/half
            return p(center+t*wide,v,base+rise*max(0,1-grade)**1.38+lift*sweep*(.65+.35*grade)+offset)
        steps=max(16,tiles)
        for i in range(steps):
            l,r=i/steps-.5,(i+1)/steps-.5
            for edge in (inner,outer):
                slopes=[0,edge*.33,edge*.70,edge]
                for a,b in zip(slopes,slopes[1:]):
                    pts=[surface(l,a),surface(r,a),surface(r,b),surface(l,b)]
                    self.face("tiles",pts if edge<0 else pts[::-1])
                pts=[surface(l,edge),surface(r,edge),surface(r,edge,-depth*.40),surface(l,edge,-depth*.40)]
                self.face("darkwood",pts)
                self.rod(surface(l,edge,.003),surface(r,edge,.003),.004,"coal",5)
            self.rod(surface(l,0,.007),surface(r,0,.007),.009,"coal",6)
        for j in range(tiles+1):
            t=j/tiles-.5
            for edge in (inner,outer):
                slopes=[0,edge*.36,edge*.75,edge,edge*1.015]
                for a,b in zip(slopes,slopes[1:]):
                    self.rod(surface(t,a,.004),surface(t,b,.004),.0035,"tiles",5)
        for t in (-.5,.5):
            for edge in (inner,outer):
                self.rod(surface(t,0,-.004),surface(t,edge,-.004),.006,"coal",6)

    def courtyard(self,g,top,alley,building_id=None):
        """Clip each range and transverse wing to its polygon. No displacement of street walls."""
        for piece in polys(g):
            rect=list(piece.minimum_rotated_rectangle.exterior.coords)
            p,q=max(zip(rect,rect[1:]),key=lambda r:math.dist(*r))
            theta=math.degrees(math.atan2(q[1]-p[1],q[0]-p[0]))
            c=piece.centroid
            local=rotate(piece,-theta,origin=c)
            x0,z0,x1,z1=local.bounds
            w,d=x1-x0,z1-z0
            wall=top-min(.235,top*.325)
            def world(a):
                return rotate(a,theta,origin=c)
            def xyz(x,z,h):
                t=math.radians(theta)
                return c.x+(x-c.x)*cos(t)-(z-c.y)*sin(t),c.y+(x-c.x)*sin(t)+(z-c.y)*cos(t),h
            openings=[]
            if w>2.01 and d>1.65:
                bays=2 if w>4.55 and d>2.65 else 1
                for j in range(bays):
                    mid=x0+w*(j+.48)/bays
                    win=box(mid-.176*w/bays,z0+.3*d,mid+.176*w/bays,z1-.3*d)
                    if local.buffer(-.265).contains(win):
                        openings.append(win)
                        local=local.difference(win)
                        self.flat(world(win),.033,"path")
                        self.stats["courts"]+=1
                        self.report["courtyards"]+=1
                        if min(.35*w/bays,.4*d)>.83:
                            tx,tz,_=xyz(mid-.066*w/bays,z0+.44*d,0)
                            self.tree(tx,tz,.667,.034)
            facade=None
            footprint=world(local)
            if alley and building_id in FRONTAGES and piece.distance(Point(FRONTAGES[building_id][1]))<.01:
                facade=Frontage(self,footprint,building_id,wall)
                edge=LineString(facade.edge)
                if edge.distance(Point(FRONTAGES[building_id][1]))>.012:
                    raise ValueError(f"Cannot locate registered footprint edge for {building_id}")
                self.report["streetFrontages"].append({"id":building_id,"type":facade.style,
                                                       "recess":facade.recess if facade.is_entry else 0})
            def recessed(body):
                return body.difference(facade.cut) if facade and facade.is_entry else body
            self.solid(recessed(footprint),.004,wall,"coalbrick","ink")
            self.solid(recessed(world(local.buffer(.021,join_style="mitre"))),.005,.114,"coalbrick")
            self.solid(recessed(world(local.buffer(.025,join_style="mitre"))),.111,.12,"stone")
            self.solid(world(local.buffer(.062,join_style="mitre")),wall-.025,wall+.006,"timber")
            edges=[]
            for ring in (local.exterior,*local.interiors):
                for a,b in zip(ring.coords,list(ring.coords)[1:]):
                    length=math.dist(a,b)
                    if length<.41:
                        continue
                    A,B=world(LineString([a,b])).coords
                    dx,dz=(B[0]-A[0])/length,(B[1]-A[1])/length
                    nx,nz=-dz,dx
                    midx,midz=(A[0]+B[0])/2,(A[1]+B[1])/2
                    if world(local).contains(Point(midx+nx*.02,midz+nz*.02)):
                        nx,nz=-nx,-nz
                    edges.append((A,dx,dz,nx,nz,length))
            for a,dx,dz,nx,nz,length in edges:
                def localpt(u,v,h):
                    return a[0]+dx*u+nx*v,a[1]+dz*u+nz*v,h
                def panel(lo,hi,b,t,depth,key):
                    self.face(key,[localpt(lo,depth,b),localpt(hi,depth,b),localpt(hi,depth,t),localpt(lo,depth,t)])
                if facade and math.dist(a,facade.edge[0])<.0001 and math.isclose(length,facade.length,abs_tol=.0001):
                    facade.build()
                    if facade.is_entry:
                        # Aim between the raised door battens, at the panel itself.
                        u=facade.mid+facade.half*.37
                        self.report["streetProbes"]["doorDepths"].append(
                            {"id":building_id,"ray":[facade.pt(u,.096,.26),facade.pt(u,-.079,.26)],
                             "depth":facade.recess})
                    if building_id=="building-66051970-0-1445":
                        self.near_views["stone-gate"]=(facade.pt(facade.mid+.386,.86,.202),
                                                        facade.pt(facade.mid,0,.316),24)
                    continue
                bays=max(1,round(length/.362))
                bay=length/bays
                for i in range(bays):
                    mid=(i+.5)*bay
                    # Place one recessed timber door within the central bay.
                    door=i==bays//2 and length>.88
                    low=.097 if door else .159
                    high=min(wall-.036,.361)
                    for u in [mid-bay*.456,mid+bay*.456]:
                        self.rod(localpt(u,.013,.081),localpt(u,.013,wall+.021),.014,"timber",6)
                    if not door and (i+1)%4==0:
                        continue
                    half=min(.132,bay*.362)
                    panel(mid-half,mid+half,low,high,.006,"cedarwood" if door else "mirror")
                    for f in range(-3,4):
                        center=mid+f*half/3
                        panel(center-.004,center+.004,low,high,.009,"lacquer")
                    for v in [low,low+.022,high-.073,high-.037,high]:
                        panel(mid-half,mid+half,v,v+.007,.012,"sash")
                    if wall>.425:
                        panel(mid-half,mid+half,.38,wall-.02,.004,"timber")
                        for j in range(-4,5):
                            center=mid+half*j/5
                            panel(center-.006,center+.006,.385,wall-.023,.009,"shutter")
                    if door:
                        for step in range(3):
                            wstep=.147-step*.033
                            base=Polygon([localpt(mid+u,v,0)[:2] for u,v in
                                [(-.161,0),(.161,0),(.161,wstep),(-.161,wstep)]])
                            self.solid(base,.021,.067+step*.018,"basalt","stone")
                        for r in (-1,1):
                            j=mid+r*half
                            self.rod(localpt(j,.03,.085),localpt(j,.03,high+.042),.021,"cedarwood",8)
                            self.rod(localpt(j,.0,high),localpt(j,.105,high+.038),.015,"timber",4)
                        self.rod(localpt(mid-half-.06,.093,high+.04),localpt(mid+half+.06,.093,high+.04),.024,"coal",4)
                        self.face("tiles",[localpt(mid+half*s,v,t) for s,v,t in
                                  [(-1.46,.0,high+.102),(1.46,.0,high+.102),(1.46,.126,high+.05),(-1.46,.126,high+.05)]])
                        if alley and length>1.26:
                            for side in (-1,1):
                                self.lantern(*localpt(mid+side*half,.079,high+.053),scale=.75 if alley else 1)
                                self.rod(localpt(mid+side*.021,.021,.203),localpt(mid+side*.021,.021,.251),.005,"brass",8)
                            panel(mid-.112,mid+.112,high-.037,high+.015,.033,"ink")
                            panel(mid-.112,mid+.112,high-.037,high-.034,.036,"brass")
                            px,pz,_=localpt(mid+half+.132,.102,0)
                            self.rod((px,pz,.03),(px,pz,.138),.051,"floor",12,.073)
                            self.circle(px,pz,.076,.134,.146,"stone",12)
                            self.shrub(px,pz,.154,.088)
                    elif i%3==1:
                        panel(mid-half+.008,mid+half-.008,low+.03,high-.006,.007,"amber")
                    if i%2==0:
                        self.rod(localpt(mid-.101,.041,.024),localpt(mid+.101,.041,.024),.019,"basalt",5)
            # Cross wings flank the courtyard. Vary runs at the smaller eaves, retain the primary ridge.
            ranges=[]
            if openings:
                front,back=openings[0].bounds[1::2]
                ranges=[(x0,z0,x1,front,False),(x0,back,x1,z1,False)]
                left=x0
                for op in openings:
                    ranges.append((left,front,op.bounds[0],back,True))
                    left=op.bounds[2]
                ranges.append((left,front,x1,back,True))
            else:
                count=max(1,math.ceil(d/1.68))
                ranges=[(x0,z0+i*d/count,x1,z0+(i+1)*d/count,False) for i in range(count)]
            for a,b,m,n,cross in ranges:
                tile=local.intersection(box(a-.0002,b-.0002,m+.0002,n+.0002)).buffer(.066,join_style="mitre")
                if cross:
                    tile=rotate(tile,90,origin=c)
                if tile.is_empty:
                    continue
                def roofpos(x,z,h):
                    return xyz(c.x+z-c.y,c.y-x+c.x,h) if cross else xyz(x,z,h)
                a,b,m,n=tile.bounds
                mid=(n+b)/2
                peak=top-.064 if cross else top
                def roofh(x,z):
                    ratio=min(1,abs(z-mid)/max(.001,(n-b)*.5))
                    lift=max(0,1-min(x-a,m-x)/.26)**2
                    return wall+.012+(peak-wall-.012)*(1-ratio)**1.38+lift*(.018+.02*ratio)
                for k in range(8):
                    lo,hi=b+(n-b)*k/8,b+(n-b)*(k+1)/8
                    strip=tile.intersection(box(a-.01,lo,m+.01,hi))
                    for sub in polys(strip):
                        for tri in constrained_delaunay_triangles(sub).geoms:
                            coords=list(tri.exterior.coords)[:-1]
                            if tri.exterior.is_ccw:
                                coords.reverse()
                            self.face("tiles",[roofpos(x,z,roofh(x,z)) for x,z in coords])
                        for ring in (sub.exterior,*sub.interiors):
                            for (u,v),(r,t) in zip(ring.coords,list(ring.coords)[1:]):
                                if abs(v-t)>.00001:
                                    self.face("coalbrick",[roofpos(u,v,wall),roofpos(r,t,wall),
                                                          roofpos(r,t,roofh(r,t)),roofpos(u,v,roofh(u,v))])
                for off in (b+.009,mid,n-.009):
                    line=LineString([(a-.01,off),(m+.01,off)]).intersection(tile)
                    for span in (line.geoms if hasattr(line,"geoms") else [line]):
                        if span.length<.09:
                            continue
                        l,r=span.bounds[0],span.bounds[2]
                        for frac,frac2 in [(0,.09),(.09,.91),(.91,1)]:
                            def pt(f):
                                x=l+(r-l)*f
                                return roofpos(x,off,roofh(x,off)+(.026 if f in (0,1) else .001))
                            self.rod(pt(frac),pt(frac2),.025 if off==mid else .013,"coal",7)
                self.report["ridges"]+=1

    def footbridge(self,line):
        self.stats["arches"]+=1
        a,b=line.coords[0],line.coords[-1]
        dx,dz=b[0]-a[0],b[1]-a[1]
        span=math.hypot(dx,dz)
        def pt(t,v,h):
            return (a[0]+dx*t+dz*v/span,a[1]+dz*t-dx*v/span,.063+.281*sin(pi*t)+h)
        for j in range(20):
            t,u=j/20,(j+1)/20
            for v in (-.169,.169):
                self.face("limestone",[pt(t,v,0),pt(u,v,0),pt(u,v,-.094),pt(t,v,-.094)])
                for h in (.046,.113):
                    self.rod(pt(t,v,h),pt(u,v,h),.009,"stone",4)
                if j%2==0:
                    self.rod(pt(t,v,-.027),pt(t,v,.141),.017,"limestone",4)
            self.face("stone" if j%2 else "dust",[pt(t,-.17,0),pt(t,.17,0),pt(u,.17,0),pt(u,-.17,0)])

    def shrub(self,x,z,y,r):
        for i in range(5):
            a=i*2.39
            u,v=r*cos(a),r*sin(a)
            self.face("spray",[(x-u,z-v,y-.04),(x+u,z+v,y-.04),(x+u-.38*v,z+v+.38*u,y+1.4*r),
                       (x-u-.38*v,z-v+.38*u,y+1.4*r)])

    def lake(self,avoid,tea_path,water):
        x,z=-68.87,7.884
        self.clearings.extend([box(-71,6.63,-66.08,9.945),box(-72.48,9.4,-70.75,13.4),
                               box(-65.88,8.2,-62.37,11.47),box(-64.5,14,-61.6,17.3)])
        apron=tea_gate(self,tea_path)
        self.clearings.append(apron.buffer(.12))
        terrace=Polygon([(-68.65,7.54),(-66.11,7.87),(-66.20,9.34),(-68.59,8.57)]).difference(water)
        self.solid(terrace,.002,.044,"stone","path")
        aisle=tea_path.buffer(.21)
        furniture=[]
        for j in range(4):
            for k in range(11):
                u=x+.39+.212*k
                v=z-.397+.244*j+.071*k+self.rng.uniform(-.026,.026)
                seat=Point(u,v).buffer(.139)
                if not terrace.buffer(-.021).covers(seat) or seat.intersects(aisle):
                    continue
                if len(avoid.query(seat,predicate="intersects")) or any(seat.centroid.distance(pt)<.223 for pt in furniture):
                    continue
                tea_table(self,u,v,self.rng.uniform(-.3,.3)+(j%2)*1.50)
                furniture.append(seat.centroid)
                self.report["teaSets"]+=1
        for u,v in [(-68.09,7.83),(-67.10,8.13),(-66.38,8.59)]:
            self.circle(u,v,.011,.046,.385,"timber",8)
            self.circle(u,v,.041,.047,.063,"basalt",12)
            for k in range(12):
                a,b=k*tau/12,(k+1)*tau/12
                p=(u+.27*cos(a),v+.27*sin(a),.284)
                q=(u+.27*cos(b),v+.27*sin(b),.284)
                self.face("cotton",[(u,v,.384),p,q])
                self.rod((u,v,.382),p,.003,"sand",4)
                self.face("sand",[p,q,(*q[:2],.265),(*p[:2],.265)])
        for j in range(49):
            xx,zz=-71.65+j*.127,8.02+j*.049
            _, bank=nearest_points(Point(xx,zz),water.boundary)
            u,v=bank.x,bank.y
            if j%7<4:
                # Coarse sandstone facing is drawn along the plan edge, close to the water.
                self.rod((u-.052,v-.011,.038),(u+.045,v+.015,.043),
                         self.rng.uniform(.023,.044),"wornstep",7,.034)
            if j%3==0 and not len(avoid.query(Point(u,v-.13),predicate="dwithin",distance=.06)):
                self.block(u,v-.13,.045,.046,.051,.151,"stone")
                self.rod((u,v-.13,.133),(u+.314,v-.010,.133),.006,"rail",5)
            cx,cz=u,v-.091
            if j%5==0 and not len(avoid.query(Point(cx,cz),predicate="dwithin",distance=.06)):
                self.shrub(cx,cz,.068,self.rng.uniform(.041,.083))
        for u,v in [(-71.56,7.11),(-69.55,7.681),(-66.36,7.53),(-65.7,8.81)]:
            self.tree(u,v,.87,.035)
        # Rowing boats on the western bank visible in the private plan.
        for i in range(7):
            a=-71.54+.078*sin(i*.74)
            b=10.62+i*.183
            self.block(a-.29,b,.106,.19,.042,.09,"timber")
            hull=scale_oval(a,b,.179,.072)
            self.solid(hull,.042,.083,["canoe","teal","ochre","sill"][i%4])
            self.flat(hull.buffer(-.018),.085,"basalt")
            for u in (-.092,.004,.086):
                self.block(a+u,b,.044,.106,.086,.092,"cotton")
            self.stats["lakeBoats"]+=1
        for k in range(25):
            for j in range(2):
                x=-70.46+k*.176+j*.055
                z=6.93+j*.076+.048*k
                if len(avoid.query(Point(x,z),predicate="dwithin",distance=.12)):
                    continue
                size=self.rng.uniform(.033,.072)
                if (k+j)%4==0:
                    self.circle(x,z,.019,.047,.077,"petal" if k%2 else "lavender",7)
                self.shrub(x,z,.067,size)


def scale_oval(x,z,a,b):
    return Polygon([(x+a*cos(j*tau/24),z+b*sin(j*tau/24)) for j in range(24)])
