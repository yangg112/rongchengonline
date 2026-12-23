"""Street-level details on two registered Chunxi North approaches."""
from math import hypot
from random import Random

from shapely import union_all
from shapely.geometry import LineString, Point, Polygon, box

from chunxi_ifs import Wall, glyphs, sign


PAVEMENT = "03 | Chunxi north pavement"
INSETS = "04 | Chunxi north insets"
BASES = "04 | Chunxi north street furniture bases"
FITTINGS = "04 | Chunxi north street furniture"
LEVEL = .031
WIDTHS = {"minor":.80,"service":.53,"path":.27,"primary":1.52,
          "trunk":1.55,"motorway":1.60,"tertiary":1.02,"secondary":1.25}
APPROACHES = {"road-5085501890-0-76":.97, "road-2433283550-0-13":.48}


def _quad(w, l, r, b, t):
    return Polygon([w.xy(u,d) for u,d in ((l,b),(r,b),(r,t),(l,t))])


def build_north_paving(a, roads):
    """Fit paved shoulders in the gaps between mapped street and footprint.

    Widths, street furniture and paving detail are derived game estimates.
    Existing road surfaces and the main junction's markings remain as built.
    """
    window=box(104,-9,134,21)
    roads_near=[(r,LineString(r["centerline"])) for r in roads]
    corridors={r["id"]:line for r,line in roads_near if r["id"] in APPROACHES}
    occupied=union_all(
        [g.buffer(.16,quad_segs=2) for _,g in a.lookup.values() if g.intersects(window)]
        + [line.buffer(WIDTHS[r["sourceClass"]]*.5+(.24 if r["sourceClass"]=="primary" else .013),
                       quad_segs=3)
           for r,line in roads_near if line.intersects(window)]
    )
    candidates=union_all([line.buffer(APPROACHES[key],cap_style="flat",quad_segs=3)
                          for key,line in corridors.items()]).difference(occupied)
    # Leave the r12 pedestrian deck intact. Discard clipped fragments that
    # are thinner than a stone course, while leaving clean edges at feeders.
    end_mask=box(103,-8.5,133.5,18.6)
    candidates=candidates.intersection(end_mask)
    pavement=union_all([p for p in getattr(candidates,"geoms",[candidates])
                        if p.area>.025 and not p.buffer(-.04).is_empty])
    if pavement.is_empty:
        raise ValueError("North pedestrian corridors have no room for pavement")
    a.model.group=PAVEMENT
    a.solid(pavement,-.013,LEVEL,"curb","limestone")

    a.model.group=INSETS
    n_panels=n_grates=0
    decor=[]
    def inset(geometry, h, material):
        clipped=geometry.intersection(pavement)
        if clipped.area>.00001:
            a.flat(clipped,h,material)
            return True
        return False

    for key,line in corridors.items():
        width=APPROACHES[key]
        border=WIDTHS["minor" if key=="road-5085501890-0-76" else "path"]*.5
        for start,end in zip(line.coords,list(line.coords)[1:]):
            if hypot(end[0]-start[0],end[1]-start[1])<.38:
                continue
            w=Wall(a,start,end)
            for side in (-1,1):
                u=.20
                j=0
                while u+.30<w.length-.14:
                    l,r=u,u+.294
                    for row in range(2):
                        d=border+.022+row*(width-border)*.52
                        f=min(width-.012,d+(width-border)*.49)
                        q=_quad(w,l,r,*sorted((side*d,side*f)))
                        n_panels+=inset(q,.0314,("stone","paving","limestone")[(j+2*row)%3])
                    if j%11==5 and key=="road-5085501890-0-76":
                        d=side*(border+.091)
                        grate=_quad(w,u+.03,u+.174,d-.038,d+.038)
                        if pavement.covers(grate):
                            inset(grate,.0318,"ink")
                            n_grates+=1
                            for i in range(7):
                                inset(_quad(w,u+.037+i*.019,u+.044+i*.019,d-.034,d+.034),.032,"steel")
                    j+=1
                    u+=.30
    center=corridors["road-5085501890-0-76"]
    axis=Wall(a,center.coords[0],center.coords[1])
    rng=Random(13041)

    # Keep the carriageway clear. One shared lighting and planting palette
    # ties the new northern reach to the southern pedestrian street.
    for u in (2.65,5.65,8.55,11.40,13.10):
        d=.713 if axis.dz>0 else -.713
        x,z=axis.xy(u,d)
        pad=Point(x,z).buffer(.071,quad_segs=4)
        if not pavement.covers(pad):
            continue
        a.model.group=BASES
        a.solid(pad,LEVEL-.003,.086,"ink")
        a.model.group=FITTINGS
        a.rod((x,z,.084),(x,z,.528),.013,"ifs-joint",8,.0085)
        h=.468
        axis.rod((u,d,h),(u,d-.115,.509),.006,"steel")
        axis.slab(u-.027,u+.027,.495,.519,d-.162,d-.083,"ink","steel")
        axis.face(u-.022,u+.022,.494,.500,d-.163,"ifs-light")
        decor.append({"kind":"lamp","xz":[x,z],"footing":.086})
    for u in (4.17,7.08,10.04):
        d=.737 if axis.dz>0 else -.737
        frame=_quad(axis,u-.29,u+.29,d-.087,d+.087)
        if not pavement.covers(frame):
            continue
        p=frame.buffer(-.019,join_style="mitre")
        x,z=axis.xy(u,d)
        a.model.group=BASES
        a.solid(frame,LEVEL-.004,.091,"limestone")
        a.model.group=FITTINGS
        a.flat(p,.092,"garden")
        a.tree(x,z,.282,.086,terrain=False,rng=rng)
        for j in range(4):
            v=d-.065+j*.018
            axis.slab(u-.265,u-.092,.090,.102,v-.005,v+.005,"timber")
            axis.slab(u+.092,u+.265,.090,.102,v-.005,v+.005,"timber")
        decor.append({"kind":"treeBed","xz":[x,z],"footing":.091})

    # Small double-sided marker on the pavement, clear of the main crossing.
    for u in (1.85,3.41,5.0):
        d=.733 if axis.dz>0 else -.733
        pad=_quad(axis,u-.065,u+.065,d-.038,d+.038)
        if not pavement.covers(pad):
            continue
        a.model.group=BASES
        a.solid(pad,LEVEL-.003,.060,"basalt")
        axis.slab(u-.053,u+.053,.059,.276,d-.015,d+.015,"ifs-teal")
        a.model.group=FITTINGS
        marks=glyphs(a)
        for side in (-1,1):
            start=axis.xy(u-side*.049,d+side*.017)
            end=axis.xy(u+side*.049,d+side*.017)
            plaque=Wall(a,start,end)
            for j,ch in enumerate("春熙路"):
                sign(plaque,marks,ch,.049,-.002,.208-j*.049,.041,"ifs-light")
        decor.append({"kind":"wayfinder","xz":list(axis.xy(u,d)),"footing":.276})
        break

    a.clearings.append(pavement)
    a.report["chunxiNorthPaving"]={"roadIds":sorted(corridors),"areaGameUnits2":round(pavement.area,4),
        "pavers":n_panels,"drains":n_grates,"streetFurniture":decor,
        "estimated":"Pavement widths, courses, drains and street furniture are game estimates fitted to the v9 plan."}
