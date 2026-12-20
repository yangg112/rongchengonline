# v9 科技馆通行与骑手衣橱

[本地单人游戏](http://127.0.0.1:5181/) · [旧版地图](http://127.0.0.1:5181/?map=v8)

## 科技馆和跳跃

![科技馆东侧通道同机位对比，左旧右新](v9-mobility-museum.jpg)
![九级台阶步行起点与到达门前平台](v9-mobility-stairs.jpg)

旧地图的花池底面高于步道，又横跨通道。主台阶高度超过旧导航的可迈步范围，柱廊顶面也会遮挡向下取样。现在花池收窄贴地，入口绘制九级踏步及平台，两翼增加石材墙裙、深色窗和分格线脚。导航仅在科技馆入口加密到约 0.128 米，柱廊下面从顶盖下方取样，门、柱脚和水面继续阻挡。铺装、步级间距、花池和侧翼窗框仍含估算，未扩大到别的街区。

- 步行按 `Space`，触屏点「跳跃」。按住只起跳一次，电摩、空中和界面打开时不会起跳。高度只在本次运行使用，读档回到路面。
- Edge 实际用 W/S 上下九级踏步，地面高度从 0.545 米到 1.839 米，再回到 0.545 米。跳跃最高离地 0.806 米。
- Blender 重开校验通过 27 个主踏步、90 个通道、3 处门前平台和柱脚样点。正交换算误差约 0.00031 像素，仅代表导出一致性。Meshopt 解码的包围盒最大偏差约 0.000031 沙盘单位。
- 两侧通道与外侧踏步有自动样点和导航测试。外侧不同梯段间的转角尚未逐处人工走查。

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
