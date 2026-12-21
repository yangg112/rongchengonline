# v9 科技馆通行与骑手衣橱

[本地单人游戏](http://127.0.0.1:5181/) · [旧版地图](http://127.0.0.1:5181/?map=v8)

## 科技馆和跳跃

![科技馆东侧通道同机位对比，左旧右新](v9-mobility-museum.jpg)
![九级台阶步行起点与到达门前平台](v9-mobility-stairs.jpg)

旧地图的花池底面高于步道，又横跨通道。主台阶高度超过旧导航的可迈步范围，柱廊顶面也会遮挡向下取样。现在花池收窄贴地，入口绘制九级踏步及平台，两翼增加石材墙裙、深色窗和分格线脚。导航仅在科技馆入口加密到约 0.128 米，柱廊下面从顶盖下方取样，门、柱脚和水面继续阻挡。铺装、步级间距、花池和侧翼窗框仍含估算，未扩大到别的街区。

- 步行按 `Space`，触屏点「跳跃」。按住只起跳一次，电摩、空中和界面打开时不会起跳。高度只在本次运行使用，读档回到路面。
- Edge 实际用 W/S 上下九级踏步，地面高度从 0.545 米到 1.839 米，再回到 0.545 米。跳跃最高离地 0.806 米。
- Blender 重开校验通过 27 个主踏步、90 个通道、3 处门前平台和柱脚样点。正交换算误差约 0.00031 像素，仅代表导出一致性。Meshopt 解码的包围盒最大偏差约 0.000031 沙盘单位。
- 两侧通道与外侧踏步有自动样点和导航测试。后续四处接缝的实机按键复验见[外围梯段复核](#外围梯段复核)。

## 骑手和换装

![衣橱内的默认熊猫帽和四部位混搭](v9-mobility-wardrobe.jpg)

[窄屏背包试穿](v9-mobility-wardrobe-touch.jpg)

原创 Q 版骑手采用圆脸、腮红、熊猫耳帽、分件服装、运动鞋和可动关节。实际加载 `/assets/models/v9/courier.glb`，包围盒宽 0.496 米、高 1.400 米、深 0.586 米。单一 2048² 图集，任意一套最多 1,736 个三角面，整份 Meshopt GLB 137,152 字节。

按 `C` 或点「衣橱」，可分别试穿 3 顶帽子、3 个背包、3 件上衣、3 条裤子，也可不背包。角色可拖动旋转，进入背包栏会转到背面。保存穿搭后刷新仍会穿着这套衣服，取消会放弃试穿。存档键 `rongcheng.outfit.v1` 与订单和钱包独立，遇到未知款式时只回退对应部位。衣橱与蓉城通互斥，打开时屏蔽移动和互动。扩款时在 `outfit.ts` 登记稳定 ID，在 Blender 为同一骨架添加对应命名的服装节点。

## 回归与性能

Node 24.24.0 下 128 项测试通过，类型检查、生产构建和包体检查通过。Edge 用实际按键完成接单、取餐、刷新续单、送达、结算，钱包从 60 到 96 蓉币，结果消息一条。重复互动和刷新后余额保持 96。蓉城通四页、旧档迁移、分片重新加载和旧 v8 入口均复查。另用 Edge 软件渲染跑通楼梯、跳跃、衣橱保存及窄屏触控。

| Edge / RTX 5060 Ti | 首帧 | 首帧前传输 | 稳定采样 | 绘制调用 |
| --- | ---: | ---: | ---: | ---: |
| 天府广场 1440×960 | 1.09 s | 17.61 MB | 60 FPS | 167 |
| 天府广场 390×844 触摸模拟 | 0.62 s | 16.08 MB | 30 FPS | 95 |

天府广场桌面初始采样 36 FPS，预热后为 60 FPS。桌面首帧前传输较上一检查点的 15.88 MB 增加约 1.73 MB，完整构建为 69,467,169 字节。桌面首帧 JS 堆约 60 MB，窄屏模拟约 36 MB，均为单次读数。未验证手机真机、弱网、GPU 显存与长时间运行。未改 Colyseus，未部署。

## 复现

这节保留该检查点的历史生成顺序。当前版本的路面、碰撞和角色请用[道路贴地与 RPhone 的命令](v9-ground-rphone.md#复现)。

使用 Node 24.24.0。Blender 路径按本机安装位置替换。下列命令从仓库根目录运行，保留现有 v9 平面和建筑轮廓。

```powershell
$o = 'outputs/chengdu-v9-entry'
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

另开终端验证。未指定浏览器通道时使用 Playwright Chromium。

```powershell
$env:CHENGDU_BROWSER_CHANNEL='msedge'
node tools/check-v9-mobility.mjs
node tools/check-chengdu-playable.mjs
```

详细数据位于本地 `outputs/v9-mobility/`、`outputs/v9-mobility-delivery/`、`outputs/v9-courier/` 和 `outputs/chengdu-v9-entry/`。此页截图只含生成后的游戏画面，私有影像及其派生像素未进入资产。

## 外围梯段复核

保留 v9 中五段 OSM 来源的台阶占地。原来各段单独生成高度，接缝两侧阶面不连续，西侧另有一条窄缝。现在用连续的同心偏移生成 37 级踏步，只在西侧局部补缝，面积约 0.064245 沙盘单位²。中央建筑轮廓和碰撞保留。两侧花池增加分缝石材压边，侧翼基座补石材线脚。踏步数量、踏面和立板尺寸、补缝、花池和基座细节均属建模估算，尚无现场测量。

| 检查 | 结果 |
| --- | --- |
| Blender 复开 | 外围占地 4/4、横向接缝 4/4、立板 1/1、侧通道 90/90。九级主入口踏步 27/27 |
| Meshopt 解码 | 科技馆模型包围盒最大偏差 0.00000382 沙盘单位，表示编解码一致性 |
| 导航网格与 Edge 实走 | 四处接缝各自双向通行，无需跳跃。中央建筑仍不可进入。第四处返程停在相邻踏面，高差 0.164 游戏米，在一个步级以内 |
| 单人回归 | RPhone、配送、换装、车库、跳跃、体育中心南入口和窄屏触控通过。配送结算和刷新后 96 蓉币，1 条消息 |
| Node 24.24.0 | 145 项测试通过（根目录 15、客户端 107、服务端 23），类型检查、构建、资产及包体检查通过 |

本机 Chromium 软件渲染同样走通四处接缝并返回，最大返程高度差约 0.329 游戏米。首次复测抓到合成器尚未显示场景的空帧。移动回归现在对截图中央区域检查色彩变化并重试，直到取得已绘制场景或超时。

更新已接入 `block-2-1.glb`、`museum.glb`、`navigation.bin` 和 `runtime.json`。首屏性能为 Windows Edge 与 RTX 5060 Ti 的本机短时采样。

| 视口 | 首帧 | 首帧前传输 | 预热 FPS | 绘制调用 | 采样 JS 堆 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 桌面 1440×960 | 1.41 秒 | 19.28 MB | 约 200 | 182 | 78.44 MB |
| 触屏模拟 390×844 | 0.81 秒 | 17.57 MB | 30 | 105 | 42.83 MB |

完整构建 71,907,154 字节。两张实机图 `museum-outer-west.png` 和 `museum-outer-east.png` 保存在本地 `outputs/v9-museum-terraces/mobility/`。东侧机位前景台阶会遮住玩家下半身，通行由完整往返日志和导航测试验证。原始与含底图影像均未提交或打包。手机真机、弱网和长时间运行未复测。
