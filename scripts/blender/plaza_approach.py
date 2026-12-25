"""Ground the existing Tianfu Square deck and grade its public approaches."""
from shapely import orient_polygons, union_all
from shapely.geometry import LineString, Point, Polygon


DECK_LEVEL = .067
FOUNDATION = -.012
# Local plan units. The deck stays at its existing level throughout the plaza.
PROFILE = ((0., DECK_LEVEL), (.20, .046), (.40, .028), (.63, .008))
NORTH_CURB = .020
NORTH_RUN = .90
NORTH_CORE = 1.0
NORTH_LIMIT = 1.9


class NorthAccess:
    """Grade the centre gap inside the registered north edge of the square."""

    def __init__(self, square):
        # This edge is a single straight segment in the registered plan.
        def north(x):
            return square.intersection(LineString([(x,-20),(x,0)])).bounds[1]
        self.left = north(-NORTH_LIMIT)
        self.right = north(NORTH_LIMIT)
        if abs(north(0) - self.edge(0)) > 1e-8:
            raise ValueError("Tianfu north access no longer follows a straight plaza edge")
        self.patch = Polygon([self.point(-NORTH_LIMIT,0),self.point(NORTH_LIMIT,0),
                              self.point(NORTH_LIMIT,NORTH_RUN),self.point(-NORTH_LIMIT,NORTH_RUN)])
        if self.patch.difference(square).area > 1e-8:
            raise ValueError("Tianfu north access extends beyond the plaza footprint")
        # The old high sidewalk persists briefly between the traced edge and
        # the asphalt. Its footprint must not cover the lowered ramp toe.
        self.sidewalk_cut = Polygon([self.point(-NORTH_LIMIT,-.16),self.point(NORTH_LIMIT,-.16),
                                     self.point(NORTH_LIMIT,NORTH_RUN),self.point(-NORTH_LIMIT,NORTH_RUN)])

    def edge(self,x):
        return self.left + (x+NORTH_LIMIT)*(self.right-self.left)/(2*NORTH_LIMIT)

    def point(self,x,d):
        # Positive depth goes inward from the north edge.
        return x,self.edge(x)+d

    def height(self,x,z):
        along = 1 - (z-self.edge(x))/NORTH_RUN
        across = (NORTH_LIMIT-abs(x))/(NORTH_LIMIT-NORTH_CORE)
        return DECK_LEVEL-(DECK_LEVEL-NORTH_CURB)*max(0,min(1,along,across))

    def plane_parts(self):
        # The diagonal in each shoulder divides the longitudinal and lateral
        # grades. Split here so Blender exports the same piecewise surface.
        yield Polygon([self.point(-NORTH_CORE,0),self.point(NORTH_CORE,0),
                       self.point(NORTH_CORE,NORTH_RUN),self.point(-NORTH_CORE,NORTH_RUN)])
        for sign in (-1,1):
            toe = self.point(sign*NORTH_CORE,0)
            inner = self.point(sign*NORTH_CORE,NORTH_RUN)
            outer_toe = self.point(sign*NORTH_LIMIT,0)
            outer_inner = self.point(sign*NORTH_LIMIT,NORTH_RUN)
            yield Polygon([toe,inner,outer_inner])
            yield Polygon([toe,outer_inner,outer_toe])


def parts(g):
    if g.geom_type == 'Polygon' and not g.is_empty:
        yield g
    elif hasattr(g, 'geoms'):
        for piece in g.geoms:
            yield from parts(piece)


def build_approach(model, square, roads, water, frontage, north):
    """Join the plaza lip to surrounding grade without changing a street or footprint."""
    model.group = '03 | Tianfu Square approaches'
    excluded = union_all([roads, water, frontage])
    previous = square
    perimeter = square.boundary
    area = 0.
    apron_sections = [
        Polygon([north.point(l,0),north.point(r,0),north.point(r,-.69),north.point(l,-.69)])
        for l,r in zip((-NORTH_LIMIT,-NORTH_CORE,NORTH_CORE),(-NORTH_CORE,NORTH_CORE,NORTH_LIMIT))
    ]
    apron_cut = union_all(apron_sections)
    for (d0,h0),(d1,h1) in zip(PROFILE,PROFILE[1:]):
        outside = square.buffer(d1, quad_segs=4, join_style='round')
        span = outside.difference(previous).difference(excluded)
        def height(x,z):
            d = min(1,max(0,(perimeter.distance(Point(x,z))-d0)/(d1-d0)))
            existing = h0 + (h1-h0)*d
            if abs(x) < NORTH_LIMIT and z < north.edge(x)+1e-8 and z > north.edge(x)-PROFILE[-1][0]-.05:
                return min(existing, north.height(x,z))
            return existing
        model.flat(span.difference(apron_cut),height,'sidewalk')
        for section in apron_sections:
            model.flat(span.intersection(section),height,'sidewalk')
        # Close only the actual edge. Split walls where they cross the apron
        # sections so the curb follows the same top profile as the paving.
        for p in parts(orient_polygons(span, exterior_cw=True)):
            for ring in (p.exterior,*p.interiors):
                for a,b in zip(ring.coords,list(ring.coords)[1:]):
                    points = [a,b]
                    if min(a[1],b[1]) < -7:
                        for x in sorted((-NORTH_LIMIT,-NORTH_CORE,NORTH_CORE,NORTH_LIMIT),
                                        reverse=a[0]>b[0]):
                            if min(a[0],b[0]) < x < max(a[0],b[0]):
                                z = a[1] + (b[1]-a[1])*(x-a[0])/(b[0]-a[0])
                                if north.edge(x)-.69 < z <= north.edge(x)+1e-8:
                                    points.insert(-1,(x,z))
                    for p0,p1 in zip(points,points[1:]):
                        model.face('curb',[(*p0,FOUNDATION),(*p1,FOUNDATION),(*p1,height(*p1)),(*p0,height(*p0))])
        area += span.area
        previous = outside
    # Close the underside using the same grade as the finished deck. Include
    # the ramp toe breakpoints along the edge so the old wall cannot protrude.
    for poly in parts(orient_polygons(square, exterior_cw=True)):
        for a,b in zip(poly.exterior.coords,list(poly.exterior.coords)[1:]):
            points = [a,b]
            if all(abs(z-north.edge(x))<1e-7 for x,z in (a,b)):
                points[1:1] = [north.point(x,0) for x in sorted(
                    (-NORTH_LIMIT,-NORTH_CORE,NORTH_CORE,NORTH_LIMIT),reverse=a[0]>b[0])
                    if min(a[0],b[0]) < x < max(a[0],b[0])]
            for p,q in zip(points,points[1:]):
                def top(v):
                    x,z = v
                    return north.height(x,z) if abs(z-north.edge(x))<1e-7 else DECK_LEVEL
                model.face('curb',[(*p,FOUNDATION),(*q,FOUNDATION),(*q,top(q)),(*p,top(p))])
    return {'area':round(area,5),'profile':PROFILE,'foundation':FOUNDATION}
