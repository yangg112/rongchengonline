"""Street markings on the audited v9 deck, in local X,Z plan units.

All paint, wear and street fittings here are estimates for the game. The
underlying asphalt, kerbs, building footprints and walk grid stay untouched.
"""
from collections import Counter, defaultdict
import json

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from PIL import Image, ImageDraw
from shapely import STRtree, constrained_delaunay_triangles, prepare, union_all
from shapely.geometry import LineString, Point, Polygon, box
from east_bridge_approaches import HEIGHT as BRIDGE_HEIGHT, JIUYAN_LINKS


def asphalt(objects, out):
    """A seamless six-metre tile. Keep the old normal and roughness maps."""
    rng = np.random.default_rng(2917)
    n = 1024
    y, x = np.mgrid[0:n, 0:n].astype('float32')/n

    def field(size):
        f = rng.standard_normal((size, size), dtype=np.float32)
        u, v = x*size, y*size
        i, j = u.astype(int), v.astype(int)
        a, b = u-i, v-j
        return ((1-a)*f[j,i]+a*f[j,(i+1)%size])*(1-b)+((1-a)*f[(j+1)%size,i]+a*f[(j+1)%size,(i+1)%size])*b

    aggregate = field(548)
    variation = 3.2*field(5) + 3*field(19) + 4.4*field(90)
    chip = np.clip(aggregate-1, 0, 1)*20 - np.clip(-1-aggregate, 0, 1)*17
    wear = variation + chip + aggregate*10 + 5*field(n)
    tile = np.clip(np.array([79,79,78])+wear[:,:,None], 27, 150)
    path = out/'road-aggregate.jpg'
    Image.fromarray(tile.astype('uint8')).save(path, quality=91, subsampling=0)
    img = bpy.data.images.load(str(path))
    img.colorspace_settings.name = 'sRGB'
    for obj in objects:
        shader = obj.active_material.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].links[0].from_node.image = img
        shader.inputs['Normal'].links[0].from_node.inputs['Strength'].default_value = .92


def parts(geometry):
    if geometry.is_empty:
        return
    if geometry.geom_type == 'Polygon':
        yield geometry
    elif hasattr(geometry, 'geoms'):
        for sub in geometry.geoms:
            yield from parts(sub)


def horizontal(obj, level):
    """Only flat tops at the exact deck height can carry markings."""
    verts = obj.data.vertices
    triangles = []
    for face in obj.data.polygons:
        if face.normal.z < .999:
            continue
        if level is not None and abs(face.center.z-level) > .00002:
            continue
        p = Polygon([(verts[i].co.x, -verts[i].co.y) for i in face.vertices])
        if p.area > 1e-10:
            triangles.append(p)
    return union_all(triangles)


def local_frame(line, point):
    d = line.project(point)
    a, b = line.interpolate(max(0,d-.17)), line.interpolate(d+.17)
    dx, dz = (b.x-a.x)/a.distance(b), (b.y-a.y)/a.distance(b)

    def xy(u, v):
        return point.x+dx*u-dz*v, point.y+dz*u+dx*v
    return xy


def rectangle(xy, u, v, w, h):
    return Polygon([xy(u+a*w, v+b*h) for a,b in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))])


def review_plan(out, decks, markings, pos, name, scale):
    """Visual cross-check from the same plan coordinates as the BVH."""
    cx, cz = pos
    w, h = 1220, 840
    image = Image.new('RGB',(w,h),'#cfcaba')
    draw = ImageDraw.Draw(image)
    extent = box(cx-5, cz-5, cx+5, cz+5)
    def pixel(a,b):
        return round(w/2+(a-cx)*scale), round(h/2+(b-cz)*scale)
    for color, geom in [('595b5d',decks['primary']),('595b5d',decks['street']),*markings]:
        if not extent.intersects(geom):
            continue
        for p in parts(geom.intersection(extent)):
            for tri in constrained_delaunay_triangles(p).geoms:
                draw.polygon([pixel(*pt) for pt in tri.exterior.coords], '#'+color)
    image.save(out/(name+'.png'))


def finish_roads(objects, layer, bounds, out, scale):
    levels = {'primary':.020, 'street':.019}
    road_objects = {o.active_material.name:o for o in objects if o.active_material.name in levels}
    decks = {k:horizontal(road_objects[k],y) for k,y in levels.items()}
    paint = next(o for o in objects if o.active_material.name=='roadpaint')
    original = horizontal(paint,.0202)
    sidewalks = union_all([horizontal(o,None) for o in objects if o.active_material.name=='sidewalk'])
    roads = layer('roads')
    lines = {r['id']:LineString(r['centerline']) for r in roads if r['grade']=='surface'}
    route = box(*bounds).buffer(2)
    elevated = union_all([LineString(r['centerline']).buffer(.87,quad_segs=3)
                          for r in roads if r['grade']=='bridge'])
    plazas = [Polygon(p['outline']).buffer(0) for p in layer('districts')+layer('openSpaces')
              if p['id'] in ('tianfu-square','science-forecourt','renmin-park','kuanzhai')]
    road_mask = route.difference(union_all([*plazas,elevated]))
    safe = {k:g.intersection(road_mask).buffer(-.002,quad_segs=2) for k,g in decks.items()}
    for area in safe.values():
        prepare(area)
    colors = {'paint':'dedbcf', 'line':'c5c5bc', 'yellow':'cfab57',
              'gutter':'414140', 'grate':'777976', 'slot':'222828'}
    counts = Counter()
    detail = defaultdict(list)
    crossings = []
    # An original zebra bar is ~0.36 x 0.048. Dashes are narrower and
    # shorter. Keep these crossings intact and add only at clear approaches.
    bars = [p for p in parts(original) if p.area>.011]
    existing = union_all(bars).buffer(.039,quad_segs=2)
    blocked = []
    counts['retainedZebras'] = len(list(parts(existing)))

    def crossing(key, line, p, span, source):
        if any(p.distance(other)<1.4 for other in crossings) or existing.distance(p)<1:
            return
        xy = local_frame(line,p)
        w = min(.40,span*.45)
        if not safe[key].covers(rectangle(xy,0,0,w+.04,span-.14)):
            return
        n = round((span-.14)/.11)
        spacing = (span-.19)/(n-1)
        stripes = [rectangle(xy,0,(j-(n-1)/2)*spacing,w,.048) for j in range(n)]
        if not all(safe[key].covers(bar) for bar in stripes):
            return
        detail[key,'paint'].extend(stripes)
        crossings.append(p)
        blocked.append(rectangle(xy,0,0,w+.59,span+.04))
        counts['zebras'] += 1
        counts['zebraBars'] += len(stripes)
        # Approach stop bars on the right half of undivided, two-lane streets.
        if key=='street':
            for sign in (-1,1):
                stop = rectangle(xy,-sign*(w*.5+.14),sign*span*.247,.032,span*.39)
                if safe[key].covers(stop):
                    detail[key,'paint'].append(stop)
                    counts['stopBars'] += 1
        records.append({'point':[round(p.x,4),round(p.y,4)],'basis':source,'deck':key})

    records = []
    # These are projections of known public approaches, not new streets.
    for rid, anchor, span, source in [
        ('road-737039920-0-14',lines['road-1002873020-0-9'].coords[0],.80,'Chunxi pedestrian end'),
        ('road-13959373382-0-0',(-17.8,4.9),1.52,'Chengdu Museum entrance'),
    ]:
        line=lines[rid]
        crossing('street' if span<1 else 'primary',line,line.interpolate(line.project(Point(anchor))),span,source)
    paths = [lines[r['id']] for r in roads if r['grade']=='surface' and r['sourceClass']=='path']
    walkers = STRtree(paths)
    motor = [r for r in roads if r['grade']=='surface' and r['sourceClass']!='path'
             and route.intersects(lines[r['id']])]
    streets = STRtree([lines[r['id']] for r in motor])
    widths = {'minor':.80,'secondary':1.25,'tertiary':1.02,'primary':1.52}
    medians = []
    for i,r in enumerate(motor):
        kind = r['sourceClass']
        line = lines[r['id']]
        if kind not in widths or line.length < 1:
            continue
        span = widths[kind]
        key = 'primary' if kind=='primary' else 'street'
        avoid = [streets.geometries[j].buffer(.5*widths.get(motor[j]['sourceClass'],.78)+.23,quad_segs=3)
                 for j in streets.query(line,predicate='dwithin',distance=1.05) if j!=i]
        exclusions = union_all(avoid)
        for idx in sorted(walkers.query(line,predicate='intersects')):
            foot = paths[idx]
            p = foot.intersection(line)
            if p.geom_type!='Point' or p.is_empty or exclusions.distance(p)<.19:
                continue
            a, b = local_frame(line,p)(1,0), local_frame(foot,p)(1,0)
            if abs((a[0]-p.x)*(b[1]-p.y)-(a[1]-p.y)*(b[0]-p.x))>.91:
                crossing(key,line,p,span,'mapped footpath')
        if kind in ('minor','tertiary','secondary') and line.length>2.2 and (
                r.get('name') or r['id']=='road-737039920-0-14'):
            medians.append((line,exclusions))

    # All bands are cut against their actual Blender mesh. Leave junctions,
    # service lanes and bridges clear. Never draw across a change in level.
    clear = union_all(blocked)
    # Remove short remnants of a dashed line ending at a new zebra.
    detail['primary','paint'].extend(p for p in parts(original.difference(clear)) if p.area>.0016)
    for line,exclusions in medians:
        for i in range(int(line.length/.62)):
            a,b = line.interpolate(i*.62+.12),line.interpolate(i*.62+.42)
            dash=LineString([a,b]).buffer(.007,cap_style='flat')
            if safe['street'].covers(dash) and not dash.intersects(exclusions) and not dash.intersects(clear):
                detail['street','yellow'].append(dash)
                counts['streetDashes']+=1

    # Keep the shop-front carriageway flush with the forecourt. There are
    # only two thin outer bands, broken at the actual service access points.
    ifs=lines['road-737039920-0-14']
    for side in (-1,1):
        line=ifs.offset_curve(side*.356)
        edge=line.buffer(.0065,cap_style='flat').difference(clear)
        detail['street','line'].append(edge.intersection(safe['street']))
        seam=ifs.offset_curve(side*.386).buffer(.010,cap_style='flat')
        detail['street','gutter'].append(seam.intersection(safe['street']).difference(clear))
    verge = safe['primary'].intersection(sidewalks.buffer(.08,quad_segs=2)).difference(clear)
    protected = decks['primary'].buffer(-.018,quad_segs=3)
    gutter = verge.difference(protected)
    edge = decks['primary'].buffer(-.039,quad_segs=3).difference(decks['primary'].buffer(-.052,quad_segs=3))
    edge = edge.intersection(verge).difference(original)
    detail['primary','line'].extend(p for p in parts(edge) if p.area>.006)
    grates=[]
    for part in parts(gutter):
        if part.area<.007:
            continue
        for a,b in zip(part.exterior.coords, list(part.exterior.coords)[1:]):
            run=LineString([a,b])
            if run.length<1.6:
                continue
            for d in np.arange(.73,run.length-.40,5.2):
                p=run.interpolate(d)
                if any(p.distance(q)<3.8 for q in grates):
                    continue
                xy=local_frame(run,p)
                for s in (-1,1):
                    if not part.contains(Point(xy(0,s*.008))):
                        continue
                    v=.018*s
                    grate=rectangle(xy,0,v,.078,.027)
                    if not safe['primary'].covers(grate) or not verge.covers(grate) or edge.intersects(grate):
                        continue
                    grates.append(p)
                    slots=union_all([rectangle(xy,j*.009,v,.0045,.018) for j in range(-3,4)])
                    detail['primary','slot'].append(slots)
                    detail['primary','grate'].append(grate.difference(slots))
                    counts['grates']+=1
                    break
    inserts=union_all(detail['primary','grate']+detail['primary','slot'])
    detail['primary','gutter'].extend(p for p in parts(gutter.difference(inserts)) if p.area>.003)

    # Use only the level slab at Jiuyan Bridge. The source lines supply the
    # orientation and the lane types; the paint is a visual estimate.
    jiuyan = {r['id']:LineString(r['centerline']) for r in roads if r['id'] in JIUYAN_LINKS}
    if jiuyan.keys() != set(JIUYAN_LINKS):
        raise ValueError('Missing Jiuyan road records')
    bridge_objects = [o for o in objects if o.active_material.name == 'bridge']
    decks['bridge'] = union_all([horizontal(o,BRIDGE_HEIGHT) for o in bridge_objects])
    bridge_safe = decks['bridge'].buffer(-.028,quad_segs=2)
    prepare(bridge_safe)
    levels['bridge'] = BRIDGE_HEIGHT
    for road_id, line in jiuyan.items():
        if road_id in JIUYAN_LINKS[:2]:
            for i in range(int(line.length/.83)):
                a,b=line.interpolate(i*.83+.15),line.interpolate(i*.83+.49)
                mark=LineString([a,b]).buffer(.008,cap_style='flat')
                if bridge_safe.covers(mark):
                    detail['bridge','paint'].append(mark)
                    counts['bridgeLaneDashes']+=1
        else:
            # The mapped bike line is not always at the slab edge. Use the
            # line toward the carriageways to separate the shared side lane.
            main = jiuyan[JIUYAN_LINKS[0]]
            edges = (line.offset_curve(-.095),line.offset_curve(.095))
            edge=min(edges,key=lambda e: main.distance(e.interpolate(.5,normalized=True)))
            mark=edge.buffer(.0065,cap_style='flat').intersection(bridge_safe)
            detail['bridge','line'].extend(p for p in parts(mark) if p.area>.008)
            counts['bridgeSideLines']+=sum(p.area>.008 for p in parts(mark))
    if counts['bridgeLaneDashes']<40 or counts['bridgeSideLines']<2:
        raise ValueError('Jiuyan lane markings did not fit onto the bridge slab')

    # One vertex-colour batch for all decals, with a measured offset of
    # ~2 mm above each deck. It carries no nav or collision surfaces.
    verts, faces, rgb, plan = [], [], [], []
    for (key,role),items in detail.items():
        color=colors[role]
        rgba=tuple(((int(color[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4))+(1.,)
        height=levels[key]+.0002
        for p in items:
            plan.append((color,p))
            for poly in parts(p):
                for tri in constrained_delaunay_triangles(poly).geoms:
                    if tri.area<1e-7:
                        continue
                    ring=list(tri.exterior.coords)[:-1]
                    if tri.exterior.is_ccw:
                        ring.reverse()
                    indices=range(len(verts),len(verts)+3)
                    faces.append(tuple(indices))
                    verts.extend((x,-z,height) for x,z in ring)
                    rgb.extend(rgba*3)
    mesh=bpy.data.meshes.new('road inlay')
    mesh.from_pydata(verts,[],faces)
    mesh.materials.append(paint.active_material)
    attr=mesh.color_attributes.new(name='Paint',type='BYTE_COLOR',domain='CORNER')
    attr.data.foreach_set('color',rgb)
    mesh.color_attributes.active_color_index=0
    mesh.update()
    paint.data=mesh
    shader=paint.active_material.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(1.,1.,1.,1.)
    nodes=paint.active_material.node_tree
    color=nodes.nodes.new('ShaderNodeVertexColor')
    color.layer_name='Paint'
    nodes.links.new(color.outputs['Color'],shader.inputs['Base Color'])
    asphalt(road_objects.values(),out)
    vertices, triangles = [], []
    for obj in [*road_objects.values(), *bridge_objects]:
        offset=len(vertices)
        vertices.extend(v.co[:] for v in obj.data.vertices)
        triangles.extend(tuple(offset+i for i in p.vertices) for p in obj.data.polygons)
    bvh=BVHTree.FromPolygons(vertices,triangles)
    down=Vector((0,0,-1))
    for face in mesh.polygons:
        hit=bvh.ray_cast(face.center+Vector((0,0,.003)),down,.005)[0]
        if hit is None or abs((face.center.z-hit.z)-.0002)>.00002:
            raise ValueError('Paint lost contact at '+str(face.center))
    counts['supportedFaces']=len(mesh.polygons)
    assert {record['basis'] for record in records} >= {'Chunxi pedestrian end','Chengdu Museum entrance'}
    for name,center in [('museum',(-15.6,4.9)),('ifs',(132.85,27.09))]:
        review_plan(out,decks,plan,center,name+'-plan',170)
    review_plan(out,{'primary':decks['bridge'],'street':Polygon()},plan,(214,190),
                'jiuyan-plan',120)
    summary={'estimated':True,'paintLiftMetres':.0002/scale,'counts':counts,'crossings':records}
    (out/'road-audit.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    print('Street contact audit:',dict(counts),flush=True)
