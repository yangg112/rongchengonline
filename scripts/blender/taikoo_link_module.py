"""Standalone, non-collision IFS -> Taikoo Li facade module.

Import this from a Blender build after ``read_factory_settings``::

    from taikoo_link_module import build, validate
    audit = build(collection, root=ROOT)
    validate(audit)

It reads the locked v9 building outlines only. No private image or reference
directory is touched. The caller owns GLB export and collection integration.
"""
from __future__ import annotations
import json, math
from pathlib import Path
import bpy

UNIT = .097335563
ROUTE = ((134.55,28.77),(139.2,29.25),(145.1,31.0),(151.0,34.0),(156.8,37.1),(162.0,40.15),(168.0,43.03))
ROAD_WIDTH, SIDEWALK_WIDTH, RADIUS = 1.28, .58, 6.2
PALETTE = {"asphalt":"40464a","sidewalk":"bdb8ae","curb":"807e79","warm_wall":"c9c2b5","grey_tile":"555d61","glass":"596f74","glass_light":"839b9a","warm":"c49a6c","roadpaint":"e6e0d4","tree_trunk":"665442","tree_leaf":"6c806b"}

def _v(x,z,y): return (float(x),float(-z),float(y))
def _segments(): return list(zip(ROUTE,ROUTE[1:]))
def _near(x,z):
    best=(1e9,None)
    for i,(a,b) in enumerate(_segments()):
        dx,dz=b[0]-a[0],b[1]-a[1]; q=dx*dx+dz*dz; t=max(0,min(1,((x-a[0])*dx+(z-a[1])*dz)/q)); p=(a[0]+t*dx,a[1]+t*dz); d=math.dist((x,z),p)
        if d<best[0]:best=(d,i)
    return best
def _mats():
    out={}
    for n,h in PALETTE.items():
        m=bpy.data.materials.get("TaikooLink/"+n) or bpy.data.materials.new("TaikooLink/"+n);m.use_nodes=True;m.use_fake_user=True;c=tuple(int(h[i:i+2],16)/255 for i in (0,2,4))+(1,);m.diffuse_color=c;b=m.node_tree.nodes.get("Principled BSDF");b.inputs["Base Color"].default_value=c;b.inputs["Roughness"].default_value=.25 if "glass" in n else .82;b.inputs["Metallic"].default_value=.32 if "glass" in n else 0;out[n]=m
    return out
def _mesh(col,mats,name,verts,faces,key):
    me=bpy.data.meshes.new(name+" mesh");me.from_pydata(verts,[],faces);me.materials.append(mats[key]);me.update();ob=bpy.data.objects.new(name,me);col.objects.link(ob);return ob
def _prism(col,mats,name,pts,bot,top,key):
    p=[(float(x),float(z)) for x,z in pts];n=len(p)
    if n<3:return None
    v=[_v(x,z,bot) for x,z in p]+[_v(x,z,top) for x,z in p];f=[tuple(range(n-1,-1,-1)),tuple(range(n,2*n))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)];return _mesh(col,mats,name,v,f,key)
def _ribbon(width):
    left=[];right=[]
    for i,(x,z) in enumerate(ROUTE):
        if i==0:dx,dz=ROUTE[1][0]-x,ROUTE[1][1]-z
        elif i==len(ROUTE)-1:dx,dz=x-ROUTE[i-1][0],z-ROUTE[i-1][1]
        else:dx,dz=ROUTE[i+1][0]-ROUTE[i-1][0],ROUTE[i+1][1]-ROUTE[i-1][1]
        l=math.hypot(dx,dz);nx,nz=-dz/l,dx/l;left.append((x+nx*width,z+nz*width));right.append((x-nx*width,z-nz*width))
    return left+right[::-1]
def _selected(data):
    out=[]
    for f in sorted(data.glob("buildings-*.json")):
        for it in json.loads(f.read_bytes()):
            p=it.get("outline") or []
            if len(p)<3:continue
            cx=sum(x for x,z in p)/len(p);cz=sum(z for x,z in p)/len(p);area=abs(sum(p[i][0]*p[(i+1)%len(p)][1]-p[(i+1)%len(p)][0]*p[i][1] for i in range(len(p)))/2);d=_near(cx,cz)[0]
            if d<=RADIUS and 132<=cx<=170 and 25<=cz<=49 and area>=.5:out.append((d,-area,it))
    out.sort(key=lambda x:(x[0],x[1]));return [x[2] for x in out[:30]]
def _edge(p):
    es=list(zip(p,p[1:]+p[:1]));return min(es,key=lambda e:_near((e[0][0]+e[1][0])/2,(e[0][1]+e[1][1])/2)[0])
def _windows(col,mats,name,e,bot,top):
    (ax,az),(bx,bz)=e;dx,dz=bx-ax,bz-az;l=math.hypot(dx,dz)
    if l<.18:return 0
    n=max(2,min(8,round(l/.42)));nx,nz=-dz/l,dx/l
    for i in range(n):
        a=(i+.14)/n;b=(i+.86)/n;x0,z0=ax+dx*a+nx*.015,az+dz*a+nz*.015;x1,z1=ax+dx*b+nx*.015,az+dz*b+nz*.015
        _mesh(col,mats,f"{name} window {i+1}",[_v(x0,z0,bot),_v(x1,z1,bot),_v(x1,z1,top),_v(x0,z0,top)],[(0,1,2,3)],"warm" if i%3==0 else "glass_light")
    return n
def _roof(col,mats,name,p,top):
    xs=[x for x,z in p];zs=[z for x,z in p];x0,x1,z0,z1=min(xs),max(xs),min(zs),max(zs)
    if x1-x0>=z1-z0: r=(z0+z1)/2;v=[_v(x0,z0,top),_v(x1,z0,top),_v(x1,z1,top),_v(x0,z1,top),_v(x0,r,top+.55),_v(x1,r,top+.55)];f=[(0,1,5,4),(3,2,5,4),(0,4,5,1),(3,2,5,4)]
    else:r=(x0+x1)/2;v=[_v(x0,z0,top),_v(x1,z0,top),_v(x1,z1,top),_v(x0,z1,top),_v(r,z0,top+.55),_v(r,z1,top+.55)];f=[(0,1,4),(3,2,5),(0,3,5,4),(1,2,5,4)]
    _mesh(col,mats,name+" grey-tile roof",v,f,"grey_tile")
def build(collection,*,root:Path,include_street_furniture=False):
    data=Path(root)/"data/processed/chengdu-core-v9";m=_mats();audit={"revision":1,"route":"成都国金中心 → 太古里","coordinateSystem":"v9 game X east, Z south, Y up","unit":UNIT,"source":"data/processed/chengdu-core-v9/buildings-*.json","privateReferenceUsed":False,"heightDisclaimer":"renderHeightM is tagged/level/footprint estimate, not surveyed height.","routePoints":[list(p) for p in ROUTE],"routeGameUnits":round(sum(math.dist(a,b) for a,b in _segments()),3),"sidewalkSegments":0,"buildings":[],"streetFurniture":0,"collisionAdded":False}
    _prism(collection,m,"mapped carriageway",_ribbon(ROAD_WIDTH/2),.002,.02,"asphalt")
    for side,label in ((1,"east"),(-1,"west")):
        for i,(a,b) in enumerate(_segments()):
            dx,dz=b[0]-a[0],b[1]-a[1];l=math.hypot(dx,dz);nx,nz=-dz/l,dx/l;near=ROAD_WIDTH/2+.025;far=near+SIDEWALK_WIDTH
            _prism(collection,m,f"{label} sidewalk {i+1}",[(a[0]+nx*near*side,a[1]+nz*near*side),(b[0]+nx*near*side,b[1]+nz*near*side),(b[0]+nx*far*side,b[1]+nz*far*side),(a[0]+nx*far*side,a[1]+nz*far*side)],.027,.045,"sidewalk");audit["sidewalkSegments"]+=1
    for it in _selected(data):
        p=it["outline"];h=max(.68,min(4.5,float(it.get("height",{}).get("renderHeightM",10))*UNIT));low=h<=1.45;_prism(collection,m,it["id"]+" footprint",p,.025,h,"warm_wall" if low else "glass");wins=_windows(collection,m,it["id"],_edge(p),.27,min(h-.13,1.22));
        if low:_roof(collection,m,it["id"],p,h)
        audit["buildings"].append({"id":it["id"],"center":[round(sum(x for x,z in p)/len(p),3),round(sum(z for x,z in p)/len(p),3)],"heightGame":round(h,4),"windows":wins,"heightEvidence":it.get("height",{}).get("evidence","estimated")})
    if include_street_furniture:
        for i,(a,b) in enumerate(_segments()):
            dx,dz=b[0]-a[0],b[1]-a[1];l=math.hypot(dx,dz);nx,nz=-dz/l,dx/l
            for side in (-1,1):
                for frac in (.32,.70):
                    x,z=a[0]+dx*frac+nx*side*1.06,a[1]+dz*frac+nz*side*1.06;bpy.ops.mesh.primitive_cylinder_add(vertices=8,radius=.045,depth=.34,location=_v(x,z,.25));o=bpy.context.object;o.name=f"Taikoo link tree {i}-{side}-{frac}";o.data.materials.append(m["tree_trunk"]);collection.objects.link(o);bpy.context.collection.objects.unlink(o);audit["streetFurniture"]+=1
    return audit
def validate(audit):
    if audit.get("privateReferenceUsed") or not audit.get("buildings") or audit["routeGameUnits"]<=30:raise ValueError("Taikoo link audit failed")
    return {"pass":True,"buildingCount":len(audit["buildings"]),"sidewalkSegments":audit["sidewalkSegments"],"routeGameUnits":audit["routeGameUnits"],"collisionAdded":audit["collisionAdded"],"heightDisclaimer":audit["heightDisclaimer"]}
