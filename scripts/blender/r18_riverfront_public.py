from __future__ import annotations

import json
from pathlib import Path
from math import hypot
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[2]
RIVER_FILE = ROOT / "data/processed/chengdu-core-v9/rivers.json"
LAYER = "04 | Riverfront r18 facade"


def _poly_strip(points, offset, width):
    """Return a shallow bank strip around a centerline, game X/Z plane."""
    out=[]
    for i,(x,z) in enumerate(points):
        if i == 0: tx,tz = points[1][0]-x, points[1][1]-z
        elif i == len(points)-1: tx,tz = x-points[i-1][0], z-points[i-1][1]
        else: tx,tz = points[i+1][0]-points[i-1][0], points[i+1][1]-points[i-1][1]
        length=max(1e-6,hypot(tx,tz)); nx,nz=-tz/length,tx/length
        out.append((x+nx*offset,z+nz*offset))
    ring=[]
    for p in out:
        ring.append((p[0]-nx*width*.5,p[1]-nz*width*.5))
    # Recompute the opposite edge in reverse to keep a valid strip.
    other=[]
    for i,(x,z) in enumerate(points):
        if i == 0: tx,tz = points[1][0]-x, points[1][1]-z
        elif i == len(points)-1: tx,tz = x-points[i-1][0], z-points[i-1][1]
        else: tx,tz = points[i+1][0]-points[i-1][0], points[i+1][1]-points[i-1][1]
        length=max(1e-6,hypot(tx,tz)); nx,nz=-tz/length,tx/length
        other.append((x+nx*(offset+width),z+nz*(offset+width)))
    return Polygon(out + other[::-1])


def _sample_bank(points, offset, step=3.9):
    rows=[]
    for i in range(len(points)-1):
        x0,z0=points[i]; x1,z1=points[i+1]
        dx,dz=x1-x0,z1-z0; length=hypot(dx,dz)
        if length <= 0.1: continue
        nx,nz=-dz/length,dx/length
        count=max(1,int(length/step))
        for j in range(count+1):
            t=j/count
            x=x0+dx*t+nx*offset; z=z0+dz*t+nz*offset
            rows.append((x,z,nx,nz))
    return rows


def build_riverfront_public(a):
    """Add a restrained north-bank promenade layer without changing nav/water."""
    rivers=json.loads(RIVER_FILE.read_text(encoding="utf-8"))
    downstream=next(r for r in rivers if r.get("id")=="downstream")
    # The first downstream bend is the fixed riverfront window used by r18.
    points=[tuple(p) for p in downstream["centerline"] if 169 <= p[0] <= 231 and 162 <= p[1] <= 208]
    if len(points)<3:
        a.report["r18RiverfrontPublic"]={"revision":"r18.3","status":"no corridor points"}
        return
    old=a.model.group; a.model.group=LAYER
    # North-bank promenade sits beyond the water edge and remains decorative.
    bank_offset=-5.15
    posts=_sample_bank(points,bank_offset,3.8)
    rail_rows=[]
    for x,z,nx,nz in posts:
        y0=.045; y1=1.02
        a.rod((x,z,y0),(x,z,y1),.028,"rail",6)
        rail_rows.append((round(x,4),round(z,4)))
    for i in range(len(posts)-1):
        x0,z0,_,_=posts[i]; x1,z1,_,_=posts[i+1]
        a.rod((x0,z0,.78),(x1,z1,.78),.020,"rail",6)
        a.rod((x0,z0,.98),(x1,z1,.98),.020,"steel",6)
    # A narrow bank strip follows the same offset as the railing. Trim it
    # against the registered water polygons and nearby road surfaces so the
    # decorative paving cannot float over water or cover a drivable lane.
    water_rows=json.loads((ROOT/"data/processed/chengdu-core-v9/waterAreas.json").read_text(encoding="utf-8"))
    water=unary_union([Polygon(item["outline"], item.get("holes", [])) for item in water_rows])
    road_rows=json.loads((ROOT/"data/processed/chengdu-core-v9/roads.json").read_text(encoding="utf-8"))
    road_union=unary_union([LineString(row["centerline"]).buffer({"primary":.82,"arterial":.82,"secondary":.66,"lane":.42,"path":.18}.get(row.get("sourceClass"),.42), cap_style=2)
                            for row in road_rows if row.get("centerline") and
                            LineString(row["centerline"]).intersects(LineString(points).buffer(12))])
    # Recompute normals at every centerline vertex for a continuous offset.
    strip=[]
    for i,(x,z) in enumerate(points):
        if i==0: tx,tz=points[1][0]-x,points[1][1]-z
        elif i==len(points)-1: tx,tz=x-points[i-1][0],z-points[i-1][1]
        else: tx,tz=points[i+1][0]-points[i-1][0],points[i+1][1]-points[i-1][1]
        length=max(1e-6,(tx*tx+tz*tz)**.5); nx,nz=-tz/length,tx/length
        strip.append((x+nx*bank_offset,z+nz*bank_offset))
    promenade=LineString(strip).buffer(.72,cap_style="flat",join_style="round")
    promenade=promenade.difference(water.buffer(.08)).difference(road_union.buffer(.12))
    if not promenade.is_empty:
        a.solid(promenade,.018,.048,"paving")
    # Low planters and shade trees at alternating intervals, outside the road.
    stations=[]
    for index,(x,z,nx,nz) in enumerate(posts[::3]):
        # Keep each prop footprint tangent to the bank, then reject it against
        # water and buffered road surfaces before creating any mesh.
        tx,tz=nz,-nx
        cx,cz=x+nx*.82,z+nz*.82
        def station_rect(width, depth, shift=.82):
            cx,cz=x+nx*shift,z+nz*shift
            ax,az=tx*width*.5,tz*width*.5
            bx,bz=nx*depth*.5,nz*depth*.5
            return Polygon([(cx-ax-bx,cz-az-bz),(cx+ax-bx,cz+az-bz),
                            (cx+ax+bx,cz+az+bz),(cx-ax+bx,cz-az+bz)])
        tree_foot=station_rect(1.1,.70)
        bench_foot=station_rect(1.55,.52)
        if tree_foot.intersects(water.buffer(.08)) or tree_foot.intersects(road_union.buffer(.12)):
            tree_foot=None
        if bench_foot.intersects(water.buffer(.08)) or bench_foot.intersects(road_union.buffer(.12)):
            bench_foot=None
        if tree_foot is None and bench_foot is None:
            continue
        stations.append((x,z,nx,nz,tree_foot,bench_foot))
        if index % 2 == 0:
            if tree_foot is None:
                continue
            a.solid(tree_foot,.05,.13,"stone")
            a.rod((cx,cz,.13),(cx+.04,cz,.13+1.65),.045,"bark",5)
            a.circle(cx+.04,cz,.34,.13+1.35,.13+2.12,"garden",10)
        else:
            # simple bench parallel to the bank
            if bench_foot is None:
                continue
            a.solid(bench_foot,.22,.30,"darkwood")
            for dx in (-.48,.48):
                a.rod((cx+tx*dx,cz+tz*dx,.05),(cx+tx*dx,cz+tz*dx,.22),.018,"steel",5)
    # Three restrained promenade lamps, aligned with the river rather than random.
    for x,z,nx,nz in posts[1::max(1,len(posts)//3)][:3]:
        a.rod((x,z,.05),(x,z,4.1),.032,"rail",6)
        a.rod((x,z,4.08),(x+nx*.42,z+nz*.42,4.08),.020,"steel",5)
    a.model.group=old
    a.report["r18RiverfrontPublic"]={
        "revision":"r18.3", "decorativeOnly":True, "navigationChanged":False,
        "bank":"downstream north-bank promenade", "railPosts":len(posts),
        "planterAndBenchStations":len(stations),
        "promenadeWaterOverlap":round(promenade.intersection(water).area,4),
        "source":"locked v9 downstream centerline; promenade details are visual estimates",
    }
