"""Render aligned review images locally and export reference-free vector graphics."""

import json
from collections import defaultdict
from html import escape
from importlib import import_module

import numpy as np
from PIL import Image
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import nearest_points

review = import_module("build-chengdu-core")
OUTPUT = review.ROOT / "docs" / "map-check"
PRIVATE = OUTPUT / "private" / "v8"
VIEWS = [
    ("overview", "一环与二环全图", (0, 0, 19456, 18688)),
    ("core", "核心区总览 · 宽窄巷子至九眼桥", (6200, 8350, 14450, 14780)),
    ("plaza", "天府广场与四川科技馆", (8790, 9180, 10050, 10645)),
    ("stadium", "成都体育中心外缘", (9195, 8404, 10075, 9254)),
    ("kuanzhai", "宽窄巷子", (6450, 8290, 7820, 9430)),
    ("park", "人民公园", (6960, 9490, 9000, 11150)),
    ("east", "春熙路与太古里", (10500, 9360, 13370, 12020)),
    ("hongxing", "东大街与红星路", (10950, 10430, 12850, 11950)),
    ("river", "府河、南河汇流与九眼桥", (11630, 12130, 14450, 14780)),
    ("confluence", "合江亭与 Y 形汇流", (11910, 12550, 13210, 13720)),
    ("jiuyan", "九眼桥及沿岸街区", (12850, 13500, 14450, 14780)),
]
STYLES = {
    "blocks": ("#817466", "#a0a69d", "#f3bf79", .32, .42, 5),
    "parks": ("#3c7051", "#b1d1ad", "#66fa9c", .65, .24, 13),
    "waterAreas": ("#29736b", "#b8e0da", "#44f4b6", .95, .38, 22),
    "buildings": ("#83776a", "#a79784", "#ffdf6a", .55, .43, 18),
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
R2_BANKS = ([12212, 12983], [12212, 13101])
R2_MIDPOINT = np.mean(R2_BANKS, axis=0).tolist()


def review_width(view_id):
    return {"overview": 1540, "core": 1450}.get(view_id, 1100)


def measure(config, previous, to_pixel, old_to_pixel, source_size, old_preview_size):
    def boundary(items, key, transform):
        return Polygon([transform(p) for p in next(item for item in items if item["id"] == key)["outline"]]).boundary

    def centerline(items, key, transform):
        return LineString([transform(p) for p in next(item for item in items if item["id"] == key)["centerline"]])

    legacy_p3 = (np.array([662, 379]) + [645, 835]) * source_size / old_preview_size
    checks = [
        ("P3", "旧点 · 体育中心东南侧", "stadium", legacy_p3, "building", "sports-center",
         "旧样点位于椭圆外的东南侧场地，已退出有效样点"),
        ("T1", "体育中心东缘", "stadium", [9860, 8817], "building", "sports-center", "可见外缘"),
        ("T2", "体育中心北缘", "stadium", [9640, 8569], "building", "sports-center", "可见外缘"),
        ("T3", "体育中心南缘", "stadium", [9650, 9038], "building", "sports-center", "可见外缘"),
        ("T4", "体育中心西缘", "stadium", [9406, 8802], "building", "sports-center", "可见外缘"),
        ("G1", "广场南侧铺装边界", "plaza", [9200, 10294], "space", "tianfu-square", "沿铺装与路侧绿化交界"),
        ("R1", "人民东路南幅", "plaza", [9460, 9910], "road", "road-8951114542-0-1",
         "原样点固定，按南幅路段 ID 复测。v7 只有蜀都大道单线"),
        ("R2-old", "南河旧样点", "river", [12212, 12993], "river", "nan", "靠北岸，已退出有效样点"),
        ("R2", "南河西侧中心线", "river", R2_MIDPOINT, "river", "nan", "原截面两条可见岸线之间的中点"),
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
            new = centerline(config["roads"], key, to_pixel)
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


def summarize_checks(checks):
    exclude = {"P3", "R2-old"}

    def strip_positions(item):
        return {key: value for key, value in item.items() if key not in ("target", "nearest", "oldNearest")}

    return {
        "unit": "original GeoTIFF pixels",
        "historical": {
            "P3-v7-report": {
                "distancePx": 6.4, "unit": "v7 resized JPEG pixels",
                "conversion": "Add the v7 crop offset, then scale X by 19456/2600 and Z by 18688/2497.",
            },
            **{item["id"]: strip_positions(item) for item in checks if item["id"] in exclude},
            "R1-v8-previous-matcher": {
                "beforePx": 18.3, "afterPx": 40.3, "matchedRoadId": "road-2118225662-0-1",
                "note": "只按名称匹配到北幅。原点复测使用无名南幅，路段几何无需移动。",
            },
        },
        "samples": [strip_positions(item) for item in checks if item["id"] not in exclude],
    }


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
                thickness = (1.4 if ring else 1.2) * level
                alpha = min(.96, (0.9 if ring else 0.68) * (level if style != "vector" else .7 + .3 * level))
                if style != "vector" and kind == "lane":
                    alpha = .16 if ratio < .13 else .43
                if style == "vector":
                    ink = {"arterial": "#82504b", "secondary": "#9b615f", "lane": "#8c7971"}[kind]
                    thickness = max(thickness, .67 if ratio >= .13 else .45)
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
        elements.append('<g id="markers">')
        occupied = []

        def place_label(x, y, label_width, label_height, offsets):
            for dx, dy in offsets:
                tx, ty = x + dx, y + dy
                box = (tx - label_width / 2, ty - label_height / 2,
                       tx + label_width / 2, ty + label_height / 2)
                left, top, right, bottom = box
                if min(left, top) < 4 or right > width - 4 or bottom > height - 4:
                    continue
                if any(left < r + 3 and right > l - 3 and top < b + 3 and bottom > t - 3
                       for l, t, r, b in occupied):
                    continue
                occupied.append(box)
                return tx, ty
            return None

        placed_samples = []
        for item in screen_markers:
            x, y = local(item["target"])
            if not (0 <= x <= width and 0 <= y <= height):
                continue
            placement = place_label(x, y, 32, 20, [(24, -17), (24, 17), (-24, -17), (-24, 17),
                                                       (0, -34), (0, 34)])
            placed_samples.append((item, x, y, placement))
        for index, item in enumerate(config["landmarks"], start=1):
            x, y = local(project(item["position"]))
            if not (6 <= x <= width - 6 and 6 <= y <= height - 6):
                continue
            fill = "#a3243e" if item["id"] == "tianfu" else "#1a5956"
            elements.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{fill}" stroke="white" stroke-width="1"/>')
            offsets = [(11, -12), (11, 16), (-13, -12), (-13, 16), (2, -28), (26, 4), (-27, 4), (0, 31)]
            placement = place_label(x, y, 19, 17, offsets)
            if placement:
                tx, ty = placement
                ink = "#fff8e8" if style != "vector" else "#173e3b"
                halo = "#172f31" if style != "vector" else "#fff9ee"
                elements.append(f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" stroke="{halo}" stroke-width="1"/>')
                elements.append(f'<text x="{tx:.1f}" y="{ty:.1f}" text-anchor="middle" dominant-baseline="central" '
                                f'font-family="sans-serif" font-size="12" font-weight="bold" fill="{ink}" '
                                f'stroke="{halo}" stroke-width="3" paint-order="stroke">{index}<title>{escape(item["name"])}</title></text>')
        for item, x, y, placement in placed_samples:
            near_x, near_y = local(item["nearest"])
            elements.extend([
                f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{near_x:.1f}" y2="{near_y:.1f}" stroke="#e653f2" stroke-width="2"/>',
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="white" stroke="#8a2778" stroke-width="1.4"/>',
            ])
            if placement is None:
                continue
            text_x, text_y = placement
            elements.extend([
                f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{text_x:.1f}" y2="{text_y:.1f}" stroke="#e653f2" stroke-width=".6"/>',
                f'<rect x="{text_x-16:.1f}" y="{text_y-10:.1f}" width="32" height="20" rx="4" fill="#4c2155" stroke="white" stroke-width=".7"/>',
                f'<text x="{text_x:.1f}" y="{text_y+4:.1f}" text-anchor="middle" font-family="sans-serif" '
                f'font-size="11" fill="white">{item["id"]}</text>',
            ])
        elements.append("</g>")
    if style == "vector" and only_layer is None:
        elements.append(f'<text x="8" y="{height-8}" fill="#293e38" font-family="sans-serif" font-size="11" '
                        'stroke="#fbf9f4" stroke-width="4" paint-order="stroke">© OpenStreetMap contributors · ODbL 1.0 · OpenMapTiles / OpenFreeMap</text>')
    return "\n".join([*elements, "</svg>"])


def render(image, config, previous, registration, old_to_pixel, old_preview_size):
    PRIVATE.mkdir(parents=True, exist_ok=True)
    checks = measure(config, previous, registration.game_to_pixel, old_to_pixel, np.array(image.size), old_preview_size)
    summary = summarize_checks(checks)
    checks = [item for item in checks if item["id"] not in {"P3", "R2-old"}]
    review.write_json(PRIVATE / "spot-coordinates.json", {"samples": checks, "r2Banks": R2_BANKS})
    review.write_json(OUTPUT / "v8-deviations.json", summary)
    index = {"layers": LAYER_NAMES, "views": [], "landmarks": config["landmarks"], "summary": summary,
             "counts": {key: len(config[key]) for key in ("roads", "blocks", "buildings", "parks", "rivers")},
             "attribution": config["meta"]["attribution"]}
    shaped_previous = {layer: previous.get(LEGACY_KEYS.get(layer, layer), []) for layer in (*STYLES, "landmarks")}
    for id, title, crop in VIEWS:
        width = review_width(id)
        height = round(width * (crop[3] - crop[1]) / (crop[2] - crop[0]))
        base = image.crop(crop).resize((width, height), Image.Resampling.LANCZOS)
        base.convert("RGB").save(PRIVATE / f"{id}-reference.jpg", quality=94, subsampling=0)
        view_checks = [item for item in checks if crop[0] <= item["target"][0] <= crop[2]
                       and crop[1] <= item["target"][1] <= crop[3]]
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
        index["views"].append({"id": id, "title": title, "width": width, "height": height,
                               "samples": [item["id"] for item in view_checks]})
    pure = svg_document(config, (0, 0, *image.size), 1540, registration.game_to_pixel)
    (OUTPUT / "chengdu-core-v8.svg").write_text(pure, encoding="utf-8")
    (PRIVATE / "index.js").write_text("window.mapV8 = " + json.dumps(index, ensure_ascii=False) + ";\n", encoding="utf-8")
