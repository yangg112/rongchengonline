"""Build a shareable 2-column fixed-camera comparison from two audit reports.

The reports contain only actual browser captures.  This helper deliberately
does not accept a reference/satellite image, so a generated montage cannot
silently publish private imagery.  Example::

    python tools/make-v9-r17-streets-montage.py \
      --left outputs/v9-r17/streets-baseline-aec4b2c/baseline-aec4b2c/report.json \
      --right outputs/v9-r17/streets-after/after/report.json \
      --output outputs/v9-r17/streets-after/r17-before-after.jpg
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


def load_report(path: Path) -> dict:
    report = json.loads(path.read_text(encoding="utf-8"))
    if report.get("status") != "ready":
        raise SystemExit(f"report is not ready: {path}")
    return report


def image_map(report: dict, report_path: Path) -> dict[str, Path]:
    result = {}
    for view in report.get("views", []):
        image = Path(view["image"])
        if not image.is_absolute():
            image = report_path.parent / image
        if not image.is_file():
            raise SystemExit(f"missing captured image for {view['id']}: {image}")
        result[view["id"]] = image
    if not result:
        raise SystemExit(f"report has no captured views: {report_path}")
    return result


def font(size: int):
    for candidate in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/arial.ttf"):
        path = Path(candidate)
        if path.is_file():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def label(image: Image.Image, title: str, subtitle: str) -> Image.Image:
    canvas = Image.new("RGB", (image.width, image.height + 66), "#f4f1eb")
    canvas.paste(image.convert("RGB"), (0, 66))
    draw = ImageDraw.Draw(canvas)
    draw.text((18, 10), title, fill="#1c2328", font=font(25))
    draw.text((18, 40), subtitle, fill="#59636a", font=font(16))
    return canvas


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--left", required=True, type=Path, help="baseline/previous report.json")
    parser.add_argument("--right", required=True, type=Path, help="candidate/after report.json")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--width", type=int, default=720, help="width of each panel")
    args = parser.parse_args()

    left_report = load_report(args.left)
    right_report = load_report(args.right)
    left = image_map(left_report, args.left)
    right = image_map(right_report, args.right)
    ids = [view["id"] for view in right_report.get("views", []) if view["id"] in left]
    if not ids:
        raise SystemExit("reports have no common fixed-camera view ids")

    panels = []
    for view_id in ids:
        left_image = Image.open(left[view_id]).convert("RGB")
        right_image = Image.open(right[view_id]).convert("RGB")
        height = round(args.width * left_image.height / left_image.width)
        left_image = ImageOps.fit(left_image, (args.width, height), method=Image.Resampling.LANCZOS)
        right_image = ImageOps.fit(right_image, (args.width, height), method=Image.Resampling.LANCZOS)
        left_panel = label(left_image, f"Before · {view_id}", "固定机位浏览器截图")
        right_panel = label(right_image, f"After · {view_id}", "固定机位浏览器截图")
        row = Image.new("RGB", (args.width * 2, left_panel.height), "#ebe7df")
        row.paste(left_panel, (0, 0))
        row.paste(right_panel, (args.width, 0))
        panels.append(row)

    gap = 18
    output = Image.new("RGB", (args.width * 2, sum(panel.height for panel in panels) + gap * (len(panels) - 1)), "#ebe7df")
    y = 0
    for index, panel in enumerate(panels):
        output.paste(panel, (0, y))
        y += panel.height + (gap if index + 1 < len(panels) else 0)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    output.save(args.output, quality=92, optimize=True)
    print(json.dumps({"output": str(args.output.resolve()), "views": ids,
                      "size": list(output.size)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
