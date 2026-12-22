# v9 r11 骑手、导航与路口实测

对照版为 `c118f00`。在 [PC 浏览器版](http://127.0.0.1:5181/) 按住 **Shift + 方向键或 WASD** 慢走。按 **C** 查看衣橱，按 **M** 进入 RPhone 地图，或点击右上角小地图。按 **V** 上下车，骑行时用 **1 / 2 / 3** 调速。

## 骑手

![同一套穿搭的 GLB 正背面，左旧右新](v9-r11-courier.jpg)

把发梢分成短发束，调整脸颊、眼神和笑容。增加帽扣、缝线、袖口、裤褶、背包徽章和鞋跟反光条。使用项目自制 2048² 纹理图集。两侧模型均来自浏览器实际请求的 GLB，按同一正交投影展示。

![同一套运行时动作代码在固定视角下的 24 帧每秒预览](v9-r11-motion.webp)

图中固定了人物根节点，便于比较着地和摆动。动作使用游戏中的 `createCourier.pose`。慢走 1.35 米/秒，跑步 5.8 米/秒。慢走时身体越过支撑脚，跑步时脚掌缩短触地时间并腾空。转向时头部先转，胸肩随步伐摆动，落地时屈膝缓冲。蹬踏动画上限 102 rpm，车轮按行驶距离滚动。

- 实际加载 `courier.glb` 726,236 字节，38 个网格。宽 0.50 米，高 1.40 米，所有穿搭叠加包围盒深 0.624 米。默认穿搭 1,920 个三角面，最重 1,996 个。帽子、背包、上衣、裤子共 108 种组合，Edge 抽查三套试穿、保存和刷新。
- 用解码后的鞋底网格在稳定步速下按 120 Hz 各测 360 帧。以 4 毫米为接触阈值，慢走没有双脚同时悬空的帧，跑步有约 39% 的腾空帧。平面最大下穿小于 1 毫米。两侧踏面相差 14.5 厘米的静止测试中，鞋底高度误差小于 3 毫米。动态楼梯受地面网格分辨率与平滑影响，不能据此推定每一帧都贴合。
- 在博物馆横道实按左右 Shift，保持前进键切换慢走与跑步。打开 RPhone 后松开控制，关闭后没有自行移动。自行车实机手掌与握把误差约 0.16 毫米。

## 道路

![同机位看成都博物馆外的路面变化](v9-r11-museum.jpg)

用 Blender 在已核对过的 v9 路面生成标线和排水细节。主次路使用新的 1024² 沥青颗粒底色，保留法线与粗糙度。原有 17 处横道保留，新增 42 处，其中 40 处在可玩范围，2 处在边缘缓冲带。新增 393 条横道白纹、47 条停止线、1,040 段分隔虚线和 113 处雨水箅。

标线仍合并到同一网格。导出前检查 18,549 个三角面均有路面支撑，交付的 Meshopt 网格标线相对路面高 1.88 至 2.19 毫米，用于消除闪烁。博物馆和国金中心前的横道分别通过双向通行检查。既有碰撞数据未变，未逐一实走全部横道。

![博物馆横道与贴地箭头](v9-r11-crossing.jpg)

[春熙路与国金中心前路面实机](v9-r11-ifs.jpg)

## 寻路与连续转向

从 v9 选取 112 条有名地面线和 555 条其他地面线，共 31 个道路名称。规划器在可行走网格上优先取路面，增加临墙代价。合并路径时复核两侧 0.65 米净空，保留可通行的窄入口。空旷广场仍可直接穿过。路幅按游戏美术宽度估算，路面覆盖率不能用作地图还原率。

| 从天府广场到 | 长度变化，游戏米 | 路幅内样点占比 | 临障样点数 |
|---|---:|---:|---:|
| 成都博物馆 | 206 → 216 | 18% → 59% | 1 → 0 |
| 春熙路 | 1,391 → 1,512 | 23% → 83% | 115 → 6 |
| 成都国金中心 | 1,491 → 1,601 | 19% → 78% | 169 → 4 |

每段从 0.5 游戏米起每米采样，若前后左右四个相距 1 米的位置中有一个不可站立，就记为临障。三个目的地新版分别有 216、1,514、1,605 个样点。新版为避开贴墙捷径，部分路线变长。9 个地标之间全部 72 条有向路线离线逐段通过，单轮最长搜索 345 毫秒。

![连续转向预告和地面引导](v9-r11-turn.jpg)

前方约 44 米用一个实例批次绘制箭头，在墙边、明显高度变化和目标附近跳过。地图和小地图共用下一转向及紧随转向。偏航时先撤去旧指引。模拟 16 米/秒骑行与 300 毫秒规划延迟，修复新路线刚返回就被连续丢弃的问题。仅首次接收结果时允许在距请求点 8 米内重新连接，必须可直达下一点，之后仍按 4 米偏航阈值检查。

## 浏览器回归与性能

- Edge，1440 × 960，RTX 5060 Ti，D3D11，本地 Vite preview。最终构建用键盘和鼠标从天府广场骑到国金中心，途中切档，26 段共 142.81 秒，含转向停顿。距目标 0.48 游戏米，刷新后位置变化 0。每 500 毫秒采样，共 285 次，222 次移动中均有箭头。抵达后箭头归零。另实走春熙路至国金中心、博物馆台阶和连廊。
- 配送启动首帧 1.275 秒，首帧前请求 26.95 MB，出生点采样 80 / 160 / 200 / 200 FPS，末次 229 calls。长线移动采样最低 132、中位数 200 FPS，JS 堆采样峰值 137.4 MB。数据来自本机游戏计数器和浏览器 JS 堆，未统计显存，短时卡顿可能落在采样间隔内。
- 完整构建 91,128,534 字节，含 52 个 GLB 和 44 张独立表面图。未把全部模型提前加载。首帧流量仍偏大，部分沿街立面重复，远处简化体块仍可见。
- 172 项 Node 测试通过，类型、构建和资源检查通过。单人接单、取餐、送达、钱包 96 蓉币及 1 条消息、重进结算幂等、RPhone 四页、车库、换装、跳跃和台阶往返均通过本地回归。未改存档格式和联机开关。

## 复现

在 Node 24 环境下执行。浏览器脚本使用已经启动的 5181 端口生产预览。本地长线实骑使用 Edge。动作预览脚本按 24 FPS 输出 112 张 PNG，按顺序合成 WebP。

```sh
npm test
pnpm run typecheck
pnpm run build
pnpm run check:bundle
pnpm run check:assets
node tools/maps/prepare-v9-route-roads.mjs --check
node tools/check-v9-route-quality.mjs
node tools/v9-review/check-road-finish.mjs
node tools/v9-review/courier-motion.mjs
node tools/check-v9-courier.mjs outputs/v9-r11/after
node tools/check-v9-street-ride.mjs
node tools/check-v9-ifs-ride.mjs
node tools/check-v9-east-runtime.mjs
node tools/check-chengdu-playable.mjs
node tools/check-v9-garage.mjs
node tools/check-v9-ground-links.mjs outputs/v9-r11/ground-links
node tools/check-v9-mobility.mjs
```

重新生成候选模型需要本地 Blender、依赖和上轮已校验场景。道路命令只生成地面候选，不覆盖正式文件。

```sh
blender -b --python-exit-code 1 -P scripts/blender/build-v9-courier.py -- --output outputs/v9-r11-courier
blender -b outputs/chengdu-v9-detail-r10d/chengdu-v9-detail.blend --python-exit-code 1 -P scripts/blender/export-chengdu-playable.py -- outputs/v9-r11-road --ground-only
```

© OpenStreetMap contributors · OpenMapTiles / OpenFreeMap · [ODbL](https://www.openstreetmap.org/copyright)。游戏化空间示意，仅用于游戏内引导。标线和街道细节为估算，未使用私有影像像素。[来源](../../data-sources-manifest.json) · [资产登记](../../assets-kit/LICENSES.md)
