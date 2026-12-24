"""Exterior photographs inform the finish of the registered Tianfu courts.

All measurements below are estimates in the compressed plan coordinate system.
They are carried by one render-only layer over the locked r19 access geometry.
"""
from math import cos, sin, pi, tau


LAYER = "05 | Tianfu court finishes"


def medallion_finish(a):
    """Shallow painted metal cap with red sweeps and pale cast scrollwork."""
    def surface(r):
        return max(.1649+.054*(1-(r/.70)**2), .2224-max(0.,r-.142)*.092)

    def p(t,r,h=0):
        return r*cos(t),r*sin(t),surface(r)+h

    radii=(0.,.142,.19,.29,.39,.49,.59,.699,.704)
    for r0,r1 in zip(radii,radii[1:]):
        for j in range(108):
            lo,hi=j*tau/108,(j+1)*tau/108
            pts=[p(lo,r0),p(hi,r0),p(hi,r1),p(lo,r1)]
            a.face("steel" if r0>=.699 else "tianfu-enamel",pts if r0 else pts[1:])
    for n in range(4):
        theta=n*tau/4+.35
        for j in range(22):
            def edges(t):
                mid=theta+1.04*t
                r=.052+.444*t
                w=.24*(1-t)**.74+.014
                return p(mid-w,r,.006),p(mid+w,r,.006)
            lo,hi=edges(j/22),edges((j+1)/22)
            a.face("tianfu-oxide",[lo[0],lo[1],hi[1],hi[0]])
        # Separate silvery relief around the outside of the cap. The curves
        # reproduce the casting treatment without tracing a protected design.
        for j in range(26):
            def scroll(t):
                angle=theta-.28+.72*t
                r=.610+.049*sin(t*tau*1.12)+.012*t
                width=.012+.010*sin(pi*t)**2
                return p(angle,r-width,.007),p(angle,r,.015),p(angle,r+width,.007)
            lo,hi=scroll(j/26),scroll((j+1)/26)
            for k in range(2):
                a.face("steel",[lo[k],hi[k],hi[k+1],lo[k+1]])
    return {"medallionInlays":4,"castReliefs":4}


def sunken_court(a):
    """Glass courses, slender bronze glazing bars and the lower gallery."""
    x, z = 4.42, -.18

    def point(t, r, h):
        return x+r*cos(t), z+r*sin(t), h

    rings = ((.71,-.603), (.88,-.579), (1.06,-.528), (1.24,-.446), (1.424,-.334),
             (1.67,-.291), (1.93,-.245), (2.15,-.275), (2.347,-.303))
    lights = ("tianfu-glass-shade", "tianfu-glass-mid", "tianfu-glass-light")
    for angle in (0, pi):
        count = 26
        t = [angle-.82+1.64*j/count for j in range(count+1)]
        # Leave the two open aprons between the crescents clear. The lower
        # glazing meets the existing roof instead of covering the fountain.
        for j in range(count):
            lo, hi = t[j]+.0028, t[j+1]-.0028
            for k, ((r0,h0),(r1,h1)) in enumerate(zip(rings,rings[1:])):
                variant = 1 if (j+k)%5 else 0
                if (j+3*k)%11 == 3:
                    variant = 2
                a.face(lights[variant],[point(lo,r0+.004,h0),point(hi,r0+.004,h0),
                                        point(hi,r1-.004,h1),point(lo,r1-.004,h1)])
                a.rod(point(t[j],r0,h0+.003),point(t[j],r1,h1+.003),.0055,"patina",4)
                a.rod(point(t[j],r1,h1+.004),point(t[j+1],r1,h1+.004),.005,"steel",4)
        for (r0,h0),(r1,h1) in zip(rings,rings[1:]):
            for edge in (t[0], t[-1]):
                a.rod(point(edge,r0,h0-.003),point(edge,r1,h1-.003),.012,"patina",4)
    # Recessed commercial glazing is read from across the void. No real
    # stores or signs are reproduced. The warm lintels catch the daylight.
    count = 64
    for j in range(count):
        lo, hi = [(j+v)*tau/count for v in (.06,.94)]
        def fascia(radius, low, high, key):
            a.face(key,[point(lo,radius,low),point(hi,radius,low),
                        point(hi,radius,high),point(lo,radius,high)])
        fascia(2.548,-.576,-.189,"mirror" if j%7 else "sash")
        fascia(2.544,-.241,-.194,"weathered")
        fascia(2.539,-.211,-.201,"sill")
        fascia(2.543,-.581,-.544,"basalt")
        for v in (.02,.53 if j%2 else .48):
            t=(j+v)*tau/count
            a.rod(point(t,2.539,-.581),point(t,2.539,-.194),.008,"patina",4)
        if j%4 == 0:
            t=(j+.105)*tau/count
            u,v,_=point(t,2.506,-.617)
            a.circle(u,v,.027,-.617,-.202,"portico",10)
            a.circle(u,v,.032,-.617,-.596,"basalt",10)
    return {"glassPanes":2*26*(len(rings)-1),"galleryBays":count,"galleryColumns":count//4}


def west_court(a):
    """Coping, drain channels and ceramic courses within the existing pool."""
    x, z = -4.42, .18

    def point(t, r, h):
        return x+r*cos(t), z+r*sin(t), h

    courses = ((2.489,.134),(2.482,.144),(2.434,.144),(2.421,.132),(2.414,.107))
    for j in range(96):
        lo,hi=[(j+v)*tau/96 for v in (.015,.985)]
        for k,((r0,h0),(r1,h1)) in enumerate(zip(courses,courses[1:])):
            key=("granitejoint", "weathered", "sill", "pooltile")[k]
            if k==1 and j%8 in (1,2):
                key="fold"
            a.face(key,[point(lo,r1,h1),point(hi,r1,h1),
                        point(hi,r0,h0),point(lo,r0,h0)])
        if j%2==0:
            r = 2.454
            for n in range(3):
                t = (j+.31+n*.165)*tau/96
                a.face("ink",[point(t,r-.011,.1455),point(t+.003,r-.011,.1455),
                              point(t+.003,r+.011,.1455),point(t,r+.011,.1455)])
    return {"copingSegments":96,"drainSlots":144}


def planters(a, h):
    """Open joints on the outside of the existing low retaining beds."""
    count = 0
    for side in (-1,1):
        for direction in (-1,1):
            row, depth = (8.085,1.01) if direction>0 else (-7.055,.67)
            z = row+direction*depth/2
            for panel in range(28):
                x = side*(2.10+(panel+.5)*8.5/28)
                # Upper drip reveal sits above the toe and below the soil.
                w = 8.5/28
                a.block(x,z+direction*.0008,w-.004,.004,h+.008,.122,"sill" if panel%9==2 else "stone")
                a.block(x,z+direction*.005,w-.005,.022,.118,.130,"limestone")
                count+=1
    return count


def lamp_fittings(a, h):
    """Keep the real pedestal centres, with a base and warm lantern cage."""
    for side in (-1,1):
        for j in range(7):
            x,z=side*10.395,-5.6+j*1.84
            a.circle(x,z,.038,h,h+.018,"basalt",12)
            a.circle(x,z,.029,h+.018,h+.06,"patina",12)
            for y in (.389,.735,.779):
                a.circle(x,z,.030,y,y+.011,"brass",10)
            for k in range(6):
                t=tau*k/6
                u,v=x+.062*cos(t),z+.062*sin(t)
                a.rod((x+(u-x)*.87,z+(v-z)*.87,.788),(u,v,.83),.0035,"patina",4)
            a.circle(x,z,.070,.825,.832,"patina",12)
            a.arch_ring(x,z,.044,.851,.073,.833,"patina",12)
            a.arch_ring(x,z,.010,.856,.044,.851,"brass",12)
            a.circle(x,z,.010,.851,.867,"patina",10)
    return 14


def add_finishes(a, h):
    previous = a.model.group
    a.model.group = LAYER
    a.report["tianfuCourtFinishes"] = {
        **medallion_finish(a), **sunken_court(a), **west_court(a),
        "retainingPanels":planters(a,h), "lampFittings":lamp_fittings(a,h),
        "layer":LAYER, "deckHeight":h,
        "basis":"Exterior photo interpretation over the registered plan. Dimensions and finishes estimated.",
    }
    a.model.group = previous
