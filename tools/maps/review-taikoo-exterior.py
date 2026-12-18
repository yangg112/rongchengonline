"""Create local GeoTIFF and street-photo comparisons for the Taikoo exterior study."""
import argparse
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[2]


def panel(images, captions, width, height):
    sheet = Image.new("RGB", (width * len(images), height + 31), "#e9ecee")
    draw = ImageDraw.Draw(sheet)
    for index, (image, caption) in enumerate(zip(images, captions)):
        tile = ImageOps.contain(image, (width, height), Image.Resampling.LANCZOS)
        offset = index * width
        sheet.paste(tile, (offset + (width-tile.width)//2, 31+(height-tile.height)//2))
        draw.text((offset+12, 8), caption, fill="#243444")
    return sheet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", required=True, type=Path)
    parser.add_argument("--geotiff", required=True, type=Path)
    parser.add_argument("--photo", required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else None)
    directory = args.study.resolve()
    if not directory.is_relative_to(ROOT / "outputs"):
        parser.error("Private comparisons must stay in the ignored outputs/ directory")
    report = json.loads((directory / "study.json").read_text(encoding="utf-8"))
    registration = json.loads((ROOT / "references/private/v8-traces.private.json").read_text(encoding="utf-8"))
    roads = json.loads((ROOT / "data/processed/chengdu-core-v8/roads.json").read_text(encoding="utf-8"))
    path = next(road["centerline"] for road in roads if road["id"] == report["pathLayerId"])
    x0, z0 = path[1]
    dx, dz = path[0][0]-x0, path[0][1]-z0
    length = math.hypot(dx, dz)
    fx, fz = dx/length, dz/length
    factor = report["groundMetresPerGameUnit"]
    grid_scale = json.loads((ROOT / "data/processed/chengdu-core-v8/manifest.json").read_text(encoding="utf-8"))["meta"]["gameUnitsPerSourceGridUnit"]
    projected_metres = 2*math.pi*6378137/(2**14*4096*grid_scale)
    camera = report["planCamera"]
    width, height = camera["pixels"]
    cx, cz = camera["centreMetres"]
    metres_per_pixel = camera["widthMetres"] / width
    Image.MAX_IMAGE_PIXELS = None
    with Image.open(args.geotiff) as raster:
        px, pz, _ = raster.tag_v2[33550]
        plaza_x, plaza_z = registration["plazaCenter"]

        def sample(u, v):
            x = cx+(u-width/2)*metres_per_pixel
            z = cz+(v-height/2)*metres_per_pixel
            gx = x0+(-fz*x+fx*(57-z))/factor
            gz = z0+(fx*x+fz*(57-z))/factor
            return plaza_x+gx*projected_metres/px, plaza_z+gz*projected_metres/pz

        a, b, c = sample(0,0), sample(width,0), sample(0,height)
        matrix = ((b[0]-a[0])/width,(c[0]-a[0])/height,a[0],
                  (b[1]-a[1])/width,(c[1]-a[1])/height,a[1])
        reference = raster.transform((width, height), Image.Transform.AFFINE, matrix,
                                     resample=Image.Resampling.BICUBIC).convert("RGB")

    def pixel(point):
        x, z = point
        return width/2+(x-cx)/metres_per_pixel, height/2+(z-cz)/metres_per_pixel

    def annotate(image):
        draw = ImageDraw.Draw(image)
        for key, coords in report["footprintPlan"].items():
            draw.line([pixel(point) for point in coords],
                      fill="#f8b658" if key == report["buildingLayerId"] else "#83d4a7", width=2)
        draw.line([pixel(point) for point in report["pathPlan"]], fill="#ff8277", width=2)
        return image

    render = Image.open(directory / "26-plan.png").convert("RGB")
    if render.size != (width, height):
        raise ValueError("Rendered view and camera metadata do not match")
    annotate(reference.copy()).save(directory / "26-geotiff-overlay.private.png")
    panel([reference, annotate(reference.copy()), annotate(render)],
          ["GeoTIFF, unmarked", "GeoTIFF + OSM", "Blender + OSM"], 768, 504
          ).save(directory / "26-plan-compare.private.png")
    with Image.open(args.photo) as photo:
        panel([photo.convert("RGB"), Image.open(directory / "26-street.png").convert("RGB")],
              ["Taikoo street photo, typology only", "Blender study, viewpoint not matched"], 830, 680
              ).save(directory / "26-street-compare.private.png")


if __name__ == "__main__":
    main()
