"""Write a human-readable review of core-route name-match outliers.

The audit intentionally compares named OSM ways and v8 segments separately from
the all-highway proximity check. This report explains whether a long tail is a
name/way segmentation artifact or evidence of a spatial mismatch. It never
rewrites the locked v8 geometry.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def classify(row: dict) -> tuple[str, str]:
    all_highway = row.get("allHighwayPointMatch") or {}
    p95 = all_highway.get("p95GameUnits")
    mean = all_highway.get("meanGameUnits")
    named_distance = row.get("symmetricLineDistanceGameUnits")
    angle = row.get("orientationDifferenceDegrees")
    length = row.get("v8LengthGameUnits")
    diagnostics = row.get("candidateDiagnostics") or []

    if p95 is not None and p95 <= 6 and named_distance is not None and named_distance > 5:
        if length is not None and length <= 4 and angle is not None and angle >= 45:
            return (
                "短连接段/命名挂接",
                "v8 短段的所有采样点仍贴近未命名或其他 OSM 道路，方向与同名长 way 不同，属于交叉口挂接或瓦片分段，不支持改写几何。",
            )
        if len(diagnostics) >= 2:
            first = diagnostics[0]
            second = diagnostics[1]
            if (
                first.get("symmetricLineDistanceGameUnits") is not None
                and second.get("symmetricLineDistanceGameUnits") is not None
                and second["symmetricLineDistanceGameUnits"] - first["symmetricLineDistanceGameUnits"] <= 3
                and first.get("tags", {}).get("oneway") == "yes"
                and second.get("tags", {}).get("oneway") == "yes"
            ):
                return (
                    "同名双幅/并行车道",
                    "多个同名单向 OSM way 距离接近，v8 合并中心线与源数据车道级分段粒度不同，不能据此移动 v8 中心线。",
                )
        return (
            "同名 way 粒度差异",
            "v8 采样点全部贴近 BBBike highway 点，但最近同名 way 的对称距离偏大，说明名称归属或 way 长度分段不同，而非道路缺失。",
        )
    if mean is not None and mean > 5:
        return (
            "待人工几何复核",
            "未命名 highway 点云也出现较大距离，自动审计不足以排除局部几何偏差，暂不改写。",
        )
    return (
        "低风险长尾",
        "名称候选距离略高，但未见独立的几何缺口证据，保留 v8。",
    )


def main() -> None:
    args = parse_args()
    report = json.loads(args.input.read_text(encoding="utf-8"))
    rows = report["coreRouteSemanticMatch"]["outliers"]
    counts: dict[str, int] = {}
    reviewed = []
    for row in rows:
        category, reason = classify(row)
        counts[category] = counts.get(category, 0) + 1
        reviewed.append((row, category, reason))

    route_summary = report["coreRouteSemanticMatch"]["summary"]
    lines = [
        "# BBBike v8 核心路线 outlier 复核",
        "",
        "本报告只解释名称候选与 v8 分段之间的长尾，不自动覆盖 `data/processed/chengdu-core-v8`。",
        "审计同时计算两类距离。`symmetricLineDistanceGameUnits` 只在同名/包含名候选中匹配，`allHighwayPointMatch` 则把 v8 中心线采样点与 BBBike 中所有 highway 点云比较。后者用于区分命名粒度问题和真实空间缺口。",
        "",
        "## 汇总",
        "",
        f"- 核心路线样本：{route_summary['samples']}。平均 {route_summary['meanGameUnits']}，P90 {route_summary['p90GameUnits']}，P95 {route_summary['p95GameUnits']} 游戏单位。",
        f"- 本次列出的 outlier：{len(rows)} 条，按名称候选对称距离从高到低排序。",
        f"- 分类计数：" + "，".join(f"{name} {count}" for name, count in counts.items()) + "。",
        "- 结论：outlier 仍保留在诊断层，没有证据支持整体平移、重建连接关系或覆盖已验收 v8 几何。",
        "",
        "## 分类规则",
        "",
        "- `短连接段/命名挂接`：v8 段很短且方向与同名长 way 不同，但所有 v8 点仍贴近 highway 点云。",
        "- `同名双幅/并行车道`：前两名同名 OSM way 都是单向道且距离接近，典型是双幅或车道级分段。",
        "- `同名 way 粒度差异`：所有 highway 点云距离较小，只有名称候选距离偏大。",
        "- `待人工几何复核`：未命名 highway 点云也偏离，才进入人工几何复核队列。",
        "",
        "## 逐条结果",
        "",
        "| v8 路段 | 名称候选距离 | 方向差 | 所有 highway 点云 P95 | v8 长度 | 分类 |",
        "| --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for row, category, _reason in reviewed:
        all_highway = row.get("allHighwayPointMatch") or {}
        lines.append(
            f"| `{row['id']}` {row['name']} | {row.get('symmetricLineDistanceGameUnits', '—')} | "
            f"{row.get('orientationDifferenceDegrees', '—')}° | {all_highway.get('p95GameUnits', '—')} | "
            f"{row.get('v8LengthGameUnits', '—')} | {category} |"
        )

    lines.extend(["", "## 重点解释", ""])
    for row, category, reason in reviewed[:12]:
        diagnostics = row.get("candidateDiagnostics") or []
        candidates = ", ".join(
            f"OSM {item['candidateId']} 距离 {item['symmetricLineDistanceGameUnits']} / 方向 {item['orientationDifferenceDegrees']}°"
            for item in diagnostics[:3]
        )
        lines.append(
            f"- `{row['id']}` {row['name']} 属于 **{category}**。{reason} 候选：{candidates}。"
        )

    lines.extend(
        [
            "",
            "## 后续处理",
            "",
            "1. v8 几何继续锁定，不把同名 OSM way 直接挤出替换。",
            "2. 进入 Blender 前，路线摆放使用 v8 的中心线与连接关系。",
            "3. 若后续需要道路名称展示，使用 v8 路段 ID 与配置化别名，不用单条 OSM way 反推整条道路。",
            "4. 只有 `待人工几何复核` 且 all-highway 点云也偏离的条目，才建立独立候选派生层。",
            "",
            "OSM 数据署名：© OpenStreetMap contributors · ODbL-1.0。",
        ]
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
