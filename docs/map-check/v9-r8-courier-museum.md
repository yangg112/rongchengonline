# v9 r8 · 骑手与科技馆复核

## 范围

本检查点只覆盖 PC 浏览器单人版的 Q 版外卖骑手和天府广场四川科技馆南立面。原始街拍和卫星影像仍留在 `references/private/`，没有进入 Git、构建或运行材质。建筑外观是依据照片和 v9 平面生成的游戏化重建，立面高度与细部尺寸仍属于影像估算。

## 骑手

- Blender 脚本 `scripts/blender/build-v9-courier.py` 重画脸部、熊猫帽、头发、腮红、肩带与背包徽章，保留四槽衣橱、眨眼 atlas tile、腿手 IK 和电摩/自行车握把锚点。
- 规格为 1.40 m 高、0.50 m 宽、约 0.598 m 深。正式 GLB 的最大可见三角面为 1,996，默认穿搭约 1,900，2048 atlas，Meshopt GLB 212,692 B。
- `node --test apps/client/test/outfit.test.mjs apps/client/test/v9-rider.test.mjs` 通过 8/8。衣橱三套穿搭、刷新恢复、自行车握把误差 0.00018 m 均通过。
- [同机位前后对照](v9-r8-rider.jpg) · [正交三视图](../../outputs/v9-courier-r8/after/model-views.png)。

## 科技馆南立面

- `scripts/blender/science_facade.py` 和 `chengdu_architecture.py` 生成四座塔柱、十根红褐柱、白色槽纹柱头、33 扇凹进窗、9 组玻璃门、连续檐带和架空馆名。
- `museum.glb` 1,791,640 B，32 meshes，73,409 triangles。正交复开审计通过，窗洞 66/66、玻璃门 9/9、柱头 10/10、台阶 27/27、侧通道 90/90，配准误差 0.00031 px 只代表模型复开一致性。
- [实机同机位前后对照](v9-r8-museum.jpg) · [Blender 正面渲染](../../outputs/chengdu-v9-detail-r8/l1-v9-portico.png)。

## 浏览器回归

- 155 项自动测试、`pnpm build`、类型检查、资产和包体检查通过。
- 单人外卖接单—取餐—送达—结算通过，刷新后只保留一条结算消息，余额 60 → 96 蓉币。
- RPhone、车库、自行车与三种车辆、跳跃、科技馆台阶和四槽换装回归通过。四个专项浏览器脚本合计 `courier=0 mobility=0 playable=0 garage=0`。
- Edge 1440×960 默认出场首帧 1.23 秒，首帧传输 23.54 MB。启动首个采样 44 FPS，随后三次达到 200 FPS。1600×960 科技馆两机位均在 1.12 秒内显示首帧，预热后约 200 FPS，131–168 次绘制。采样硬件为 RTX 5060 Ti，低端设备待验证。

## 未覆盖

春熙路、太古里和外围普通建筑仍需逐栋照片复核。旅行电摩的多级细节、长时间骑行内存和真实硬件低端性能仍待后续检查。
