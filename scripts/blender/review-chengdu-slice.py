"""Write local orthographic overlays from the Blender render and locked v8 data."""
import argparse
import json
import sys
from importlib import import_module
from pathlib import Path

from PIL import Image, ImageDraw
from shapely.geometry import LineString, Polygon, box

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/maps"))
v8 = import_module("build-chengdu-v8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--review", type=Path, default=ROOT / "outputs/chengdu-v8-slice")
    args = parser.parse_args()
    data = ROOT / "data/processed/chengdu-core-v8"
    load = lambda file: json.loads(file.read_text(encoding="utf-8"))
    manifest = load(data / "manifest.json")
    config = {name: [item for filename in meta["files"] for item in load(data / filename)]
              for name, meta in manifest["layers"].items()}
    runtime = load(ROOT / "apps/client/public/assets/models/v8/slice.json")
    review = Image.open(args.review / "blender-ortho.png").convert("RGBA")
    width, height = review.size
    left, top = -30, .5 - 233 * height / width / 2
    scale = width / 233
    location = lambda x,z: ((x-left)*scale, (z-top)*scale)
    image_range = box(left,top,left+width/scale,top+height/scale)
    coverage = v8.unary_union([box(*zone["bounds"]) for zone in runtime["zones"]])
    overlays = Image.new("RGBA", review.size)
    draw = ImageDraw.Draw(overlays)
    for layer, color in {"blocks":(127,197,255,145), "waterAreas":(43,255,190,220),
                         "buildings":(255,222,96,185), "openSpaces":(255,247,142,240),
                         "roads":(255,105,125,205), "rivers":(53,255,213,245)}.items():
        for feature in config[layer]:
            if "outline" in feature:
                path = Polygon(feature["outline"], feature["holes"]).boundary
            else:
                path = LineString(feature["centerline"])
            if not image_range.intersects(path):
                continue
            for segment in v8.parts(path.intersection(coverage).intersection(image_range), "LineString"):
                draw.line([location(x,z) for x,z in segment.coords], fill=color, width=1 if layer != "openSpaces" else 2)
    Image.alpha_composite(review, overlays).save(args.review / "ortho-v8-overlay.png")

    Image.MAX_IMAGE_PIXELS = 400_000_000
    traces = load(v8.review.PRIVATE / "v8-traces.private.json")
    with Image.open(args.reference) as source:
        registration = v8.Registration(source, traces["plazaCenter"])
        x0,z0 = registration.game_to_pixel((left,top))
        x1,z1 = registration.game_to_pixel((left+width/scale,top+height/scale))
        base = source.resize(review.size, Image.Resampling.LANCZOS,
                             box=(x0,z0,x1,z1)).convert("RGBA")
    mask = Image.new("L", review.size)
    mask_draw = ImageDraw.Draw(mask)
    for zone in runtime["zones"]:
        x0,z0,x1,z1 = zone["bounds"]
        mask_draw.rectangle([location(x0,z0),location(x1,z1)], fill=104)
    reference = Image.composite(review, base, mask)
    private = ROOT / "docs/map-check/private/v8"
    private.mkdir(parents=True, exist_ok=True)
    private_name = "slice-v2-ortho-geotiff.png" if runtime.get("visualVersion") == 2 else "slice-ortho-geotiff.png"
    Image.alpha_composite(reference, overlays).save(private / private_name)


if __name__ == "__main__":
    main()
