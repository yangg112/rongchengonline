"""Chunxi south shop bays, in the local Wall frame used by chunxi_ifs.

The four wall lengths come from the registered street. The displays, colours,
glazing divisions and dimensions below are visual estimates. No photo pixels,
brand marks or commercial sign artwork are used.
"""
from collections import Counter
from math import cos, pi, sin

from chunxi_ifs import IFS_COLLISION, IFS_LAYER


# Fascia, jamb and tenant order. Two cases share a single shop entrance.
MILLWORK = {
    "timber":    ("cedarwood", "bronze",     ("coat", "bags", "vases")),
    "limestone": ("ifs-clay",  "ifs-silver", ("books", "coffee", "vases", "bags", "coat")),
    "cladding":  ("ifs-teal",  "bronze",     ("vases", "coat", "coffee", "books","bags")),
    "ink":       ("ink",       "ifs-silver", ("bags", "coat", "books", "coffee", "vases")),
}


def _taper(w, x, d, y, sections, key):
    """A turned display object. Radii and heights are relative to its shelf."""
    for (b, r), (t, s) in zip(sections, sections[1:]):
        w.a.rod(w.p(x, d, y+b), w.p(x, d, y+t), r, key, 8, s)


def _bag(w, x, y, colour):
    # Structured leather shell, stitched flap, handle and latch.
    w.slab(x-.031,x+.031,y,y+.039,-.099,-.068,colour)
    w.face(x-.030,x+.030,y+.021,y+.037,-.100,"ifs-shadow")
    w.face(x-.029,x+.029,y+.023,y+.038,-.101,colour)
    w.face(x-.005,x+.005,y+.017,y+.025,-.102,"brass")
    points=[(x+.015*cos(i*pi/4),-.084,y+.039+.016*sin(i*pi/4)) for i in range(5)]
    for p,q in zip(points,points[1:]):
        w.rod(p,q,.0024,colour,5)


def _display(w, left, right, kind, variant, accent):
    """One plinth and a group of objects behind the front transom and sill."""
    x=(left+right)/2
    half=(right-left)*.5
    y=.094
    w.slab(left,right,.054,y,-.108,-.045,"ifs-linen" if variant%2 else "timber","bronze")
    w.face(left,right,.080,.084,-.109,"ifs-warm")
    if kind=="coat":
        # A hanging rail with two different fabric silhouettes and lapels.
        w.rod((left,-.075,.269),(right,-.075,.269),.003,"bronze")
        for i in (-1,1):
            u=x+i*half*.45
            colours=("ifs-linen",accent) if variant%2 else (accent,"ifs-warm")
            key=colours[0 if i==1 else 1]
            w.rod((u,-.075,.269),(u,-.075,.246),.0017,"bronze",5)
            hem=y+(.014 if i==1 else .054)
            for s in (-1,1):
                def patch(mat,*pts):
                    w.a.face(mat,[w.p(u+s*du,d,h) for du,d,h in pts])
                patch(key,(0,-.089,hem),(.034,-.080,hem),(.024,-.077,.236),(0,-.089,.248))
                patch(key,(.017,-.084,.221),(.032,-.082,.237),(.049,-.079,.165),(.035,-.084,.157))
                patch("ifs-teal" if i==1 else "ifs-linen",
                      (0,-.091,.197),(.019,-.088,.236),(.007,-.090,.246))
    elif kind=="bags":
        # Stepped podiums keep the rear items visible at player eye level.
        for i,h in enumerate((.006,.078,.035)):
            u=x+(i-1)*half*.63
            w.slab(u-.038,u+.038,y,y+h,-.105,-.051,"ifs-teal","bronze")
            _bag(w,u,y+h,(accent,"ifs-linen","ifs-clay")[(i+variant)%3])
    elif kind=="vases":
        for i,h in enumerate((.075,.136,.055)):
            u=x+(i-1)*half*.57
            h*=.76 if variant%2 else 1
            _taper(w,u,-.079,y,[(0,.018),(.34*h,.026),(.67*h,.020),(.81*h,.008),(h,.010)],
                   ("ifs-linen","ifs-clay","ifs-teal")[(i+variant)%3])
            w.rod((u,-.079,y+h),(u,-.079,y+h+.003),.011,"bronze",8)
    elif kind=="coffee":
        # Espresso machine on a marble counter with a pair of bell shades.
        w.slab(x-.069,x+.069,y,y+.070,-.078,-.047,"ifs-silver")
        w.slab(x-.070,x+.070,y+.042,y+.071,-.106,-.076,accent,"ifs-silver")
        w.face(x-.058,x+.058,y+.053,y+.057,-.107,"ifs-light")
        for i in (-1,1):
            u=x+i*.038
            _taper(w,u,-.093,y,[(0,.008),(.019,.012)],"ifs-linen")
            w.rod((u,-.093,y+.042),(u,-.093,y+.032),.005,"ink")
            u=x+i*half*.63
            w.rod((u,-.078,.287),(u,-.078,.251),.0016,"ink",5)
            _taper(w,u,-.078,.222,[(0,.024),(.028,.007)],"bronze")
            w.rod((u,-.078,.218),(u,-.078,.222),.021,"ifs-light",8)
    else:
        colours=("ifs-clay","ifs-teal","ifs-linen","bronze","ifs-shadow")
        for row in range(2):
            base=y+row*.076
            if row:
                w.slab(left,right,base-.007,base,-.104,-.045,"timber")
            for group in (-1,1):
                u=x+half*.47*group
                for i in range(5):
                    key=colours[(variant+i+row)%len(colours)]
                    if group==1-2*((row+variant)%2):
                        b=base+i*.009
                        w.slab(u-.045,u+.045,b,b+.009,-.098,-.055,key)
                        w.face(u-.039,u+.039,b+.002,b+.007,-.099,"ifs-linen")
                    else:
                        l=u+(i-2.5)*.016
                        h=.043+.006*((i+row)%4)
                        w.slab(l,l+.0155,base,base+h,-.095,-.056,key)
                        w.face(l+.002,l+.013,base+h-.012,base+h-.009,-.096,"bronze")


def _entrance(w,left,right,trim):
    # Door heads are 2.6 m over the pedestrian paving. The brass grab bars
    # have short returns into each leaf and stop below the transom.
    centre=(left+right)*.5
    w.face(left,right,.029,.306,-.038,"ifs-deep")
    w.a.model.group=IFS_COLLISION
    w.slab(left,right,.020,.031,-.107,-.025,"basalt","limestone")
    for edge in (left,right):
        w.slab(edge-.008,edge+.008,.024,.309,-.119,-.021,trim)
    w.a.model.group=IFS_LAYER
    for direction in (-1,1):
        l,r=(left+.008,centre-.002) if direction<0 else (centre+.002,right-.008)
        w.face(l,r,.031,.276,-.057,"ifs-pane")
        w.face(l,r,.031,.043,-.059,trim)
        w.face(l,r,.122,.127,-.060,"ifs-linen")
        handle=centre+direction*.019
        w.rod((handle,-.077,.088),(handle,-.077,.193),.0034,trim)
        for h in (.093,.188):
            w.rod((handle,-.077,h),(handle,-.057,h),.003,trim)
    w.face(centre-.002,centre+.002,.031,.276,-.060,trim)
    w.face(left,right,.276,.285,-.062,trim)
    w.face(left,right,.286,.303,-.060,"ifs-blue")


def _visor(w,l,r,shade,trim):
    # Steel spine, glass blades and a short overhang above the fascia.
    w.slab(l,r,.399,.412,-.211,-.019,"canopy","atrium")
    w.slab(l,r,.394,.414,-.216,-.208,trim)
    for x in (l+.048,r-.048):
        w.slab(x-.005,x+.005,.390,.414,-.212,-.021,"steel")
        # Short fascia sockets and cantilevers carry the panes. Keep the
        # upper storefront free for the first-floor reveals and sign arms.
        w.rod((x,-.021,.421),(x,-.210,.412),.0035,"steel")
        if not shade:
            w.rod((x,-.104,.315),(x,-.200,.394),.0035,trim)
    if shade:
        # Pleated fabric valance under the glazed canopy, with stitched
        # seams, a slim contrasting hem and cantilever brackets.
        strips=10
        for i in range(strips):
            left=l+(r-l)*i/strips
            right=l+(r-l)*(i+1)/strips
            edge=-.248-.006*(i%2)
            end=-.248-.006*((i+1)%2)
            w.a.face(shade,[w.p(left,edge,.306),w.p(right,end,.306),
                            w.p(right,-.105,.353),w.p(left,-.105,.353)])
            w.a.face(shade,[w.p(left,edge,.285),w.p(right,end,.285),
                            w.p(right,end,.306),w.p(left,edge,.306)])
            w.a.face("ifs-linen",[w.p(left,edge-.001,.288),w.p(right,end-.001,.288),
                                  w.p(right,end-.001,.291),w.p(left,edge-.001,.291)])
        for u in (l+.009,r-.009):
            w.rod((u,-.107,.279),(u,-.245,.301),.003,trim)


def storefronts(w, material, count, exposed=None):
    """Replace the ground-floor repeat on one mapped walk frontage."""
    fascia,trim,sequence=MILLWORK[material]
    pitch=w.length/count
    if exposed is None:
        exposed=count
    stats=Counter(bays=exposed,glassCanopies=exposed,doors=exposed,displays=2*exposed)
    offset=len(w.a.retail)//3
    for i in range(exposed):
        origin=i*pitch
        l,r=origin+.025,origin+pitch-.025
        centre=(l+r)/2
        door=centre+(-.036,0,.036)[(i+len(sequence))%3]
        left,right=door-.123,door+.123
        if min(left-l,r-right)<.226:
            raise ValueError("Shop bay too narrow for the registered display cases")
        kind=sequence[(offset+i)%len(sequence)]
        for side,(a,b) in enumerate(((l,left-.008),(right+.008,r))):
            stats[kind]+=1
            w.a.retail.append(kind)
            w.face(a,b,.054,.287,-.047,"chunxi-retail")
            # Only the physical sill, threshold and jambs block the player.
            # Overhead glass, brackets and awnings stay out of the nav grid.
            w.a.model.group=IFS_COLLISION
            w.slab(a,b,.021,.054,-.114,-.020,"basalt","limestone")
            w.a.model.group=IFS_LAYER
            w.slab(a,b,.284,.307,-.113,-.024,"ifs-shadow")
            w.face(a,b,.286,.304,-.114,"ifs-pane")
            w.face(a,b,.282,.286,-.115,"ifs-light")
            _display(w,a+.006,b-.006,kind,2*i+side,("ifs-clay","ifs-teal","ink")[i%3])
            # A single clear skin per vitrine, forward of the physical props.
            # The door is a separate opaque material, no overlapping glass.
            w.face(a+.004,b-.004,.054,.283,-.113,"chunxi-display")
            w.face(a+.008,b-.008,.259,.261,-.114,"ifs-silver")
            jamb=a+.007 if side==0 else b-.007
            w.slab(jamb-.003,jamb+.003,.046,.306,-.115,-.044,trim)
        _entrance(w,left,right,trim)
        w.a.model.group=IFS_COLLISION
        for u in (l-.012,r+.012):
            w.slab(u-.012,u+.012,.019,.397,-.121,-.020,material)
            w.face(u-.004,u+.004,.034,.308,-.122,trim)
        w.a.model.group=IFS_LAYER
        w.slab(l,r,.307,.394,-.110,-.022,fascia)
        w.face(l,r,.310,.316,-.111,trim)
        w.slab(l,r,.385,.392,-.155,-.107,trim)
        shade=i in (1,4) and material in ("limestone","cladding")
        if shade:
            stats["fabricAwnings"]+=1
        w.a.retail.append(kind+str((i+offset)%2))
        if shade:
            w.face(centre-.196,centre+.196,.341,.389,-.113,"chunxi-retail")
        else:
            w.face(l,r,.315,.388,-.113,"chunxi-retail")
        _visor(w,l,r,("ifs-teal" if material=="limestone" else "ink") if shade else None,trim)
    return dict(stats)
