"""Street-level shopfronts between the mapped south pedestrian lane and IFS.

All placement is local to a surveyed polygon edge or a v9 path segment.
Window divisions, canopies, colour, lettering and paving are visual estimates.
"""
from math import dist
from shapely.geometry import LineString, Polygon
from shapely import union_all

from chunxi_ifs import Wall, glyphs, sign, showcase, IFS_LAYER, IFS_FORECOURT


# Vertex indices follow the original, unsimplified outlines. The short corner
# shop and the two taller overlapping parts have separate ground and roof lines.
WALK_FRONTS = {
    "building-6529709300-0-25": (3,0,"timber","锦织",3),
    "building-3149417860-0-11": (3,4,"limestone","蜀光",6),
    "building-3149417810-0-6": (1,2,"cladding","漫庭",6),
    "building-6090652780-0-26": (8,9,"ink","玉树",4),
}


def shop_row(w,high,material,text,levels,marks):
    # The wall backs the glazing. Exposed return cheeks, spandrels and
    # soffits project from it, with a common paved sill at the bottom.
    count=max(2,round(w.length/.95))
    bay=w.length/count
    lintel=.397
    w.slab(.005,w.length-.005,.019,high,-.025,.006,material,"sill")
    w.slab(.005,w.length-.005,.021,.069,-.058,-.021,"basalt")
    w.slab(.002,w.length-.002,high-.057,high+.024,-.085,.043,"sill","steel")
    for i in range(count):
        l,r=bay*i+.024,bay*(i+1)-.024
        showcase(w,l,r,-.043,.027,.342,True)
        w.slab(l-.022,l+.006,.022,lintel,-.103,-.022,material)
        w.slab(l,r,.343,lintel,-.061,-.023,"shutter")
        w.slab(l,r,.345,.354,-.129,-.06,"ifs-light")
        # Individual glass visor and two suspension ties per opening.
        w.slab(l,r,lintel,lintel+.015,-.204,-.019,"canopy","atrium")
        for u in (l+.063,r-.063):
            w.rod((u,-.198,lintel+.015),(u,-.048,lintel+.138),.005,"steel")
        if i%2==0:
            sign(w,marks,text,(l+r)/2,-.063,.351,.043,"ifs-light")
    # Continuous upper display windows alternate with recessed, framed bays.
    pitch=(high-.505)/(levels-1)
    n=count if material!="ink" else count*2
    for j in range(levels-1):
        base=.441+j*pitch
        for k in range(n):
            l,r=w.length*k/n,w.length*(k+1)/n
            reveal=.013 if material=="ink" else .039
            w.face(l+reveal,r-reveal,base+.022,base+pitch-.039,-.032,
                   "ifs-pane" if material=="ink" else "atrium" if j%2 else "smoke")
            for i in range(1,4):
                u=l+reveal+(r-l-2*reveal)*i/4
                w.face(u-.004,u+.004,base+.022,base+pitch-.039,-.041,"steel")
            w.slab(l,l+reveal,base,base+pitch,-.079,-.022,material)
        w.slab(.01,w.length-.01,base-.012,base+.016,-.071,-.025,"sill","steel")
    if high>1.32:
        # Double-sided narrow blade, with real outriggers at the two ends.
        u=.23*w.length
        for h in (.702,1.257):
            w.rod((u,-.016,h),(u,-.257,h),.009,"steel")
        w.slab(u-.021,u+.021,.665,1.297,-.289,-.079,"ink","steel")
        for s in (-1,1):
            face=Wall(w.a,w.xy(u+s*.023,-.184-s*.105),w.xy(u+s*.023,-.184+s*.105))
            face.face(0,.21,.684,1.28,0,"cedarwood" if material=="ink" else "rail")
            for j,c in enumerate(text):
                sign(face,marks,c,.105,-.003,1.053-j*.213,.145,"ifs-light")
    return count


def pedestrian_street(a,roads):
    line=next(r["centerline"] for r in roads if r["id"]=="road-1002873020-0-9")
    end,start=line
    if dist(start,(118.35,18.89))>.01 or dist(end,(132.85,27.09))>.01:
        raise ValueError("Check the registered pedestrian street orientation")
    axis=Wall(a,start,end)
    lane=LineString(line)
    # Clip the generous paving at the perimeter of the mapped shops and
    # at the asphalt edge, retaining the through path to the forecourt.
    sidewalk=lane.buffer(1.47,cap_style="flat")
    neighbours=[g for b,g in a.lookup.values() if g.intersects(sidewalk)]
    cross=next(r["centerline"] for r in roads if r["id"]=="road-737039920-0-14")
    sidewalk=sidewalk.difference(union_all(neighbours+[LineString(cross).buffer(.39)]))
    a.clearings.append(sidewalk)
    a.model.group="03 | Streets"
    a.solid(sidewalk,-.008,.028,"curb","stone")
    for d in (-.64,-.57,.57,.64):
        edge=LineString([axis.xy(u,d) for u in (0,axis.length)])
        a.flat(edge.buffer(.013,cap_style="flat").intersection(sidewalk),.029,"basalt")
    for j in range(1,16):
        seam=LineString([axis.xy(j*1.02,d) for d in (-.57,.57)])
        a.flat(seam.buffer(.009,cap_style="flat").intersection(sidewalk),.029,"sill")

    marks=glyphs(a)
    bays=0
    a.model.group=IFS_LAYER
    for key,(i,j,mat,name,levels) in WALK_FRONTS.items():
        b,footprint=a.lookup[key]
        coords=footprint.exterior.coords
        wall=Wall(a,coords[i],coords[j])
        if not footprint.contains(Polygon([wall.xy(u,d) for u,d in
                ((.10,.01),(.15,.01),(.15,.02),(.10,.02))])):
            raise ValueError("Unexpected shop wall orientation "+key)
        bays+=shop_row(wall,b["height"]["renderHeightM"]*a.u+.052,mat,name,levels,marks)

    # Raised planting troughs with timber bench slats, clear of the straight
    # line to the IFS entrance. All geometry starts below the top of the paving.
    a.model.group=IFS_FORECOURT
    for u,d in [(3.30,.94),(6.52,.94),(9.85,.94),(13.35,.94)]:
        bed=Polygon([axis.xy(u+x,d+z) for x,z in ((-.41,-.14),(.41,-.14),(.41,.14),(-.41,.14))])
        if not sidewalk.contains(bed):
            continue
        a.solid(bed,.023,.081,"limestone","basalt")
        a.solid(bed.buffer(-.022),.081,.086,"garden")
        for j in range(4):
            axis.slab(u-.39,u+.39,.072,.082,d-.144+.018*j,d-.129+.018*j,"timber")
        a.tree(*axis.xy(u,d+.025),.56,.078,terrain=False)
    a.report["chunxiStreet"]={
        "fronts":list(WALK_FRONTS),"bays":bays,"pavementM2":round(sidewalk.area/a.u**2),
        "approaches":{"street":axis.xy(6.84,0),"ifs":[134.55,28.77]},
        "detailEvidence":"v9 named pedestrian segment and footprints. Estimated exterior details and planting.",
    }
