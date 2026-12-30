# 当前状态

## 城市体验与制作计划 · 提案 01

- 依据已核验的 v9 r21（`f474344`）基线，完成 26 章 PC 浏览器单人版设计提案和 28 项工作包。包括两种送茶走法、回访、不接单活动、路线制作、画面与性能验收、合规准入和首章工作量估算。
- 本次只新增设计文档与工作区首页说明，不改游戏逻辑、地图资源、Blender 场景或运行时资产。故事、门槛和工期是建议，尚未实现、审批或试玩验收。
- 可离线审阅的 HTML 与 PDF 位于 ignored `outputs/plan/`。仓库内可提交的文字/CSV 计划在 `docs/plan/`。r22 候选和其他已有未提交改动保持原样。
- 下一检查点从 A01/A02 开始，先锁正式 r21 旧档和基准证据、梳理素材权属与公开边界，再决定如何处理 r22 候选和广场东西出口。不得把候选场景的坡度或截图写成正式实测。

## v9 r21 · 天府广场北口至体育中心方向

- 重做天府广场北口接路短坡，最大单次步行高差从约 0.483 降到 0.041 游戏米。科技馆前场改为齐平的深灰石带，保留台阶及侧道。
- 四处北向接缝双向实走通过，156 条地标路线通过。体育中心入口台阶和门厅保留，外卖结算与刷新无重复奖励。
- [r21 同机位与检测记录](map-check/v9-r21-north-corridor.md)。接下来修广场东、西出口并精修成都博物馆街口和蜀都大道沿街面。硬件帧率待实测。

## v9 r20 · 天府广场由中心向外

- 东侧下沉广场补放射玻璃与环廊分格。西侧水池补压顶、排水缝及陶瓷收边。中心盘补黄釉、暗红嵌纹和金属铸饰。花坛石基和原位灯具同时细化。
- 锁定广场标高、道路、水面、建筑占地和碰撞。只更新 `tianfu.glb` 与分片清单，导航数据逐字节一致。几何尺寸和遮挡细节来自照片估算。
- [r20 验收记录](map-check/v9-r20-tianfu.md)包含 Blender 复开、浏览器机位和四向出口检查。北、东、西出入口仍有约 0.48 游戏米局部落差。优先沿科技馆前场和体育中心方向处理，再推进广场东西侧邻接街口。

## v9 r19 · 合江亭至九眼桥岸线与楼底精修

- 按 v9 水面轮廓重做北岸栏杆和铺装，恢复 3 张长椅、3 个树池、3 盏灯。保存后复开验证 286 个栏杆柱和 9 处街具均有铺装支撑，与道路、桥面、水面、建筑占地重叠为零。
- 细化滨河东机位正对的一栋登记建筑底层，补石材基座、石柱、分窗与门厅。外立面与街具细节为估算。锁定道路、水面、建筑壳和导航保持不变。
- 已导出并接入三片更新的 GLB。七个固定机位无加载错误，软件渲染首帧 0.53–0.64 秒。完整检查见 [r19 验收记录](map-check/v9-r19.md)。对岸普通体块、桥侧轮廓与一环内其余建筑尚待精修。

## v9 r18.4 · 滨河公共空间几何修正（2026-12-23）

- 复核发现 r18.3 滨河铺装带有水面/道路重叠风险。本轮沿 `downstream` 中心线重算岸侧法线，并用注册 `waterAreas` 与道路缓冲区裁切。`promenadeWaterOverlap=0.0`。
- 树池/长椅候选逐个做水面和道路交叠检查，当前 `planterAndBenchStations=0`，避免把不安全的街具带入正式资产。栏杆柱与连续扶手保留，导航与水面边界不变。
- `outputs/v9-r18-detail9/chengdu-v9-detail.blend`、`outputs/v9-r18-runtime9` 通过几何/r18 专项审计。五机位无页面、控制台或 HTTP 错误，FPS `196–200`，draw calls `103–169`，首帧 `0.58–1.13s`。
- 远侧普通体块、近距离整面玻璃墙和一环内多数未登记建筑仍未完成写实精修。详情见 `docs/map-check/v9-r18.4.md`。

## v9 r18.3 · 北侧公共界面与滨河空间精修（2026-12-23）

- 北侧 14 栋已登记 v9 占地增加底层入口、201 个橱窗开间、23 条连续雨棚和 66 组少量街具。滨河装饰层增加 22 个栏杆柱、连续扶手、树池/长椅站点和 3 盏灯。所有新增对象复用装饰层，导航、水面和碰撞壳不变。
- Blender `outputs/v9-r18-detail8/chengdu-v9-detail.blend` 通过 `check-chengdu-v9-l1.py` 与 `check-r18-frontages.py`，r18 专项为 22 栋/108 面，`pass=true`。
- `outputs/v9-r18-runtime8` 已同步到 `apps/client/public/assets/models/v9/`。五个固定机位实际加载无错误，FPS `189–200`，draw calls `103–169`，首帧 `0.47–1.06s`。`pnpm run check:assets`、`check:bundle`、`check` 通过。
- 这轮只改善北侧底商和滨水公共空间。远侧普通体块、较大空地和部分整面玻璃墙仍待视觉精修，不能宣称一环内逐栋写实完成。
- 详情与截图见 `docs/map-check/v9-r18.3.md`。

## v9 r18 · 一环内连续精修推进（进行中）

### r18.1 相邻立面补充（2026-12-23）

- 在已登记 v9 占地的北侧和合江亭—九眼桥近景窗口增加 `04 | R18 neighbour facade` 装饰层，补齐固定机位可见的侧立面窗带与底层玻璃节奏。命中 122 条装饰记录，北侧 87、滨河 35。该数量是装饰层记录，不能写成一环内已完成建筑数。
- `outputs/v9-r18-detail6/chengdu-v9-detail.blend` 通过独立几何复开和 r18 临街面审计。原占地壳、道路、水面和导航边界不变，装饰层排除导航。
- 五个 r18 浏览器固定机位无页面、控制台或 HTTP 错误，FPS 196–200，draw calls 98–162，首帧 0.54–1.18 秒。候选运行时导出在 `outputs/v9-r18-runtime6`，已同步 `apps/client/public/assets/models/v9/`。
- 最新 r18.2 将 4 栋固定机位正对的邻接楼纳入显式立面模块。`outputs/v9-r18-detail7` 几何与 22 栋/108 面 r18 审计通过，候选运行时 `outputs/v9-r18-runtime7` 已同步。技术加载无错误，但截图仍显示普通体块与空地，视觉精修未宣称完成。覆盖审计已更新为 22 个显式模块。
- 公开图片/视频仅作为形态研究，未下载或嵌入构建。私有影像和街拍仍不进 Git、public 或首包。

- 用户已注册域名 `rongchengonline.cn`。当前仅记录域名，DNS、服务器和生产部署尚未接入或验证，不能视为已上线。
- 本轮按一环内连续路线推进，优先体育中心—人民中路—骡马市北侧与合江亭—九眼桥滨河段。只对已核验的 v9 占地登记独立装饰层，保留原占地壳作为碰撞，避免一次性挤出一环内约 9,390 条占地。
- 北侧批次已对 12 栋登记占地增加道路朝向立面层，滨河批次已对 6 栋登记占地增加门厅/底商/窗格/阳台层。两类装饰层均排除运行时导航，原有占地壳未改变。一环内多数建筑仍使用通用体块。普通建筑未实测的高度按 OSM 标签、层数换算或估高区分，屋顶和不可见细部按影像推定记录。
- Blender 5.2.2 几何复开通过，候选目录 5 个 r18 固定机位实际加载通过。FPS `196–200`，绘制调用 `75–136`，首帧 `0.49–1.09s`。既有九眼桥/太古里四机位也已复核，导航网格 SHA-256 与上一版一致。详见 `docs/map-check/v9-r18.md`。
- 私有卫星、GeoTIFF 和街拍目录继续由 `.gitignore` 隔离，不进入 Git、`public/`、构建或正式运行材质。OSM 署名保持 `© OpenStreetMap contributors`。

## v9 r17 · 九眼桥桥面与太古里背街

- 分支为 `feat/map-reconstruction`。本轮只替换已登记的东南分片近景，不全量挤出建筑，不提交私有影像。
- 九眼桥车行桥和两侧非机动车道增加桥面中心虚线、侧道边线、护栏压顶与 68 个护栏立柱。路面审计通过，桥面标线 324 个顶点偏移 `1.881–2.038mm`，普通标线偏移 `1.881–2.273mm`。导航碰撞没有改动。
- 太古里背街追加 6 栋 v9 已登记占地的独立立面层。包含灰瓦坡屋顶、屋脊和 2,353 条瓦垄、玻璃盒子、暖白墙、木格栅、连续底商、雨棚、橱窗和虚构招牌。整栋占地壳保留为碰撞体，装饰层排除导航。高度与立面细节均标为影像/街拍估算。
- 正式运行分片更新 `block-5-2`、`block-6-2`、`block-6-3`、`ground`，runtime 字节与 GLB 实际一致。四个固定机位实际加载新版 GLB，HTTP/页面/控制台错误为 0。采样 FPS 为 `192–200`，绘制调用 `67–307`，首帧 `0.44–1.04s`。截图与并排图见 `docs/map-check/v9-r17-streets-comparison.jpg`、`outputs/v9-r17/streets-after/`。
- 合江亭→九眼桥 Edge 实骑 `748.18m / 8 段 / 53.9s`，抵达误差 `0.237m`，刷新位置误差 `0`，RPhone 9 点路线和水边碰撞通过。完整报告见 `outputs/v9-r17/jiuyan-ride/report.json`。
- Node `24.24.0` 下 `pnpm run check`、`check:assets`、`check:bundle`、182 项测试、道路生成、东区严格审计均通过。Edge 外卖闭环仍为余额 `96`、1 条消息、只结算一次。已把四机位审计加入 GitHub Actions。
- 远侧普通楼、合江亭外观和太古里更大范围街区仍有白模或估算，不能表述为一环内逐栋写实完成。

## v9 r16 · 合江亭—九眼桥下游与太古里走廊复核

- 分支仍为 `feat/map-reconstruction`。本轮只扩展东南下游桥面和太古里近景走廊，没有全量挤出建筑，也没有提交私有参考图。
- 九眼桥 `downstream` 分区已接入。严格 Edge 实骑合江亭→九眼桥 748.18 游戏米、8 段、53.9 秒，终点误差 `0.110m`。RPhone 蓝线 9 个顶点，显示「已抵达」。刷新后位置误差 `0` 且保持骑行，水面碰撞在桥面边界正确停住。报告和截图见 `docs/map-check/v9-r16-east-riverfront.md`、`outputs/v9-r16/jiuyan-browser/`。
- 8 段桥面与侧道门禁同时要求双向可通行和短距两岸连接。最大步高为东门桥 `0.092m`、合江桥 `0.082m`、九眼桥车行段 `0.092m`，均低于 `0.15m`。桥宽、标高、栏杆和引坡仍为模型估算。
- 太古里固定机位确认正式 `block-5-2` / `block-6-2` 已加载新增走廊细节。After 主街约 `198 FPS / 150 calls / 83.8 MiB`，西视角约 `168 FPS / 272 calls / 85.0 MiB`，无页面、控制台或 HTTP 错误。远侧普通楼仍有白模，不能表述为一环内逐栋写实完成。
- 重新生成道路索引后，离线 156 条有向路线全部通过，最慢约 `3.45s`。一环审计记录 9,390 条占地，导航矩形占保守边界 `20.18%`，非空碰撞采样面 `13.65%`。
- Edge 外卖回归通过。接单、取餐、刷新续单、送达、再次刷新只结算一次，余额 `96` 蓉币、`1` 条消息。默认首帧 `1.36s`，首帧前传输 `27.88MB`，预热约 `200 FPS / 228 calls`。报告见 `outputs/v9-r16/delivery-browser/report.json`。
- Node `24.24.0` 下 `pnpm run check`、`check:assets`、`check:bundle` 通过。全量构建约 `98.78MB`，不把它误报为首屏体积。私有参考文件未被 Git 跟踪。

## v9 r15 · 太古里单街 L2 精修

- 分支仍为 `feat/map-reconstruction`。本检查点只处理太古里一条样街，正式运行时采用 `block-5-2` 与 `block-6-2` 两个东南分片，未注册同区域的独立 `taikoo-l2` chunk。
- 已完成 4 栋 v9 登记占地的立面细节。目标为 `building-202753130-0-1099`、`building-202753130-0-1102`、`building-202753130-0-1104`、`building-5828451530-0-6`。共生成 9 个屋顶对象和 18 个立面对象，包含灰瓦坡屋顶、屋脊/瓦垄、深檐、木格栅、灰蓝玻璃、连续底商、暖橱窗及虚构招牌。
- Blender 专项审计已通过，报告位于本地 `outputs/v9-r15-taikoo/trial/taikoo-v9-audit.json`，脚本为 `scripts/blender/check-taikoo-v9.py`。4 栋高度为 `9.5 / 9.5 / 9.5 / 12.5m`，全部标注为影像/街拍推定，不是实测。
- 独立审阅 GLB 为 `6,361,780 B / 31 meshes / 14,114 triangles / 22 materials / 15 embedded images`，留在 `outputs/v9-r15-taikoo/`。正式运行时使用合并后的两个地块 GLB，避免重复加载。
- 已运行 `pnpm run check:assets`，资产索引 `538` 个文件，`forbidden=[]`、`unreadable=[]`。私有参考未进入 Git、`public/` 或构建。
- Edge 固定机位已确认真实请求两个正式分片，审计见本地 `outputs/v9-r15-taikoo/audit/taikoo-l2-browser.json`。两片均 HTTP 200、无 page/console/HTTP 错误或存档警告。太古里主机位首帧 `1205.4ms`、约 `198 FPS / 135 calls`，西视角首帧 `855.5ms`、约 `176 FPS / 272 calls`。独立审阅 GLB 仍未注册为运行时资源。
- 待办。远侧仍可见通用白色体块，样街之外普通楼、背街立面与街角道具仍需逐栋精修。西视角受镜头距离影响骑手相对偏大，后续固定机位需保持第三人称比例基准。

## v9 · RPhone 长路线接续

- 路线在后台计算。连续选择地标时，只保留最后一个还未开始计算的目标。旧目标不会覆盖当前地图。
- 骑行期间收到延迟路线时，按等待时间和载具上限计算一次性接线范围，最多 32 游戏米。接线可以经当前路段上的投影点绕开墙角，每段都要通过原碰撞检测。后续偏航恢复原来的 4 游戏米判定。
- Edge 生产预览中连续选择太古里、东门大桥、合江亭。受控延迟结束后只执行前后两个请求，合江亭蓝线 47 个顶点，结束导航恢复地图总览，无浏览器错误。测试命令为 `node tools/check-v9-rphone-retarget.mjs`。

## v9 r14 · 国金中心—太古里—东门大桥—合江亭东延

分支 `feat/map-reconstruction`，仅 PC 浏览器单人版。[浏览器试玩](http://127.0.0.1:5181/) · [东延实机与复核](map-check/v9-r14-east-hejiang.md) · [一环覆盖图](map-check/v9-ring1-coverage.svg)。

- 新增东南导航栅格 `145.02..215.04 × 27..169.02`，与主网格在国金中心—太古里区域重叠。新增 `block-5-4`、`block-5-5`、`block-6-4`、`block-6-5`、`block-7-2..7-5` 及更新后的 `ground.glb`、`runtime.json`、`navigation.bin`、`map.svg`。
- 可站立入口固定为太古里 `[169.27,43.43]`、东门大桥西岸 `[182.50,91.00]`、合江亭滨江东路观景侧 `[172.02,157.53]`。合江亭原始汇流点 `[169.75,162.99]` 保留为水面标记，导航拒绝站立。
- 新增桥面与引坡接缝。东门桥双向最大步高约 `0.092m`，合江桥两条桥段统一桥面后最大步高约 `0.082m`，四段均双向可通行。府河无桥断面和合流点均保持不可走。
- `findV9Route` 默认搜索上限调整为 `180,000`。长距离路线使用距离渐进启发式，体育中心→合江亭不再耗尽搜索上限，同时保留道路偏好和每段碰撞校验。
- 离线 132 条有向地标路线全部通过。Edge 实骑 IFS→太古里→东门大桥→合江亭通过，终点偏差分别 `0.367m / 0.291m / 0.043m`，无浏览器错误。东延脚本报告、截图和审计见 `docs/map-check/v9-r14-east-hejiang.md`、`outputs/v9-r14/final-browser/ride/`。
- Node `24.24.0` 下共 176 项测试通过，类型检查和生产构建通过。Edge 外卖、存档、地面接缝、车库、换装、跳跃和东延浏览器回归通过。RTX 5060 Ti 默认出场首帧约 1.29 秒，首帧前请求约 27.72 MB，预热后 HUD 约 200 FPS、229 次绘制。完整构建目录约 96.68 MB，首帧传输仍超过早期的 15 MB 目标。
- 一环覆盖审计包含东南分区后，导航矩形占环内约 19.53%，非空导航采样面约占 13.22%。范围统计包含可导航的游戏地面，精修比例需另行核对。
- 仍未完成：九眼桥作为下一批东南扩展，太古里独立 L2 立面还需沿街逐栋复核，东延普通楼仍有白模/估算高度，移动端不作为本轮验收。私有参考图未进入 Git、`public/` 或构建。

## v9 r13 · 一环内首批，春熙路北段至总府路

分支 `feat/map-reconstruction`。[浏览器试玩](http://127.0.0.1:5181/) · [同机位前后对照](map-check/v9-r13-chunxi-north-comparison.jpg) · [一环覆盖图](map-check/v9-ring1-coverage.svg) · [实测与来源](map-check/v9-r13-ring1-chunxi-north.md)。

- 8 栋楼保留 v9 占地与高度证据。补 15 段沿街立面、45 个底商开间、482 扇上层窗和两条街段的铺装、排水、树池、照明及导向牌。招牌为虚构。开间与材料依据街景估算。
- Blender 复开专项 1,753 项通过。45 处玻璃阻挡、45 处窗前可站、6 个街具基脚阻挡。Edge 实走春熙路北段到南段，258.3 游戏米规划，终点差 0.067 游戏米。Node 24 共 174 项测试、72 条有向地标路线、配送幂等、RPhone、换装与车库回归通过。
- 一环内 9,390 条占地记录。导航矩形约占环内 15.92%，非空导航采样面约占 10.77%。首批窗口相交 52 条占地，其中只对上述 8 栋沿街面精修。现有保存点和可玩外边界未变。
- 下一批核对国金中心至太古里、东门大桥和合江亭的街面与桥岸接缝。后续推进北侧和西南。背街、远处屋面、普通楼及一环内多数区域仍需建模或扩充通行。未发布生产环境。

## v9 r12 · 春熙路南段和国金中心方向

分支 `feat/map-reconstruction`，基线 `e57e66e`。[浏览器试玩](http://127.0.0.1:5181/) · [同机位前后对照](map-check/v9-r12-chunxi-comparison.jpg) · [实机、建模和复核记录](map-check/v9-r12-chunxi.md)

- 沿 v9 占地更新步行街两侧 4 栋建筑的主立面和 6 段转角。去掉被低楼遮住的两组底商后，保留 36 个沿街开间、72 面展示窗。另更新周边 8 栋楼共 47 个立面。店名为虚构，立面与街具按街拍估算。
- 分片已接入 PC 浏览器版。补齐橱窗、门框与灯杆碰撞，测试覆盖 36 处窗前、6 处灯座和双向步行通道。Edge 从春熙路步行至国金中心入口，终点差 0.023 游戏米以内。
- Blender 春熙路专项 311 项通过。Node 24 测试 174 项、72 条地标路线、生产构建、资源隔离和外卖等本地回归通过。首帧前请求约 26.94 MB，天府广场启动不请求春熙路分片。橱窗机位首个 HUD 样本曾降至 50 FPS，加载后短时采样平稳。
- 本轮覆盖南段和近邻。背街、远处屋面与重复立面仍需逐处核实。店内仅做橱窗陈列。

## v9 r11 · 骑手动作、沿路导航与路面细节

分支 `feat/map-reconstruction`，基线 `c118f00`。[本地试玩](http://127.0.0.1:5181/) · [动作预览](map-check/v9-r11-motion.webp) · [路面前后对照](map-check/v9-r11-museum.jpg) · [实机和复核报告](map-check/v9-r11-courier-navigation.md)

- Blender 骑手高 1.4 米，服装共用 2048² 图集。手脚由关节驱动，左右鞋底分别采样。按住 Shift 慢走，松开恢复跑步。换装、眨眼、自行车踏板与五辆车的握把回归通过。
- RPhone 读取 667 条 v9 地面线，显示路名、连续拐弯和偏航重算。9 个地标的 72 条有向路线逐段可通。天府广场到国金中心 1,601 游戏米，沿路样点占 78%，比 r10 多走 110 游戏米。最终构建实骑 26 段，142.81 秒抵达，刷新位置差为 0。
- 更新了沥青颗粒、路缘、横道、停止线、分隔线和排水细节。标线按游戏路面推算。保留原路面高程和碰撞网格，未做全城路口逐处校验。
- Node 24 共 172 项测试通过，类型、构建、资源隔离及 Edge 回归通过。1440×960 / RTX 5060 Ti 首帧 1.28 秒，首帧前请求 26.95 MB，完整构建 91.13 MB。首帧流量和非地标楼宇重复立面仍有改进空间。

## v9 r10 · 成都博物馆及近邻、春熙路南段与成都国金中心

分支 `feat/map-reconstruction`。[本地试玩](http://127.0.0.1:5181/) · [复核报告与复现命令](map-check/v9-r10-museum-chunxi.md) · [成都博物馆](map-check/v9-r10-museum-facade.jpg) · [博物馆周边俯视](map-check/v9-r10-render-museum-neighbors.jpg) · [春熙路](map-check/v9-r10-chunxi-pedestrian.jpg) · [IFS](map-check/v9-r10-ifs-facade.jpg)。

- PC 单人默认地图接入新外景。博物馆 17,684 个三角面，复核入口折面、青铜屏风、台阶、石墩与周边架空连廊。春熙路南段沿四个建筑轮廓补 25 个开间，连接 IFS 门廊、五段底商、四座塔楼和屋顶花园。独立 `chunxi-ifs.glb` 为 2,289,524 字节、100,163 个三角面。GLB 未使用私有影像。博物馆和步行街靠近后反射周边实景模型。
- Blender 复开专项检查 88 + 87 + 172 = 347 项通过，另查地面树根 1,963 处。8 组 Meshopt 几何解码通过。玻璃、门脸和屋面细部有照片推断，楼高使用 OSM 标签或估算，未实测。
- 同一 v9 坐标系中扩至 [-141, -87, 168, 48]。原点、配送点和旧存档布局不变。RPhone 从天府广场至成都博物馆、春熙路南段、国金中心分别为 206、1,391、1,491 游戏米。逐段寻路通过。Edge 实走博物馆台阶和连廊往返、春熙路至 IFS 约 125 游戏米，初始自行车另从出生点骑完全程 29 段，耗时 141.67 秒，刷新后位置差为 0。
- Node 24.24.0，158 项测试通过。类型、构建、资源检查、Edge 东延及原配送读档、RPhone、车库、换装、跳跃和道路回归通过。桌面 1440×960 / RTX 5060 Ti 分片改动后复测首帧 1.256 秒，首帧前请求 25.86 MB，完整构建 89.99 MB。出生点采样 72 / 158 / 200 / 200 FPS，末次 229 calls。另做三轮独立启动对照，其中一次低于 60 FPS。
- 第一轮长路线发现近处白模。沿实际路线补齐临街门窗，近景建筑增加 64 处，有立面的占地从 441 增至 521。[街巷实机](map-check/v9-r10-ride-turn-13.jpg) · [抵达国金中心](map-check/v9-r10-ride-arrival.jpg)。
- 较早的远端作业在道路测试第 60 秒失败，具体错误未核实。修正分片间等待与截图判定，保留实际模型、步行与往返要求。本地 Chromium 软件渲染复测四处双向通行和东区场景通过。11 个场景均无缺失地块，春熙路步行至 IFS 与目标相差 0.28 游戏米。单独模拟一次地块 HTTP 503，确认显示缺失编号并阻止验收。远端结果见[分支工作流](https://github.com/yangg112/rongchengonline/actions?query=branch%3Afeat%2Fmap-reconstruction)。
- 启动时错开独显周边地块加载，行驶后立即补齐下载空位。与 `c9c0aee` 交替各三轮，首个 FPS 样本中位数从 43 提高到 60，首帧后周边地块到齐的中位时间从 513 增至 848 ms。修正测试脚本在窄弯处提前松键的误判后，全程复骑 142.78 秒，抵达误差 0.56 游戏米，刷新误差 0。
- 后续核对博物馆背面、东侧普通建筑和远景，检查长距离驾驶与低配机器的启动和分片耗时。无可进入的商场、展厅或屋顶。未发布生产环境。

## v9 r9 · 天府广场接路、科技馆柱脚与四川大剧院

分支 `feat/map-reconstruction`。[浏览器试玩](http://127.0.0.1:5181/) · [实测与复核范围](map-check/v9-r9-ground-links.md) · [科技馆同机位](map-check/v9-r9-contact.jpg) · [剧院同机位](map-check/v9-r9-theatre.jpg)。

- 修复广场南侧和科技馆上平台两处实机卡点，科技馆两侧接路改缓坡，塔柱和翼墙补石材基座。Blender 复开验证科技馆接地 49/49、广场南坡 6/6。导航检测 11 条双向路径，Edge 实走其中 4 条，无需跳跃。
- 东北侧四川大剧院按一座建筑重建，保留原占地，补四面坡屋顶、转角玻璃与外层格栅。剧院 16 项复开检查通过。高度标签与立面估算均未实测，东、北面仍需细化。
- Node 24.24.0 本地测试 157/157，类型与构建、资产检查、配送读档、RPhone、车库和骑行回归通过。默认出场首帧 1.69 秒，首次采样 24 FPS，后续三次 118–189 FPS。持续低配置性能尚待验证。
- 下一步逐段补查其他街口与台阶，继续逐栋核对普通楼立面。未发布生产环境。

## v9 r8 · Q 版骑手与科技馆立面复核

分支 `feat/map-reconstruction`。[浏览器试玩](http://127.0.0.1:5181/) · [骑手前后对照](map-check/v9-r8-rider.jpg) · [科技馆前后对照](map-check/v9-r8-museum.jpg)。

- 骑手 GLB 已重新烘出，脸颊、表情、熊猫帽耳衬、发际、肩带和背包图案完成一轮收口。规格 1.40 m 高、默认约 1,900 可见三角面、Meshopt 文件 212,692 B。四槽衣橱、眨眼、腿手 IK、自行车握把保持兼容。
- 四川科技馆南立面接入 r8。四座塔柱、十根柱廊、33 扇凹窗、9 组玻璃门、柱头和台阶已通过 Blender 复开及浏览器导航检查。主檐约 28.5 m、塔柱约 32.6 m 是照片估算，不能表述为实测。
- Node 24.24.0 下类型检查、构建、资产检查、单人配送、RPhone、车库、台阶、换装和骑手回归通过。Edge 1440×960 默认出场首帧 1.23 秒，首帧传输约 23.54 MB。1600×960 科技馆机位预热后约 200 FPS，131–168 次绘制。
- 下一步继续逐栋核对天府广场周边及春熙路、太古里普通立面，补充长时骑行和低端硬件数据。仍仅面向 PC 浏览器单人版，未发布生产环境。

## v9 · 电脑浏览器五车车库与广场实景纠错

分支 `feat/map-reconstruction`。[试玩](http://127.0.0.1:5181/) · [同机位对照与实测](map-check/v9-plaza-r7.md) · [三款新车](map-check/v9-r7-rides.jpg)。

- 新增松柏货运车、砾石公路车和远行旅行电摩，RPhone 以真实 GLB 渲染预览，校验通过后扣款。新车快行实测为 14.5、18、22 游戏米每秒。旅行电摩使用 5,432 个三角面，暂未分级。
- 核对 22 张新增照片，另登记 4 个视频入口。区分广场东西两座水景，修正倒影越界、南侧屋顶错误挤出、雨棚实墙和低层遮挡导致的高楼空白。重做南侧五栋塔楼和一处商业裙房。普通立面共覆盖 319 个占地，185 个估高，尚未逐栋核实。
- Blender 正交及解码检查、155 项测试、构建和 Edge 实机回归通过。一次配送结算 60 → 96 蓉币，刷新后仍为一条消息。1440 × 960 首帧 1.20 秒，首帧资源 23.32 MB，首次采样 48 FPS，随后三次 200 FPS。私有参考未入库，未上线。
- 下一步继续复查普通楼立面和分片首帧传输量，验证长时间骑行性能。仍仅面向 PC 浏览器单人版。

## v9 仅维护电脑浏览器单人版

分支 `feat/map-reconstruction`。[浏览器试玩](http://127.0.0.1:5181/) · [天府广场至成都博物馆导航实机图](map-check/v9-browser-museum-route.jpg)。

- 交付目标为 PC 浏览器 WebGL，沿用当前浏览器本地存档。没有独立客户端构建步骤。暂不推进移动端或联机开发。
- 修正小地图下方箭头在直线路段始终向上的问题。左右两处提示使用相同的镜头相对角度，原地转动视角也会同步。近距离导航根据目的地调整范围，远距离保留局部视野。
- `pnpm run check:bundle` 现检查实际构建中 28 个 GLB 的 43 张外链材质，核对文件名中的内容摘要与总字节数。Edge 模拟缺图时页面提示加载失败，刷新后广场周边 37 张材质请求恢复，未见资源错误。
- Node 24.24.0 下 150 项测试、类型检查、构建与车库、导航、外卖实机回归通过。本机试玩，无公网发布。普通立面逐栋校对和长时性能验证仍在后续范围。

## v9 电脑端 · 广场周边与键鼠骑行

分支 `feat/map-reconstruction`。[同机位对照、模型依据和回归结果](map-check/v9-pc-plaza.md)。

- 当前只推进 PC 单机版。保留既有联机开关与触屏兼容，本轮不安排联机或手机端开发。
- 科技馆前场外围改为 14 级踏步，调整台基、扶栏和侧翼窗带。重做成都博物馆及四川省图书馆临街外形。普通立面已覆盖 308 个占地，其中 185 个高度为估算。外观仍需逐栋核对。
- 单人三套地图共用车库与余额。按 `G` 进入车库，`V` 上下车，`1/2/3` 调速。右上角小地图常驻，鼠标拖动支持俯仰。高档骑行接近订单交互点自动减速。
- Node 24.24.0 下 149 项测试、类型检查和生产构建通过。Edge 复测车库、四处外围接缝和配送，连续三次刷新恢复测试均只结算一次。私有影像只作本地校对。未发布生产环境。

## v9 四川科技馆外围梯段接通

分支 `feat/map-reconstruction`。[本地试玩](http://127.0.0.1:5181/) · [梯段实走与复核](map-check/v9-mobility.md#外围梯段复核)。

- 按 v9 原有五段 OSM 台阶轮廓生成连续的 37 级踏步，只在西侧补窄缝。中央建筑保持阻挡。两侧花池补石材压边，侧翼基座补分层线脚。踏步尺寸、补缝和侧翼细部为模型估算。
- Blender 复开检查通过 4 处外围占地、4 处横向接缝和 90 个侧通道样点。Edge 与 Chromium 软件渲染均用实际按键通过四处接缝并返回。主入口、体育中心、跳跃、RPhone、换装、车库和配送回归通过，刷新后余额 96 蓉币，1 条结算消息。
- Node 24.24.0 下 145 项测试、类型检查、构建、资产和包体检查通过。桌面首帧 1.41 秒，预热约 200 FPS，182 次绘制。触屏模拟 30 FPS，105 次绘制。私有参考未入库或进入构建。
- 真实阶数与立面尺寸、科技馆周边逐栋外观、手机真机、弱网和长时间运行仍待核对。本轮未扩展片区或发布生产环境。

## v9 体育中心南入口比例与到达提示

分支 `feat/map-reconstruction`。[本地试玩](http://127.0.0.1:5181/) · [建模与实走复核](map-check/v9-north-frontages.md#南入口比例与路线复核)。

- 体育中心南入口按游戏米制重做双扇玻璃门、上方固定玻璃、门把手与防撞条。科技馆北翼和体育中心的既有占地、外圈与道路保留。门扇与把手的尺寸是建模估算。
- RPhone 的体育中心终点移到南入口台阶下方。局部地图显示门前步道、花坛和台阶。走上七级台阶和平台时仍显示「已抵达」，离开入口后可重新规划。打开 RPhone 时隐藏其后的小地图和档位。
- Node 24.24.0 下类型检查、144 项测试、构建通过。Edge 配送、换装、车库和体育中心实走通过，本机 Chromium 软件渲染另行通过入口实走。配送刷新后余额 96 蓉币，1 条结算消息。
- 前次北翼和入口基础改动的 [GitHub Actions](https://github.com/yangg112/rongchengonline/actions/runs/50774795035) 已通过。外围建筑逐栋复核、手机真机、弱网和长时运行仍待完成。

## v9 北翼与体育中心入口复核

分支 `feat/map-reconstruction`。[本地试玩](http://127.0.0.1:5181/) · [复核记录](map-check/v9-north-frontages.md)

- 科技馆北翼连续窗湾、基座和立面分缝已沿 v9 占地补齐。体育中心入口增加七级外部台阶、平台、玻璃门分格和侧向通道，入口台阶未重新引入阻挡。
- Blender 重新导出、复开和 Meshopt 解码检查通过。北翼窗湾 135/135、体育中心台阶 21/21、平台 3/3、闭门 3/3 全部命中。
- Node 24.24.0 下类型检查、143 项测试及构建通过。Edge 的移动、配送和车库回归通过，Chromium 软件渲染的移动回归也通过。桌面首帧约 1.45 秒、首帧传输 19.17 MB、预热 187–200 FPS、182 次绘制。触屏模拟 30 FPS、105 次绘制。
- 手机真机、弱网、长期内存和东侧片区仍未验证。下一步是补做外围立面与真机性能检查。

## v9 天府广场和车库

分支 `feat/map-reconstruction`。[本地试玩](http://127.0.0.1:5181/) · [建模、操作与实测](map-check/v9-tianfu-garage.md)。

- 天府广场改为齐平石材铺装，移除叠加窄面引发的远处径向碎纹。广场和科技馆周边 92 个建筑占地补窗带、首层开口和檐线。立面及 60 个高度为估算，保留 v9 占地和 OSM 署名。
- v9 钱包移除载具提速入口，RPhone 新增车库。城市自行车免费，青釉电摩 120 蓉币。可按车型筛选和价格排序。已付费的旧档直接获得电摩。按 V 上下车，按 1、2、3 切换速度，骑行导航可直接打开路线地图。
- Blender 保存后几何复核、142 项测试、类型检查、构建、Windows Edge 硬件及软件渲染功能回归通过。配送刷新后 96 蓉币、1 条结算消息。桌面本机首帧 1.42 秒、18.98 MB，预热 164–211 FPS、182 次绘制。窄屏触控模拟 30 FPS、105 次绘制。私有参考未进入构建或 Git。
- 远端软件渲染的旧配送回归因五分钟订单到期而失败。浏览器回归在 CI 中固定订单时钟并继续实际按键骑行，本机 SwiftShader 重跑通过。正式订单时限未改，过期扣罚仍由独立测试覆盖。
- 下一批继续核查科技馆北翼、体育中心入口和外围立面。手机真机、弱网、长期内存及东侧片区未纳入本轮验证。

## v9 路口、骑行与地图导航精修

分支 `feat/map-reconstruction`。[本地试玩](http://127.0.0.1:5181/) · [实机对比与复核](map-check/v9-refined-streets.md)。

- 修正路口人行铺装覆盖车道的问题，拆除广场分片沿用旧标高的白条。目前 11 处斑马线及 1,794 段车道虚线辅以地表复核，具体样式和尺寸为游戏估算。
- 电摩换用独立米制 GLB。圆轮贴地、两轮分别取样、双手随握把转向，骑手具备自然眨眼，衣橱兼容原有存档。
- RPhone 支持总览、附近和全程视图。地标名称避让，已走路段随进度缩短，返回配送及下一转向提示已验证。
- 137 项自动测试、Edge 硬件及软件渲染的功能回归通过，覆盖配送幂等、科技馆台阶、换装、旧档和城西分片。真机、弱网、长时内存和外围逐街校验仍待验证。

## v9 道路贴地、角色动画和 RPhone

分支 `feat/map-reconstruction`。[本地试玩](http://127.0.0.1:5181/) · [实机和复验](map-check/v9-ground-rphone.md)。

- 普通道路和人行道重做路基、路缘与连续路口。按实际地表安放树根并重导碰撞。重新打开 Blender 的 72,126 个道路中心线样点与 1,787 个树根检查全部通过。
- Q 版骑手调整脸部、帽子和步态，保持四部位衣橱。电摩车轮独立滚动，增加方向把和骑手随车身转向的轻微倾斜。
- 蓉城通统一改名 RPhone。单人 v9 地图有朝向、配送导航、可点选的五处地标以及按碰撞规划的路线。离开地标导航恢复配送目标。
- 131 项自动测试、Edge 外卖和衣橱、楼梯往返、RPhone 窄屏与地标导航通过。真机、弱网、全城逐街走查及未开放区域本轮未做。路线规划及道路尺寸为游戏行为。

## v9 科技馆通行、跳跃和换装

分支 `feat/map-reconstruction`。[本地试玩](http://127.0.0.1:5181/) · [实机截图与复验](map-check/v9-mobility.md)。

- 修正科技馆九级主台阶和东西侧入口。重新采样柱廊下方的台阶及平台，横挡通道的悬空花池改到路侧并贴地。侧翼窗、台阶间距和花池尺寸仍含估算。
- 单人版可按空格或点「跳跃」。按 C 或点「衣橱」可换帽子、背包、上衣和裤子。圆脸 Q 版骑手以原创 Meshopt GLB 导入，四部件共 12 款，背包可卸。穿搭保存独立于订单与钱包。
- Edge 上下主楼梯、空格跳跃、触控、保存穿搭、外卖闭环、存档幂等、分片切换、旧版入口通过。Node 24.24.0 下 128 项测试通过。桌面首帧 1.09 秒、17.61 MB，预热后 60 FPS；窄屏模拟 30 FPS。GitHub Actions 加入楼梯与衣橱回归。
- 外层梯段转角待逐处实走，真机、弱网和长期内存尚未复测。联机及生产发布不在本次改动内。

## v9 单人游戏入口

分支 `feat/map-reconstruction`。[本地试玩](http://127.0.0.1:5202/) · [实机图与回归记录](map-check/v9-playable.md)。

- 默认单人入口使用已审阅的 v9 城西地图。首批开放天府广场、四川科技馆、成都体育中心、人民公园和宽窄巷子的室外区域与之间的步行、骑行路线。春熙路和太古里保留在旧版 `?map=v8`，Colyseus 模块与配置保留。
- 从已审阅的 Blender 几何生成运行时地面、街区分片、碰撞与路面高度网格。5 处近景保留细化模型，40 张材质图共享。蓉城通在城西总览与配送区之间切换。首批 3 处虚构站点均位于天府广场，旧存档的活跃订单保留进度并对应到新站点。
- Edge 实际按键完成配送、刷新续单、结算、钱包及消息，重复交互和再次刷新后余额仍为 96 蓉币。旧版固定机位、窄屏触控、按距离卸载与重新加载地块均通过。Node 24 下 123 项测试、类型检查、构建和资产检查通过。
- RTX 5060 Ti 本机 Edge 1440×960 首帧约 0.97 秒，首帧前传输约 15.88 MB。三处采样机位预热后为 60 FPS，窄屏模拟为 30 FPS。客户端完整构建约 68.32 MB。手机真机、慢网与长时内存仍待验证。
- 本轮是本地单人游戏接入。未进行服务器部署或域名发布。建筑高度与局部外观继续沿用 v9 的来源和估算标注。

## v9 第二轮街景纠错

分支 `feat/map-reconstruction`。[复验报告](map-check/v9-street-corrections.md) · [同机位前后对照](map-check/v9-street-corrections.jpg) · [本地沙盘](http://127.0.0.1:5201/)。

- 宽窄巷子沿八段现有临街墙面细化四类门脸，其中四道内退木门通过 Blender 射线校验。人民公园的步道门楼、茶座和五组竹椅茶桌已建模，六条入口净空射线通过。
- 锁定 v8 平面和 v9 高度来源。门脸逐户对应、茶社摆位和局部尺寸仍有估算。私有影像对照留在本机。模型使用独立材质，并保留 OSM 署名。
- 七片 GLB 共 106,345,824 字节。保存后正交复核、Meshopt 解码、Edge 十四个固定机位和窄屏测试通过。Node 24 下 119 项测试以及类型、构建、资产和包体检查通过。
- 本轮交付独立浏览器沙盘，未改正式游戏、外卖流程或多人模块。后续可核对科技馆北翼与体育中心入口的立面尺寸。正式游戏接入仍需另做碰撞、流式加载、外卖浏览器回归和真机性能。

## 2026-12-20 · v9 首批五处建筑细化

分支 `feat/map-reconstruction`。[图集与报告](map-check/v9-architecture.md) · [同机位对比](map-check/v9-architecture-pairs.jpg) · [本地交互审阅](http://127.0.0.1:5199/)。

- 在已通过 L1 审阅的 v9 平面上精修天府广场下沉区、科技馆柱廊、体育中心斜撑和挑檐、宽窄巷子屋面与木门窗、人民公园湖岸茶座。结合私有街拍及公开照片比对。未使用原图像素作贴图，保留外形与高度估算标记。
- 正交样点校验全部通过。Blender 导出精度改为 24 位后，解码包围盒差由 0.125 降至 0.00003052 个沙盘单位，修复远离原点的木格窗缺失、灯笼变形和草地贴地。
- 七片 GLB 共 103,319,184 字节、2,245,288 三角面。Edge 桌面及移动视口检查七个俯视和五个近景机位，零报错。119 项测试、类型检查、构建与资产检查通过。原 5 MB 和 15 MB 硬限制已撤销，继续记录构建大小并拦截私有影像。
- 精修 Blender 源文件、七片 GLB、校验及归档包保留在 `outputs/chengdu-v9-detail/`。Git 只提交代码、说明和无参考影像的成果图。正式游戏仍使用原场景，本轮没有声称正式游戏接入或真机性能通过。
- 后续可复核宽窄门脸差异、科技馆北翼、体育中心入口和人民公园茶座实物尺寸，再对可玩路线进行择区接入和回归。太古里、春熙路与全城精修不属于本检查点。

## 2026-12-20 · v9 城市体块与首批五处 L1 模型

当前分支为 `feat/map-reconstruction`。[首批图集与复核报告](map-check/v9-l1.md) · [高度与来源](map-check/v9-height-evidence.png) · [本地交互审阅](http://127.0.0.1:5199/)。

- v8 平面锁定不动。v9 保存 8,014 条道路、3 段主水系、109 个水面、297 个绿地、2,040 个街坊与 27,389 条建筑占地记录。局部 PBF 配准后唯一匹配 7,077 条。高度中 227 条来自 OSM 高度标注，596 条由层数换算，26,566 条为估算，独立实测 0 条。已按地面比例换算楼高，并用分件替代 8 个重复外壳。
- Blender 场景在 `outputs/chengdu-v9-l1/chengdu-v9-l1.blend`。天府广场双环、四川科技馆柱廊与天窗、成都体育中心椭圆肋顶、宽窄巷子坡屋面、人民公园湖岛和步道已建成 L1。近景用分材质模型，外围用简化灰模。Cycles 渲染启用环境遮蔽和柔光。
- 重开保存的场景，72,126 个道路样点、833 个桥梁分段中点、27 个河道样点、109 个水面及 297 个绿地内点均命中。中轴三处各 128 点，宽窄与公园合计 720 个屋面样点通过。模型一致性与影像真实精度分开记录。
- 七片 Meshopt GLB 共 11,621,680 字节。Edge 桌面与窄屏审阅七个机位、点选高度、旋转缩放和私有资源隔离，未见页面或控制台错误。Node 24 下 118 项测试、类型检查、构建、包体检查通过。现有客户端 6,290,988 字节。
- 此检查点交付独立沙盘，游戏入口沿用旧场景。用户已通过体量审阅，后续见上方建筑细化记录。原图、含图叠图、原始 PBF、Blender 文件和 GLB 只保留在本地。

## 2026-12-19 GeoTIFF 优先建模与局部瓦片审阅

- 用户明确授权将本地 `tb239831120524.tif` 作为最高优先级建模依据，并解除同栋街拍/GPS 前置门槛。之前的同栋照片阻塞已失效。屋顶、占地、街宽和退界可由影像辅助提取；俯视影像不能直接证明建筑高度，估算需标明。
- GeoTIFF 为 19,456×18,688 px，像素大小约 0.5971643 m。按锁定 v8 原点像素配准，平面方向北向上，约 20 个源像素/游戏坐标单位，X/Z 比例差小于 0.00001%。原点控制像素仅保存在私有输入数据中。
- 新工具 `tools/maps/build-geotiff-core-review.py` 生成三个局部裁片与 512px 的 1×/2×/4×瓦片：太古里 1300×1280、春熙路 1200×1560、天府广场/科技馆/体育中心 2840×2760。叠图含 v8 道路、水系、公园、街坊/建筑轮廓和地标；另有纯矢量图。报告与交互审阅页生成器为 `tools/maps/build-geotiff-review-page.py`。
- 用户影像本身烧录了 POI 中文、楼栋数、图标、黄色/彩色路线和建筑边线。本轮没有对它做有损自动擦除，也没有把影像或影像派生瓦片作为 3D 贴图。局部切片仅留在 Git 忽略的 `outputs/geo-2026/`。来源/再分发许可尚未确认，所以不进入 `public/`、运行包或公开审阅。
- Three.js GLB 贴图现在启用 mipmap 与至少 4× anisotropy 设置，WebGL 设备能力会在采样时限制上限；运行时 GLB 分区已有距离 LOD 和 LRU 卸载。新 HTML 页中的影像瓦片距离滑块是本地审阅器，不是游戏运行时卫星纹理流。
- 固定审阅图已以 1800×1250、DPR 1.25 运行：太古里 60 FPS/40 calls，春熙路 60 FPS/27 calls，天府广场 60 FPS/25 calls。对应 GLB 均真实加载，存档不可用提示未出现，浏览器无页面/控制台报错。Taikoo 目前仍是单栋样件。Chunxi 和 Tianfu GLB 没有嵌入贴图槽，截图仍显示现有方块/低细节基线，不能称为新 L2 视觉通过。
- 本地瓦片页在 Chromium/Edge 验证了近/中/远距离的三层切换和三个片区选择，浏览器错误为 0。截图、裁片、叠图与瓦片当前共 115 个文件、约 70 MB，全部位于被忽略的 `outputs/geo-2026/`，不影响首屏或正式构建。
- 本检查点进一步修复审阅页缩放：全域概览最长边 2048px；三个核心片区由 512px 瓦片选择 1×/2×/4×，默认以原始像素查看，可单独开关影像与 v8 矢量。Edge 自动验证了纯矢量不加载影像瓦片、纯影像仍加载瓦片、100%/200%显示和所有片区/LOD，页面与控制台错误为 0。
- 三张并排图由 `tools/capture-geotiff-comparisons.mjs` 捕获，游戏画面 1800×1250 与原生裁片尺寸并列，未为拼图缩放。游戏运行材质不含私有 GeoTIFF；叠图端保留源图烧录标注，仅供本地几何校准。该流程不代表三处场景新建模。
- Node 24.24.0 下 `pnpm test` 116 项通过；工作区 build 通过；资产检查 211 个索引文件且无禁用/超大文件；包体 `6,290,988` 字节，低于 15 MB。`git diff --check` 通过，私有参考与本机 `outputs/geo-2026/` 均未被 Git 跟踪。
- 影像采样、比例与叠图说明见 [GeoTIFF 局部瓦片审阅](map-check/geotiff-tile-review.md)。
- 下一检查点是在局部叠图核验后，分别重建太古里、春熙路与天府广场候选几何并做 Blender 正交对照；之后回归外卖与存档。当前未重建 Blender 资产，未进行外卖完整浏览器闭环，本轮不宣称视觉或闭环验收完成。

## 2026-12-18 Blender 可用性与太古里来源复核

- 用户提供的桌面快捷方式已解析到 Blender CLI `E:\blender.exe`，本机版本为 Blender 5.2.2 LTS。此前“环境没有 Blender CLI”的记录已过时。
- 在隔离目录 `outputs/taikoo-l2/round-6-repro/` 使用 `scripts/blender/build-chengdu-slice.py --taikoo-only` 重跑。导出的 `taikoo.glb` 和 `taikoo-street.glb` 分别与正式资产 SHA-256 完全一致，因此本次复现没有带来视觉改进，也没有覆盖正式资产。Blender 正交图留在被忽略的本地 outputs 中。
- 补全 26 栋目标占地与 BBBike 原始 PBF 建筑 way/relation 的 IoU 统计。20 游戏单位范围内共 106 条 way 候选（43 条带高度/层数标签），并解析出 51 个建筑 relation（均不在目标范围内）。way 中有正面积重叠的仅 2 条，IoU≥0.25 的仅 1 条，IoU≥0.5 的为 0 条；两条重叠候选均无高度/层数标签。附近有层数标注的建筑不能用于推断目标楼高度。无原始坐标写入结果，保留 © OpenStreetMap contributors · ODbL-1.0 署名。
- 复核数据见 [`taikoo-footprint-tag-review.md`](map-check/taikoo-footprint-tag-review.md) 和机器可读 [`taikoo-footprint-tags.json`](map-check/taikoo-footprint-tags.json)。目标建筑高度及立面细节仍缺少可证明为同一栋、同一侧的多角度证据。本检查点不代表写实外观通过，也不扩展街区。
- 对扩展 moodboard 的 16 张太古里/屋顶图检查 EXIF，GPS 标签为 0；KartaView 公开接口 23 次本地查询（21 组位置/zoom 组合）无结果，文档示例控制查询返回 5 条。没有下载图片。`MAPILLARY_ACCESS_TOKEN` 与 `MAPILLARY_CLIENT_TOKEN` 均未配置，因此尚未取得可定位到目标单体的立面组照。
- Blender 5.2 渲染/导出警告来自已弃用的 `Material.use_nodes` 赋值。本轮已移除两处冗余赋值，复跑成功，GLB 哈希保持不变。
- Node 24.24.0 下 116 项测试、工作区构建、资产检查和包体检查通过。资产索引 206 个文件，无禁用文件或超大文件；完整构建为 6,290,261 字节，低于 15 MB。由于正式 GLB 未变化，本轮没有重新测量 FPS 或 draw calls，沿用已记录的浏览器实测。
- 审计检查点已提交在 `feat/map-reconstruction`，远端 `origin/feat/map-reconstruction` 仍停在 `a543f0f`。本轮两次 HTTPS 推送分别遇到连接重置与连接超时，未触及 main，未 force push。私有参考目录和 outputs 仍不进入 Git、`public/` 或构建。

## 2026-12-18 BBBike OSM 输入检查点

- 已在 `feat/map-reconstruction` 获取 BBBike 核心区 OSM PBF。文件 `data/raw/bbbike/chengdu-core.osm.pbf` 为 785,545 字节，用户提供 MD5 校验一致，SHA-256 已记入 `data-sources-manifest.json`。约 22 km²，数据 replication 时间为 `2026-12-18T00:00:00Z`，许可为 ODbL 1.0。
- `.gitignore` 忽略 `data/raw/*.osm.pbf` 与 `data/raw/bbbike/`。已确认 PBF 被忽略且未被 Git 跟踪。精确原始坐标及带坐标的下载 URL 不写入仓库文件。
- 本地审计读取到 72,877 节点、12,486 ways、265 relations。按关系外环成员去重后有 8,588 个逻辑建筑要素，1,326 个有 `height` 或 `building:levels`。高度单位检查仍不完整，且未做地面实测核验。
- v8 建筑要素的直接数字 ID 与原始 PBF 建筑 ID 交集为 0。v8 的导出 ID 不能直接当作 OSM 对象 ID，空间配准匹配仍待完成。太古里在 PBF 中有商业用地名称对象，但没有对应命名单栋建筑轮廓。
- 已完成首次空间匹配复核，脚本为 `tools/maps/audit-bbbike-v8.py`，汇总见 `docs/map-check/bbbike-v8-spatial-audit.md`。核心框 6,961 个 v8 建筑质心的平均最近邻误差为 1.55 游戏单位，P90 为 2.55，98.2% 在 5 单位内。三段主水系平均线段误差为 0.81，P95 为 0.96。全图建筑长尾主要来自 BBBike 边界小于 v8 全图。
- 对象级轮廓复核已补充。体育中心外环质心误差 1.23、面积比 0.92。太古里商业用地与 v8 街区轮廓质心误差 1.46、面积比 0.84。下一步是边界采样和核心路线道路段匹配，不自动覆盖已验收几何。
- 边界和道路方向复核已完成。体育中心双向边界 P95 均低于 2 单位，核心框道路方向 P95 为 8.97°。太古里商业用地面双向边界 P95 为 7.54 和 6.17，但语义上不等于街区外轮廓，本轮保留 v8，不更新几何。
- 道路端点拓扑复核已完成。896 个核心框端点的近邻 P95 为 3.56，91.4% 在 2 单位内，未发现需要整体平移或重建 v8 连接关系的证据。
- 核心路线名称语义匹配已收紧为完全同名优先、包含关系次之、关键词交集兜底。136 个样本的线距离 P95 为 10.71，方向差 P90 为 3.34°。少数同名双幅和组合道路长尾已记录为 outliers，未用于自动改写 v8。
- 新 PBF 仅作数据源审计，未改动已通过终审的 v8 JSON，未生成新 3D 资产。下一检查点是对体育中心椭圆、太古里商业用地和核心路线道路段做对象级轮廓匹配，再决定是否产出独立候选派生层。

- 工作分支 `feat/map-reconstruction`。`origin` 已连接到 [GitHub](https://github.com/yangg112/rongchengonline)，远端默认分支为 `feat/map-reconstruction`。v7 提交 `9e7427f` 的 [GitHub Actions](https://github.com/yangg112/rongchengonline/actions/runs/50035546302) 已通过。
- 原型保留基础移动和驾驶、单人外卖、蓉城通四页与早期多人模块。
- 检查点 0 为本地工程基线、原始数据交接说明和校验命令。历史本地截图及 3D 资产试验留在 `outputs/`。
- 检查点 0 本地验证通过。Node 24 下 `npm test` 共 105 项通过，工作区构建通过，客户端构建为 660,175 字节。已暂存的 116 个文件中无私有参考和超 5 MB 文件。GitHub Actions 配置待远端运行。
- 检查点 1a 已生成 v7 审阅稿。修正东西特写与总览的道路接缝、人民公园轮廓、天府广场南缘引道和 Y 形汇流。试画与原道路命名不一致的路段暂保留原描线。第二轮复核重描了人民公园西缘和府河东弯。
- v7 有 62 条道路、116 个候选路口、69 个街坊、28 个建筑轮廓、20 个地标。4 张本地前后叠图及 22 个样点的偏差见 [校验说明](map-check/README.md)。一环路抚琴北段和体育中心椭圆边缘仍需复核。
- 检查点 1a 的 107 项测试与工作区构建通过，客户端构建为 660,175 字节。Edge 在 1440×1000 与 390×844 下验证图层、地标定位、回到全图和 JSON/SVG/PNG 下载。Vite 拒绝访问私有原图和含底图的叠图。
- 检查点 1b 已交付 v8 2D 审阅稿。使用 OpenFreeMap 的 OSM 矢量瓦片与用户 GeoTIFF 配准。分层数据含 8,014 个道路要素、2,040 个街坊、27,389 个建筑轮廓、297 个公园与绿地面和 3 段主水系。边界覆盖一环与二环，名称和连接仍受瓦片源数据限制。
- 交付包括本地审阅页、分层数据清单、纯矢量图和偏差表。本地 Edge 验证 1440×1000 和 390×844 两个视口。含底图证据留在被 Git 忽略的 `docs/map-check/private/v8/`。见 [本地审阅说明](map-check/README.md)。
- 检查点 1c 已提交 v8 2D 终审。R1 原点改按南幅路段复测为 5.6 px。R2 改用可见两岸中点复测为 4.6 px，旧 P3 与旧 R2 移入历史记录。[终审报告](map-check/v8-final-review.md)记录核心区和全图的 GeoTIFF 分区抽样及 OSM 源一致性。核心区街坊 24 px 内为 57.0%，全图存在外围水系中心线覆盖缺口。
- Edge 在 1440×1000 和 390×844 检查了 11 个视图、图层开关、抽样标记、索引与 JSON 下载。用户已通过 v8 2D 终审，数据按原有提交与来源哈希锁定。
- 检查点 2a–3b 已完成第一批单路线切片。Blender 生成四块场景、540 个建筑占地和 7 个 Meshopt GLB，并做了正交叠图。单人生产预览通过外卖、续档、蓉城通四页与输入屏蔽回归。桌面三个实测位置稳定为 60 FPS，移动模拟为 30 FPS。移动真机和全路线人工驾驶待试玩确认。[切片报告](map-check/v8-slice-review.md)
- 单路线视觉 v2 的工程和外卖流程回归通过。用户退回视觉验收，指出角色、楼体、道具和镜头的比例失衡。[v2 实测](map-check/v8-slice-v2-review.md)
- V3 比例检查点已在本机 Edge 生产预览验证。骑手 1.40 m、电摩 1.80 × 1.00 m，2.80 m 门、10.00 m 太古里参照、25.00 m 商业楼参照与 14.00 m 道路均加载真实 Blender GLB。正式镜头后距 11.2 m、高 5 m、FOV 49°，无阻挡时实测骑手投影占屏高 12.1%。拦截骑手 GLB 请求后错误在界面显示。下一检查点为 V3 街拍分析及太古里样街。
- V3 太古里样街已接入单人实机，白天、傍晚、同机位前后对照和 Blender 屋顶图均可审阅。沿用 v8 一段主巷中心线，局部重排贴街模块和入口净空。样街通过场景加载、既有路线碰撞和单人外卖浏览器回归。太古里固定机位本机 60 FPS、50 calls，移动视口模拟 30 FPS、49 calls。当前检查点等待样街视觉审阅，天府广场与春熙路机位作为 V3 改造前的基线。见 [样街报告](map-check/v3-taikoo-review.md)。
- 最新全方位扩展街拍包已重新扫描。17 类共 112 张分类图、2 张 contact sheet，文件清单与 SHA-256 见 [参考 manifest](moodboard-manifest.json)，逐张映射见 [参考 mapping](moodboard-mapping.md)。私有目录仍未被 Git 跟踪。
- L1 城市体块沙盘已生成。核心范围为 `[-190,-210,245,245]` 游戏坐标，使用 6,934 个建筑体块、549 段主/次/三级道路、92 个公园面和水系，建筑按低层/中层/高层/地标分级。俯瞰和斜视审阅图在本地 `outputs/chengdu-v8-slice-v3/l1-city-massing-overview.png` 与 `l1-city-massing-street.png`，可加载 GLB 为 `models/massing/l1-city-massing.glb`。这一步只作为 L1 体块参照，尚未替换正式路线的 L2 精修模块。
- 上一提交 `372d23a` 的 GitHub Actions 已通过：[run 50119778055](https://github.com/yangg112/rongchengonline/actions/runs/50119778055)。本次 manifest、L1 资源和运行时 Asset Contract 在本地校验通过，提交后等待新 CI。

## Checkpoint V3-0 review (2026-12-18)

- Expanded street-photo package scanned into 17 categories and 112 classified images. The private reference directory remains ignored by Git.
- L1 city massing generated for `[-190,-210,245,245]`, with 6,934 building masses, 549 road segments, and 92 park faces. It remains a density and height reference and does not replace L2 street modules.
- Runtime asset audit now accepts Blender/GLTFLoader normalization of `LOD0.001` into names such as `LOD0001`. `tianfu`, `shudu`, `chunxi`, `taikoo`, and `taikoo-street` each report `LOD0/LOD1/LOD2`.
- Fixed-camera review output is in `outputs/chengdu-v8-slice-v3/final6/`. Scale sandbox uses 49 FOV, 11.2 m follow distance, and 5 m height. Rider screen ratio is 12.15%. Desktop views measured 44–56 FPS with up to 50 draw calls. Mobile viewport simulation measured about 30 FPS.
- Client build, route tests, asset checks, bundle checks, and `git diff --check` passed locally. The build bundle is 5,433,890 bytes, below the 15 MB limit.
- Current gate is visual review. Continue refining the Taikoo Li sample street against the expanded references before extending the slice to Chunxi Road and Tianfu Square.

## 太古里 26 栋写实复刻检查点

- 用锁定 v8 与用户 GeoTIFF 确认 26 栋和步道的位置。按原占地生成米制单体，三轮复核后输出本地 Blender、Meshopt GLB、外观图、正交及街拍并排图。原来的压缩比例试作保留在游戏内。
- 现有街拍未确认同一栋同一侧，屋顶、玻璃分格、开间和高度仍有估算。未通过视觉验收，尚未接入样件、扩展片区或改动玩法。详见 [26 栋写实复刻检查点](map-check/taikoo-exterior-study.md)。
- 固定审阅修正了缺参朝向、屋顶裁切与孤立招牌筛选。审阅存档继续隔离，游戏使用支持的 Three.js 阴影模式。Node 24 下 116 项测试、客户端构建和本地 Edge 固定机位及单人回归通过，桌面太古里稳态 60 FPS。完整构建约 6.29 MB。

## 2026-12-18 来源核查与PBR检查点

- 用户确认上一检查点验收通过，并授权继续使用公开地图、建模工具及可核实许可的素材。本轮仍限定单人版城市建模和数据来源核查。
- 新增根目录 `data-sources-manifest.json` 和 `docs/map-check/source-data-audit.md`，记录已用与候选来源、作者、许可、用途、下载位置、访问状态和 21 项缺失/待确认凭据与账号清单。`assets-kit/LICENSES.md` 已区分实际导入和待核候选。
- 本地 v8 OSM 瓦片审计发现目标建筑只有 `render_height=5`、`render_min_height=0`，没有原始 `height` 或层数标签。不得把 5 米说成实测值。
- 下载并接入 Poly Haven `grey_roof_01` 的 CC0 1K PBR 贴图，生成太古里 26 栋本地 Blender 审阅 GLB 和图片。新旧私有参考仍未进入 Git、`public/` 或构建。
- Overpass 当前探测为服务端错误，OSM API 超时。BBBike 自定义 PBF 提取页要求提交邮箱并触发邮件通知，本轮没有代为提交。Mapillary API 超时。其它需账号或密钥的数据入口尚未接通，清单见 `data-sources-manifest.json` 的 `credentialChecklist`。
- 下一检查点为核实原始 OSM 建筑标签和可用高度数据源，再根据同栋街拍证据继续校准外立面。当前 PBR 材质试验不是精确测高或整栋外观终验。

## 2026-12-18 route outlier review

- Added candidate-level diagnostics to `tools/maps/audit-bbbike-v8.py`. Each core-route outlier now records OSM way ID, candidate centroid, length, orientation, tags, v8 segment metrics, and `allHighwayPointMatch`.
- Re-ran the BBBike audit against the ignored local PBF. The core route remains 136 samples with mean 2.45, P90 6.55, P95 10.71 game units for named-way matching.
- Reviewed 40 outliers in `docs/map-check/bbbike-v8-route-outliers.md`. The largest named-way distance is 16.37, while the largest all-highway mean is 3.61 and largest P95 is 5.59. This separates same-name way segmentation, parallel one-way carriageways, and short connector labels from a real spatial gap.
- No v8 geometry was overwritten. The locked `data/processed/chengdu-core-v8` layer remains the source for Blender placement.
- Next checkpoint is to use the reviewed route IDs during Blender slice generation. Do not auto-replace v8 roads from the name-only heuristic.

## 2026-12-18 browser runtime review

- Ran `tools/capture-chengdu-review.mjs` against the local Vite client using the Edge channel. Tianfu, Chunxi, Taikoo Li day/dusk, and mobile Taikoo views all passed the runtime checks.
- Desktop fixed views measured 60 FPS at 16.7 ms with 25, 27, and 40 draw calls. Mobile viewport measured 30 FPS at 33.3 ms with 39 draw calls.
- `taikoo-street.glb` was genuinely requested and audited at runtime with 30 meshes, 16 material slots, 13 texture slots, and LOD0/LOD1/LOD2. No page errors, console errors, asset errors, or unavailable-save banner were observed.
- Local evidence is in `outputs/chengdu-review-current/`. The screenshots and report remain ignored from Git.
- Blender CLI was later located from the desktop shortcut at `E:\blender.exe` and verified as 5.2.2 LTS. An isolated rerun generated exact byte-identical GLBs, so the browser validation remains valid but no new visual upgrade was produced.
- The local runtime-review commit is `ccc7ff7`, followed by local push-diagnostic commit `e385174`. Push attempts, including a retry on 2026-12-18, were reset by the GitHub connection. Verify `origin/feat/map-reconstruction` before the next push attempt.

## 2026-12-18 造形家 GLB 授权条件与覆盖复核

- 用户提供的外部 GLB 下载标记指向造形家。已查阅杭州多算科技有限公司发布的导出模型授权声明，确认其对合法生成且具备有效导出权限的模型允许商业游戏项目使用与修改，但禁止原始/可独立提取模型作为单体资产、开放下载或资源包传播。授权声明不覆盖底层第三方地图影像。
- 官方文档说明造形家可配置星图地球 2025/2026 影像底图；该 GLB 没有标注实际使用来源，也没有账户导出凭据，因此只做外部本地模型检查，不接入客户端或正式 GLB。
- Blender 5.2.2 导入盘点为 40 个建筑对象、1,045 个球状植被对象，约 744,002 tris，完整场景包围盒约 664.31 × 879.11 × 202.11 个本地场景单位。顶视检查为灰色地形和通用体块，不能作为太古里立面精修资产。
- 以 GLB 的 ENU 根位置配准到 v8 统一游戏坐标后，平面包络为 X `[-30.49, 34.17]`、Z `[-66.30, 19.27]`，落在天府广场北侧核心区，不覆盖太古里目标占地。包络与 224 个 v8 建筑轮廓相交，40 个 GLB 建筑对象与 v8 建筑中心一对一近邻匹配的中位距离为 1.23、P90 为 4.46 游戏单位。此为质心诊断，不是轮廓 IoU 或测绘精度。
- 进一步检查显示，40 个模型建筑对象中有 26 个水平包围盒与多个 v8 单体轮廓相交，说明中心近邻不能视为同栋配对，模型无法直接替换 v8 单体轮廓。
- 证据、许可条件、空间统计与限制见 [`shapezo-model-review.md`](map-check/shapezo-model-review.md)。完整模型、截图和逐对象审计只在被忽略的 `outputs/private-ga-model-audit/`，未进入 Git、`public/` 或构建。
- Wikimedia Commons 与 Openverse 查询在当前网络环境超时，未下载图像。街拍包无可用 GPS，KartaView 周边抽样无目标照片，Mapillary token 缺失；太古里同栋多角度立面证据仍待取得。
- 下一检查点为确认用户导出的有效权限与实际底图来源，继续寻找有授权且能确认同栋的立面证据。收到证据前不声称 L2 太古里外观通过，也不扩春熙路/天府广场精修。
