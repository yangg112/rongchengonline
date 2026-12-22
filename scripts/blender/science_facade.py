"""Science museum south elevation, fitted to the v9 plan and r7 exterior views.

All vertical dimensions and details are photo estimates. Main coordinates are
(east, south, height), as in chengdu_architecture. No reference pixels exported.
"""
from math import cos, sin, tau

from shapely import union_all
from shapely.geometry import box


CENTRE = -.54
EAVES = 2.77
CAP = 3.17
# The paving around the museum ends at the service paths. The outer piers
# and both return walls also touch the lower terrain and need full footings.
FOUNDATION = -.012
# Five columns on either side of the slightly broader central opening.
COLS = sorted(CENTRE + side * (.4025 + i * .67) for side in (-1, 1) for i in range(5))
BAYS = [(x+y)*.5 for x, y in zip(COLS, COLS[1:])]
WINGS = [-6.315, -5.645, -4.975, 3.895, 4.565, 5.235]


def face_z(x):
    # Interpolate the three edges from the v9 plan separately. In particular
    # the eastern wing steps back and is not parallel with the portico.
    if x < -4:
        return -22.7
    if x > 2.86:
        return -22.83 - (x - 2.86) * .12 / 3.56
    return -22.33 - (x + 3.95) * .12 / 6.81


def window_row(a, wall, bottom, top, xs):
    cuts = []
    for x in xs:
        z = face_z(x)
        cuts.append(box(x-.184,z-.092,x+.184,z+.035))
        # Inset structural glazing, slender casements and projecting stone sill.
        a.block(x,z-.078,.368,.026,bottom,top,"smoke")
        a.block(x,z-.036,.392,.12,bottom-.021,bottom+.001,"sill")
        a.block(x,z-.033,.376,.117,top-.004,top+.013,"sill")
        for dx in (-.18,-.096,.096,.18):
            a.block(x+dx,z-.054,.009,.029,bottom,top,"seam")
        for i in range(6):
            y = bottom+.003+(top-bottom-.012)*i/5
            a.block(x,z-.056,.364,.023,y,y+.007,"seam")
    a.solid(wall.difference(union_all(cuts)),bottom,top,"gallery")


def capital(a, x, z):
    # The white collar flares into a ribbed bell. Fold the profile around
    # the full circumference so the outer columns read correctly from below.
    for y0,y1,r0,r1 in ((1.582,1.606,.089,.094),(1.606,1.62,.094,.092),
                        (1.62,1.768,.092,.102),(1.768,1.801,.102,.121),
                        (1.801,1.823,.121,.123)):
        a.rod((x,z,y0),(x,z,y1),r0,"porcelain",24,r1)
    for i in range(16):
        theta = i*tau/16
        a.rod((x+.093*cos(theta),z+.093*sin(theta),1.615),
              (x+.103*cos(theta),z+.103*sin(theta),1.779),.005,"sill",5,.01)
    a.block(x,z,.253,.253,1.823,1.856,"sill")


def entrance(a):
    # Recessed curtain wall. The three middle bays form one tall glass opening.
    a.block(CENTRE,-23.013,6.745,.103,.175,1.851,"mirror")
    for i,x in enumerate(COLS):
        z = -.017*x-22.344
        a.circle(x,z,.101,.177,.345,"granite",16)
        a.circle(x,z,.104,.345,.365,"redstone",16)
        a.rod((x,z,.365),(x,z,1.582),.093,"portico",12,.086)
        capital(a,x,z)
        a.stats["museumColumns"] += 1
        if i not in (4,5):
            a.block(x,-22.91,.149,.144,.178,1.846,"gallery")
            for sign in (-1,1):
                a.block(x+sign*.067,-22.836,.012,.016,.178,1.846,"sill")
        else:
            a.block(x,-22.948,.018,.03,.178,1.846,"ink")
    for i,(x,right) in enumerate(zip(COLS,COLS[1:])):
        c = BAYS[i]
        for j in range(1,5):
            a.block(x+(right-x)*j/5,-22.95,.006,.021,.183,1.847,"ink")
        # Paired glass doors with stainless stiles, bottom rails and D pulls.
        for side in (-1,1):
            dx = c+side*.084
            a.block(dx,-22.905,.165,.041,.179,.452,"smoke")
            for gap in (-.08,.08):
                a.block(dx+gap,-22.879,.007,.015,.179,.455,"seam")
            a.block(dx,-22.877,.167,.017,.179,.196,"seam")
            a.block(c+side*.017,-22.859,.005,.006,.252,.341,"steel")
            for h in (.258,.333):
                a.block(c+side*.017,-22.872,.005,.026,h,h+.005,"steel")
        a.block(c,-22.903,.36,.092,.452,.469,"seam")
    for j in range(12):
        y = .456+j*.122
        a.block(CENTRE,-22.947,6.71,.016,y,y+.006,"ink")
    # The soffit is visible from below the overhang. Model.solid has no bottom.
    a.face("sill", [(-3.93,-23.05,1.846),(2.84,-23.05,1.846),
                    (2.84,-22.353,1.846),(-3.93,-22.353,1.846)])
    for x in COLS:
        a.block(x,-22.675,.018,.635,1.834,1.846,"porcelain")
    for x in (-3.924,2.835):
        for i in range(6):
            y = .236+i*.265
            a.block(x,-22.671,.019,.18,y,y+.102,"mirror")
            a.block(x,-22.671,.024,.01,y,y+.102,"seam")


def tower(a, x, front_z):
    z = front_z-.434
    # Dressed stone over a continuous dark footing. Carry both courses
    # around the returns so a view along the wing never sees under the pier.
    a.block(x,z,.688,.902,FOUNDATION,.068,"basalt")
    a.block(x,z,.676,.89,.068,.193,"granite")
    a.block(x,z,.684,.898,.193,.204,"redstone")
    a.block(x,z,.668,.868,.204,2.944,"gallery")
    for side in (-1,1):
        a.block(x+side*.319,front_z,.021,.028,.204,2.944,"sill")
        a.block(x+side*.338,z,.002,.889,.128,.13,"granitejoint")
        for offset in (-.276,-.092,.092,.276):
            a.block(x+side*.338,z+offset,.002,.002,.068,.193,"granitejoint")
    a.block(x,z+.445,.676,.002,.128,.13,"granitejoint")
    for offset in (-.169,0,.169):
        a.block(x+offset,z+.445,.002,.002,.068,.193,"granitejoint")
    a.block(x,z,.675,.875,2.944,3.054,"granite")
    a.block(x,z,.573,.83,3.054,CAP,"granite")


def south_elevation(a, front, recess):
    # Three visible storeys on each wing, then the continuous top storey.
    lower = front.difference(recess)
    # Only the open portico has a high landing. Along the wings a projecting
    # stone course closes the former air gap below the tiled window wall.
    a.solid(lower.buffer(.012,join_style="mitre"),FOUNDATION,.103,"basalt")
    a.solid(lower.buffer(.019,join_style="mitre"),.103,.117,"wornstep")
    level = .117
    for low in (.223,.83,1.437):
        a.solid(lower,level,low,"gallery")
        level = low+.397
        window_row(a,lower,low,level,WINGS)
    a.solid(lower,level,1.85,"gallery")
    a.solid(front,1.85,2.076,"gallery")
    window_row(a,front,2.076,2.51,BAYS+WINGS)
    a.solid(front,2.51,2.665,"gallery","felt")
    for y,top,offset,mat in ((1.85,1.883,.153,"porcelain"),(1.883,1.996,.134,"granite"),
                             (1.996,2.014,.159,"sill"),(2.014,2.068,.109,"granite"),
                             (2.513,2.537,.046,"sill"),(2.537,2.663,.072,"granite"),
                             (2.663,2.691,.132,"porcelain"),(2.691,2.749,.155,"granite"),
                             (2.749,EAVES,.166,"redstone")):
        a.solid(front.buffer(offset,join_style="mitre").difference(front.buffer(-.031)),y,top,mat)
    # Narrow piers between each pair of windows. The four taller corner
    # pylons carry a two-part stone cap beyond the eaves.
    for x in (*COLS,-5.98,-5.31,4.23,4.9):
        z = face_z(x)
        low = 2.068 if x in COLS else .117
        a.block(x,z,.091,.081,low,2.52,"gallery")
        a.block(x,z+.016,.095,.062,2.515,2.653,"granite")
    for sign in (-1,1):
        for offset,z in ((3.704,-22.19),(6.458,-22.526)):
            x = CENTRE+sign*offset
            front_z = z-.017*x
            tower(a,x,front_z)
    entrance(a)
    a.report["museumSouthElevation"] = {
        "estimated": True, "columns":len(COLS), "casements":len(BAYS)+4*len(WINGS),
        "corniceEstimateM":round(EAVES/a.u,1), "pylonEstimateM":round(CAP/a.u,1)
    }
    a.report["estimatedDetails"].append("Science museum south elevation, colonnade, lettering and tower heights")
