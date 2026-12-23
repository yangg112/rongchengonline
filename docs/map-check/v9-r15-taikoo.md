# v9 r15 · 太古里沿街 L2 精修与导航回归

本检查点只更新太古里已锁定占地内的四栋沿街建筑，没有扩展新的玩法或把私有影像放进运行时。

## 已接入的建筑

| OSM 占地 ID | 类型 | 渲染高度 | 屋顶 | 沿街细节 |
| --- | --- | ---: | --- | ---: |
| `building-202753130-0-1099` | 川西灰瓦街屋 | 9.5m 估算 | 剪裁四坡顶、屋脊、瓦垄、深檐 | 4 个开间 |
| `building-202753130-0-1102` | 灰蓝玻璃盒子 | 9.5m 估算 | 平顶玻璃亭 | 5 个开间 |
| `building-202753130-0-1104` | 川西灰瓦街屋 | 9.5m 估算 | 剪裁四坡顶、屋脊、瓦垄、深檐 | 6 个开间 |
| `building-5828451530-0-6` | 院落式街屋 | 12.5m 估算 | 剪裁四坡顶、屋脊、瓦垄、深檐 | 11 个开间 |

外墙使用暖白/青砖基座、深木格栅、灰蓝玻璃、连续橱窗和虚构招牌。模型原点、坐标和碰撞沿用 v9，屋顶和檐口层被排除在导航采样之外。上述高度、坡度、街面开间和细节来源于 v9 占地与本地私有街拍的视觉估算，不是实测。

## Blender 审计

- `scripts/blender/check-taikoo-v9.py` 复开 `outputs/v9-r15-taikoo/trial/chengdu-v9-detail.blend` 通过。
- 4 个目标占地、3 个 L2 图层、18 个临街墙体组、9 个屋顶组均存在。
- Blender 审计包围盒为 `X=164.409..174.970`、`Z=37.596..46.897`、`Y=-0.018..1.269` 游戏单位。
- 4 栋模型的估算高度均处于 9–13m 范围。材质网格有 UV，独立试验 `taikoo-l2.glb` 留在 `outputs/`，没有进入 `public/`。

## 正式分片

- `block-5-2.glb` 与 `block-6-2.glb` 融合了 L2 沿街外观。
- runtime 记录分别更新为 `2,261,376 B / 108 meshes / 102,428 triangles` 和 `266,728 B / 44 meshes / 7,556 triangles`。
- 独立试验 GLB 没有注册到 runtime，避免重复绘制。正式场景仍按原有分片 LRU 加载。
- L2 storefront / roof 层不进入导航碰撞，沿街取景点的 walkup 射线通过，窗内与玻璃面保持阻挡。

## 导航与浏览器回归

- `node tools/check-v9-route-quality.mjs`：132 条有向路线通过，最慢搜索约 1.89 秒。
- `node tools/check-v9-east-hejiang.mjs --strict`：东延与四段桥面双向通过，水面仍不可站立。
- `node tools/check-v9-rphone-retarget.mjs`：连续选择太古里、东门大桥、合江亭时只发送最新待处理目标，合江亭路线 47 个顶点，浏览器无错误。
- Node 24.24.0：类型检查、生产构建、完整测试 142 + 23 项通过。
- `check:assets` 与 `check:bundle` 通过。构建目录约 97.15 MB，完整运行时资源约 69.06 MB。PC 首屏实测约 1.29 秒，首帧传输约 27.72 MB，预热后约 200 FPS，移动端模拟约 30 FPS。

私有卫星图和街拍仍只在 `references/private/` 与本地审阅输出中使用。正式材质没有烘焙 POI 文字、图标和彩色路线，保留 `© OpenStreetMap contributors` 署名。

## Blender 专项几何审计补充

`scripts/blender/check-taikoo-v9.py` 在保存的 `outputs/v9-r15-taikoo/trial/chengdu-v9-detail.blend` 上通过 131 项检查，覆盖四栋来源轮廓、4 个结构壳体、18 个沿街对象、9 个屋顶对象、26 个橱窗面、26 个基座面、室外 walkup 净空和 11 个带纹理网格的 UV。四段样街步道连续可走，窗内与玻璃面维持阻挡。独立导出的本地审阅 GLB 为 `6,361,780 B / 31 meshes / 14,114 triangles / 22 materials / 15 embedded images`，不进入运行时。

## Edge 固定机位与前后对比

审计复现命令：

```powershell
node outputs/v9-r15-taikoo/audit/check-taikoo-runtime.mjs
```

结果记录在 `outputs/v9-r15-taikoo/audit/taikoo-l2-browser.json`，包含：

- `taikoo-v9-walk-before.jpg` / `taikoo-v9-walk-after.jpg`
- `taikoo-v9-west-before.jpg` / `taikoo-v9-west-after.jpg`
- `taikoo-v9-walk-comparison.jpg` / `taikoo-v9-west-comparison.jpg`

1440×960 Edge 固定机位中，正式 `block-5-2` 和 `block-6-2` 均 HTTP 200，响应体与 runtime 清单的 bytes、meshes、triangles 完全一致。页面无 pageerror、console error、HTTP error 或“存档不可用”警告。太古里主机位首帧 `1205.4ms`、HUD 约 `198 FPS / 135 calls`、JS heap 约 `69.2 MiB`。西视角首帧 `855.5ms`、HUD 约 `176 FPS / 272 calls`、JS heap 约 `82.8 MiB`。连续 3 秒 `requestAnimationFrame` 采样仅作诊断，不能替代低配机器长期基准。

主机位能看到青砖基座、深木格栅、深檐、灰蓝玻璃盒子、铺装和连续底商。远侧仍有未精修的通用白色体块，西视角因镜头距离会放大骑手观感，这两项列入下一轮普通楼与固定机位纠错。太古里高度、坡向、屋脊形态和立面开间均为依据 v9 占地与私有街拍作出的估算，不能表述为实测。
