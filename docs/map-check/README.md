# 成都核心区 2D 校验

含用户底图的校验 PNG 置于本目录的 `private/`，由 Git 忽略。私有原始参考仍在 `references/private/`。可分享的矢量导出、偏差汇总及不含底图的 PNG 可随功能分支提交。

## v8 本地审阅

打开 [v8 审阅页](v8.html)，可选择一环与二环总图、天府广场、成都体育中心、西区、东区和水系六个视口。各视口支持底图与纯矢量双栏、v7 与 v8 同底图对照以及图层开关。含底图对照在本机 `private/v8/`，可分享的文件见 [纯矢量 SVG](chengdu-core-v8.svg)、[纯矢量 PNG](chengdu-core-v8.png)、[分层 JSON 清单](../../data/processed/chengdu-core-v8/manifest.json)和[v8 偏差表](v8-deviations.json)。

| 项目 | 处理 | 待复核 |
| --- | --- | --- |
| 道路与环线 | 使用 OSM 道路几何替换手描长斜线和外围环线。保留次干道、主要街巷和沿街建筑轮廓 | 道路宽度采用游戏估计。一环和二环的道路名称来自瓦片标签，路段名和路口拓扑仍需结合更完整的 OSM 源复核 |
| 水系 | 沿 OSM 河道几何保留府河、南河与下游转折，同名河段跨瓦片接缝后在合江亭形成 Y 形。保留东门大桥和九眼桥 | 旧 R2 西侧样点为 36.3 个原始像素，仍需复核水面中线 |
| 体育中心 | 按原始 GeoTIFF 上可见的外缘描绘，T1 东缘从 24.3 降至 0.8 个原始像素，另保留北、南、西三个样点 | 旧 P3 报告为 6.4 个缩小预览像素。统一到原始 GeoTIFF 坐标后为 47.8 → 86.5。点在椭圆外的东南侧场地，保留作历史对照 |
| 核心片区 | 重描广场铺装、科技馆主楼和前广场、人民公园边界，并保留宽窄巷子与春熙路、太古里主要街区范围 | 片区边界是外部空间示意。R1 人民东路南幅样点与同名矢量差 40.3 个原始像素，待复核车行方向及标签归属 |

样点为人工在参考图选择的局部校验位置。T1–T4 校验可见外缘和当前描线的贴合程度，暂未统计全域逐要素重合率。分层 JSON 共包含 8,014 个道路要素、2,040 个道路围合街坊和 27,389 个建筑轮廓。道路要素含分幅、拆分路段与街巷，同一条命名道路可对应多个要素。瓦片裁切、来源覆盖和敏感用地筛除会影响局部密度。详查可用原始 OSM GeoJSON 补充。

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
