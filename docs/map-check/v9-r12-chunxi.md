# 春熙路南段与周边商业建筑 · v9 r12

从 [PC 浏览器试玩](http://127.0.0.1:5181/) 打开右上角小地图，选春熙路。沿步行街向国金中心走，回头可以查看街口转角。以下两组实机图使用相同的存档位置、朝向、俯角和 1440 × 960 视口。左边为 `e57e66e`，右边为 r12。

![街口与沿街店面前后对照](v9-r12-chunxi-comparison.jpg)

[街口原图](v9-r12-chunxi-corner.jpg) · [近看橱窗](v9-r12-chunxi-shops.jpg) · [对街商业楼](v9-r12-chunxi-gallery.jpg) · [Blender 半俯视渲染](v9-r12-chunxi-blender.jpg)

![从步行街看向国金中心的浏览器画面](v9-r12-chunxi-pedestrian.jpg)

## 范围与证据

| 范围 | 依据及改动 |
| --- | --- |
| 南段两侧 4 栋楼 | 沿 v9 原有建筑控制边和步行街中心线排布。保留上层窗带，区分浅石材及铜肋、灰绿玻璃、深色金属、木格栅。低楼前凸处省去 2 组藏在墙内的底商。 |
| 主街 23 个、6 段转角 13 个开间 | 共 36 组双开门与玻璃雨棚，5 处织物折篷，72 面玻璃展示窗。书、包、服饰、咖啡用具和陶器为实体陈列。图集包含 10 个虚构店名、5 种灯光背景和 3 幅原创装饰画。 |
| 邻近 4 栋街角商业楼和 4 栋高楼 | 47 个立面，另有 31 个商铺开间。保留原来的建筑轮廓及高度分级，在相接的裙楼上方开始做高层幕墙。 |
| 步行空间 | 石材接缝、排水带、检修盖、7 处花池与配套座椅、4 棵树、6 组双悬灯、2 块双面路牌。接触阴影按自有几何生成。 |

本轮仅覆盖春熙路南段和近邻。4 栋主楼中 2 栋沿用高度标签、2 栋由层数推算。近邻 8 栋中 5 栋沿用高度标签、3 栋由层数推算。开间、装饰、颜色、陈列、树木及灯位依据本机街拍估算。店铺室内没有开放，背街、远楼和屋顶仍有简化。国金中心主体和原有熊猫沿用上一版。

© OpenStreetMap contributors · OpenMapTiles / OpenFreeMap · [ODbL](https://www.openstreetmap.org/copyright)。[来源清单](../../data-sources-manifest.json)与[许可登记](../../assets-kit/LICENSES.md)记录了模型、Noto Sans SC 和程序生成的图集。未把街拍、卫星图或它们的像素带入游戏与本页。

## 返工与检查

1. 首轮实机回望街口仍见旧方窗。将底商和立面延伸到转角，并把遮挡国金中心方向的灯杆移到街侧。
2. 近看橱窗时重复招牌明显，商品缺少层次。加入玻璃反射、灯光图集、分店陈列和街具接触阴影。改用字体非零环绕填充，避免交叉笔画被挖空。
3. 原碰撞只到楼体边缘，垂直采样也漏掉了 6 根灯杆中的 3 根。将橱窗基座、门槛和边框纳入碰撞层，固定灯座占用格，保持雨棚和灯臂下方可走。最终在运行网格上检查 36 个开间的窗前和玻璃后侧、6 个灯座和双向通道。
4. Blender 5.2.2 重开场景，春熙路和国金中心专项 311 项通过，博物馆与周边另外通过 88 和 87 项。正交相机配准最大差 0.00031 px，春熙路 Meshopt 解码最大顶点差约 0.0000153 个 v9 单位。这两项仅验证模型和导出的一致性，不能推断与实景的偏差。
5. Edge 全套 17 张截图均等待所需分片到齐。实走春熙路至国金中心入口，终点偏差 0.0224 游戏米。9 个地标间 72 条有向路线通过，出生点到春熙路为 29 段、1,512 游戏米。博物馆与国金中心横道、入口台阶和连廊下方均可双向通行。
6. Node 24 测试通过 174 项，含旧存档迁移。独立浏览器存档完成接单、取餐、重载、送达和结算，余额由 60 变为 96，再刷新仍为 96。RPhone、换装、跳跃和车库检查通过。浏览器回归使用隔离存档。

## 体量和性能

浏览器实际请求的 `chunxi-ifs.glb` 为 3,777,436 字节，89 个网格、165,438 个三角面、14 个带法线贴图的材质。天府广场出生点不请求该分片。生产包共 93,406,698 字节，52 个 GLB 与 47 份共享表面通过校验。共享表面共 17,514,945 字节。网格、UV、透明玻璃、灯光及阴影材质另有构建检查。

Windows 本机，Edge、RTX 5060 Ti、1440 × 960。本机外卖回归首帧 1.248 秒，首帧前传输 26.94 MB。下表为在指定机位恢复存档后的短测。最后一列来自第二次独立复测，每个机位加载后观测 5 秒。

| 机位 | 首帧 ms | 游戏 HUD 三次 FPS | 最后一次 draw calls | JS 堆 MB | 浏览器回调间隔 P95 / 最大 ms |
| --- | ---: | --- | ---: | ---: | --- |
| 国金中心方向 | 595 | 200 / 200 / 200 | 197 | 84.7 | 2.6 / 2.7 |
| 步行街转角 | 548 | 200 / 200 / 200 | 194 | 81.6 | 2.6 / 2.7 |
| 橱窗近景 | 545 | 50 / 200 / 200 | 177 | 79.2 | 2.6 / 2.7 |

橱窗首样曾低于 60 FPS，复测为 64 / 200 / 200。游戏 HUD 有时间步长下限，浏览器回调也不等同于物理屏幕输出。短测未覆盖低配机、弱网及持续跨区骑行。首帧传输量和首样波动仍需优化。

## 复现

沿用 [r10 的 Blender 和导出步骤](v9-r10-museum-chunxi.md#复核命令)，输出目录改为 `outputs/chengdu-v9-detail-r12d`。先运行 `tools/maps/prepare-v9-surfaces.py` 生成新图集，再构建场景。复核既有生产资源时可直接从 Node 命令开始。最后两条需要先在 5181 端口启动构建预览。

```powershell
blender -b outputs/chengdu-v9-detail-r12d/chengdu-v9-detail.blend --python-exit-code 1 -P scripts/blender/render-museum-chunxi.py -- --chunxi
npm test
pnpm run typecheck
pnpm run build
pnpm run check:assets
pnpm run check:bundle
node tools/check-v9-route-quality.mjs
node tools/v9-review/check-road-finish.mjs
node tools/check-v9-east-runtime.mjs --offline
$env:CHENGDU_BROWSER_CHANNEL = 'msedge'
$env:CHENGDU_EAST_OUTPUT = 'outputs/v9-r12/review'
node tools/check-v9-east-runtime.mjs --shops --frames
node tools/check-chengdu-playable.mjs
```
