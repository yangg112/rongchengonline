# 成都博物馆及近邻、春熙路南段与成都国金中心

v9 r10，基线 `0472d3e`。PC 浏览器单人版按 **M → 地图**，可选「成都博物馆」「春熙路」「成都国金中心」。三处停靠点均在建筑外。默认配送任务仍在天府广场周边。

## Edge 实机

![从天府广场看成都博物馆折面与入口](v9-r10-museum-facade.jpg)

博物馆保留 v9 占地。按东面和东南侧照片估计三段大开口、青铜竖片与斜格网、内凹玻璃折面、门厅和南侧转角。模型有 276 根竖片、10 级踏步、12 个石墩和 7 处屋顶采光构件。18 扇门为外观，展厅未开放。[台阶实机](v9-r10-museum-entry.jpg) · [南侧双塔](v9-r10-museum-neighbors.jpg) · [从架空连廊下穿出](v9-r10-museum-underpass.jpg)

![沿春熙路南段步行街看向 IFS](v9-r10-chunxi-pedestrian.jpg)

春熙路取 v9 步行段 `road-1002873020-0-9`。按两侧四处建筑轮廓布置 25 个商铺开间、玻璃挑檐、吊杆、展示架、双面竖招与树池坐凳。修正了第一轮导航点过于靠近国金中心的问题。现在从独立的步行街目的地出发，经街口抵达国金中心前场。[街口实机](v9-r10-ifs-approach.jpg)

![IFS 西立面、玻璃凸窗、熊猫体块及商铺](v9-r10-ifs-facade.jpg)

IFS 重新拼合跨分片的塔楼轮廓。西侧裙房有 5 段底商、4 个凸窗、金属分格、点式玻璃固定件、门廊和两列固定踏步。熊猫为原创简化造型，前肢搭上女儿墙，后足与外墙相接。店招为虚构名称。[前场实机](v9-r10-ifs-street.jpg) · [RPhone 导航](v9-r10-ifs-rphone.jpg)

桌面硬件 WebGL 在走近博物馆或春熙路并载入周边分片后，用场景自身生成一次六面环境反射。离开后释放。它近似表现周边楼宇和绿化，无法提供所有窗户各自的精确视差。低配置路径保留天空反射。

## Blender 外观复核

下列俯视图使用同一份 Blender 场景，Cycles 12 采样。远处普通建筑仍以分层体块为主。屋顶花园仅作外观展示。

![博物馆、邻近双塔连廊和西御大厦](v9-r10-render-museum-neighbors.jpg)

![四塔与中部裙房](v9-r10-render-ifs-four.jpg)

![屋顶花园与西侧商铺](v9-r10-render-ifs-garden.jpg)

## 空间与通行复核

天府广场原点和 v9 轴向不变。下表坐标为导出平面 X、Z，单位换算沿用每游戏米 0.097335563 个平面单位。路线长度是寻路折线长度，仅供游戏使用。

| 户外目标 | 平面入口 | 出生点寻路长度 | 逐段碰撞校验 |
| --- | --- | ---: | ---: |
| 成都博物馆 | −17.79, 4.89 | 206 m | 4/4 |
| 春熙路南段 | 124.29, 22.23 | 1,391 m | 30/30 |
| 成都国金中心 | 134.55, 28.77 | 1,491 m | 29/29 |

- Blender 5.2.2 复开检查通过 347 项。成都博物馆 88 项，邻楼和连廊 87 项，IFS 与步行街 172 项。地面树根另测 1,963/1,963。正交相机换算最大偏差 0.00031 px，只反映内部配准一致性。8 组 Meshopt 解码与源几何比对通过。
- 导航网格共 12,432,300 格。复核了 IFS 五段商铺墙、四根门柱阻挡和两列入口踏步双向可走。踏步止于外立面，上层商场没有室内通路。
- Edge 用独立测试存档设置机位，等待分片加载后按 W、S。博物馆门前从 0.082 m 上到 1.623 m 再返回，架空连廊下方往返通过。春熙路南段至 IFS 前场连续按 W 约 125 m，最终距目的地 0.17 m，HUD 切至成都国金中心。[步行到达入口的实机图](v9-r10-ifs-entrance.jpg)
- 从出生点打开 RPhone，逐个核对三个目标和地图终点。配送接单、骑行取餐、刷新续单、送达、重进读档、钱包和消息通过。初始余额 60，结算后 96，订单状态 `settled`，消息 1 条。车库、换装、上下车、跳跃、原广场和科技馆接路均有独立回归。

## 初始自行车全程实走

第一轮从天府广场骑行发现，导航绕到南侧街巷时，近处楼房仍按远景简化。第二轮沿实际经过的路段扩展近景范围，恢复 64 个占地的近景几何，带立面的建筑从 441 处增至 521 处。补入门框、玻璃底商和窗台。部分普通建筑仍共用开间样式，缺少逐栋街拍核实。路线点只用于决定哪些建筑应当显示细节。路网与占地仍来自 v9，恢复完整轮廓后重新生成了碰撞网格。

在本地预览运行 `node tools/check-v9-ifs-ride.mjs`。测试使用全新 Edge 上下文，打开 RPhone 导航，按 V 骑上初始自行车。用鼠标转向、数字键切挡、W 骑行，按同一寻路器返回的折线转弯。全程没有修改玩家位置或跳过路段。29 段共用时 141.67 秒，含停下转向、截图和等候镜头。实际终点距导航点 0.14 游戏米，刷新后位置差为 0，已卸载天府广场分片。

约每半秒记录一次 HUD。282 次采样中 209 次处于移动状态，移动时采到的最低帧率为 90 FPS，中位数 200 FPS，全程 JS 堆采样峰值约 126 MB。此记录不覆盖两个样点间的瞬时抖动。

分片调度调整后复跑，在一个窄弯发现测试脚本误报卡墙。重新规划后第一个转向点仅相距 0.11 米，原先 0.24 米的提前松键距离让脚本在起步前就松开了 W。碰撞网格复核显示，绕过这个转向点无法直达下一段。现在按剩余距离限制提前松键量，只有下一段能直通才跳过已靠近的转向点。未改碰撞网格或游戏速度。重新从出生点骑行，29 段原始路线共进行了 30 次行驶调整，用时 142.78 秒，抵达误差 0.56 游戏米，刷新误差 0。共 285 次采样，213 次在移动中，移动时最低样本 109 FPS、中位数 200 FPS，JS 堆峰值 138.9 MB。

[途中门面](v9-r10-ride-turn-13.jpg) · [窄巷转角](v9-r10-ride-turn-23.jpg) · [自行车抵达 IFS](v9-r10-ride-arrival.jpg)

## 分片加载与截图验收

地块选择仍由玩家位置决定。首帧前只预备出生点必要地块。硬件 WebGL 刚启动且玩家静止时，每 0.22 个模拟秒至多补一个周边地块，避免与阴影、水景和着色器初始化挤在同一帧。开始移动或首批到齐以后，后台最多同时加载两块，空位立即补上。软件 WebGL 直接使用后者。在 `?debug=runtime` 下，`#app` 的 `data-runtime` 包含应显示的 `wanted`、已加载的 `chunks`、正在请求的 `pending` 和失败的 `failed`。

道路和东区验收会核对当前机位所需的整组地块，并独立指定必须出现的模型。资源失败或加载超时时，检查目录中的 `scene-failure.json` 记录缺失编号、当前角色位置、加载状态和浏览器报错。单独在 Edge 测试窗口令 `block-3-1.glb` 返回 HTTP 503，确认检查立即失败，页面提示对应编号，仅该地块缺失，其他六块仍能加载。正常试玩没有拦截请求。

较早的 [GitHub 作业](https://github.com/yangg112/rongchengonline/actions/runs/50999672982/job/157449476646) 在道路检查第 60 秒失败，与旧等待上限一致，未获取具体错误日志。软件渲染改用 768×640 桌面视口，地块等待上限 180 秒。春熙路步行全程持续按住 W，每约 10 米检查一次前进、落地和步行状态。仍然核验终点误差、目的地名称、模型下载字节数和实际截图。

## 性能与资产

Node 24.24.0，Vite 生产构建在回环地址预览，Playwright 启动 Edge，RTX 5060 Ti / D3D11，1440×960。表中帧率为游戏 HUD 短时采样，间隔约 550 ms。首帧按 `chengdu-first-frame` 计时，传输统计该时点前已完成的 Resource Timing 请求。堆数据来自浏览器 JS heap，未包含全部显存。MB 用十进制。

| 机位 | 首帧 ms | 首帧前 MB | FPS 样本 | 末次 draw calls | JS 堆 MB |
| --- | ---: | ---: | --- | ---: | ---: |
| 默认天府广场 | 1256 | 25.86 | 72 / 158 / 200 / 200 | 229 | 123.5 |
| 成都博物馆外景 | 570 | 25.86 | 200 / 200 / 200 | 182 | 117.9 |
| 博物馆台阶 | 500 | 25.86 | 84 / 137 / 200 | 138 | 86.8 |
| 春熙路南段 | 555 | 22.09 | 200 / 200 / 200 | 181 | 69.9 |
| IFS 西立面 | 552 | 22.09 | 200 / 200 / 200 | 158 | 71.0 |
| IFS 前场 | 505 | 20.16 | 200 / 200 / 200 | 146 | 70.0 |

最初尝试立即补满两个后台槽位时，出生点首个样本仅 8 FPS、440 次绘制，已放弃这一启动方式。同机交替启动旧版 `c9c0aee` 和现版各三次，每次重新启动 Edge，使用相同的七块模型。下表按各自运行顺序记录。末块到达按 `chengdu-world-chunk` 的事件时间统计，不包含后续 GPU 绘制耗时。

| 版本 | 首帧 ms | 首个 HUD 样本 FPS | 首帧至末块到达 ms | 初始采样期最长帧间隔 ms |
| --- | --- | --- | --- | --- |
| 原调度 | 1293 / 1268 / 1342 | 42 / 46 / 43 | 539 / 513 / 502 | 203 / 207 / 193 |
| 启动时错开加载 | 1402 / 1275 / 1319 | 46 / 78 / 60 | 883 / 801 / 848 | 260 / 200 / 223 |

首个 HUD 样本中位数由 43 提高到 60 FPS，代价是周边分片到齐的中位时间增加 335 ms。最长帧间隔仍可达 260 ms。两版都有启动卡顿，后续高帧率仅代表本机短测，尚未在弱网、低配 PC 或长时间跨区驾驶中验证。

- 调整分片调度后构建总计 89,991,518 字节。城市场景 GLB 共 64,447,560 字节，43 份共享表面共 16,158,302 字节。导航网格 1,715,008 字节。52 份 GLB 含骑手及车辆均通过构建资源检查。
- 成都博物馆本体 17,684 个三角面，随 `block-2-1`、`block-2-2` 加载。`museum.glb` 是四川科技馆。独立 `chunxi-ifs.glb` 含 100,163 个三角面、68 个网格、12 个使用法线贴图的材质，共 2,289,524 字节。实机验证出生点不加载这一分片，进入东侧时实际下载字节与清单一致。

## 来源与边界

© OpenStreetMap contributors · OpenMapTiles / OpenFreeMap · [ODbL](https://www.openstreetmap.org/copyright)。详见[来源清单](../../data-sources-manifest.json)和[许可登记](../../assets-kit/LICENSES.md)。博物馆 46.88 m 和四座塔楼 248、248、188、198 m 来自现有数据标签，裙房 21 m 为估算。建筑背面、屋顶、橱窗和绿化有推断成分，未进行实地量测。用户八张建模参考与私有街拍仅用于造型比较，原图及其像素均未用于游戏材质。

## 复核命令

在根目录使用 Node 24、Blender 5.2 和项目已有的 Python 材质工具环境。运行资料输出到本地审阅目录。构建时检查的是已经接入客户端的资源。

```powershell
$out = 'outputs/chengdu-v9-detail-r10d'
$scene = "$out/chengdu-v9-detail.blend"
python tools/maps/prepare-v9-surfaces.py
blender -b --python-exit-code 1 -P scripts/blender/build-chengdu-v9-l1.py -- --detail --entry-review --output $out
blender -b $scene --python-exit-code 1 -P scripts/blender/check-chengdu-v9-l1.py -P scripts/blender/check-chengdu-museum.py -P scripts/blender/check-museum-neighbors.py -P scripts/blender/check-chunxi-ifs.py
blender -b $scene --python-exit-code 1 -P scripts/blender/render-museum-chunxi.py
blender -b $scene --python-exit-code 1 -P scripts/blender/export-chengdu-v9-l1.py
node tools/v9-review/check-geometry.mjs $out
blender -b $scene --python-exit-code 1 -P scripts/blender/export-chengdu-playable.py -- "$out/runtime"
node tools/check-v9-east-runtime.mjs "$out/runtime" --offline
pnpm run typecheck
npm test
pnpm build
pnpm run check:assets
pnpm run check:bundle
```

在 `127.0.0.1:5181` 启动构建预览后，用 `CHENGDU_BROWSER_CHANNEL=msedge` 执行 [东延检查](../../tools/check-v9-east-runtime.mjs)、[外卖与 RPhone](../../tools/check-chengdu-playable.mjs)、[车库](../../tools/check-v9-garage.mjs)、[道路与台阶](../../tools/check-v9-ground-links.mjs)、[换装与移动](../../tools/check-v9-mobility.mjs)。CI 使用 Chromium 软件渲染检查功能与截图，不作为硬件帧率基准。
