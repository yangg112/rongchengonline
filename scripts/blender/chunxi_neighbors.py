"""Facades outside the four south-walk shops. X,Z are the locked v9 axes.

The market corners, bronze ribs and shop panels interpret the local private
Chunxi views. No source pixels or real tenant names enter these meshes.
"""
from shapely.geometry import Point
from chunxi_ifs import IFS_LAYER, IFS_COLLISION, Wall, glyphs, sign


# Preserve the original collision shells. A tower on a shared party wall
# starts at the roof of the adjacent shop, never across its display windows.
TOWERS = {
    # envelope, podium, fin, spandrel, glass, rhythm
    "building-6536851072-0-0": ("building-6090652780-0-26", "sill", "ifs-teal", "atrium", 3),
    "building-6532701950-0-1": ("building-6090652780-0-26", "ifs-silver", "ifs-deep", "ifs-blue", 4),
    "building-6535418990-0-0": ("building-3149417810-0-6", "cladding", "rail", "smoke", 2),
    "building-6536851182-0-0": ("building-6090652780-0-24", "rail", "ifs-joint", "ifs-pane", 5),
}
MARKETS = {
    # original ring indices of the active shop elevations
    "building-6529709300-0-24": ((0,3), "锦庭", "ifs-clay", "ifs-light", "gallery"),
    "building-6529709300-0-26": ((0,1,5), "玉光", "ifs-teal", "ifs-linen", "limestone"),
    "building-4986502570-0-31": ((0,1), "蓉里", "ink", "brass", "stone"),
    "building-6090652780-0-24": ((0,4), "蜀锦", "rail", "ifs-light", "gallery"),
}
NEIGHBOR_IDS = frozenset((*TOWERS, *MARKETS))


def upper(w, base, top, fin, band, pane, rhythm):
    """Storey ribbons turn with each mapped chamfer. A two-level mullion
    grid follows the true length of each wall, even on the shallow cutbacks.
    """
    length = w.length
    floors = max(1, round((top-base)/.375))
    pitch = (top-base-.062)/floors
    bays = max(1, round(length/(.145*rhythm)))
    width = length/bays
    w.slab(0,length,base,top,-.009,.012,band)
    for j in range(floors):
        y = base+j*pitch
        bottom = y+pitch*(.24 if rhythm in (2,3) else .12)
        end = y+pitch-.014
        for i in range(bays):
            x = i*width
            # Pairs of operable windows in the taller curtain wall.
            tint = pane if (i*2+j//2)%7 else "ifs-pane"
            w.face(x,x+width,bottom,end,-.015,tint)
            if rhythm == 4 and (i+j)%3 == 1:
                w.face(x+width*.5,x+width*.75,end-.072,end,-.019,"ifs-deep")
        if rhythm == 3:
            w.slab(.003,length-.003,y+.018,y+.043,-.054,-.008,fin,"steel")
        else:
            w.face(0,length,y+.01,y+.021,-.021,"ifs-silver" if rhythm==4 else fin)
    for k in range(1,bays*rhythm):
        x = width*k/rhythm
        if k%rhythm:
            w.face(x-.004,x+.004,base,top-.06,-.022,"steel" if rhythm==4 else band)
        else:
            depth = .074 if rhythm==2 else .042
            w.slab(x-.014,x+.014,base,top-.041,-depth,-.008,fin)
            if rhythm==2:
                w.face(x-.005,x+.005,base,top-.046,-depth-.002,"brass")
    # Wrap the corner with a full-height return and cap the parapet.
    w.slab(-.012,.022,base,top,-.061,.015,fin)
    w.slab(0,length,top-.06,top+.019,-.067,.015,fin,"steel")
    w.face(0,length,top-.047,top-.033,-.069,band)


def window(w,l,r,door,trim):
    """Two recessed doors or a framed window with stepped backlit shelves."""
    centre=(l+r)/2
    w.a.model.group=IFS_COLLISION
    w.slab(l,r,.015,.332,-.027,.003,"ifs-deep")
    for x in (l,(l+centre)/2,centre,(r+centre)/2,r):
        w.slab(x-.006,x+.006,.023,.325,-.063,-.021,"ink")
        w.face(x-.002,x+.002,.044,.319,-.064,trim)
    w.a.model.group=IFS_LAYER
    for i in range(4):
        start=l+i*(r-l)/4+.006
        end=l+(i+1)*(r-l)/4-.006
        if door and i in (1,2):
            w.face(start,end,.028,.254,-.03,"smoke")
            x=centre+(.024 if i==2 else -.024)
            for h in (.114,.207):
                w.rod((x,-.024,h),(x,-.073,h),.004,"brass")
            w.rod((x,-.073,.111),(x,-.073,.21),.005,"brass")
        else:
            w.face(start,end,.03,.252,-.029,"ifs-teal" if i%2 else "ifs-warm")
            w.a.model.group=IFS_COLLISION
            w.slab(start,end,.024,.082,-.06,-.022,"basalt")
            w.a.model.group=IFS_LAYER
            for j in range(2):
                y=.082+j*.076
                w.slab(start,end,y,y+.006,-.062,-.024,"brass")
                for t in range(3):
                    x=start+(end-start)*(.25+.25*t)
                    h=(.044,.033,.056)[(i+j+t)%3]
                    w.slab(x-.011,x+.011,y+.006,y+.006+h,-.051,-.032,
                           ("ifs-linen","ifs-clay","cedarwood")[(i+j+t)%3])
        w.face(start,end,.26,.315,-.03,"atrium")
    w.slab(l,r,.252,.261,-.059,-.021,"ink")
    w.slab(l,r,.315,.325,-.072,-.023,"ifs-light")


def corner(w, top, text, fascia, trim, wall, marks, main):
    """Stone surrounds with recessed brass-framed shop windows,
    lit coves, a projecting cornice and a row of upper clerestories."""
    length = w.length
    n = max(1,round(length/.82))
    bay = length/n
    w.slab(.003,length-.003,.013,.43,-.013,.01,wall)
    for i in range(n):
        l,r = i*bay,(i+1)*bay
        window(w,l+.033,r-.033,i%2==0,trim)
        w.slab(l,l+.025,.018,.35,-.079,-.008,wall)
        w.face(l+.005,l+.013,.056,.316,-.081,trim)
    w.slab(length-.025,length,.018,.35,-.077,-.008,wall)
    w.slab(.005,length-.005,.331,.429,-.086,-.008,fascia)
    w.slab(.003,length-.003,.324,.339,-.148,-.012,"rail","steel")
    w.face(.01,length-.01,.325,.332,-.150,"ifs-light")
    if main:
        sign(w,marks,text,length*.5,-.09,.346,.072,trim)
        for f in (.2,.8):
            w.face(length*f-.055,length*f+.055,.375,.38,-.089,trim)
    if top>1:
        upper(w,.43,top,wall,fascia,"atrium",3 if fascia=="rail" else 4)
    else:
        w.slab(.002,length-.002,.43,top,-.024,.008,fascia)
        for i in range(n):
            x=i*bay
            w.face(x+.031,x+bay-.031,.457,top-.068,-.03,"atrium")
            for j in range(1,5):
                u=x+bay*j/5
                w.face(u-.005,u+.005,.458,top-.067,-.037,"brass")
            w.slab(x,x+.028,.43,top,-.063,-.019,wall)
        w.slab(.003,length-.003,top-.065,top-.044,-.079,-.02,wall)
        w.slab(0,length,top-.024,top+.018,-.117,.009,fascia,"steel")
        w.face(0,length,top-.015,top-.006,-.12,trim)
    return n


def build_neighbors(a):
    a.model.group = IFS_LAYER
    marks = glyphs(a)
    rows=[]
    for key in sorted(NEIGHBOR_IDS):
        source,footprint = a.lookup[key]
        ring = list(footprint.exterior.coords)
        top = source["height"]["renderHeightM"]*a.u+.052
        if footprint.exterior.is_ccw:
            raise ValueError("Review reversed v9 polygon "+key)
        base, windows, shops = .013, 0, 0
        if key in TOWERS:
            podium,fin,band,pane,rhythm = TOWERS[key]
            base = a.lookup[podium][0]["height"]["renderHeightM"]*a.u+.052
        else:
            active,name,fascia,trim,material = MARKETS[key]
        for i,(p,q) in enumerate(zip(ring,ring[1:])):
            w = Wall(a,p,q)
            if w.length < .22:
                continue
            if not footprint.covers(Point(*w.xy(w.length/2,.002))):
                raise ValueError("Review outward normal "+key)
            if key in TOWERS:
                upper(w,base,top,fin,band,pane,rhythm)
            elif i in active:
                shops+=corner(w,top,name,fascia,trim,material,marks,i==active[0])
            else:
                upper(w,base,top,material,fascia,"smoke",3)
            windows+=1
        rows.append(dict(id=key,facades=windows,shops=shops,base=base,top=top,
                         heightEvidence=source["height"]["evidence"]))
    a.report["chunxiNeighbors"]={
        "buildings":rows,
        "estimated":"Shop divisions, cornices, fins, storey pitch and colours interpreted from Chunxi street references. Original v9 outlines and height classes.",
    }
