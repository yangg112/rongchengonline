# v9 天府广场建模修正和车库

[本机试玩](http://127.0.0.1:5181/) · 功能分支 `feat/map-reconstruction`

## 广场与周边第一批

旧广场底面上叠有不同高度的深色步道、圆环和大量独立径向窄面。固定机位可复现远处的径向碎纹。此次将铺装重建为四块互不重叠的齐平石材面，用连续的独立 PBR 材质表达砖缝。双环、喷泉和下沉区保留。跟随镜头近裁剪面从 0.1 调至 0.38 米，以提高远处立面深度精度。新版广场主视角的铺装碎纹明显减少，截图里的其他零星亮点仍需按具体机位核查。

为广场与科技馆周边 92 个建筑占地补上 3,208 个立面开间，包括窗带、首层入口、石材基部和檐线。沿用 v9 占地和高度来源，其中 17 个有 OSM 高度标签，15 个由层数换算，60 个为高度估算。新增普通楼立面也属于估算。科技馆北翼、体育中心入口、其余外围建筑与逐栋外立面对照仍待细化。

Blender 5.2.2 保存后复开检查通过，涵盖四区铺装高度、立面几何、72,126 个道路样点、树根与楼梯。Meshopt 解码后包围盒的最大坐标差约 0.000031 沙盘单位。没有变更 v8 矢量基准、v9 建筑占地或道路中心线。沿用 © OpenStreetMap contributors（ODbL）署名。卫星图、街拍和含参考底图的图像均未进入运行材质、构建或 Git。

## 操作与存档

- 按 `M` 打开 RPhone，选「车库」。可按自行车、电摩筛选，按价格升序或降序查看。初始赠送城市自行车，青釉电摩售价 120 蓉币。旧档已付费提速的玩家直接获得电摩。
- 按 `V` 上下车。下车后可换车。按 `1`、`2`、`3` 或点击骑行档位按钮切换慢行、巡航、快行。新档默认巡航。松开方向键或打开 RPhone 会停止移动。
- 步行为 5.8 游戏米/秒。自行车三档为 4.2、8.2、10.4，电摩为 5.2、10.4、13。数值为当前玩法设定。自行车使用 Blender 原创分件模型，尺寸约 0.49 × 0.91 × 1.75 米，共 2,736 三角面，轮组、曲柄、脚踏和握把姿态分别驱动。
- 导航显示北向局部地图、下一步转向和距离。点击小地图进入 RPhone 地图。既有外卖标记和走错路重规划继续可用。

## 实测

| 验证 | 结果 |
| --- | --- |
| Node 24.24.0 | 142 项测试通过，类型检查及构建通过 |
| Edge 硬件渲染 | 配送刷新续单与幂等结算、RPhone 原有四页、车库筛选排序与购买、刷新恢复、档位触控、跳跃、楼梯、碰撞、换装及跨分片加载通过。订单结算后为 96 蓉币和 1 条结果消息。车库样本购买前 132 蓉币，购买后 12 蓉币 |
| Windows SwiftShader | 配送完整独立重跑通过，固定机位、移动和车库回归通过。软件渲染仅用于功能检查 |
| RTX 5060 Ti，无头 Edge，1440 × 960 | 天府广场首帧约 1.42 秒，首帧前传输 18.98 MB，预热采样 164–211 FPS、182 次绘制 |
| 同机触屏模拟，390 × 844 | 首帧约 0.89 秒，首帧前传输 17.46 MB，30 FPS、105 次绘制 |
| 客户端完整构建 | 71,657,407 字节。禁入文件检查无发现 |

首帧为本地预览采样，当前按已解除的文件大小限制如实记录传输量。手机真机、弱网及长时间运行仍待验证。GitHub Actions 将固定机位、配送、移动和车库分步执行，便于分别定位失败步骤。

[旧版远端日志](https://github.com/yangg112/rongchengonline/actions/runs/50746037229)记录了配送失败时的「订单已超时」提示。当时自行车按键有效，角色最终骑到取餐点附近，订单已无法取餐。配送回归现在只在 CI 浏览器测试页固定 `Date.now()`，保持真实帧时钟、按键和碰撞。本机用 SwiftShader 和 `CI=true` 复测通过，刷新续单后仍结算一次。正式五分钟订单时限和过期扣罚测试保留。

## 文件与复查

- 建模与导出见 `scripts/blender/chengdu_architecture.py`、`build-chengdu-v9-l1.py`、`check-chengdu-v9-l1.py`、`export-chengdu-playable.py` 和 `tools/maps/prepare-v9-surfaces.py`。新车辆见 `scripts/blender/build-v9-bicycle.py` 与 `vehicle_mesh.py`。
- 车库、存档和移动见 `apps/client/src/simulation/garage.ts`、`local-delivery.ts`、`v9-locomotion.ts`。RPhone 与骑行导航见 `apps/client/src/ui/city-phone.ts`、`driving-hud.ts`，渲染接入见 `apps/client/src/renderer/chengdu-playable-scene.ts` 与 `courier.ts`。
- 本地校验图、GLB 解码审计与测量日志位于 `outputs/v9-tianfu-garage/`。试玩实机为 `playable-final/spawn.png`、`garage-final/garage.png`、`garage-final/ride-navigation.png`。其余参考对照保留本地。
- 在构建与启动预览后运行 `node tools/check-chengdu-playable.mjs`、`node tools/check-v9-mobility.mjs` 和 `node tools/check-v9-garage.mjs`。旧版入口与 Colyseus 模块保留。
