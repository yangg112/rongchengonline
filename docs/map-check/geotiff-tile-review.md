# GeoTIFF 局部瓦片审阅

## 授权与用途

用户授权本地 GeoTIFF 优先用于成都核心区平面、建筑占地、可见屋顶形态、街宽和退界建模，不等待同栋街拍或 GPS。当前影像发布方与再分发许可未核实，原图外置、裁片和审阅瓦片仅本机可用，不进入 Git、`public/`、运行材质、构建包或公开 PR。

影像中已有中文 POI、楼栋编号、图标、黄色/彩色道路笔画和细建筑线。本轮没有用有损修补伪造无标注影像，也没有将这些标注带入 3D 材质。当前 3D 使用各自 GLB/PBR 材质。高度只能作为估算，不能由俯视图称作实测。

原始 GeoTIFF 的 SHA-256 为 `fbe2e8d602d2fa11344ea656b33042e6c06ac18fabfd5f4a337df54b1077b1c4`。完整像素/像素尺寸记录在根目录 `data-sources-manifest.json`。

## 配准口径

- 原点采用锁定 v8 的天府广场像素锚点，Y 图像向下转换为游戏 Z 向南。
- GeoTIFF 标注为北向上 Web Mercator，像素大小为 `0.5971642834 × 0.5971643254 m`。
- 沿用 v8 的 `0.05 game units/source grid unit` 均匀缩放，得到约 `20 px/game unit`。X/Z 的换算差异约 `0.000007%`，未发现需要拉伸或镜像的证据。
- 影像与游戏场景的正交地图方向统一。固定机位实机截图是透视视图，不能把 3D 截图直接当成同投影叠图。

## 局部影像与瓦片层

生成器为 `tools/maps/build-geotiff-core-review.py`。目标范围以锁定 v8 游戏坐标截取，保持源像素密度。每区瓦片是 512px，1×、1/2、1/4 三层。远景另有 2048px 概览。审阅页 `tools/maps/build-geotiff-review-page.py` 提供独立影像/矢量开关、低清全域概览、原始像素 100% 和 200% 显示。默认使用原始像素尺寸，适配窗口会缩小显示，仅供快速查看。含底图叠图与纯矢量另存，可用于检查几何和图层开关。

| 区域 | 游戏坐标框 `[west,north,east,south]` | 源像素裁片 | 本机瓦片数，1×/1:2/1:4 |
| --- | --- | ---: | ---: |
| 太古里 | `[140,12,205,76]` | `1300×1280` | `9 / 4 / 1` |
| 春熙路 | `[96,-10,156,68]` | `1200×1560` | `12 / 4 / 1` |
| 天府广场、科技馆、体育中心 | `[-70,-96,72,42]` | `2840×2760` | `36 / 9 / 4` |

审阅页由 `tools/maps/build-geotiff-review-page.py` 生成在 `outputs/geo-2026/index.html`。页面用距离滑块展示本地瓦片 LOD 切换，自动化验证了三个片区和 1×/2×/4×层级。这是影像审阅器，不是网页游戏运行时纹理路径。游戏现有 GLB chunk 已按玩家距离选 LOD，并用 LRU 限制驻留 chunk。

OSM 矢量派生图保留 `© OpenStreetMap contributors · OpenMapTiles / OpenFreeMap · ODbL` 来源。审阅图、原始裁片、派生瓦片均 Git 忽略。

## 当前运行截图与资产审计

截图通过本地 Edge 以 `1440×1000 CSS`、`DPR 1.25` 捕获，Canvas 为 `1800×1250`。捕获前等待对应 GLB 加载审计完成。

| 区域 | 真实加载资产 | 网格 | 材质槽 | 贴图槽 | FPS / draw calls |
| --- | --- | ---: | ---: | ---: | ---: |
| 太古里 | `taikoo-street.glb` | 30 | 16 | 13 | 60 / 40 |
| 春熙路 | `chunxi.glb` | 45 | 29 | 0 | 60 / 27 |
| 天府广场 | `tianfu.glb` | 50 | 32 | 0 | 60 / 25 |

| 区域 | 实机截图 | GeoTIFF + v8 矢量叠图 | 纯矢量 |
| --- | --- | --- | --- |
| 太古里 | `outputs/geo-2026/runtime/taikoo-game-1800.png` | `outputs/geo-2026/taikoo/satellite-vector-overlay.jpg` | `outputs/geo-2026/taikoo/vector-only.jpg` |
| 春熙路 | `outputs/geo-2026/runtime/chunxi-game-1800.png` | `outputs/geo-2026/chunxi/satellite-vector-overlay.jpg` | `outputs/geo-2026/chunxi/vector-only.jpg` |
| 天府广场 | `outputs/geo-2026/runtime/tianfu-game-1800.png` | `outputs/geo-2026/tianfu/satellite-vector-overlay.jpg` | `outputs/geo-2026/tianfu/vector-only.jpg` |

原生像素并排图为 `outputs/geo-2026/{taikoo,chunxi,tianfu}/game-and-geotiff-review.png`，由 `tools/capture-geotiff-comparisons.mjs` 生成。游戏画面保持 1800×1250，校准裁片保持源裁片尺寸（太古里 1300×1280、春熙路 1200×1560、天府广场 2840×2760），不再缩小后拼图。左右视图不是同一投影，不能直接把透视截图当作正交重合率证据。2D 影像与矢量叠图才是平面几何校准证据。

影像/矢量开关和三个片区、三档瓦片 LOD 已在 Edge 自动验证。纯矢量模式不请求影像瓦片；仅影像模式按 512px 瓦片显示；原始像素模式实际画布为 `1300×1280`、`1200×1560` 和 `2840×2760`。全域概览缩至最长边 2048px。浏览器页面错误及控制台错误为 0。

太古里 GLB 的 13 个纹理槽都报告 mipmap 与 anisotropy `4`，渲染器像素比限制在 `1.25`，实测画布 `1800×1250`。太古里当前截图为 `60 FPS / 40 calls`，春熙路 `60 / 27`，天府广场 `60 / 25`。春熙路和天府广场 GLB 没有贴图槽，因此它们当前没有纹理采样项可供各向异性审计。此数据不等于手机真机性能。

## 状态与限制

本轮修复了整图适配窄栏导致的审阅缩放问题，提供原始像素查看、独立影像/矢量开关与原生像素对比图。实机图中的地面和屋顶没有 GeoTIFF POI 文字或黄色路网线，因为影像未接入 GLB 材质。右侧校准参照会保留原图烧录的标注和黄色线，仅供本地配准；不能把它误读成游戏画面。太古里仍为隔离单建筑样件，春熙路与天府广场仍加载当前 GLB 基线，后两者贴图槽为 0。以上不是新 L2 场景，也不构成视觉通过。

运行截图未出现“存档不可用”提示，页面错误与控制台错误为 0。此次未执行完整接单—取餐—送达—结算浏览器流程，需由现有自动化回归和后续场景更新再验收。下一步按三个局部叠图调整 3D 候选几何，Blender 正交复核后再做单人外卖回归。私有底图仍不进入正式材质或公开交付。
