# 一环以内精修首批 · 春熙路北段至总府路

一环内首批精修覆盖春熙路北段—总府路两条既有 v9 路段及相邻街面。下方对照均为游戏截图，左为 r12，右为本次构建。

![同机位前后对照](v9-r13-chunxi-north-comparison.jpg)

![北段沿街实机](v9-r13-north-street.jpg) · [总府路方向支巷](v9-r13-north-side-lane.jpg) · [走向南段](v9-r13-north-to-south.jpg)

## 本轮落地

- 8 栋已有 v9 占地的临街建筑，保留原始占地和高度证据。
- 15 段注册立面，45 个连续底商开间，482 个上层窗格。
- 立面按不同街段拆分材质，包含玻璃、窗台、檐口、雨棚、虚构中文店招和橱窗陈列。
- 新增两条街段的人行铺装、排水格栅、检修盖、树池、路灯、座椅和双面导向牌。
- 装饰层不进入导航碰撞。楼体壳、窗台、灯座和导向牌进入碰撞。窗台碰撞面已外移到玻璃平面，避免角色进入橱窗。

## 几何和运行时检查

Blender 保存后复开专项检查共 1,753 项通过，其中包括 15 个 v9 原边、15 个屋缘、482 扇上层窗、45 个玻璃和碰撞窗台、16 个雨棚、6 个街具基脚及 1,021 个铺装三角面。45/45 窗前位置可站立，45/45 玻璃位置被阻挡，6/6 街具中心被阻挡。道路的 3 个中心线段均可双向通过，5 个北段端点和转折点均可往返既有春熙路入口。

Edge 固定机位实测如下。

| 机位 | 首帧 | 首帧前传输 | 预热后 FPS | draw calls |
| --- | ---: | ---: | ---: | ---: |
| 北段沿街 | 1338 ms | 25.24 MB | 200 | 262 |
| 总府路方向支巷 | 581 ms | 27.22 MB | 200 | 191 |

从北段到既有春熙路入口的规划距离为 258.3 游戏米。按键走了约 46 秒，终点偏差 0.067 游戏米，三个停步采样点均贴地，过程中没有页面或资源错误。帧率来自本机 Edge、1440×960、RTX 5060 Ti 的短测，尚未覆盖低配机、弱网和长时间骑行。

## 一环覆盖口径

[一环覆盖图](v9-ring1-coverage.svg)和[分区 JSON](v9-ring1-coverage.json)由 `tools/maps/audit-v9-ring1.py` 生成。保守的一环边界内有 9,390 条建筑占地记录，首批窗口相交 52 条。当前运行时导航矩形覆盖参考面积 15.92%，非空高度采样面为 10.77%。这些指标不能推导出全环连通、逐栋精修或真实测绘精度。下一批依次安排东侧河岸、北侧街区和西南街区。

## 回归

- `npm test` 通过，shared 16、client 135、server 23 项。
- `pnpm run typecheck`、`pnpm run build`、`pnpm run check:assets`、`pnpm run check:bundle` 通过。
- 72 条有向地标路线、春熙路到国金中心、博物馆台阶、车库、换装、跳跃和外卖存档幂等保持通过。
- 完整构建为 94,014,498 字节。天府广场初次出场 1.315 秒，首帧前传输 26.96 MB。北段 GLB 按现有街区分片加载。

## 来源与限制

© OpenStreetMap contributors · OpenMapTiles / OpenFreeMap · [ODbL](https://www.openstreetmap.org/copyright)。地块位置和高度证据来自 v9 OSM 派生层。立面划分、橱窗、铺装和街具是基于内部街拍参考的游戏估算，未进行独立测量。私有街拍、卫星图和 GeoTIFF 仍留在忽略目录，没有进入 Git、`public/`、构建或 GLB 纹理。

8 栋楼中 1 栋有 OSM 高度标签、6 栋按楼层换算、1 栋为估高。背街、窗内空间、远处屋顶和首批窗口其余占地尚未逐栋精修。新铺装移除了一棵遮挡的旧行道树，共用的树木随机序列使其他 9 个分片的树冠和枝干发生轻微变化。保留了统一重导的结果，这些分片的建筑轮廓未改。

复现命令如下。

```powershell
& E:/blender.exe -b --factory-startup --python-exit-code 1 -P scripts/blender/build-chengdu-v9-l1.py -- --detail --entry-review --output outputs/chengdu-v9-detail-r13final
& E:/blender.exe -b outputs/chengdu-v9-detail-r13final/chengdu-v9-detail.blend --python-exit-code 1 -P scripts/blender/check-chengdu-v9-l1.py -P scripts/blender/check-chunxi-north.py
& E:/blender.exe -b outputs/chengdu-v9-detail-r13final/chengdu-v9-detail.blend --python-exit-code 1 -P scripts/blender/export-chengdu-v9-l1.py
node tools/v9-review/check-geometry.mjs outputs/chengdu-v9-detail-r13final
& E:/blender.exe -b outputs/chengdu-v9-detail-r13final/chengdu-v9-detail.blend --python-exit-code 1 -P scripts/blender/export-chengdu-playable.py -- outputs/chengdu-v9-detail-r13final/playable
python tools/maps/audit-v9-ring1.py --check
node tools/check-v9-chunxi-north.mjs
```
