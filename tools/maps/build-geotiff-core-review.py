"""Create ignored, local-only GeoTIFF review crops and vector overlays.

The source raster remains outside the repository. Outputs are written under
outputs/geo-2026 and are ignored by Git. Nothing produced here is a runtime
texture or a shipping asset.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "work/map-geometry"))
from PIL import Image, ImageDraw


SOURCE = Path(r"E:\BaiduNetdiskDownload\tb239831120524.tif")
TRACES = ROOT / "references/private/v8-traces.private.json"
DATA = ROOT / "data/processed/chengdu-core-v8"
OUTPUT = ROOT / "outputs/geo-2026"
TILE_METRES = 2 * math.pi * 6378137 / (2**14 * 4096)
GAME_PER_GRID = 0.05

# Crop bounds are in locked v8 game coordinates, [west, north, east, south].
REGIONS = {
    "taikoo": {"name": "太古里", "bounds": [140, 12, 205, 76], "color": (223, 69, 70, 205)},
    "chunxi": {"name": "春熙路", "bounds": [96, -10, 156, 68], "color": (80, 202, 118, 205)},
    "tianfu": {"name": "天府广场·科技馆·体育中心", "bounds": [-70, -96, 72, 42], "color": (242, 184, 57, 205)},
}


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def iter_layer(manifest, name):
    for filename in manifest["layers"][name]["files"]:
        yield from read_json(DATA / filename)


def load_layers():
    manifest = read_json(DATA / "manifest.json")
    return {name: list(iter_layer(manifest, name)) for name in (
        "roads", "rivers", "waterAreas", "parks", "buildings", "landmarks",
        "districts", "openSpaces", "bridges",
    )}


def bounds_intersect(points, bounds):
    if not points:
        return False
    xs = [point[0] for point in points]
    zs = [point[1] for point in points]
    return not (max(xs) < bounds[0] or min(xs) > bounds[2]
                or max(zs) < bounds[1] or min(zs) > bounds[3])


def main():
    if not SOURCE.is_file():
        raise FileNotFoundError(f"Private GeoTIFF is missing: {SOURCE}")
    Image.MAX_IMAGE_PIXELS = None
    OUTPUT.mkdir(parents=True, exist_ok=True)
    tile_preview = OUTPUT / "tiles"
    tile_preview.mkdir(exist_ok=True)

    trace = read_json(TRACES)
    plaza_pixel = trace["plazaCenter"]
    layers = load_layers()

    with Image.open(SOURCE) as source:
        if source.format != "TIFF" or source.mode not in ("RGB", "RGBA"):
            raise ValueError(f"Unexpected GeoTIFF encoding: {source.format}/{source.mode}")
        tags = source.tag_v2
        pixel_size = tags[33550]
        if not (pixel_size[0] > 0 and pixel_size[1] > 0):
            raise ValueError("GeoTIFF has invalid ModelPixelScaleTag")
        px_per_game_x = (TILE_METRES / pixel_size[0]) / GAME_PER_GRID
        px_per_game_z = (TILE_METRES / pixel_size[1]) / GAME_PER_GRID
        if abs(px_per_game_x - px_per_game_z) > 0.002:
            raise ValueError("GeoTIFF X/Y scales diverge; do not stretch the reference")

        # The v8 registration stores Tianfu Square in original TIFF pixels.
        def to_pixel(point):
            return (plaza_pixel[0] + point[0] * px_per_game_x,
                    plaza_pixel[1] + point[1] * px_per_game_z)

        report = {
            "source": "external local GeoTIFF; original publisher/license not independently verified",
            "vectorAttribution": "© OpenStreetMap contributors · OpenMapTiles / OpenFreeMap · ODbL",
            "sourceSha256": None,
            "sourceRasterPixels": list(source.size),
            "sourcePixelSizeMetres": [pixel_size[0], pixel_size[1]],
            "registration": {
                "basis": "locked v8 origin pixel and uniform GeoTIFF Web Mercator pixel scale",
                "origin": "Tianfu Square, local review only",
                "pixelsPerGameUnit": [px_per_game_x, px_per_game_z],
                "gameUnitPerSourceGridUnit": GAME_PER_GRID,
                "northUp": True,
            },
            "outputsAreLocalReviewOnly": True,
            "runtimeTexture": False,
            "regions": {},
        }

        overview = source.copy()
        overview.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
        overview.save(OUTPUT / "chengdu-overview.jpg", quality=88, optimize=True)

        for region_id, region in REGIONS.items():
            bounds = region["bounds"]
            left, top = to_pixel((bounds[0], bounds[1]))
            right, bottom = to_pixel((bounds[2], bounds[3]))
            crop_box = (round(left), round(top), round(right), round(bottom))
            raw = source.crop(crop_box).convert("RGB")
            if raw.width < 256 or raw.height < 256:
                raise ValueError(f"Crop too small for {region_id}: {raw.size}")
            out = OUTPUT / region_id
            out.mkdir(exist_ok=True)
            raw.save(out / "source-crop-private.jpg", quality=94, subsampling=0)
            # This commercial map raster has POI names, building counts,
            # colored lines and icons burned into it. Do not try to erase them
            # into a supposedly clean texture. It is only a local calibration
            # reference; production materials remain separate PBR assets.
            base = raw

            sx = base.width / (bounds[2] - bounds[0])
            sz = base.height / (bounds[3] - bounds[1])
            if abs(sx - sz) > 0.02:
                raise ValueError(f"Non-uniform crop scale for {region_id}: {sx:.4f}/{sz:.4f}")

            # Draw vectors on a transparent 2x canvas and reduce once. The
            # satellite remains at native source resolution in reference.jpg.
            scale = 2
            overlay = Image.new("RGBA", (base.width * scale, base.height * scale), (0, 0, 0, 0))
            draw = ImageDraw.Draw(overlay, "RGBA")

            def local(point):
                px, py = to_pixel(point)
                return ((px - crop_box[0]) * scale, (py - crop_box[1]) * scale)

            def ring(coords, fill, outline, width=2):
                points = [local(point) for point in coords]
                if len(points) > 2:
                    draw.polygon(points, fill=fill, outline=outline, width=width * scale)

            # Open spaces and parks are translucent so the underlying raster
            # and its street texture remain readable.
            for layer, fill, edge in (
                ("waterAreas", (56, 176, 220, 44), (42, 173, 218, 185)),
                ("parks", (73, 184, 109, 30), (78, 209, 124, 165)),
                ("openSpaces", (248, 203, 91, 34), (255, 199, 79, 205)),
            ):
                for feature in layers[layer]:
                    outline = feature.get("outline", [])
                    if bounds_intersect(outline, bounds):
                        ring(outline, fill, edge, 2)
                        for hole in feature.get("holes", []):
                            ring(hole, (0, 0, 0, 0), edge, 1)

            for feature in layers["roads"]:
                line = feature.get("centerline", [])
                if bounds_intersect(line, bounds) and len(line) > 1:
                    points = [local(point) for point in line]
                    color = (241, 80, 81, 145) if feature.get("class") == "arterial" else (255, 224, 115, 125)
                    draw.line(points, fill=color, width=(4 if feature.get("class") == "arterial" else 2) * scale,
                              joint="curve")

            for feature in layers["rivers"]:
                line = feature.get("centerline", [])
                if bounds_intersect(line, bounds) and len(line) > 1:
                    draw.line([local(point) for point in line], fill=(43, 183, 224, 185), width=5 * scale,
                              joint="curve")

            # Building outlines retain their density while the coarse road
            # and landmark layers stay legible above them.
            for feature in layers["buildings"]:
                outline = feature.get("outline", [])
                if bounds_intersect(outline, bounds):
                    points = [local(point) for point in outline]
                    if len(points) > 2:
                        draw.line(points + [points[0]], fill=(174, 246, 151, 150), width=1 * scale,
                                  joint="curve")

            for feature in layers["districts"]:
                outline = feature.get("outline", [])
                if feature.get("id") in ("taikoo", "chunxi") and bounds_intersect(outline, bounds):
                    ring(outline, (0, 0, 0, 0), (255, 103, 100, 230), 3)

            for feature in layers["landmarks"]:
                point = feature.get("position")
                if point and bounds[0] <= point[0] <= bounds[2] and bounds[1] <= point[1] <= bounds[3]:
                    x, y = local(point)
                    radius = 7 * scale
                    draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=(255, 73, 70, 230),
                                 outline=(255, 255, 255, 245), width=2 * scale)

            overlay = overlay.resize(base.size, Image.Resampling.LANCZOS)
            overlay.save(out / "vector-overlay.png", optimize=True)
            composite = Image.alpha_composite(base.convert("RGBA"), overlay)
            composite.convert("RGB").save(out / "satellite-vector-overlay.jpg", quality=94, subsampling=0)

            # A vector-only view at the same scale supports geometric review.
            blank = Image.new("RGBA", base.size, (247, 246, 242, 255))
            blank = Image.alpha_composite(blank, overlay)
            blank.convert("RGB").save(out / "vector-only.jpg", quality=94, subsampling=0)

            # Three image-pyramid levels for local review; only crops are
            # tiled, never the full-resolution city raster.
            tile_levels = []
            for level, divisor in enumerate((1, 2, 4)):
                level_image = base if divisor == 1 else base.resize(
                    (max(1, base.width // divisor), max(1, base.height // divisor)),
                    Image.Resampling.LANCZOS,
                )
                level_dir = out / "tiles" / str(level)
                level_dir.mkdir(parents=True, exist_ok=True)
                count = 0
                for y in range(0, level_image.height, 512):
                    for x in range(0, level_image.width, 512):
                        tile = level_image.crop((x, y, x + 512, y + 512))
                        tile.save(level_dir / f"{x // 512}_{y // 512}.jpg", quality=90, optimize=True)
                        count += 1
                tile_levels.append({"level": level, "downsample": divisor,
                                    "width": level_image.width, "height": level_image.height,
                                    "tileSize": 512, "tiles": count})

            report["regions"][region_id] = {
                "name": region["name"], "gameBounds": bounds,
                "sourcePixelCrop": list(crop_box), "nativeRasterPixels": list(raw.size),
                "sourceContainsEmbeddedAnnotations": True,
                "productionTexture": False,
                "textureDecision": "Use separate PBR/hand-authored materials. Do not remove baked labels by approximate inpainting.",
                "cropPixelsPerGameUnit": [sx, sz], "tilePyramid": tile_levels,
                "files": ["source-crop-private.jpg", "vector-overlay.png",
                          "satellite-vector-overlay.jpg", "vector-only.jpg"],
            }

    digest = hashlib.sha256()
    with SOURCE.open("rb") as handle:
        for block in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(block)
    report["sourceSha256"] = digest.hexdigest()
    (OUTPUT / "review-manifest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8")
    print(json.dumps({key: value["nativeRasterPixels"] for key, value in report["regions"].items()},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
