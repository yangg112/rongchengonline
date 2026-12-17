"""Render aligned review images locally and export reference-free vector graphics."""

import json
from collections import defaultdict
from html import escape
from importlib import import_module

import numpy as np
from PIL import Image
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import nearest_points, unary_union

review = import_module("build-chengdu-core")
OUTPUT = review.ROOT / "docs" / "map-check"
PRIVATE = OUTPUT / "private" / "v8"
VIEWS = [
    ("overview", "一环与二环全图", (0, 0, 19456, 18688)),
    ("plaza", "天府广场与四川科技馆", (8790, 9180, 10050, 10645)),
    ("stadium", "成都体育中心外缘", (9195, 8404, 10075, 9254)),
    ("west", "宽窄巷子与人民公园", (6150, 8140, 9030, 11200)),
    ("east", "春熙路与太古里", (10500, 9360, 13370, 12020)),
    ("river", "府河、南河汇流与九眼桥", (11630, 11560, 14110, 14720)),
]
STYLES = {
    "blocks": ("#b6afa6", "#a0a69d", "#d3ad76", .17, .22, 1),
    "parks": ("#3c7051", "#b1d1ad", "#66fa9c", .65, .24, 13),
    "waterAreas": ("#29736b", "#b8e0da", "#44f4b6", .95, .38, 22),
    "buildings": ("#83776a", "#a79784", "#ffdf6a", .55, .30, 18),
    "roads": ("#963a43", None, "#ff5b76", 1.05, .22, 22),
    "rivers": ("#167a6b", None, "#32ffd3", 1.5, .45, 28),
    "districts": ("#896328", None, "#ffcc62", 1.1, .45, 28),
    "openSpaces": ("#7c6333", "#f3dfba", "#ffe57c", .75, .52, 24),
}
LAYER_NAMES = {
    "blocks": "街坊", "parks": "公园与绿地", "waterAreas": "水面", "buildings": "建筑轮廓",
    "roads": "道路", "rivers": "水系中心线", "districts": "核心片区边界", "openSpaces": "广场",
    "markers": "地标与样点",
}
LEGACY_KEYS = {"buildings": "buildingFootprints"}


def measure(config, previous, to_pixel, old_to_pixel, source_size, old_preview_size):
    def boundary(items, key, transform):
        return Polygon([transform(p) for p in next(item for item in items if item["id"] == key)["outline"]]).boundary

    def centerline(items, key, transform):
        return LineString([transform(p) for p in next(item for item in items if item["id"] == key)["centerline"]])

    legacy_p3 = (np.array([662, 379]) + [645, 835]) * source_size / old_preview_size
    # Spot checks read from the source image. P3 retains its original position.
    checks = [
        ("P3", "旧点 · 体育中心东南侧", "stadium", legacy_p3, "building", "sports-center",
         "旧样点落在椭圆外的东南侧场地，保留原位并记录偏差"),
        ("T1", "体育中心东缘", "stadium", [9860, 8817], "building", "sports-center", "可见外缘"),
        ("T2", "体育中心北缘", "stadium", [9640, 8569], "building", "sports-center", "可见外缘"),
        ("T3", "体育中心南缘", "stadium", [9650, 9038], "building", "sports-center", "可见外缘"),
        ("T4", "体育中心西缘", "stadium", [9406, 8802], "building", "sports-center", "可见外缘"),
        ("G1", "广场南侧铺装边界", "plaza", [9200, 10294], "space", "tianfu-square", "沿铺装与路侧绿化交界"),
        ("R1", "人民东路南幅", "plaza", [9460, 9910], "road", "人民东路", "与最近的同名车行方向比较"),
        ("R2", "南河西侧中心线", "river", [12212, 12993], "river", "nan", "目视水面中线"),
        ("R3", "合江亭汇流中心", "river", [12773, 13349], "join", "hejiang", "水系连接点，目视估计"),
    ]
    result = []
    for id, name, view, reference, kind, key, note in checks:
        old, new = None, None
        if kind == "building":
            old = boundary(previous["buildingFootprints"], key, old_to_pixel)
            new = boundary(config["buildings"], key, to_pixel)
        if kind == "space":
            old = boundary(previous["openSpaces"], key, old_to_pixel)
            new = boundary(config["openSpaces"], key, to_pixel)
        if kind == "road":
            lines = [LineString([to_pixel(p) for p in item["centerline"]]) for item in config["roads"]
                     if key in item.get("name", "") and item["class"] == "arterial"]
            if lines:
                new = unary_union(lines)
                old = centerline(previous["roads"], "shudu", old_to_pixel)
        if kind == "river":
            old = centerline(previous["rivers"], key, old_to_pixel)
            new = centerline(config["rivers"], key, to_pixel)
        if kind == "join":
            old = Point(old_to_pixel(next(item for item in previous["landmarks"] if item["id"] == key)["position"]))
            new = Point(to_pixel(config["waterConnections"][0]["position"]))
        anchor = Point(reference)
        closest = lambda geometry: nearest_points(anchor, geometry)[1] if geometry is not None else None
        old_hit, hit = closest(old), closest(new)
        if hit is None:
            continue
        result.append({
            "id": id, "name": name, "view": view, "note": note,
            "beforePx": round(anchor.distance(old_hit), 1) if old_hit is not None else None,
            "afterPx": round(anchor.distance(hit), 1),
            "target": list(reference), "oldNearest": list(old_hit.coords[0]) if old_hit is not None else None,
            "nearest": list(hit.coords[0]),
        })
    return result


def svg_document(config, crop, width, project, style="vector", only_layer=None, screen_markers=()):
    height = round(width * (crop[3] - crop[1]) / (crop[2] - crop[0]))
    ratio = width / (crop[2] - crop[0])

    def local(point):
        return ((point[0] - crop[0]) * ratio, (point[1] - crop[1]) * ratio)

    def coordinates(path):
        return [local(project(point)) for point in path]

    def svg_path(points, closed):
        xs, ys = zip(*points)
        if max(xs) < 0 or min(xs) > width or max(ys) < 0 or min(ys) > height:
            return ""
        return "M" + " ".join(f"{x:.1f},{y:.1f}" for x, y in points) + ("Z" if closed else "")

    elements = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        "<title>成都核心区 v8 · 游戏化空间校验</title>",
        '<desc>© OpenStreetMap contributors · ODbL 1.0 · OpenMapTiles / OpenFreeMap</desc>',
    ]
    if style == "vector" and only_layer is None:
        elements.append('<rect width="100%" height="100%" fill="#fbf9f4"/>')
    for layer, (stroke, fill, overlay, opacity, line_width, overview_alpha) in STYLES.items():
        if only_layer and layer != only_layer:
            continue
        paths = defaultdict(list)
        for item in config.get(layer, []):
            key = (item.get("class"), item.get("ring"), item.get("source") == "reference-exterior-trace")
            if "outline" in item:
                data = svg_path(coordinates(item["outline"]), True)
                if data:
                    paths[key].append(data + "".join(svg_path(coordinates(hole), True) for hole in item.get("holes", [])))
            elif "centerline" in item:
                data = svg_path(coordinates(item["centerline"]), False)
                if data:
                    paths[key].append(data)
        elements.append(f'<g id="{layer}" stroke-linejoin="round" stroke-linecap="round" fill-rule="evenodd">')
        for (kind, ring, traced), paths_of_style in sorted(paths.items(), key=lambda entry: repr(entry[0])):
            alpha = opacity
            thickness = line_width * 2
            ink = stroke
            surface = fill or "none"
            if style != "vector":
                ink, surface = overlay, "none"
                if ratio < .13:
                    alpha = overview_alpha / 100
            if layer == "roads":
                level = {"arterial": 1, "secondary": .68, "lane": .45}[kind]
                thickness = (1.4 if ring else 1.1) * level
                alpha = min(.96, (0.9 if ring else 0.68) * (level if style != "vector" else .7 + .3 * level))
                if style != "vector" and ratio < .13 and kind == "lane":
                    alpha = .16
                if style == "vector":
                    ink = "#8b4141" if ring else "#876863" if kind == "arterial" else "#a0958d"
            if traced:
                thickness, alpha = 1.35, .83
            data = "".join(paths_of_style)
            if layer == "roads" and kind == "arterial" and style == "overlay":
                band = min(6, 2 + ratio * 5)
                elements.append(f'<path d="{data}" stroke="{ink}" stroke-width="{band:.2f}" '
                                'opacity=".13" fill="none"/>')
            elements.append(f'<path d="{data}" stroke="{ink}" stroke-width="{thickness:.2f}" '
                            f'opacity="{alpha:.2f}" fill="{surface}"/>')
        elements.append("</g>")
    if only_layer in (None, "markers"):
        occupied = []
        for index, item in enumerate(config["landmarks"], start=1):
            x, y = local(project(item["position"]))
            if not (6 <= x <= width - 6 and 6 <= y <= height - 6):
                continue
            fill = "#a3243e" if item["id"] == "tianfu" else "#1a5956"
            elements.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{fill}" stroke="white" stroke-width="1"/>')
            offsets = [(11, -12), (11, 16), (-13, -12), (-13, 16), (2, -28), (26, 4), (-27, 4), (0, 31)]
            for dx, dy in offsets:
                tx, ty = x + dx, y + dy
                if not (13 <= tx <= width - 13 and 13 <= ty <= height - 13):
                    continue
                if any(abs(tx - px) < 25 and abs(ty - py) < 21 for px, py in occupied):
                    continue
                occupied.append((tx, ty))
                ink = "#fff8e8" if style != "vector" else "#173e3b"
                halo = "#172f31" if style != "vector" else "#fff9ee"
                elements.append(f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" stroke="{halo}" stroke-width="1"/>')
                elements.append(f'<text x="{tx:.1f}" y="{ty:.1f}" text-anchor="middle" dominant-baseline="central" '
                                f'font-family="sans-serif" font-size="12" font-weight="bold" fill="{ink}" '
                                f'stroke="{halo}" stroke-width="3" paint-order="stroke">{index}<title>{escape(item["name"])}</title></text>')
                break
        for idx, item in enumerate(screen_markers):
            x, y = local(item["target"])
            near_x, near_y = local(item["nearest"])
            text_x = min(max(x + (17 if idx % 2 == 0 else -39), 19), width - 19)
            text_y = min(max(y + (15 if idx % 2 == 0 else -14), 19), height - 19)
            elements.extend([
                f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{near_x:.1f}" y2="{near_y:.1f}" stroke="#e653f2" stroke-width="2"/>',
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="white" stroke="#8a2778" stroke-width="1.4"/>',
                f'<rect x="{text_x-16:.1f}" y="{text_y-10:.1f}" width="32" height="20" rx="4" fill="#4c2155" stroke="white" stroke-width=".7"/>',
                f'<text x="{text_x:.1f}" y="{text_y+4:.1f}" text-anchor="middle" font-family="sans-serif" '
                f'font-size="11" fill="white">{item["id"]}</text>',
            ])
    if style == "vector" and only_layer is None:
        elements.append(f'<text x="8" y="{height-8}" fill="#293e38" font-family="sans-serif" font-size="11" '
                        'stroke="#fbf9f4" stroke-width="4" paint-order="stroke">© OpenStreetMap contributors · ODbL 1.0 · OpenMapTiles / OpenFreeMap</text>')
    return "\n".join([*elements, "</svg>"])


def render(image, config, previous, registration, old_to_pixel, old_preview_size):
    PRIVATE.mkdir(parents=True, exist_ok=True)
    checks = measure(config, previous, registration.game_to_pixel, old_to_pixel, np.array(image.size), old_preview_size)
    summary = {
        "unit": "original GeoTIFF pixels",
        "historical": {"P3-v7-report": {"distancePx": 6.4, "unit": "v7 resized JPEG pixels"}},
        "samples": [{key: value for key, value in item.items()
                     if key not in ("target", "nearest", "oldNearest")} for item in checks],
    }
    review.write_json(OUTPUT / "v8-deviations.json", summary)
    index = {"layers": LAYER_NAMES, "views": [], "landmarks": config["landmarks"], "summary": summary,
             "counts": {key: len(config[key]) for key in ("roads", "blocks", "buildings", "parks", "rivers")},
             "attribution": config["meta"]["attribution"]}
    shaped_previous = {layer: previous.get(LEGACY_KEYS.get(layer, layer), []) for layer in (*STYLES, "landmarks")}
    for id, title, crop in VIEWS:
        width = 1100 if id != "overview" else 1540
        height = round(width * (crop[3] - crop[1]) / (crop[2] - crop[0]))
        base = image.crop(crop).resize((width, height), Image.Resampling.LANCZOS)
        base.convert("RGB").save(PRIVATE / f"{id}-reference.jpg", quality=94, subsampling=0)
        view_checks = [item for item in checks if item["view"] == id]
        old_checks = [{**item, "nearest": item["oldNearest"]} for item in view_checks if item["oldNearest"] is not None]
        old = svg_document(shaped_previous, crop, width, old_to_pixel, "overlay", screen_markers=old_checks)
        (PRIVATE / f"{id}-v7.svg").write_text(old, encoding="utf-8")
        (PRIVATE / f"{id}-v8.svg").write_text(
            svg_document(config, crop, width, registration.game_to_pixel, "overlay", screen_markers=view_checks),
            encoding="utf-8",
        )
        (PRIVATE / f"{id}-vector.svg").write_text(
            svg_document(config, crop, width, registration.game_to_pixel), encoding="utf-8",
        )
        for name in LAYER_NAMES:
            for mode in ("overlay", "vector"):
                (PRIVATE / f"{id}-{mode}-{name}.svg").write_text(
                    svg_document(config, crop, width, registration.game_to_pixel, mode, name,
                                 screen_markers=view_checks if mode == "overlay" else []),
                    encoding="utf-8",
                )
        index["views"].append({"id": id, "title": title, "width": width, "height": height})
    pure = svg_document(config, (0, 0, *image.size), 1540, registration.game_to_pixel)
    (OUTPUT / "chengdu-core-v8.svg").write_text(pure, encoding="utf-8")
    (PRIVATE / "index.js").write_text("window.mapV8 = " + json.dumps(index, ensure_ascii=False) + ";\n", encoding="utf-8")
