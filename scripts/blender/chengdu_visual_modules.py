"""Street modules shared by the Chengdu route and the reusable GLB exports."""
import math
from shapely.affinity import scale
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union


PALETTE = {
    "road": "41494f", "stone": "bcb2a1", "roof": "46535a", "tile-light": "657078",
    "cream": "e5d7bc", "green": "667952", "wood": "724b37", "wood-light": "b49972",
    "brick": "9a7764", "granite": "847f75", "plaza-light": "d6cbbc", "plaza-dark": "a89784",
    "plaza-rose": "b7826f", "window-warm": "daae77", "window-amber": "bd8b60",
    "glass": "4d747d", "glass-light": "8baeb0", "glass-sky": "a8c1c2",
    "rust": "bb5745", "teal": "477e78", "honey": "d39159", "charcoal": "282d31",
    "white": "f0e7d5", "column": "ac7970", "sport-blue": "597c83", "track": "a97868",
    "paving-shadow": "a19888", "road-shadow": "383e45",
}


def weighted_style(feature_id, shape, zone):
    code = sum(ord(char) for char in feature_id[-7:])
    if zone == "taikoo":
        style = "glass" if code % 4 == 0 and shape.area >= 9 else "timber"
        return style, 2.82 + (code % 3) * .57
    return "retail", min(12.8, 4.5 + math.sqrt(shape.area) * .51 + (code % 3) * .38)


class Bay:
    def __init__(self, batch, start, end):
        self.batch = batch
        self.x, self.z = start
        self.length = math.dist(start, end)
        self.dx, self.dz = (end[0] - self.x) / self.length, (end[1] - self.z) / self.length
        self.nx, self.nz = self.dz, -self.dx

    def point(self, at, offset):
        return self.x + at*self.dx + offset*self.nx, self.z + at*self.dz + offset*self.nz

    def panel(self, at, width, bottom, top, material, offset=.025):
        self.batch.wall(self.point(at + width/2, offset), self.point(at - width/2, offset),
                        bottom, top, material)

    def beam(self, at, width, bottom, top, back, front, material):
        outline = Polygon([self.point(at-width/2, back), self.point(at+width/2, back),
                           self.point(at+width/2, front), self.point(at-width/2, front)])
        self.batch.extrude(outline, bottom, top, material, material)

    def sign(self, target, label, at, height, width, offset, tall=None):
        x, z = self.point(at, offset)
        sign = [round(x, 3), round(z, 3), round(height, 3), math.atan2(self.nx, self.nz), width, label]
        if tall:
            sign.append(tall)
        target.append(sign)


def curtain_wall(bay, height, trim, bottom=1.7):
    width = bay.length
    count = max(2, min(16, math.ceil(width / .72)))
    step = width / count
    levels = max(1, min(7, math.ceil((height-bottom)/1.19)))
    course = (height - bottom) / levels
    for level in range(levels):
        sill = bottom + level * course
        bay.panel(width/2, width*.98, sill, sill+.095, trim, .044)
        for index in range(count):
            at = (index + .5) * step
            tint = ("glass", "glass-light", "glass", "glass-sky", "glass")[((index*3 + level) % 5)]
            bay.panel(at, step*.945, sill+.102, sill+course-.065, tint)
            if index:
                bay.panel(index*step, .038, sill+.1, sill+course-.05, trim, .05)


def shop_windows(bay, columns, style):
    width = bay.length
    step = width / columns
    trim = "wood" if style == "timber" else "charcoal"
    bay.beam(width/2, width*.975, .07, .22, -.055, .095, "granite")
    for index in range(columns):
        at = (index+.5) * step
        bay.panel(at, step*.87, .22, 1.58, trim)
        bay.panel(at, step*.77, .28, 1.51, "window-warm" if index%3 != 1 else "glass-light", .051)
        bay.panel(at, step*.60, .44, .535, "window-amber", .055)
        bay.panel(at, step*.60, .75, .797, "cream", .059)
        bay.panel(at, step*.60, 1.06, 1.095, "cream", .059)
        bay.panel(at, .042, .27, 1.54, trim, .068)
        bay.panel(at, step*.77, 1.25, 1.29, trim, .068)


def timber_front(bay, height, frontal):
    width = bay.length
    bay.beam(width/2, width*.98, 1.69, 1.82, -.07, .16, "wood")
    bay.beam(width/2, width*.98, height-.22, height-.09, -.07, .14, "wood")
    bay.panel(width/2, width*.98, 1.89, height-.36, "wood")
    count = max(4, min(26, round(width/.28)))
    for index in range(count):
        at = (index+.5)*width/count
        bay.panel(at, width/count*.69, 1.94, height-.40,
                  "glass" if index%3 else "glass-light", .045)
        bay.panel(at+width/count*.42, .07, 1.87, height-.32, "wood-light", .075)
    if frontal:
        bay.beam(width/2, width*.88, 1.78, 1.87, -.045, .22, "roof")
        for at in (width*.12, width*.87):
            bay.beam(at, .10, .22, 1.69, -.035, .11, "wood")


def street_facades(batch, shape, height, style, frontage, obstacles, corridor, signs, labels, seed):
    ring = list(orient(shape).exterior.coords)
    edges = []
    for start, end in zip(ring, ring[1:]):
        length = math.dist(start, end)
        if length < 1.2:
            continue
        bay = Bay(batch, start, end)
        edge = LineString([start, end])
        point = Point(bay.point(length/2, .35))
        clearance = obstacles.distance(point)
        if clearance > .085:
            edges.append((corridor.distance(edge.centroid) + 2/max(1, length), clearance, bay))
    edges.sort(key=lambda edge: edge[0])
    for index, (_, clearance, bay) in enumerate(edges[:5]):
        width = bay.length
        front = (index == 0 or (index == 1 and clearance > .30)) and width > 1.6 and frontage
        if style == "timber":
            timber_front(bay, height, front)
        else:
            trim = "charcoal" if style == "glass" else ("cream" if seed%3 else "granite")
            curtain_wall(bay, height, trim)
            if style == "retail":
                bay.beam(width/2, width*.985, 1.67, 1.89, -.07, .12, trim)
                bay.beam(width/2, width*.985, height-.19, height, -.08, .10, trim)
                for at in (width*.042, width*.958):
                    bay.beam(at, .11, 1.9, height-.19, -.045, .08, trim)
        if not front:
            continue
        columns = max(1, min(6, round(width/1.42)))
        shop_windows(bay, columns, style)
        if style == "retail":
            color = ("rust", "teal", "honey", "wood")[seed%4]
            projection = .17 if clearance < .29 else .26
            bay.beam(width/2, width*.97, 1.65, 1.78, -.05, projection, color)
            bay.beam(width/2, width*.97, 1.81, 2.13, -.01, .13, "charcoal")
        else:
            bay.beam(width/2, width*.82, 1.74, 2.01, -.01, .12, "wood")
        row = labels.pop(0) if labels and index == 0 else 5+(seed+index)%8
        bay.sign(signs, row, width/2, 1.971 if style == "retail" else 1.887,
                 min(4.6, width*.81), .143, .26 if style == "retail" else .219)
        if style == "retail" and index == 0 and width >= 2.7 and seed%3 != 0 and clearance > .29:
            at = width*.12
            center = min(height-1, 3.35)
            bay.beam(at, .43, center-.8, center+.8, .07, .25, ("rust", "teal", "honey")[seed%3])
            bay.sign(signs, row, at, center, .44, .265, 1.54)


def tile_roof(batch, shape, y, vertex, ribs=True):
    outline = shape.minimum_rotated_rectangle
    if outline.area < 1 or shape.area / outline.area < .74 or shape.interiors:
        return False
    # Limit the modest overhang to the same tolerance in every direction.
    rim = shape.buffer(.095, quad_segs=2)
    for factor in (1.02, .99, .95, .9, .83, .76):
        roof = scale(outline, xfact=factor, yfact=factor, origin="center")
        if rim.covers(roof):
            break
    else:
        return False
    points = list(orient(roof, sign=-1).exterior.coords)[:-1]
    if math.dist(points[0], points[1]) < math.dist(points[1], points[2]):
        points = points[1:] + points[:1]
    a, b, c, d = points
    length = math.dist(a, b)
    span = math.dist(a, d)
    peak = min(1.32, .41*span)

    def point(u, v, offset=0):
        return vertex(a[0] + (b[0]-a[0])*u + (d[0]-a[0])*v,
                      a[1] + (b[1]-a[1])*u + (d[1]-a[1])*v,
                      y+peak*(1-(1-2*min(v, 1-v))**1.2)+offset)

    bands = (0, .13, .33, .5, .67, .87, 1)
    for lower, upper in zip(bands, bands[1:]):
        batch.face("roof", [point(0,lower),point(1,lower),point(1,upper),point(0,upper)])
        if ribs:
            for col in range(1, min(28, max(3, round(length/.24)))):
                rows = min(28, max(3, round(length/.24)))
                u = col/rows
                delta = min(.013, .024/length)
                batch.face("tile-light", [point(u-delta,lower,.017),point(u+delta,lower,.017),
                                         point(u+delta,upper,.017),point(u-delta,upper,.017)])
    batch.face("wood", [point(0,0), point(0,.5), point(0,1)])
    batch.face("wood", [point(1,1), point(1,.5), point(1,0)])
    for start, end in ((a,b),(c,d)):
        batch.extrude(LineString([start,end]).buffer(.052,cap_style="flat"), y-.085, y+.024, "wood","roof")
    ra, rb = ((a[0]+d[0])/2, (a[1]+d[1])/2), ((b[0]+c[0])/2, (b[1]+c[1])/2)
    batch.extrude(LineString([ra,rb]).buffer(.061,cap_style="flat"), y+peak-.07, y+peak+.08,
                  "charcoal","tile-light")
    return True


def paving(batch, shape, y, width, height, limit=640):
    if shape.is_empty:
        return
    x0,z0,x1,z1 = shape.bounds
    columns = math.ceil((x1-x0)/width)
    rows = math.ceil((z1-z0)/height)
    for row in range(rows):
        for column in range(-1, columns):
            if (row*17 + column*13)%4 == 0 or row*columns+column >= limit:
                continue
            x, z = x0 + (column+(row%2)*.5)*width, z0+row*height
            slab = box(x+.014,z+.014,x+width-.014,z+height-.014).intersection(shape)
            if slab.area >= .035:
                batch.polygon(slab,y,("stone","plaza-light","plaza-dark","cream")[(row*5+column*3)%4])


def plaza_art(batch, shape, ellipse, trees, vertex):
    disk = ellipse(0,0,12.5,10.35).intersection(shape)
    west, east = ellipse(-5.87,.22,3.31,3.31), ellipse(5.87,.22,3.44,3.44)
    paving(batch, shape.difference(disk), .068, 1.12, .72)
    middle = disk.difference(west.union(east))
    curve = [(-12.5,0),(-10.4,-3.7),(-7,-4.35),(-3.9,-3.45),(-2,-1.63),
             (0,.22),(2,2.07),(3.9,3.89),(7,4.79),(10.4,4.14),(12.6,.44)]
    divider = Polygon([*curve,(13,12),(-13,12)])
    batch.polygon(middle.intersection(divider), .074, "plaza-light")
    batch.polygon(middle.difference(divider), .074, "plaza-dark")
    batch.polygon(LineString(curve).buffer(.046).intersection(middle),.078,"plaza-rose")
    batch.polygon(ellipse(0,0,1.14,1.14),.084,"granite")
    batch.polygon(ellipse(0,0,1.03,1.03),.088,"gold")
    batch.polygon(ellipse(0,0,.31,.31),.094,"plaza-rose")
    for index in range(12):
        theta = math.tau*index/12
        ray = [(radius*math.cos(theta+turn), radius*math.sin(theta+turn))
               for radius,turn in ((.37,0),(.58,.09),(.80,.23))]
        batch.polygon(LineString(ray).buffer(.025,cap_style="flat"), .094, "plaza-light")
    for x, radius in ((-5.87,3.31),(5.87,3.44)):
        outside = ellipse(x,.22,radius,radius)
        inner = ellipse(x,.22,radius-.41,radius-.41)
        batch.polygon(outside.difference(inner),.076,"granite")
        batch.polygon(inner,.079,"water" if x>0 else "plaza-dark")
        for index in range(3):
            r = 1.1 - index*.26
            batch.extrude(ellipse(x,.22,r,r),.08,.13+.11*index,"granite","plaza-light")
        if x > 0:
            batch.extrude(ellipse(x,.22,.19,.19),.26,1.44,"gold","white")
            for index in range(40):
                def point(step, edge):
                    t=step/40
                    angle=t*math.tau*1.48
                    radius=.96-.79*t+edge*.065
                    return vertex(x+radius*math.cos(angle),.22+radius*math.sin(angle),.42+t*1.18)
                corners=[point(index,-1),point(index,1),point(index+1,1),point(index+1,-1)]
                batch.face("gold",corners)
                batch.face("gold",list(reversed(corners)))
            for index in range(12):
                theta = math.tau*index/12
                spoke = LineString([(x+r*math.cos(theta),.22+r*math.sin(theta)) for r in (1.12,radius-.44)])
                batch.polygon(spoke.buffer(.02,cap_style="flat"),.093,"glass-sky")
    for x in (-10.25,10.25):
        for z in (-6.1,6.5):
            batch.block(x,z,.06,3.32,1.12,.12,"granite")
            batch.block(x,z,.177,3.15,.97,.05,"green")
            trees.extend(((x-.85,z), (x+.85,z)))
            for index in range(7):
                batch.block(x-1.27+index*.42,z,.23,.27,.33,.06,
                            "plaza-rose" if index%3 else "honey")


def science_museum(batch, shape, height):
    batch.extrude(shape, 0, height, "cream", "granite")
    for index in range(4):
        step = shape.buffer(.25).intersection(box(-8,-25,7,-22.31-index*.13))
        batch.extrude(step, .02, .09*(index+1), "granite", "plaza-light")
    for x0,x1,z in ((-7.70,-4.06,-22.71),(-3.93,2.85,-22.35),(2.89,6.39,-22.93)):
        bay = Bay(batch,(x1,z),(x0,z))
        bay.beam(bay.length/2,bay.length*.98,4.93,height+.07,-.06,.115,"column")
        bay.beam(bay.length/2,bay.length*.98,3.78,3.97,-.04,.115,"cream")
        curtain_wall(bay,4.91,"column",3.99)
        for index in range(1,math.ceil(bay.length/.68)):
            at = index*bay.length/math.ceil(bay.length/.68)
            bay.panel(at,.39,.71,3.63,"glass")
            bay.beam(at+.25,.15,.39,3.82,-.025,.19,"column")
            bay.beam(at+.25,.24,3.63,3.82,-.04,.218,"plaza-light")
    batch.extrude(shape.buffer(-.62),height,height+.36,"cream","column")


def stadium(batch, shape):
    center = shape.centroid
    roof = shape.difference(shape.buffer(-2.32))
    batch.extrude(shape.difference(shape.buffer(-.42)),0,.32,"granite","granite")
    batch.extrude(roof,1.9,2.24,"granite","plaza-light")
    batch.extrude(shape.buffer(-.28).difference(shape.buffer(-1.96)),2.24,2.35,"granite","cream")
    interior = shape.buffer(-2.25)
    batch.polygon(interior,.071,"track")
    batch.polygon(shape.buffer(-3.13),.079,"green")
    side = shape.exterior
    for index in range(48):
        p = side.interpolate((index+.5)/48, normalized=True)
        dx, dz = center.x-p.x, center.y-p.y
        length = math.hypot(dx,dz)
        nx,nz=dx/length,dz/length
        tip = (p.x+nx*.16,p.y+nz*.16)
        end = (p.x+nx*2.02,p.y+nz*2.02)
        beam = LineString([tip,end]).buffer(.045,cap_style="flat").intersection(shape)
        batch.extrude(beam,2.34,2.44,"granite","sport-blue")
        x,z=p.x+nx*.73,p.y+nz*.73
        wall = Bay(batch,(x-nz*.077,z+nx*.077),(x+nz*.077,z-nx*.077))
        wall.beam(.077,.145,.21,2.04,-.05,.055,"cream")


def terrace_props(batch, x, z, kind, oval):
    if kind == "tea":
        batch.block(x,z,.58,.62,.62,.068,"wood")
        for dx in (-.24,.24):
            for dz in (-.24,.24):
                batch.block(x+dx,z+dz,.055,.048,.048,.535,"wood-light")
        for dx in (-.155,.155):
            oval(batch,x+dx,z,.686,.061,.061,.034,"white",8,4)
        for sign in (-1,1):
            dx=x+sign*.53
            batch.block(dx,z,.31,.29,.31,.045,"wood-light")
            batch.block(dx+sign*.14,z,.35,.045,.31,.28,"wood-light")
            for xoff in (-.11,.11):
                for dz in (-.11,.11):
                    batch.block(dx+xoff,z+dz,.055,.035,.035,.255,"wood")
    if kind == "bench":
        for dz in (-.10,.03,.16):
            batch.block(x,z+dz,.43,1.18,.106,.052,"wood-light")
        for dx in (-.46,.46):
            batch.block(x+dx,z,.06,.062,.28,.37,"charcoal")
            batch.block(x+dx,z+.15,.45,.052,.052,.34,"charcoal")
        batch.block(x,z+.15,.666,1.17,.066,.113,"wood")
    if kind == "bin":
        batch.block(x,z,.07,.34,.32,.54,"teal")
        batch.block(x,z,.60,.36,.34,.06,"charcoal")
        batch.block(x,z-.164,.457,.166,.018,.061,"charcoal")
    if kind == "lamp":
        batch.block(x,z,.055,.102,.105,2.93,"charcoal")
        batch.block(x+.21,z,2.94,.51,.105,.1,"charcoal")
        oval(batch,x+.42,z,2.914,.157,.093,.058,"window-warm",8,4)


def bicycle(batch, x, z, vertex):
    radius = .215
    for dx in (-.38,.38):
        for i in range(16):
            corners = []
            for step,r in ((i,radius),(i+1,radius),(i+1,radius-.039),(i,radius-.039)):
                theta = math.tau*step/16
                corners.append(vertex(x+dx+r*math.cos(theta),z,radius+.046+r*math.sin(theta)))
            batch.face("charcoal",corners)
            batch.face("charcoal",list(reversed(corners)))
    for a,b in [((-.38,.26),(-.14,.57)),((-.14,.57),(.27,.55)),
                ((.27,.55),(.38,.26)),((-.38,.26),(.03,.29)),
                ((-.14,.57),(.03,.29)),((.03,.29),(.27,.55)),((.27,.55),(.22,.76))]:
        dx,dy=b[0]-a[0],b[1]-a[1]
        length=math.hypot(dx,dy)
        nx,ny=-dy*.019/length,dx*.019/length
        corners=[vertex(x+px+sign*nx,z,py+sign*ny) for (px,py),sign in ((a,1),(b,1),(b,-1),(a,-1))]
        batch.face("teal",corners)
        batch.face("teal",list(reversed(corners)))
    batch.block(x-.15,z,.585,.16,.078,.035,"charcoal")
    batch.block(x+.22,z,.747,.05,.24,.035,"charcoal")


def export_modules(mesh, attach, mats, export, destination, vertex):
    roof = mesh()
    tile_roof(roof, box(-2,-1,2,1), 0, vertex)
    glazing = mesh()
    glazing.extrude(box(-2,0,2,2),0,3.25,"glass","granite")
    curtain_wall(Bay(glazing,(2,2),(-2,2)),3.25,"charcoal",.19)
    timber = mesh()
    timber.extrude(box(-2,0,2,.32),0,3.25,"cream","wood")
    bay = Bay(timber,(2,.32),(-2,.32))
    timber_front(bay,3.25,True)
    shop_windows(bay,3,"timber")
    for name, module in (("taikoo-tile-roof",roof),("taikoo-glass-box",glazing),
                         ("taikoo-timber-front",timber)):
        root = attach(name)
        module.emit(root,(0,0),mats)
        export(root,destination/(name+".glb"))
        for obj in root.children_recursive:
            obj.hide_render = True
