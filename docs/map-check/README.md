# 成都核心区 2D 校验

含用户底图的校验 PNG 置于本目录的 `private/`，由 Git 忽略。私有原始参考仍在 `references/private/`。可分享的矢量导出、偏差汇总及不含底图的 PNG 可随功能分支提交。

## v8 本地审阅

打开 [v8 审阅页](v8.html#core)，可选 11 个视口，支持底图与纯矢量双栏、v7 与 v8 同底图对照、图层开关和分层抽样误差标注。含底图对照在本机 `private/v8/`。可分享的文件包括 [纯矢量 SVG](chengdu-core-v8.svg)、[纯矢量 PNG](chengdu-core-v8.png)、[分层 JSON 清单](../../data/processed/chengdu-core-v8/manifest.json)、[样点复测](v8-deviations.json)和[分层统计](v8-overlap.json)。

[2D 终审报告](v8-final-review.md)记录 R1、R2 和旧 P3 的复核、核心区与全图误差口径及剩余缺口，附 [Blender 生成计划](v8-blender-plan.md)。分层 JSON 含 8,014 个道路要素、2,040 个道路围合街坊和 27,389 个建筑轮廓。道路要素含分幅、拆分路段与街巷。瓦片裁切、来源覆盖和敏感用地筛除会影响局部密度。

v8 本地生成使用 `python tools/maps/build-chengdu-v8.py --reference <用户 GeoTIFF 本地路径>`。依赖 NumPy、Pillow、Shapely 和 mapbox-vector-tile，读取 `work/osm-v8/` 中的 OpenFreeMap z14 瓦片，以及 `references/private/` 中 v7 配准与 v8 描线。数据依据 [OSM ODbL](https://www.openstreetmap.org/copyright)，瓦片由 OpenMapTiles 与 OpenFreeMap 提供。私有输入和含底图产物需留在本地。

## v7 本地审阅

- 总览、人民公园与南河、春熙路与太古里、天府广场与四川科技馆和成都体育中心各有一张前后叠图。文件为 `private/{overview,west,east,plaza}-before-after.png`。左右两栏使用同一底图和裁切，紫线指向样点的最近矢量位置。
- [分层 JSON](../../data/processed/chengdu-core-calibration.json)包含坐标与统一比例 `meta`、道路 `roads`、河流 `rivers`、绿地 `parks`、街坊 `blocks`、地标 `landmarks` 和节点 `nodes`。建筑轮廓另列为 `buildingFootprints`。道路连接和桥位均为平面几何候选，道路和水道宽度采用游戏估计。
- [纯矢量 SVG](../maps/chengdu-core-calibration.svg)和[无底图 PNG](chengdu-core-calibration.png)可直接打开。本地 Vite 校准页为 `/core-calibration.html`，支持图层开关、地标定位、返回全图和三种文件下载。
- [偏差表](deviations.json)记录 22 个样点的最短距离。每组单位为对应原始参考图的像素，含曾用于修正的样点。街坊由道路和水系围合得到，密度仍需用 OSM 核查。

| 需复核位置 | v6 → v7 | 处理与现状 |
| --- | --- | --- |
| 东大街红星路以西 E3 | 97.2 → 0.6 px | 用东部特写修正走廊并衔接总览 |
| 合江亭汇流 A6 | 25.8 → 1.4 px | 两条支流水系连接到同一汇流点 |
| 人民公园西缘 W5 | 31.9 → 3.0 px | 第二轮沿特写绿地边界重描 |
| 府河华星路东弯 A5 | 26.5 → 3.1 px | 第二轮按总览水面复核中心线 |
| 一环路抚琴北段 A1 | 0.2 → 1.4 px | 连续走廊重描后此样点偏差增加，待 OSM 复核 |
| 成都体育中心椭圆边缘 P3 | 6.4 → 6.4 px | 保留现有卫星轮廓，待清晰特写或 OSM 轮廓核对 |

## 重现

使用安装了 NumPy、Pillow 和 Shapely 的 Python 运行 `python tools/maps/build-chengdu-core.py`。脚本读取私有描线、配准参数和 v6 对照 JSON。若缺少私有对照 JSON，可从基线提交 `7570609` 的 `docs/maps/chengdu-core-calibration.json` 恢复。纯矢量 PNG 可在校准页重新导出。OSM 数据要求见[原始数据说明](../../data/raw/README.md)。
