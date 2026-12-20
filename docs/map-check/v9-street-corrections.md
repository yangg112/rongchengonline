# v9 街景纠错 · 宽窄巷子与人民公园

[本地审阅](http://127.0.0.1:5201/) · [同机位前后对照](v9-street-corrections.jpg) · [首轮建筑精修](v9-architecture.md)

![宽窄巷子和人民公园的两轮渲染对照](v9-street-corrections.jpg)

本轮保留已审阅的 v8 平面和 v9 高度来源，细化宽窄巷子的一排行进视线与人民公园的湖畔茶社。天府广场、科技馆、体育中心未在本轮开展精修。正式游戏场景、外卖玩法、存档结构和 Colyseus 未改动。

## 照片证据与估算边界

| 审阅目标 | 取形依据 | 生成结果 | 仍待核对 |
| --- | --- | --- | --- |
| 宽窄巷子 | 全方位街拍包 09 组，重点为 `kuanzhai_detail_01/02/04/05.jpg`。另用既有公开游客照片的砖券近景作轮廓参考 | 沿 v9 占地选择八段临街墙面，区分砖券拱门、木门楼、灰泥墙窗和菱格窗。四道门有几何凹槽，木门内退，石阶与铺地衔接 | 真实逐户门脸与拍摄年代、门深、台阶尺寸及个别檐口仍未逐户测量或配准 |
| 人民公园 | 同一街拍包 10 组，重点为 `peoples_detail_01/02/03.jpg`。用 v9 步道、水面与已有 GeoTIFF 配准约束摆位 | 湖畔步道上增加四柱三檐门楼、曲面瓦垄、石柱脚和中性“湖畔茶座”牌匾，桌椅沿茶座外摆，留出入口通行空间 | 门楼位置沿地图步道推定，檐口净宽、桌椅和设施摆位为估算 |

原始街拍、卫星、街拍并排图及含底图正交检查只保存在本地。GLB 采用项目生成的材质、Poly Haven 的 CC0 `grey_roof_01` 与 Noto Sans SC 字形，许可见 [资产记录](../../assets-kit/LICENSES.md)。原照片和 GeoTIFF 像素未用于材质，真实牌匾和品牌未复制。

## 复验方法

1. 同一机位比较首轮和本轮的巷内与湖畔视角，另看砖券和茶社门楼近景。首轮预览后修正了踏步基座和茶社铺装接缝，并清理挡住桌椅的灌木。
2. 保存后重新打开 `.blend`，按道路、水面、桥、绿地与屋面抽样。新增四道门的墙面至门板射线校验，以及门楼入口净空的六道水平射线。第一条门洞射线原先落在凸出门板的门条上，已改用板面取点。
3. 核对 Meshopt 解码后的模型范围、三角面和贴图。在 Edge 检查模型加载、固定机位、桌面/窄屏、选取建筑高度与私有路径隔离。

| 项目 | 实测 |
| --- | --- |
| Blender 5.2.2 | 道路 72,126 个中心线样点、桥梁分段 833 个中点、河道 27 个样点、桥位 3 个样点、水面 109 个样点、绿地 297 个样点均命中。宽窄和公园共 720 个屋面样点，三处中轴地标各 128 个样点均命中。正交投影换算最大差 0.00031 px |
| 新增街景几何 | 八段四类门脸。四块门板实测内退 0.065 沙盘单位，约合压缩前尺度 0.67 m，门板厚度偏移已计入。茶社入口六条净空射线通过，设五组茶桌竹椅 |
| GLB | 七片 Meshopt 共 106,345,824 字节、198 个网格、2,341,755 个三角面。40 张独立贴图，分片合计 125 条贴图记录。解码顶点包围盒最大分量差 0.00003052 沙盘单位 |
| Edge 浏览器 | 本机 RTX 5060 Ti，从导航至检测到七片已加载约 1.45 s。七个俯视机位、七个近景、移动视口及表面点选通过，页面与控制台 0 错误。砖券拱门和茶社门楼近景分别为 119 与 207 次绘制调用 |
| 性能诊断 | 1536×960 和 390×844 均在同一台 PC 上测试。无头 Edge 对脚本缩放用 GPU 同步绘制，2.4 s 内约 400 与 399 次完成绘制每秒，P95 回调间隔 2.6 ms。这是无显示同步的诊断吞吐，未测真机显示帧率。采样 JS 堆约 27.9 MB 与 49.8 MB，包含不同检查步骤后的分配，未测显存、设备总内存或长期内存趋势 |
| 正式项目回归 | Node 24.24.0 下 119 项测试通过，覆盖现有外卖、幂等存档、手机和移动逻辑。类型、构建与资产检查通过，现有客户端构建 6,290,988 字节。未将新版沙盘接入游戏 |

正交检查测量模型与锁定地图数据的一致性。街拍对照可见，巷内的招牌、老砖风化与檐下层次仍有简化，茶社两侧铺装与绿化的细节和街拍也有差异。合成对照图保存在 `references/private/v9-architecture/v9-street-reference-r2.jpg`。门脸及公共设施与照片的逐栋匹配未验证。

## 本地复现

```powershell
& work/python313/python.exe tools/maps/prepare-v9-surfaces.py
$out = 'outputs/chengdu-v9-detail-r2'
& E:/blender.exe -b --factory-startup --python-exit-code 1 -P scripts/blender/build-chengdu-v9-l1.py -- --detail
& E:/blender.exe -b "$out/chengdu-v9-detail.blend" --python-exit-code 1 -P scripts/blender/check-chengdu-v9-l1.py
& E:/blender.exe -b "$out/chengdu-v9-detail.blend" --python-exit-code 1 -P scripts/blender/export-chengdu-v9-l1.py
& work/python313/python.exe tools/maps/review-chengdu-v9.py --detail --previous-detail outputs/chengdu-v9-detail --local-tiff
node tools/v9-review/check-geometry.mjs $out
$env:V9_PORT = '5201'
node tools/v9-review/serve.mjs
```

另开终端，在同一端口运行 `node tools/v9-review/check.mjs`。设置 `V9_TEST_VIEW='tea-gate'` 可复验近景链接直达。首轮资产用 `--first-detail` 审阅，L1 体块用 `--l1` 审阅。首轮对照渲染由提交 `7e676e2` 生成。

[© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) · OpenMapTiles / OpenFreeMap · BBBike · [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)。
