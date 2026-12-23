"""Inventory for the open v9 game-space data within Chengdu First Ring Road.

Reproducible inputs are tracked v9 processed geometry, tracked runtime
navigation data, and the two tracked R18 footprint-ID lists. No file under
outputs/ or references/private/ is read. Clean-checkout dependency:
``python -m pip install shapely==2.1.2`` then
``python tools/maps/audit-v9-ring1.py`` (add ``--check`` to verify outputs).
An ignored ``work/map-geometry`` package is only a local fallback for the
Blender installation where the system Python environment is unavailable.
"""

import argparse
from collections import Counter
from html import escape
import json
import math
from pathlib import Path
import re
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts" / "blender")]
try:
    import shapely
except ModuleNotFoundError:
    local_shapely = ROOT / "work" / "map-geometry"
    if not (local_shapely / "shapely" / "__init__.py").is_file():
        raise RuntimeError("Install Shapely 2.1.2 with `python -m pip install shapely==2.1.2`")
    sys.path.insert(1, str(local_shapely))
    import shapely

if tuple(int(part) for part in shapely.__version__.split(".")[:2]) < (2, 1):
    raise RuntimeError(f"Shapely 2.1+ is required, found {shapely.__version__}")
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from shapely.prepared import prep
from north_r18 import R18_BUILDINGS as NORTH_R18_BUILDINGS
from riverfront_r18 import RIVERFRONT_BUILDINGS


V9 = ROOT / "data/processed/chengdu-core-v9"
GAME = ROOT / "apps/client/public/assets/models/v9"
OUT = ROOT / "docs/map-check/v9-ring1-coverage"
NAME = re.compile(r"一环路(?:东[一二三四五]|南[一二三四]|西[一二三]|北[一二三四])段")
# Named bridges carry the same ring route but not the road name.
CONNECTORS = {
    "road-1152272812-0-0": "九眼桥",
    "road-3379313882-0-0": "九眼桥",
    "road-5386081932-0-0": "高升桥跨线桥",
    "road-5386081932-0-1": "高升桥跨线桥",
    "road-5386081992-0-0": "高升桥跨线桥",
    "road-5386081992-0-1": "高升桥跨线桥",
}
FIRST = (106, -5, 141, 20)
SECTOR_LABELS = {
    "nw": "西北街区",
    "n": "骡马市至文殊院",
    "ne": "东北河岸及街区",
    "w": "人民公园至城西街区",
    "c": "天府广场及中轴",
    "e": "春熙路至太古里",
    "sw": "武侯祠至锦里",
    "s": "锦江宾馆至华西坝",
    "se": "东门大桥至九眼桥",
}


def read(path):
    return json.loads(path.read_bytes())


def load_layer(manifest, name):
    return [row for path in manifest["layers"][name]["files"] for row in read(V9 / path)]


def components(geom, name):
    if geom.is_empty:
        return
    if geom.geom_type == name:
        yield geom
    elif hasattr(geom, "geoms"):
        for part in geom.geoms:
            yield from components(part, name)


def ring_interior(lines, radius):
    strip = unary_union([line.buffer(radius) for line in lines])
    origin = Point(0, 0)
    holes = [
        Polygon(hole)
        for piece in components(strip, "Polygon")
        for hole in piece.interiors
        if Polygon(hole).contains(origin)
    ]
    if len(holes) != 1:
        raise ValueError(f"Expected one closed enclosure at radius {radius}, found {len(holes)}")
    return holes[0]


def footprint(row):
    shape = Polygon(row["outline"], row.get("holes", []))
    return shape if shape.is_valid else shape.buffer(0)


def sector(x, z):
    col = 0 if x < -100 else 2 if x >= 100 else 1
    row = 0 if z < -85 else 2 if z >= 85 else 1
    return tuple(SECTOR_LABELS)[row * 3 + col]


def non_void_coverage(runtime, raw, boundary):
    """Clip occupied cells to the ring and respect runtime overlap priority."""
    main_box = box(*runtime["bounds"])
    entry = runtime["entry"]
    entry_box = box(*entry["bounds"])
    if not main_box.covers(entry_box):
        raise ValueError("Entry overlay outside the parent navigation grid")
    region = prep(boundary)
    grids = []
    total_count = 0
    earlier = main_box  # Entry is entirely inside the main grid.
    for key, grid in [("main", runtime), ("entry", entry),
                      ("southeast", runtime.get("southeast")),
                      ("downstream", runtime.get("downstream"))]:
        if grid is None:
            continue
        x0,z0,x1,z1 = grid["bounds"]
        cell=grid["cell"]
        if (math.ceil((x1-x0)/cell-1e-8) != grid["columns"]
            or math.ceil((z1-z0)/cell-1e-8) != grid["rows"]):
            raise ValueError("Unexpected navigation dimensions")
        size=grid["rows"] * grid["columns"]
        extent = box(x0, z0, x1, z1)
        mask = {"main": entry_box, "entry": None}.get(key, earlier)
        clip = boundary.intersection(extent)
        if mask is not None:
            clip = clip.difference(mask)
        # Keep the rectangular fast path where no cells straddle the ring
        # and the overlap mask can be expressed as one rectangle.
        simple = region.covers(extent) and (mask is None or mask.equals(box(*mask.bounds)))
        grids.append((grid,total_count,size,simple,mask.bounds if simple and mask is not None
                      else None,clip,prep(clip)))
        if key in ("southeast", "downstream"):
            earlier = earlier.union(extent)
        total_count += size
    walkable = 0.0
    idx = 0
    for count, level in struct.iter_unpack("<Hh", raw):
        end = idx + count
        if not count or end > total_count:
            raise ValueError("Invalid navigation RLE")
        if level != -32768:
            for grid, offset, total, simple, mask, clip, clip_prepared in grids:
                lo, hi = max(idx - offset, 0), min(end - offset, total)
                if lo >= hi:
                    continue
                x0, z0, x1, z1 = grid["bounds"]
                n, cell = grid["columns"], grid["cell"]
                while lo < hi:
                    row, col = divmod(lo, n)
                    size = min(hi - lo, n - col)
                    a, b = x0 + col * cell, z0 + row * cell
                    c, d = min(x1, a + size * cell), min(z1, b + cell)
                    if simple:
                        walkable += (c - a) * (d - b)
                        if mask:
                            p, q, r, s = mask
                            walkable -= max(0, min(c, r) - max(a, p)) * max(0, min(d, s) - max(b, q))
                    else:
                        span = box(a, b, c, d)
                        if clip_prepared.covers(span):
                            walkable += (c - a) * (d - b)
                        elif clip_prepared.intersects(span):
                            walkable += clip.intersection(span).area
                    lo += size
        idx = end
    if idx != total_count:
        raise ValueError("Navigation grid is truncated")
    return walkable


def build():
    manifest = read(V9 / "manifest.json")
    runtime = read(GAME / "runtime.json")
    roads = load_layer(manifest, "roads")
    named = [
        r for r in roads
        if NAME.fullmatch(r.get("name", "")) and r.get("class") in ("arterial", "secondary")
    ]
    bridges = [r for r in roads if r["id"] in CONNECTORS]
    if len(named) != 139 or {r["id"] for r in bridges} != CONNECTORS.keys():
        raise ValueError("The referenced ring records changed. Review the source selection.")
    if any(r.get("name") != CONNECTORS[r["id"]] or r.get("grade") != "bridge" for r in bridges):
        raise ValueError("Check the ring connector identities")
    ring_lines = [LineString(r["centerline"]) for r in named + bridges]
    loop = ring_interior(ring_lines, 3)
    variants = [ring_interior(ring_lines, r) for r in (3.25, 3.5)]
    if not all(loop.symmetric_difference(p).area / loop.area < .01 for p in variants):
        raise ValueError("The enclosure is not stable under a small buffer change")
    if not (250000 < loop.area < 275000):
        raise ValueError("Unexpected enclosure size. Verify that this is the First Ring Road.")

    nav = box(*runtime["bounds"])
    for name in ("southeast", "downstream"):
        if extension := runtime.get(name):
            nav = nav.union(box(*extension["bounds"]))
    covered = prep(loop)
    playable = prep(nav)
    pilot = prep(box(*FIRST))
    all_layers = {k: load_layer(manifest, k) for k in ("buildings", "landmarks", "waterAreas", "parks")}
    landmarks = {r["id"]: r for r in all_layers["landmarks"]}
    for anchor in ("tianfu", "ifs", "wenshu", "wuhou", "339"):
        if not covered.covers(Point(landmarks[anchor]["position"])):
            raise ValueError(f"Expected inner reference anchor {anchor}")
    if covered.covers(Point(landmarks["jianshe"]["position"])):
        raise ValueError("An outer reference anchor falls inside the ring")
    inner = []
    heights = Counter()
    preexisting = Counter()
    pilot_heights = Counter()
    seats = {id: [] for id in SECTOR_LABELS}
    focus = []
    for b in all_layers["buildings"]:
        p = footprint(b)
        if p.is_empty:
            continue
        point = p.representative_point()
        if not covered.covers(point):
            continue
        evidence = b["height"]["evidence"]
        inside_nav = playable.covers(point)
        inner.append((b, p, inside_nav))
        heights[evidence] += 1
        if inside_nav:
            preexisting[evidence] += 1
        seats[sector(point.x, point.y)].append((b["id"], evidence, inside_nav))
        if pilot.intersects(p):
            focus.append(b["id"])
            pilot_heights[evidence] += 1

    # R18 counts are sourced from the Blender modules' tracked ID lists, not
    # review renders or local build artifacts. They denote independent facade
    # modules on locked v9 footprint records, not complete building models.
    north_ids = set(NORTH_R18_BUILDINGS)
    riverfront_ids = set(RIVERFRONT_BUILDINGS)
    if north_ids & riverfront_ids:
        raise ValueError("R18 facade modules contain duplicate footprint IDs")
    r18_by_id = {b["id"]: (b, p, inside_nav) for b, p, inside_nav in inner}
    r18_ids = north_ids | riverfront_ids
    missing_r18 = sorted(r18_ids - set(r18_by_id))
    if missing_r18:
        raise ValueError(f"R18 facade IDs must resolve to inner locked v9 footprints: {missing_r18}")
    def r18_group(name, module, ids):
        rows = [r18_by_id[key] for key in sorted(ids)]
        return {
            "id": module,
            "name": name,
            "footprintRecordCount": len(rows),
            "footprintIds": sorted(ids),
            "withRepresentativePointInsideNavigationBounds": sum(int(row[2]) for row in rows),
            "heightEvidenceByRecord": dict(sorted(Counter(row[0]["height"]["evidence"] for row in rows).items())),
            "detailScope": "Independent facade-only module on each listed v9 footprint; generic shell and all unlisted sides remain unchanged.",
        }
    r18_north = r18_group("北侧骡马市—顺城大街街段", "scripts/blender/north_r18.py::R18_BUILDINGS", north_ids)
    r18_river = r18_group("合江亭—九眼桥东南河岸街段", "scripts/blender/riverfront_r18.py::RIVERFRONT_BUILDINGS", riverfront_ids)
    r18_count = len(r18_ids)
    ring_records = len(inner)
    walkable = non_void_coverage(runtime, (GAME / "navigation.bin").read_bytes(), loop)
    manifest_out = {
        "source": "Locked v9 game-space map with OpenStreetMap road records",
        "attribution": manifest["meta"]["attribution"],
        "license": manifest["meta"]["license"],
        "attributionUrl": manifest["meta"]["attributionUrl"],
        "scope": "Conservative local planning area inside the inward edge of the First Ring Road",
        "units": "v9 game units; X east, Z south",
        "origin": [0, 0],
        "outlineXZ": [[round(x, 4), round(z, 4)] for x, z in loop.exterior.coords],
        "boundsXZ": [round(v, 2) for v in loop.bounds],
        "ringDefinition": {
            "algorithm": "Union of round centerline buffers; enclosed interior containing Tianfu Square",
            "bufferGameUnits": 3,
            "meaning": "Enclosure operation, not a surveyed ring or road width",
            "namedMainLineIds": sorted(r["id"] for r in named),
            "connectorIds": CONNECTORS,
            "stabilityAreaAtBuffer3_25And3_5": [
                round(p.area, 2) for p in variants
            ],
        },
        "areaGameUnitsSquared": round(loop.area, 2),
        "navigation": {
            "boundsXZ": runtime["bounds"],
            "southeastBoundsXZ": (runtime.get("southeast") or {}).get("bounds"),
            "downstreamBoundsXZ": (runtime.get("downstream") or {}).get("bounds"),
            "boundsAreaPercent": round(100 * loop.intersection(nav).area / loop.area, 2),
            "nonVoidSurfaceGameUnitsSquared": round(walkable, 2),
            "nonVoidSurfacePercent": round(100 * walkable / loop.area, 2),
            "measurement": "Non-void height samples clipped to the ring, priority entry, main, southeast and downstream. Does not measure connectivity, clearance or visual quality.",
        },
        "coverageMeasures": {
            "registeredFootprintDataRecordsInsideRing": ring_records,
            "sourceCountMeaning": "v9 source building records selected by representative point; may include split/overlapping source parts and is not a count of visually completed buildings",
            "playableBoundsAreaPercentOfRing": round(100 * loop.intersection(nav).area / loop.area, 2),
            "nonVoidPlayableSampleAreaPercentOfRing": round(100 * walkable / loop.area, 2),
            "independentR18FacadeModuleCount": r18_count,
            "facadeModuleCountMeaning": "Counts only the unique v9 footprint IDs listed in the R18 facade scripts. It does not imply whole-building reconstruction or completion of all buildings inside the ring.",
        },
        "r18FacadeCoverage": {
            "batch": "r18 north + Hejiang–Jiuyan riverfront",
            "uniqueFacadeModuleCount": r18_count,
            "listedFootprintRecordCount": r18_count,
            "ringFootprintRecordCount": ring_records,
            "ringFootprintDataCountIsNotCompletedBuildingCount": True,
            "playableBoundsAreaPercentOfRing": round(100 * loop.intersection(nav).area / loop.area, 2),
            "nonVoidPlayableSampleAreaPercentOfRing": round(100 * walkable / loop.area, 2),
            "nonVoidPlayableSampleAreaGameUnitsSquared": round(walkable, 2),
            "modules": [r18_north, r18_river],
            "limit": f"The modules add facade-only visual detail to {r18_count} named v9 footprint IDs. Existing generic building shells and collision remain authoritative; the rest of the ring and other elevations are not thereby reconstructed.",
        },
        "footprintInventory": {
            "inclusion": "Representative point inside the conservative enclosure; counts are source records, not verified unique buildings",
            "records": len(inner),
            "byHeightEvidence": dict(sorted(heights.items())),
            "withPointInsideNavBoundsByHeightEvidence": dict(sorted(preexisting.items())),
            "sectors": [
                {
                    "id": id, "name": SECTOR_LABELS[id],
                    "records": len(records),
                    "inNavBounds": sum(int(inside) for _, _, inside in records),
                    "byHeightEvidence": dict(sorted(Counter(e for _, e, _ in records).items())),
                    "candidateIds": sorted(key for key, _, _ in records),
                }
                for id, records in seats.items()
            ],
        },
        "firstBatch": {
            "name": "春熙路北段至总府路", "boundsXZ": FIRST,
            "inclusion": "Inner footprints intersecting the review window, before geometry validation and selection",
            "candidateRecords": len(focus),
            "byHeightEvidence": dict(sorted(pilot_heights.items())),
            "candidateIds": sorted(focus),
        },
        "reviewSequence": [
            {
                "id": "east-first-batch", "name": "春熙路北段至总府路", "sectorIds": ["e"],
                "evidence": "v9 registered road and building IDs, plus local-only street references",
                "gate": "Check the existing walk and adjoining r12 facade seams",
            },
            {
                "id": "east-river", "name": "国金中心至太古里、东门大桥、合江亭和九眼桥", "sectorIds": ["e", "se"],
                "evidence": "v9 road, roof footprint and water geometry; confirm bridges before expanding traversal",
                "gate": "Separate bridge decks from the river and test both banks before opening",
            },
            {
                "id": "north", "name": "体育中心至骡马市和文殊院，再接北侧河岸", "sectorIds": ["n", "nw", "ne"],
                "evidence": "v9 plan; most footprint heights are model estimates; exterior references require review",
                "gate": "Walk the centre axis and neighbourhood links with consistent floor levels",
            },
            {
                "id": "south-west", "name": "人民公园至锦里、南河与华西坝", "sectorIds": ["w", "c", "sw", "s"],
                "evidence": "v9 plan and existing People's Park, museum and plaza exteriors",
                "gate": "Review river crossings, doors and service lanes; keep down-town saves compatible",
            },
        ],
    }
    return manifest_out, loop, nav, inner, all_layers, roads, ring_lines


def map_path(coords, close=False):
    return "M" + " ".join(f"{x:.2f},{z:.2f}" for x, z in coords) + ("Z" if close else "")


def polygon_path(p):
    return "".join(map_path(r.coords, True) for q in components(p, "Polygon")
                   for r in (q.exterior, *q.interiors))


def svg(data, loop, nav, inner, layers, roads, ring_lines):
    ring_path = polygon_path(loop)
    line_classes = {}
    for road in roads:
        if road.get("class") not in ("arterial", "secondary") or road.get("grade") == "tunnel":
            continue
        ln = LineString(road["centerline"])
        if not ln.intersects(loop):
            continue
        line_classes.setdefault(road["class"], []).extend(
            map_path(v.coords) for v in components(ln.intersection(loop), "LineString")
        )
    patches = {}
    for group in ("waterAreas", "parks"):
        patches[group] = "".join(polygon_path(p.intersection(loop)) for row in layers[group]
                                  if (p := footprint(row)).intersects(loop))
    building_path = "".join(polygon_path(p) for _, p, _ in inner)
    north_ids = set(NORTH_R18_BUILDINGS)
    riverfront_ids = set(RIVERFRONT_BUILDINGS)
    north_detail_path = "".join(polygon_path(p) for b, p, _ in inner if b["id"] in north_ids)
    river_detail_path = "".join(polygon_path(p) for b, p, _ in inner if b["id"] in riverfront_ids)
    anchors = {r["id"]: r for r in layers["landmarks"]}
    positions = {
        "tianfu": (-66, -15),
        "sports-center": (21, -78),
        "wenshu": (32, -181),
        "kuanzhai": (-171, -75),
        "renmin-park": (-139, 18),
        "taikoo": (178, 55),
        "wuhou": (-167, 110),
        "huaxiba": (12, 172),
        "dongmen": (197, 100),
        "hejiang": (181, 159),
        "jiuyan": (237, 201),
        "339": (270, -55),
    }
    info = []
    for aid, (tx, ty) in positions.items():
        a = anchors[aid]
        x, z = a["position"]
        info.append(f'<circle cx="{x}" cy="{z}" r="2.8" fill="#203f43"/>'
                    f'<text class="map-label" x="{tx}" y="{ty}">{escape(a["name"])}</text>')
    total = data["footprintInventory"]["records"]
    nav_pct = data["navigation"]["boundsAreaPercent"]
    surface_pct = data["navigation"]["nonVoidSurfacePercent"]
    first_count = data["firstBatch"]["candidateRecords"]
    facade_count = data["r18FacadeCoverage"]["uniqueFacadeModuleCount"]
    north_count = data["r18FacadeCoverage"]["modules"][0]["footprintRecordCount"]
    river_count = data["r18FacadeCoverage"]["modules"][1]["footprintRecordCount"]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1180 860" role="img" aria-labelledby="title desc">
<title id="title">成都一环内精修覆盖</title>
<desc id="desc">使用 v9 局部坐标制作。墨绿虚线为当前游戏导航网格边界，橙色矩形为首批审阅窗，棕红及青色占地表示 r18 立面细节模块。</desc>
<style>
text{{font-family:"Noto Sans SC","Microsoft YaHei",sans-serif}}
.map-label{{font-size:9px;fill:#203f43;font-weight:700;paint-order:stroke;stroke:#f8f4eb;stroke-width:2.6;stroke-linejoin:round}}
.map-line{{fill:none;stroke-linecap:round;stroke-linejoin:round}}
.body{{font-size:15px;fill:#314d4d}}
.hint{{font-size:13px;fill:#465a58}}
</style>
<rect x="0" y="0" width="1180" height="860" fill="#f6f3eb"/>
<text x="40" y="61" font-size="38" font-weight="700" fill="#1a3737">成都一环内精修覆盖</text>
<text x="41" y="88" font-size="15" fill="#465a58">蓉城Online · v9 游戏坐标 · 天府广场原点 · 北向上</text>
<rect x="37" y="111" width="738" height="693" rx="5" fill="#eeece1"/>
<svg x="48" y="119" width="715" height="677" viewBox="-262 -334 626 622">
<defs><clipPath id="ring"><path d="{ring_path}"/></clipPath></defs>
<path d="{ring_path}" fill="#faf6ea"/>
<g clip-path="url(#ring)" fill-rule="evenodd">
<path d="{patches["parks"]}" fill="#d3dfc4"/>
<path d="{building_path}" fill="#bdb9ae"/>
<path d="{patches["waterAreas"]}" fill="#9ccbd2"/>
<path d="{north_detail_path}" fill="#c86f54" fill-opacity=".93" stroke="#873d30" stroke-width=".22"/>
<path d="{river_detail_path}" fill="#348b83" fill-opacity=".94" stroke="#1c5e5b" stroke-width=".22"/>
<path d="{"".join(line_classes.get("secondary", []))}" class="map-line" stroke="#fdfaf0" stroke-width="1.6"/>
<path d="{"".join(line_classes.get("arterial", []))}" class="map-line" stroke="#d3af82" stroke-width="1.8"/>
<path d="{polygon_path(nav)}" fill="#63aaa3" fill-opacity=".18" stroke="#1c6969" stroke-width="1.7" stroke-dasharray="6 3"/>
<rect x="{FIRST[0]}" y="{FIRST[1]}" width="{FIRST[2]-FIRST[0]}" height="{FIRST[3]-FIRST[1]}"
      fill="#f1ac58" fill-opacity=".37" stroke="#ae481f" stroke-width="1.8"/>
</g>
<path d="{"".join(map_path(l.coords) for l in ring_lines)}" class="map-line" stroke="#8e5538" stroke-width=".95"/>
<path d="{ring_path}" class="map-line" stroke="#2e4542" stroke-width="1.25"/>
<path d="M323 -280v-24m-5 8 5-8 5 8" fill="none" stroke="#203f43" stroke-width="2"/>
<text x="317" y="-313" font-size="11" font-weight="700" fill="#203f43">北</text>
{"".join(info)}
</svg>
<path d="M802 111v693" fill="none" stroke="#d4d1c2"/>
<text x="832" y="145" font-size="18" font-weight="700" fill="#1a3737">建筑占地记录</text>
<text x="829" y="205" font-size="56" font-weight="700" fill="#1a3737">{total:,}</text>
<text x="832" y="230" class="hint">按占地内部代表点统计</text>
<text x="832" y="285" font-size="18" font-weight="700" fill="#1a3737">当前游戏导航范围</text>
<text x="829" y="343" font-size="54" font-weight="700" fill="#17716c">{nav_pct:.2f}%</text>
<text x="832" y="369" class="hint">导航分区占环内面积</text>
<text x="832" y="394" class="hint">非空碰撞采样面占 {surface_pct:.2f}%</text>
<rect x="824" y="430" width="320" height="108" rx="7" fill="#f2e3cb"/>
<text x="843" y="461" font-size="14" font-weight="700" fill="#935227">首批审阅</text>
<text x="843" y="492" font-size="22" font-weight="700" fill="#553c2d">春熙路北段至总府路</text>
<text x="843" y="524" class="hint">{first_count} 条相交占地记录待筛选</text>
<rect x="824" y="550" width="320" height="116" rx="7" fill="#e4ece6"/>
<text x="843" y="579" font-size="14" font-weight="700" fill="#276d68">r18 独立立面模块</text>
<text x="843" y="608" font-size="22" font-weight="700" fill="#244442">北侧 {north_count} + 河岸 {river_count} = {facade_count}</text>
<text x="843" y="633" class="hint">环内占地记录 {total:,} · 非空可玩采样面 {surface_pct:.2f}%</text>
<text x="843" y="653" class="hint">立面计数不代表整栋或一环逐栋完成</text>
<path d="M833 690h27" stroke="#2e4542" stroke-width="2.2"/>
<text x="875" y="695" class="body">一环保守内边界</text>
<path d="M833 716h27" stroke="#1c6969" stroke-width="2" stroke-dasharray="6 3"/>
<text x="875" y="721" class="body">当前导航分区</text>
<rect x="833" y="738" width="27" height="12" fill="#f2c88c" stroke="#ae481f"/>
<text x="875" y="750" class="body">首批审阅窗</text>
<rect x="833" y="762" width="27" height="12" fill="#bdb9ae"/>
<text x="875" y="774" class="body">环内 v9 占地数据</text>
<rect x="833" y="786" width="27" height="12" fill="#c86f54" stroke="#873d30"/>
<text x="875" y="798" class="body">北侧立面</text>
<rect x="993" y="786" width="27" height="12" fill="#348b83" stroke="#1c5e5b"/>
<text x="1035" y="798" class="body">河岸立面</text>
<text x="40" y="835" class="hint">{escape(data["attribution"])} · r18 ID 清单见 scripts/blender/north_r18.py 与 riverfront_r18.py</text>
</svg>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if the committed review files differ")
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = parser.parse_args(argv)
    report, *layers = build()
    outputs = {
        OUT.with_suffix(".json"): json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        OUT.with_suffix(".svg"): svg(report, *layers),
    }
    for file, data in outputs.items():
        if args.check:
            if file.read_text(encoding="utf-8") != data:
                raise SystemExit(f"Stale review file: {file.relative_to(ROOT)}")
        else:
            file.write_text(data, encoding="utf-8", newline="\n")
    print(json.dumps({
        "records": report["footprintInventory"]["records"],
        "boundsPercent": report["navigation"]["boundsAreaPercent"],
        "surfacePercent": report["navigation"]["nonVoidSurfacePercent"],
        "firstBatchRecords": report["firstBatch"]["candidateRecords"],
        "r18FacadeModules": report["r18FacadeCoverage"]["uniqueFacadeModuleCount"],
    }))


if __name__ == "__main__":
    main()
