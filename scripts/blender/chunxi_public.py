"""Public realm along the south pedestrian segment, in v9 plan units.

The staggered lighting and raised planting strip are visual estimates from
the Chunxi street photos and the street-furniture sheet, not surveyed points.
Only grounded solids enter the collision pass. Hanging lights, the leaves of
trees and sign blades must not project an invisible wall onto the pavement.
"""
from math import cos, sin, tau
from random import Random

from shapely.geometry import Polygon

from chunxi_ifs import IFS_FORECOURT, IFS_LAYER, Wall, sign


PAVE = .028


def _lamp(w, u, d):
    """Paired pendant luminaires on stepped, graphite-coloured poles."""
    a = w.a
    x, z = w.xy(u, d)
    a.model.group = IFS_FORECOURT
    a.circle(x, z, .031, PAVE-.004, .039, "ink", 8)
    a.circle(x, z, .021, .039, .127, "ifs-joint", 8)
    a.model.group = IFS_LAYER
    a.rod((x,z,.122), (x,z,.606), .012, "ink", 8, .008)
    for height, radius in [(.125,.023), (.143,.014), (.538,.014), (.599,.015)]:
        a.circle(x,z,radius,height,height+.006,"ifs-warm",8)
    # Keep the transverse arm inside the pedestrian strip, below blade signs.
    for s in (-1,1):
        drop = d+s*.097
        w.rod((u,d,.509), (u,d+s*.064,.576), .005, "ink", 5)
        w.rod((u,d,.572), (u,drop,.58), .0075, "ink", 6)
        w.rod((u,drop,.58), (u,drop,.553), .005, "ink", 6)
        X,Z = w.xy(u,drop)
        a.rod((X,Z,.538), (X,Z,.556), .035,"ink",8,.01)
        a.rod((X,Z,.48), (X,Z,.538), .017,"ifs-light",8,.025)
        a.rod((X,Z,.469), (X,Z,.482), .009,"ink",8,.022)
        for i in range(4):
            t = i*tau/4
            w.rod((u+.017*cos(t),drop+.017*sin(t),.48),
                  (u+.025*cos(t),drop+.025*sin(t),.54),.002,"ink",4)


def _bench(w, u, d, length, side, back):
    """Two steel trestles and a five-slat timber seat, looking into the lane."""
    w.a.model.group = IFS_FORECOURT
    for delta in (-.017,-.0085,0,.0085,.017):
        w.slab(u-length/2,u+length/2,.068,.074,d+delta-.0037,d+delta+.0037,"timber")
    for v in (u-length*.36,u+length*.36):
        w.slab(v-.012,v+.012,PAVE-.004,.034,d-.020,d+.020,"ink")
        w.slab(v-.008,v+.008,.034,.063,d-.014,d+.014,"ifs-joint")
        w.slab(v-.010,v+.010,.063,.068,d-.020,d+.020,"ink")
        if back:
            w.rod((v,d+side*.015,.061),(v,d+side*.029,.111),.004,"ink",5)
    if back:
        for i in range(3):
            y = .081+i*.010
            offset = d+side*(.019+i*.003)
            w.slab(u-length/2,u+length/2,y,y+.009,offset-.003,offset+.003,"timber")


def _plant(w, u, d, length, radius, tree, back, rng):
    """Chamfered stone coping, inset joint, mixed edging and a free-standing seat."""
    a = w.a
    side = 1 if d>0 else -1
    half = length/2
    c = min(.033,radius*.48)
    outline = Polygon([w.xy(u+x,d+y) for x,y in [
        (-half+c,-radius),(half-c,-radius),(half,-radius+c),(half,radius-c),
        (half-c,radius),(-half+c,radius),(-half,radius-c),(-half,-radius+c)]])
    a.model.group = IFS_FORECOURT
    a.solid(outline.buffer(-.008,join_style="mitre"),PAVE-.004,.043,"basalt")
    a.solid(outline,.043,.075,"limestone","ifs-joint")
    a.solid(outline.difference(outline.buffer(-.011,join_style="mitre")),.075,.080,"stone")
    a.flat(outline.buffer(-.010,join_style="mitre"),.076,"garden")
    seat = min(length*.74,.258)
    _bench(w,u,d-side*(radius+.033),seat,side,back)
    a.model.group = IFS_LAYER
    # Small staggered leaf sprays have irregular silhouettes even at foot level.
    for i in range(round(length/.021)):
        cx = u+rng.uniform(-half+.031,half-.031)
        cz = d+rng.uniform(-radius+.021,radius-.021)
        h = rng.uniform(.024,.058)
        for j in range(6):
            t = j*tau/6+rng.uniform(-.3,.3)
            dx,dz = .017*cos(t),.017*sin(t)
            end = rng.uniform(.48,1.0)
            blade = [w.p(cx,cz,.075),
                     w.p(cx+dx*.63-dz*.39,cz+dz*.63+dx*.39,.076+h*.58*end),
                     w.p(cx+dx,cz+dz,.076+h*end),
                     w.p(cx+dx*.63+dz*.39,cz+dz*.63-dx*.39,.076+h*.58*end)]
            a.face(rng.choice(("garden","olive","jade","leaf")),blade[::-1])
        if i%3==0:
            w.rod((cx,cz,.075),(cx,cz,.076+h*.62),.0015,"jade",4)
            a.circle(*w.xy(cx,cz),.006,.076+h*.57,.078+h*.76,
                     "ginkgo" if i%2 else "ifs-clay",5)
    if tree:
        # Keep all four calls on the existing tree sequence. Isolating the
        # flower RNG prevents a change of planting in later city districts.
        a.tree(*w.xy(u,d),tree,.074,terrain=False)


def _wayfinder(w, u, d, marks):
    """Two faces read correctly when entering from either end of the street."""
    a = w.a
    a.model.group = IFS_FORECOURT
    w.slab(u-.027,u+.027,.024,.049,d-.074,d+.074,"basalt")
    w.slab(u-.018,u+.018,.049,.308,d-.064,d+.064,"ifs-teal","ifs-joint")
    a.model.group = IFS_LAYER
    for s in (-1,1):
        face = Wall(a,w.xy(u+s*.018,d-s*.064),w.xy(u+s*.018,d+s*.064))
        face.face(.005,.123,.063,.300,-.001,"ink")
        face.face(.013,.115,.277,.281,-.002,"ifs-warm")
        for i,c in enumerate("春熙路"):
            sign(face,marks,c,.064,-.002,.213-i*.061,.051,"ifs-light")


def build_public(a, axis, sidewalk, marks):
    # +D is the wider side of this particular street. The first 3 units
    # on the opposite side include a short shop that projects into the lane.
    beds = [(2.88,.86,.64,.105,.389,True),
            (6.17,.904,.472,.092,.347,False),
            (9.45,.86,.724,.107,.372,True),
            (12.69,.88,.385,.076,0,False),
            (4.23,-.514,.438,.064,0,True),
            (10.30,-.523,.387,.058,0,False),
            (14.31,-.92,.54,.098,.378,True)]
    lamps = [(1.71,.824),(5.18,-.537),(7.92,.816),(11.95,-.519),
             (13.57,.827),(15.46,-.832)]
    signs = [(3.45,-.53),(14.63,.789)]
    records = []
    def reserve(kind,u,d,du,dd):
        footprint = Polygon([axis.xy(u+x,d+y) for x,y in
                             [(-du,-dd),(du,-dd),(du,dd),(-du,dd)]])
        if abs(d)-dd<.38 or not sidewalk.buffer(-.225).contains(footprint):
            raise ValueError(f"Chunxi {kind} at {u},{d} outside furniture strip")
        records.append({"item":kind,"xz":axis.xy(u,d),"base":PAVE})
    rng = Random(7125)
    previous = a.model.group
    for u,d,length,radius,tree,back in beds:
        reserve("treeBed" if tree else "planter",u,d,length/2,radius+.059)
        _plant(axis,u,d,length,radius,tree,back,rng)
    for u,d in lamps:
        reserve("lamp",u,d,.036,.133)
        _lamp(axis,u,d)
    for u,d in signs:
        reserve("sign",u,d,.028,.075)
        _wayfinder(axis,u,d,marks)
    a.model.group = previous
    a.report["chunxiPublic"] = {
        "estimates":"Street-photo-based materials and forms. Furniture locations are game estimates.",
        "items":records,"benches":len(beds),"clearHalfWidth":.38,
    }
