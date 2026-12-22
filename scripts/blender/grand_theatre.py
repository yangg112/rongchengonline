"""Sichuan Grand Theatre exterior, on its eight overlapping v9 footprints."""
from math import dist
from shapely.geometry import Polygon

OUTLINE = "building-8158345752-0-0"
ROOF = "building-13957615690-0-0"
REAR = "building-15335539792-0-0"
REAR_CAP = "building-15335539912-0-0"
GLASS = "building-3149417860-0-1"
THEATRE_PARTS = frozenset((OUTLINE, ROOF, REAR, REAR_CAP, GLASS,
    "building-15335539842-0-0", "building-3149417810-0-1", "building-3149417860-0-3"))


def interpolate(a, b, fraction):
    return tuple(x + (y-x)*fraction for x,y in zip(a,b))


def hip_roof(a, shape, bottom, top):
    # The inner ring marks the high flat cap. Match each hip to the
    # corresponding low eave vertex, independent of ring winding or start.
    outside = list(shape.exterior.coords)[:-1]
    inside = list(shape.interiors[0].coords)[:-1]
    apex = [min(inside, key=lambda q: dist(p,q)) for p in outside]
    if len(outside) != 4 or len(set(apex)) != 4:
        raise ValueError("Unexpected Grand Theatre roof rings")
    a.solid(Polygon(outside), bottom-.085, bottom, "ink", "coal")
    a.solid(Polygon(apex), top-.012, top+.055, "felt", "rib")
    for i, p in enumerate(outside):
        q, high, end = outside[i-1], apex[i], apex[i-1]
        # Ridge, hip flashing and standing seams following the roof pitch.
        a.face("shutter", [(*p,bottom), (*q,bottom), (*end,top), (*high,top)])
        a.rod((*p,bottom), (*high,top), .016, "coal")
        a.rod((*high,top+.05), (*end,top+.05), .013, "ink")
        a.rod((*p,bottom-.067), (*q,bottom-.067), .012, "seam")
        n = round(dist(p,q)/.14)
        for j in range(1,n):
            a.rod((*interpolate(p,q,j/n),bottom), (*interpolate(high,end,j/n),top),
                  .007, "ink", 4)


def elevation(a, start, end, eave, long_side):
    # Local U follows the street. Positive D recedes under the eaves.
    length = dist(start,end)
    dx, dz = ((end[i]-start[i])/length for i in (0,1))

    def point(u,d,h):
        return start[0]+dx*u+dz*d, start[1]+dz*u-dx*d, h

    def panel(u,v,b,t,d,key):
        a.face(key,[point(u,d,b),point(v,d,b),point(v,d,t),point(u,d,t)])

    def shelf(u,v,b,t,d,D,key):
        shape = Polygon([point(x,z,0)[:2] for x,z in ((u,d),(u,D),(v,D),(v,d))])
        a.solid(shape,b,t,key)
        a.flat(shape,b,key)

    # Glass returns are open at the corners, visible above and beneath
    # the projecting limestone screen. No branding from the study photo.
    a.face("ink",[point(0,0,eave-.085),point(length,0,eave-.085),
                  point(length,.48,eave-.085),point(0,.48,eave-.085)])
    left, right = .30, length-.30
    n = round((right-left)/.187)
    panel(left,right,.032,eave-.08,.296,"smoke")
    for j in range(n):
        u = left + (right-left)*j/n
        panel(u,u+.016,.034,eave-.083,.282,"ink")
        panel(u+.016,u+.022,.034,eave-.083,.284,"seam")
        if j % 3 == 1:
            panel(u+.023,u+.153,2.38,eave-.088,.294,"mirror")
    for level in (.36,.56,1.17,1.8,2.4,2.678):
        panel(left,right,level,level+.012,.277,"ink")
    for j in range(6 if long_side else 3):
        u = length*.5 + (j-(2.5 if long_side else 1))*.27
        panel(u-.126,u+.126,.035,.31,.26,"atrium")
        for side in (-1,1):
            panel(u+side*.055-.004,u+side*.055+.004,.123,.212,.249,"steel")
            panel(u+side*.125-.004,u+side*.125+.004,.034,.31,.25,"steel")
        panel(u-.13,u+.13,.306,.321,.24,"steel")
        panel(u-.005,u+.005,.035,.306,.247,"ink")

    # Ivory screen band and interlocking stone key pattern. Each pocket
    # exposes dark shadow behind the crossbars rather than a baked photo.
    lo, hi = .68, length-.68
    field = lo + (hi-lo)*(.64 if long_side else 1)
    shelf(lo,hi,.561,.665,.071,.307,"limestone")
    shelf(lo,hi,2.257,2.429,.071,.307,"limestone")
    shelf(lo,lo+.11,.665,2.257,.071,.306,"limestone")
    shelf(field-.11,hi,.665,2.257,.071,.306,"limestone")
    lo += .11
    hi = field-.11
    panel(lo,hi,.665,2.257,.133,"sash")
    cells = round((hi-lo)/.228)
    pitch = (hi-lo)/cells
    for row in range(7):
        b = .665 + row*(2.257-.665)/7
        h = (2.257-.665)/7
        panel(lo,hi,b,b+.018,.072,"sill")
        for k in range(cells):
            x = lo + pitch*k
            for off in (0,.5):
                u = x+pitch*off
                panel(u,u+.016,b+.018,b+h,.072,"sill")
                y = b + (.089 if ((row+k)%2==0)==(off==0) else .15)
                panel(u+.016,u+pitch*.5,y-.009,y+.009,.072,"sill")
                # Alternate teeth above and below the crossbar.
                start_y,end_y = (y+.009,b+h) if y-b<.1 else (b+.018,y-.009)
                panel(u+pitch*.245,u+pitch*.245+.015,start_y,end_y,.072,"sill")
    return cells*7


def grand_theatre(a):
    """Photo-based reconstruction using the registered r7/65 southwest view."""
    a.model.group = "04 | Grand Theatre"
    building, plan = a.lookup[OUTLINE]
    roof = a.lookup[ROOF][1]
    # The BBBike source way 1395761569 has min_height=30, height=38.
    # v9 has an estimated 26m height for that part. Keep source data intact.
    eave, top = 30*a.u, 38*a.u
    a.solid(plan,-.008,.036,"basalt","stone")
    body = Polygon(roof.exterior).buffer(-.30,join_style="mitre")
    a.solid(body,.031,eave-.076,"smoke")
    for key in (REAR, REAR_CAP):
        item, outline = a.lookup[key]
        a.solid(outline,.028,item["height"]["renderHeightM"]*a.u,"limestone","felt")
    hip_roof(a,roof,eave,top)
    se, ne, nw, sw = list(roof.exterior.coords)[:4]
    cells = elevation(a,nw,sw,eave,False) + elevation(a,sw,se,eave,True)
    a.report["grandTheatre"] = {
        "id":building["id"],"footprints":sorted(THEATRE_PARTS),
        "eaveAndRoofTagsM":[30,38],"source":"BBBike OSM way 1395761569",
        "southWestScreenCells":cells,
        "detailEvidence":"Estimated from the registered r7 exterior photo. No image pixels used."
    }
