# v9 首批建筑细化与纠错

2026-12-20 · `feat/map-reconstruction` · [交互审阅](http://127.0.0.1:5199/) · [同机位前后对照](v9-architecture-pairs.jpg)

本页记录首轮检查点，复现以下命令请使用提交 `7e676e2`。当前版本的制作与复验见 [第二轮街景纠错](v9-street-corrections.md)。

本轮修正天府广场、四川科技馆、成都体育中心、宽窄巷子、人民公园的可见外观，保留已审阅的 v8 平面数据与 v9 高度分级。交付是独立建筑审阅场景。正式游戏场景、移动、联网和玩法保持原状。

![首批五处的 Blender 近景与俯瞰](v9-architecture.jpg)

## 参照与改动

按 v9 矢量与本地 GeoTIFF 校对占地、道路、屋顶和水岸位置。立面查阅扩展街拍包的天府广场、科技馆、体育中心、宽窄巷子、人民公园五组共 30 张图，另从下列公开页面取 16 张照片做本地比对。体育中心以扩展包中可见的外环斜撑和 GeoTIFF 中的浅色内场为据。照片拍摄时间和部分细部尺寸未确认。街拍与实机的并排复核图留在被忽略的 `references/private/v9-architecture/v9-detail-comparison.jpg`，与公开的同机位 Blender 前后对照分开。

| 位置 | 参考与可见特征 | 本轮改动 | 待核实 |
| --- | --- | --- | --- |
| [天府广场](https://you.ctrip.com/sight/chengdu104/50285.html) | 双环铺装、东侧下沉区、环形立面 | 东环实际挖空。增加玻璃顶框格、环廊、栏杆和水景轮廓，修正一段原来悬空的步道 | 下沉深度、两侧水景细节、花坛及铺装尺寸 |
| [四川科技馆](https://you.ctrip.com/sight/chengdu104/1475857.html) | 正面通高柱廊、玻璃退界、两侧窗列、后部天窗 | 10 根分节柱、退台玻璃、窗框、石材铺地、横向檐口和天窗格栅。馆名采用中性字形 | 正立面尺寸、北翼实际高度及天窗曲率 |
| 成都体育中心 | 私有扩展包的外立面、浅色屋顶和椭圆轮廓 | 76 道肋与分节斜撑、浅色环墙、窄窗带、连续挑檐、入口门廊及前场灯柱 | 入口开间、内场细节、前场植被和铺装 |
| [宽窄巷子](https://you.ctrip.com/sight/chengdu104/63456.html) | 青砖、木门窗、临街灰瓦和院落 | 沿原占地加青砖基座、木格窗、门罩台阶和起翘屋脊。屋面分为正房和厢房，局部开天井 | 逐户门脸、屋面坡向、院落的位置与数量，目前仍有重复构件 |
| [人民公园](https://you.ctrip.com/sight/chengdu104/11693.html) | 临湖茶座、川西檐口、湖岸绿植 | 茶座、门楼、两处既有桥线上的拱桥、七艘小船、栏杆与植被。与宽窄合计生成 31 处推断天井和 188 段坡屋面 | 茶座布置、船只数量、桥梁断面和树种 |

墙砖、木纹、沥青、铺装、锌板、水面和草地采用原创程序化颜色、法线与粗糙度贴图。叶片透空纹理由脚本生成。瓦面使用 Rob Tuytel 在 Poly Haven 发布的 CC0 `grey_roof_01`。馆名的字形来自 Noto Sans SC 500，许可为 SIL OFL 1.1。商业地图和照片未经授权的像素未进入模型。来源、作者与许可见 [登记表](../../assets-kit/LICENSES.md)。

## 导出后几何纠错

浏览器初稿中，远离原点的木格窗缺失、灯笼呈块状、部分草地压到地表。检查 Meshopt 解码后的顶点，确认 Blender 5.2 导出默认使用共享指数的 12 位量化设置。离原点较远的坐标参与共享指数计算，令细构件的相邻顶点合并。只在精修版导出进程中改用 24 位，并复核全部七片的位置缓冲区。解码包围盒对比 GLB 记录值的最大分量差从 `0.125` 降为 `0.00003052` 个沙盘单位，草地高度回到 `0.012 ± 0.000024` 个沙盘单位。该结果衡量导出一致性。

## 验证记录

| 项目 | 结果 |
| --- | --- |
| Blender | 5.2.2，RTX 5060 Ti，Cycles 24 采样。保存后复开检查全部 40 张贴图的路径与字节。 |
| 正交与几何 | 道路 72,126 点、桥梁分段 833 个中点、主河道 27 点、桥位 3 点、水面 109 点、绿地 297 点全部命中。宽窄 585 个屋面点、公园 135 个屋面点、广场/科技馆/体育中心各 128 点全部命中。正交相机投影换算最大差 0.00031 px。 |
| 导出大小 | `.blend` 76,136,119 字节。七片 Meshopt GLB 共 103,319,184 字节，188 个网格、2,245,288 三角面。 |
| 材质 | 40 张独立贴图，分片内合计 122 张贴图记录、40 条带法线贴图的材质记录。 |
| Edge | 1536×960、390×844 视口检查七个俯视机位、五个近景机位、旋转缩放、屋面点选与私有路径隔离。页面和控制台 0 错误。整体 98–364 次绘制调用，近景 98–219 次。 |
| 既有游戏 | Node 24.24.0，119 项测试、类型检查、构建和包体检查通过。覆盖既有配送、存档幂等和手机输入等逻辑。当前客户端构建 6,290,988 字节。 |

正交数据检查衡量与锁定底层数据的一致性。27,389 条占地记录中仍有 26,566 条高度估算，另有 227 条 OSM 高度标注和 596 条层数换算，均未经独立实测。外围建筑仍用简化体量。审阅页会一次请求七片，只有镜头或选择变化时才重绘。本轮未测正式游戏接入后的首屏、帧率、内存或移动真机性能。

项目原 5 MB 单文件与 15 MB 客户端构建硬限制已撤销。检查仍记录大小，并拦截私有影像和本地原始 PBF。正式游戏接入前再测下载、解码、显存和分片生命周期。

## 本地文件与复现

模型、渲染和验证 JSON 位于 `outputs/chengdu-v9-detail/`。本地模型 ZIP 包含打包贴图的 Blender 源文件、七片 GLB、OSM 署名与验证结果。带底图的叠图 `orthographic-private.sat.jpg` 仅在本地输出目录，未收入 ZIP、Git 或审阅服务。可分享版本见 `orthographic-overlay.jpg`。

以下命令在仓库根目录运行。依赖 Node 24、Blender 5.2.2、Shapely 2.1、NumPy、Pillow 和 FontTools（含 WOFF2 所需的 Brotli 支持）。`v9-pairs.jpg` 还需要原 L1 图集对应的五张渲染，生成方法见 [L1 报告](v9-l1.md)。

```powershell
& work/python313/python.exe tools/maps/prepare-v9-surfaces.py
& E:/blender.exe -b --factory-startup --python-exit-code 1 -P scripts/blender/build-chengdu-v9-l1.py -- --deps work/map-geometry --detail
& E:/blender.exe -b outputs/chengdu-v9-detail/chengdu-v9-detail.blend --python-exit-code 1 -P scripts/blender/check-chengdu-v9-l1.py
& E:/blender.exe -b outputs/chengdu-v9-detail/chengdu-v9-detail.blend --python-exit-code 1 -P scripts/blender/export-chengdu-v9-l1.py
& work/python313/python.exe tools/maps/review-chengdu-v9.py --detail
node tools/v9-review/check-geometry.mjs
node tools/v9-review/serve.mjs
```

另开终端运行 `node tools/v9-review/check.mjs`。用 `--l1` 启动审阅服务可看上一检查点。叠图命令可加 `--local-tiff` 作私有验证，输出不随场景发布。

[© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) · OpenMapTiles / OpenFreeMap · BBBike。衍生数据库适用 [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)。场景为按比例压缩的游戏空间。
