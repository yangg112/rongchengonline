# v9 道路贴地、骑手动画与 RPhone

[本地试玩](http://127.0.0.1:5181/) · [旧版地图](http://127.0.0.1:5181/?map=v8)

## 道路和树根

![游戏内主路、人行铺装、路缘及贴地树根](v9-grounded-street.jpg)

旧的普通道路由每条路各自铺一张抬高的平面，边缘下方没有侧面，同一路口也叠有多个不同高度的路面。步道、草坪和路边树沿用不同的默认高度。新版的普通道路按铺装优先级合并占地，底部进入地表，补齐路缘与主路沿线人行道。道路、桥面及 OSM 中心线的平面位置保持原有基准。地表加强了树荫，树根在 Blender 里按铺装、草坪或花池的实际表面采样并稍微埋入。附近建筑体块的底边也延伸到地表。桥梁、台阶与下沉广场保留原有高差。

- Blender 重开校验命中 72,126 个道路中心线样点、833 个高架段样点、1,787 棵树的根部和 27 个科技馆踏步样点。
- 原来部分行道树的预设基部为 0.067 沙盘单位，遇到高度为 0 的地面会留约 0.69 米的间隙。新树根埋入采样地表约 0.082 米。路宽、树位及铺装仍有游戏估算。
- 运行时重新导出地形与碰撞，步行载入、上台阶和旧档回归通过。这一轮处理的是默认 v9 路面和绿化，外围仍有简化建筑，未重制 v8 场景。

## 角色

![熊猫帽和新版脸部](v9-rider-courier.jpg)

[侧视骑行截图](v9-rider-profile.jpg)

保留 1.4 米角色和四部位换装存档。加宽脸颊、放大眼睛高光和熊猫耳，增加头部轮廓细分。骑手任一套最多 1,824 个三角面，GLB 137,984 字节。步行动画按真实位移调节步频，分开脚支撑和摆动，通过膝关节解算约束鞋底。台阶高度给渲染层做有限平滑，碰撞和落脚面仍使用原采样。电摩前后轮独立滚动，前轮和方向把转动，转弯时人车轻微倾斜。桌面采用浏览器刷新节奏，窄屏继续使用 30 FPS 帧率策略。

## RPhone 和导航

![RPhone 城西地图地标导航](v9-rphone-map.jpg)

[窄屏实机](v9-rphone-touch.jpg)

按 `M` 或点 RPhone。订单、地图、钱包、消息保留，采用统一图标和新布局。地图按世界宽高比例显示当前位置和朝向，提供配送区与城西总览。接单后地图默认跟踪取餐或送达目标，点地标可临时导航，结束后恢复配送导航。城西入口坐标为可站立的户外落点。Web Worker 按同一份碰撞网格计算路线，地图以蓝线绘制可通过的线段，屏幕指引朝下一个转向点。偏航会重新规划。暂时算不到配送路线时只显示标有「直线」的距离，不绘制一条穿障碍的路线。该导航仅用于游戏，窄巷和密集障碍仍可能没有可用路线。

## 实测

- 131 项自动测试与生产构建通过。测试包含绕过广场喷泉、从广场规划到四处户外地标、90 Hz / 144 Hz 帧间隔以及旧档迁移。
- Edge 实际键鼠验证科技馆往返、起跳、转弯时车轮与车身动画、试穿存档、RPhone 打开时屏蔽移动、配送地图与地标切换、手机四页和外卖完整闭环。结算余额 96 蓉币，反复交互与刷新未重复发放。窄屏触摸模拟已验证 RPhone 地图。
- 本机 RTX 5060 Ti 桌面 Edge 无头回归采样天府广场首帧约 1.06 秒、首帧前传输约 17.81 MB、稳定机位 168 次绘制调用。390×844 触屏模拟约 0.62 秒、16.29 MB、30 FPS、102 次绘制调用。无头桌面刷新不受实体显示器刷新率限制，未用该数字声明实体显示器帧率。完整构建约 69.72 MB。未做手机真机、弱网和全城逐街人工验证。
- 未改 Colyseus 和生产部署。OpenStreetMap 署名保留，正式资产和截图不含私有影像。

## 复现

```powershell
$o = 'outputs/chengdu-v9-ground'
$scene = "$o/chengdu-v9-detail.blend"
& E:/blender.exe -b --factory-startup --python-exit-code 1 -P scripts/blender/build-chengdu-v9-l1.py -- --detail --output $o --entry-review
& E:/blender.exe -b $scene --python-exit-code 1 -P scripts/blender/check-chengdu-v9-l1.py
& E:/blender.exe -b $scene --python-exit-code 1 -P scripts/blender/export-chengdu-v9-l1.py
node tools/v9-review/check-geometry.mjs $o
& E:/blender.exe -b $scene --python-exit-code 1 -P scripts/blender/export-chengdu-playable.py
& E:/blender.exe -b --factory-startup --python-exit-code 1 -P scripts/blender/build-v9-courier.py
pnpm.cmd run build
pnpm.cmd --filter @rongcheng/client exec vite preview --host 127.0.0.1 --port 5181 --strictPort
```

另开终端，以 `tools/check-v9-mobility.mjs` 和 `tools/check-chengdu-playable.mjs` 验证。详细记录位于本地 `outputs/chengdu-v9-ground/`、`outputs/v9-ground-rphone-mobility/` 和 `outputs/v9-ground-rphone-delivery/`。
