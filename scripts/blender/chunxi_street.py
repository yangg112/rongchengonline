"""Street-level shopfronts between the mapped south pedestrian lane and IFS.

All placement is local to a surveyed polygon edge or a v9 path segment.
Window divisions, canopies, colour, lettering and paving are visual estimates.
"""
from collections import Counter
from math import dist
from shapely.geometry import LineString, Polygon
from shapely import union_all

from chunxi_ifs import Wall, glyphs, sign, IFS_LAYER
from chunxi_public import build_public
from chunxi_storefronts import storefronts
from chunxi_neighbors import upper


# Vertex indices follow the original, unsimplified outlines. The short corner
# shop and the two taller overlapping parts have separate ground and roof lines.
WALK_FRONTS = {
    "building-6529709300-0-25": (3,0,"timber","锦织",2),
    "building-3149417860-0-11": (3,4,"limestone","蜀光",8),
    "building-3149417810-0-6": (1,2,"cladding","漫庭",6),
    "building-6090652780-0-26": (8,9,"ink","玉树",4),
}


def building_wrap(w,top,material,text,levels,marks,count):
    # Varied bays follow the four measured-in-plan edges. No change in the
    # source outlines or top elevations. Storey divisions are visual estimates.
    length=w.length
    frame,glass,spandrel={
        "limestone":("limestone","chunxi-green","bronze"),
        "cladding":("cladding","atrium","ifs-teal"),
        "ink":("ifs-joint","ifs-pane","ink"),
        "timber":("timber","smoke","cedarwood"),
    }[material]
    w.slab(.001,length-.001,.421,top,-.032,.002,spandrel,"steel")
    pitch=(top-.455)/(levels-1)
    n=count*2 if material=="ink" else count
    bay=length/n
    for j in range(levels-1):
        b=.425+j*pitch
        t=b+pitch
        heavy=material in ("limestone","timber")
        # Glass above the opaque spandrel, with the operable transom
        # separated from the outer pane by a fine double shadow reveal.
        for k in range(n):
            l,r=k*bay,(k+1)*bay
            edge=.032 if heavy else .012
            w.face(l+edge,r-edge,b+.046,t-.012,-.040,glass)
            w.face(l+edge,r-edge,t-.078,t-.014,-.042,
                   "ifs-blue" if material=="ink" else "chunxi-green" if heavy else "smoke")
            div=3 if material=="ink" else 5
            for i in range(1,div):
                u=l+bay*i/div
                w.face(u-.003,u+.003,b+.041,t-.011,-.047,"ifs-joint" if heavy else "ifs-silver")
            if k%4==1 and j%2==1:
                u=l+bay/div
                w.face(u+.005,u+bay/div-.005,t-.075,t-.018,-.048,"ifs-deep")
            w.face(l,r,t-.085,t-.076,-.049,spandrel if heavy else "steel")
        w.slab(0,length,b,b+.027,-.068,-.023,frame,"rail")
        w.face(0,length,b+.003,b+.008,-.069,"bronze" if heavy else "ifs-silver")
        if material=="cladding" and j in (0,2):
            # Continuous green-grey metal valance. Champagne capping with
            # projecting supports reads even from the ground at the west end.
            w.slab(.005,length-.005,t-.075,t,-.097,-.03,"ifs-teal","steel")
            w.face(.005,length-.005,t-.071,t-.063,-.099,"brass")
            for k in range(2*n):
                u=(k+.5)*bay*.5
                w.rod((u,-.054,t-.122),(u,-.098,t-.07),.004,"bronze")
    for j in range(n+1):
        u=j*bay
        edge=.034 if material in ("limestone","timber") else .013
        l,r=max(0,u-edge),min(length,u+edge)
        w.slab(l,r,.417,top,-.086,-.019,frame)
        if material=="limestone":
            w.face(l,r,.448,top-.059,-.088,"bronze")
            for k in range(3):
                v=l+(r-l)*(k+.5)/3
                w.slab(v-.003,v+.003,.442,top-.048,-.097,-.086,"brass")
        if material=="ink" and j%4==0:
            # Extruded bronze fins turn the corner of the graphite block.
            for k in range(6):
                x=u+k*.019
                if x+.01<length:
                    w.slab(x,x+.009,.44,top-.036,-.115,-.029,"bronze" if j%8 else "ifs-silver")
    # Deep cap, shadow gap, and stainless coping.
    w.slab(0,length,top-.044,top-.018,-.121,.014,"rail","steel")
    w.slab(-.012,length+.012,top-.016,top+.024,-.135,.054,frame,"steel")
    if material=="timber":
        for k in range(27):
            u=(k+.5)*length/27
            w.slab(u-.009,u+.009,.44,top-.028,-.104,-.044,"timber")
        sign(w,marks,text,length*.5,-.108,.501,.141,"ifs-light")
        return

    # Original editorial prints in a recessed bronze frame. The atlas is
    # drawn offline, including typography. One textured batch across stores.
    idx,location,h0,height={"limestone":(0,.515,.516,1.55),
                            "cladding":(2,.786,.507,1.174),
                            "ink":(1,.848,.469,.926)}[material]
    u=location*length
    l,r=u-height/3,u+height/3
    w.slab(l-.027,r+.027,h0-.026,h0+height+.026,-.141,-.026,"ifs-shadow","rail")
    w.slab(l-.011,r+.011,h0-.011,h0+height+.011,-.149,-.14,"bronze")
    w.face(l,r,h0,h0+height,-.151,"chunxi-print")
    w.a.prints.append(idx)
    for x in (l+.075,r-.075):
        w.rod((x,-.135,h0+height+.014),(x,-.194,h0+height+.036),.003,"steel")
        w.slab(x-.028,x+.028,h0+height+.027,h0+height+.045,-.201,-.186,"ink")
        w.face(x-.021,x+.021,h0+height+.027,h0+height+.032,-.202,"ifs-light")
    # Vertical street-facing signs are attached at both ends, and the
    # smaller perpendicular blades have legible type in both directions.
    x=length*(.905 if material=="limestone" else .498 if material=="ink" else .512)
    hue={"limestone":"cerise","cladding":"ifs-teal","ink":"ifs-clay"}[material]
    label={"limestone":"蜀光","cladding":"漫庭","ink":"玉树"}[material]
    w.slab(x-.142,x+.142,.463,top-.056,-.124,-.026,hue)
    for j in range(2):
        sign(w,marks,label[j],x,-.128,top-.365-.263*j,.202,"ifs-light")
    for dx in (-.134,.134):
        w.slab(x+dx-.004,x+dx+.004,.47,top-.057,-.131,-.124,"bronze")
    for u,h,words in [(.23*length,.665,text),(.666*length,.539,"锦织" if material=="ink" else "蓉间")]:
        for y in (h+.037,h+.592):
            w.rod((u,-.012,y),(u,-.259,y),.009,"steel")
        w.slab(u-.021,u+.021,h,h+.632,-.289,-.079,"ink","steel")
        for s in (-1,1):
            face=Wall(w.a,w.xy(u+s*.023,-.289 if s==1 else -.079),
                      w.xy(u+s*.023,-.079 if s==1 else -.289))
            face.face(0,.21,h+.019,h+.615,0,"cedarwood" if material=="ink" else "rail")
            face.face(.004,.206,h+.023,h+.611,-.001,hue if words==text else "ifs-teal")
            for k in range(2):
                sign(face,marks,words[k],.105,-.003,h+.388-k*.213,.145,"ifs-light")
            for y in (h+.042,h+.586):
                face.face(.013,.197,y,y+.005,-.003,"gilt")


def shop_row(w,high,material,text,levels,marks,abutting):
    count=max(2,round(w.length/.95))
    w.slab(.005,w.length-.005,.019,high,-.025,.006,material,"sill")
    w.slab(.005,w.length-.005,.021,.048,-.041,-.021,"basalt")
    # The low timber corner overlaps the last two bays of the taller
    # limestone elevation. Keep the upper ribbon, omit hidden ground shops.
    exposed=count
    if abutting is not None:
        while exposed and abutting.contains(Polygon([w.xy((exposed-f)*w.length/count,d)
                for f,d in ((.35,-.08),(.65,-.08),(.65,-.12),(.35,-.12))])):
            exposed-=1
    stats=storefronts(w,material,count,exposed)
    building_wrap(w,high,material,text,levels,marks,count)
    return stats


def paving(axis,sidewalk):
    # Staggered granite courses, a paired drainage channel and transverse
    # bands, following the street axis. The structural deck remains at .028.
    a=axis.a
    a.model.group=IFS_LAYER
    a.flat(sidewalk,.02835,"chunxi-tile")
    def patch(l,r,b,t,h,key):
        shape=Polygon([axis.xy(u,d) for u,d in ((l,b),(r,b),(r,t),(l,t))])
        if shape.intersects(sidewalk):
            a.flat(shape.intersection(sidewalk),h,key)
    for d in (-.39,.39):
        patch(.002,axis.length,d-.024,d+.024,.02875,"basalt")
        patch(.002,axis.length,d-.004,d+.004,.02898,"ifs-joint")
        for j in range(1,85):
            u=j*.195
            patch(u,u+.004,d-.024,d+.024,.02912,"steel")
    for j in range(16):
        u=.38+j*1.037
        patch(u,u+.043,-1.47,1.47,.02932,"floor")
        patch(u+.043,u+.051,-1.47,1.47,.02952,"basalt")
    for u,d in [(1.94,.24),(6.21,-.296),(10.21,.19),(13.55,-.16)]:
        a.flat(axis.oval(u,d,.045,.045,24),.02955,"rail")
        a.flat(axis.oval(u,d,.04,.04,24),.02979,"shutter")
        for i in range(-3,4):
            v=u+.009*i
            patch(v-.002,v+.002,d-.021,d+.021,.02998,"ink")


def corner_returns(a,marks):
    """Follow both doglegs of the street mouth around to the cross street."""
    stats=Counter()
    returns={
        "building-6090652780-0-26":(7,9,10,0),
        "building-3149417810-0-6":(0,5),
    }
    for key,indices in returns.items():
        b,poly=a.lookup[key]
        coords=poly.exterior.coords
        top=b["height"]["renderHeightM"]*a.u+.052
        for i in indices:
            w=Wall(a,coords[i],coords[i+1])
            length=w.length
            ink=key.endswith("0-26")
            stats.update(shop_row_return(w,ink))
            if i==9:
                # Bronze-framed entrance marker on the diagonal return.
                w.slab(0,length,.420,top,-.083,.023,"ifs-teal","steel")
                for k in range(52):
                    x=(k+.5)*length/52
                    w.slab(x-.004,x+.004,.438,top-.024,-.105,-.080,"bronze")
                w.slab(.067,length-.067,.616,1.297,-.116,-.083,"ink","rail")
                w.face(.078,length-.078,.627,1.286,-.118,"brass")
                w.face(.087,length-.087,.638,1.275,-.120,"ifs-teal")
                sign(w,marks,"春熙路",length*.5,-.123,.904,.208,"ifs-light")
                sign(w,marks,"CHUNXI",length*.5-.112,-.123,.759,.049,"ifs-linen")
                sign(w,marks,"ROAD",length*.5+.225,-.123,.759,.049,"ifs-linen")
            else:
                upper(w,.42,top,"ifs-joint" if ink else "cladding",
                      "ink" if ink else "ifs-teal","chunxi-green" if ink else "atrium",3)
                if i in (0,5) and length>3:
                    for k in range(4):
                        x=length*.18+k*.044
                        w.slab(x,x+.015,.425,top-.009,-.118,-.028,"brass")
            stats["elevations"]+=1
    a.report["chunxiReturns"]=dict(stats)


def shop_row_return(w,ink):
    count=max(1,int(w.length/.899))
    w.slab(.005,w.length-.005,.019,.424,-.025,.006,"ifs-shadow")
    return storefronts(w,"ink" if ink else "cladding",count)


def bake_contacts(a,axis,sidewalk):
    # Rasterise exclusively our own geometry. The darkening follows each
    # furniture footing and the shop walls, with a short and a broad falloff.
    from PIL import Image,ImageDraw,ImageFilter,ImageChops
    size=(2048,384)
    mask=Image.new("L",size)
    draw=ImageDraw.Draw(mask)
    def project(x,z):
        u=(x-axis.x)*axis.dx+(z-axis.z)*axis.dz
        d=(x-axis.x)*axis.dz-(z-axis.z)*axis.dx
        return round(u*size[0]/axis.length),round((.5-d/3)*size[1])
    for (_,g) in a.lookup.values():
        if g.intersects(sidewalk.envelope):
            for p in getattr(g,"geoms",[g]):
                draw.polygon([project(*xy) for xy in p.exterior.coords],fill=255)
    for (layer,mat),(vs,fs) in a.model.mesh.items():
        if layer not in (IFS_LAYER,"11 | IFS forecourt","11 | IFS shell"):
            continue
        for face in fs:
            x,y,h=vs[face[0]]
            if not 116<x<134 or not -29<y<-17 or h>.11:
                continue
            heights=[vs[i][2] for i in face]
            if max(heights)-min(heights)<.002 or min(heights)>.105:
                continue
            draw.line([project(vs[i][0],-vs[i][1]) for i in face],fill=255,width=6)
    combined=Image.new("L",size)
    for radius,strength in ((3,.36),(12,.47),(44,.39)):
        layer=mask.filter(ImageFilter.GaussianBlur(radius)).point(lambda p:p*strength)
        combined=ImageChops.add(combined,layer)
    img=Image.new("RGBA",size,(26,22,25,255))
    img.putalpha(combined)
    img.save(a.files/"chunxi-contact.png")
    a.chunxi_axis=axis
    a.model.group=IFS_LAYER
    a.flat(sidewalk,.03022,"chunxi-contact")
    a.report["chunxiContact"]={"pixels":size,"source":"v9 plan and generated street geometry"}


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
    paving(axis,sidewalk)
    marks=glyphs(a)
    counts=Counter()
    a.prints=[]
    a.retail=[]
    a.model.group=IFS_LAYER
    for key,(i,j,mat,name,levels) in WALK_FRONTS.items():
        b,footprint=a.lookup[key]
        coords=footprint.exterior.coords
        wall=Wall(a,coords[i],coords[j])
        if not footprint.contains(Polygon([wall.xy(u,d) for u,d in
                ((.10,.01),(.15,.01),(.15,.02),(.10,.02))])):
            raise ValueError("Unexpected shop wall orientation "+key)
        neighbour=a.lookup["building-6529709300-0-25"][1] if key=="building-3149417860-0-11" else None
        counts.update(shop_row(wall,b["height"]["renderHeightM"]*a.u+.052,mat,name,levels,marks,neighbour))

    corner_returns(a,marks)
    build_public(a,axis,sidewalk,marks)
    bake_contacts(a,axis,sidewalk)
    a.report["chunxiStreet"]={
        "retailPanels":len(a.retail),
        "fronts":list(WALK_FRONTS),"bays":counts["bays"],"fitOut":dict(counts),"prints":a.prints,"pavementM2":round(sidewalk.area/a.u**2),
        "approaches":{"street":axis.xy(6.84,0),"ifs":[134.55,28.77]},
        "detailEvidence":"v9 named pedestrian segment and footprints. Estimated exterior details and planting.",
    }
