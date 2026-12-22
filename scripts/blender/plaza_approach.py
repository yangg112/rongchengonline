"""Ground the existing Tianfu Square deck and grade its public approaches."""
from shapely import orient_polygons, union_all
from shapely.geometry import Point


DECK_LEVEL = .067
FOUNDATION = -.012
# Local plan units. The deck stays at its existing level throughout the plaza.
PROFILE = ((0., DECK_LEVEL), (.20, .046), (.40, .028), (.63, .008))


def parts(g):
    if g.geom_type == 'Polygon' and not g.is_empty:
        yield g
    elif hasattr(g, 'geoms'):
        for piece in g.geoms:
            yield from parts(piece)


def build_approach(model, square, roads, water, frontage):
    """Join the plaza lip to surrounding grade without changing a street or footprint."""
    model.group = '03 | Tianfu Square approaches'
    excluded = union_all([roads, water, frontage])
    previous = square
    perimeter = square.boundary
    area = 0.
    for (d0,h0),(d1,h1) in zip(PROFILE,PROFILE[1:]):
        outside = square.buffer(d1, quad_segs=4, join_style='round')
        span = outside.difference(previous).difference(excluded)
        def height(x,z):
            d = min(1,max(0,(perimeter.distance(Point(x,z))-d0)/(d1-d0)))
            return h0 + (h1-h0)*d
        model.flat(span,height,'sidewalk')
        # Close the edge at asphalt and obstruction cuts as well as the toe.
        # Ring seams sharing a level are internal and cannot cast a visible gap.
        for p in parts(orient_polygons(span, exterior_cw=True)):
            for ring in (p.exterior,*p.interiors):
                for a,b in zip(ring.coords,list(ring.coords)[1:]):
                    model.face('curb',[(*a,FOUNDATION),(*b,FOUNDATION),(*b,height(*b)),(*a,height(*a))])
        area += span.area
        previous = outside
    # Close the underside of the flat deck where the street touches it and
    # no apron can be added. Only vertical faces are emitted here.
    for poly in parts(orient_polygons(square, exterior_cw=True)):
        for a,b in zip(poly.exterior.coords,list(poly.exterior.coords)[1:]):
            model.face('curb',[(*a,FOUNDATION),(*b,FOUNDATION),(*b,DECK_LEVEL),(*a,DECK_LEVEL)])
    return {'area':round(area,5),'profile':PROFILE,'foundation':FOUNDATION}
