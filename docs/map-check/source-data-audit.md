# 地图与资产来源审计

检查日期为 2026-12-18。详细来源、作者、许可、用途、下载位置和访问需求见仓库根目录的 [`data-sources-manifest.json`](../../data-sources-manifest.json)。

## 本轮已落地

### BBBike 原始 OSM 核心区 PBF

- 已取得 BBBike 自定义 OSM PBF，约 22 km²，源数据 replication 时间为 `2026-12-18T00:00:00Z`。本地文件 `data/raw/bbbike/chengdu-core.osm.pbf` 为 785,545 字节。MD5 `8a03d53cd524fc7a178ae273b4e046ac` 与用户提供值一致，SHA-256 为 `261972CD94C629F62B347A25B0CB72064D9150E4179F89F05E374A61CA9E24CC`。
- PBF 被 `.gitignore` 忽略，`git check-ignore` 已确认且 `git ls-files` 未跟踪。直接下载地址含原始地理边界，因此未写入跟踪文档。输入仅保留本机，许可为 © OpenStreetMap contributors，ODbL 1.0；BBBike 提取服务另有服务条款。
- 使用 `osmium 4.4.0` 对 PBF 做的本地初步审计计得 72,877 个节点、12,486 条 way、265 条 relation。含 `building` 或 `building:part` 标签的原始 OSM 对象为 8,541 条 way 与 51 条 relation。这个对象数尚未按 relation 成员及同一物理建筑做几何去重，不能直接解释为唯一建筑数量。
- 复核建筑关系外环后，发现 4 条带建筑标签的 way 同时作为带建筑标签 relation 的外环成员。按「relation 为一个逻辑面、重复外环 way 不另计」去重后为 8,588 个逻辑要素。该规则是 OSM 对象级去重，不是完整的面合并或真实物理建筑识别。
- 去重后 513 个逻辑要素有 `height`、1,087 个有 `building:levels`、274 个两者都有、1,326 个至少有一项。覆盖率为 6.0%、12.7%、3.2% 和 15.4%。其中 512 个 `height` 值符合纯数字/米单位格式，另有一个需人工校验；`building:levels` 有 1,087 个数值格式。数值格式检查不等于现场实测，仍不能把 OSM 标签称为实测楼高。
- 初步可识别天府广场、四川科技馆、成都市体育中心、人民公园、宽窄巷子、春熙路、太古里、合江亭与九眼桥等名称对象，也包含道路等级、水系及绿地标签。该检查只证明源文件可读及相关要素存在，不证明地标轮廓已与 v8 或影像配准。
- 几何对象名检查显示「成都太古里」对应商业用地名称对象，不是单栋建筑轮廓；相邻若干酒店建筑带有 `building:levels`，但这些不能代表太古里街巷的实际高度或立面。体育中心 relation 带有 `building:levels=10`，无 `height`，仍需独立证据核验。
- 对 v8 的 27,387 个建筑要素做了直接数字 ID 交集检查，匹配数为 0。v8 输出 ID 是矢量瓦片要素键经分组后的本地 ID，目前不能作为原始 OSM 对象 ID 使用。下一步必须用同一配准下的几何位置和命名地标做空间匹配，不能据 ID 交集推断缺失或变化。
- 已完成一次不写出原始坐标的空间匹配复核，详见 [BBBike-v8 空间审计](bbbike-v8-spatial-audit.md)。核心游戏框内 6,961 个 v8 建筑质心与 PBF 建筑候选最近邻的平均距离为 1.55 单位，P90 为 2.55，98.2% 在 5 单位内。v8 三段主水系与 PBF waterway 线段的平均最近距离为 0.81，P95 为 0.96。v8 全图建筑包含超出 BBBike 范围的区域，因此全图建筑近邻长尾不作为配准失败结论。
- 体育中心外环对象级复核的质心误差为 1.23 游戏单位，面积比为 0.92。太古里商业用地面与锁定街区轮廓的质心误差为 1.46，面积比为 0.84。两项结果支持继续做边界级采样，但不构成自动替换 v8 轮廓的授权。
- 边界采样显示体育中心源面与 v8 双向 P95 均低于 2 单位，太古里商业用地面双向 P95 为 7.54 和 6.17。核心框同名道路方向差 P95 为 8.97°。本轮据此不更新 v8，太古里保留人工边界复核项。
- 核心框道路端点近邻检查 896 个样本，P95 为 3.56，91.4% 在 2 单位内。道路连接关系没有出现需要整体更新的信号。
- 核心路线名称语义匹配 136 个样本，中位数线距离 1.03、P95 为 10.71，方向差 P90 为 3.34°。长尾集中在同名双幅和组合道路分段，未触发 v8 自动更新。
- 当前 v8 数据仍锁定为 2D 终审基准。新 PBF 还没有导入 `data/processed/`，也没有用于覆盖 v8、Blender 建模或客户端构建。

- 沿用已锁定的 `data/processed/chengdu-core-v8/` 和 `work/osm-v8/`。地图来源标为 OpenFreeMap / OpenMapTiles 提供的 OpenStreetMap 数据，保留 ODbL 署名。没有替换或重写 v8 位置数据。
- 审计本地 36 个 z14 PBF 瓦片中的目标要素，文件合计 3,019,800 字节。`building` 图层 871 个要素。目标建筑瓦片属性只有 `render_height=5` 与 `render_min_height=0`，没有 `height`、`building:levels` 或 `levels`。这些字段不是已核实的建筑实测高度，当前不能用来宣称真实高度。
- `road-1002873020-0-24` 在 `transportation` 图层显示为 `class=path`、`subclass=pedestrian`、`surface=paved`。这是瓦片中的道路属性，不代表已获得最新原始 OSM 标签或完整步道关系。
- 从 Poly Haven 下载 `grey_roof_01` 的 1K diffuse、roughness、OpenGL normal 和 AO JPG。作者为 Rob Tuytel，许可为 CC0。文件总计 1,673,799 字节，哈希见来源 manifest。
- 将 PBR 材质接入太古里 26 栋的本地 Blender 审阅脚本，渲染输出放在被忽略的 `outputs/taikoo-exterior/iteration-4-pbr/`。它只改善通用灰瓦表面细节，没有证明目标楼实地瓦材完全相同。GLB 仍为本地试验，不接入线上场景。

## 网络访问结果

- Poly Haven API 和许可页可访问，材质文件下载成功，未使用凭据。
- Overpass 备用端点返回 HTTP 200，但响应体是服务端数据库错误页。另一个 Overpass 端点返回 406 或 502。OpenStreetMap API 请求超时。BBBike 自定义提取任务已完成并取得 PBF，原始文件仍仅在本机保存。
- KartaView 首页及公开照片 GET API 可访问，无需 token。对太古里周边做了 23 次查询，包含 21 组不同的粗略位置/zoomLevel 组合，范围为 9–18，均未返回照片；文档示例控制点返回 5 条，说明 API 本身正常。未下载图片，单图权利仍待核实。采样汇总见 [KartaView 覆盖检查](kartaview-coverage-check.json)。
- Mapillary API 需要 `MAPILLARY_ACCESS_TOKEN`。当前本地未配置 token，本轮没有访问受限图像端点。
- Mapillary API 探测超时。其余商业地图、成都 GIS、建筑高度数据及其它 AI 建模服务没有账号、密钥或已确认的可再分发许可，未请求或导入受限数据。
- 已核实用户提供的造形家 GLB 来源为 GISBox 旗下造形家。官方[导出模型授权声明](https://shapezo.gisbox.com.cn/authorization-statement)允许满足有效生成/导出权限的模型用于商业游戏项目，同时限制原始或可独立提取模型作为单体资产、开放下载或资源包分发；底层地图影像等第三方权利仍需单独遵守。当前没有账户导出凭据或影像数据授权信息，模型只在本地做平面几何比对，没有接入场景。详见[模型审计](shapezo-model-review.md)。
- Wikimedia Commons 与 Openverse 的公开查询在当前环境超时，未下载图片。之前的街拍包没有 GPS，KartaView 采样也未找到太古里目标照片；同栋多角度立面证据仍缺。
- 所有用户提供的卫星图、GeoTIFF 和街拍留在本地私有目录或原始外置路径，没有复制到 Git 跟踪目录、`public/` 或构建包。

## 下一个有效数据检查点

太古里目标占地周围的 way 和 relation 几何复核已完成首轮，详见 [目标占地标签复核](taikoo-footprint-tag-review.md)。其他地标与建筑仍需同一对象/空间位置匹配和高度标签单位校验。确认配准与许可后，另行生成游戏坐标候选层，不覆盖 v8 终审基线。无法取得实测高度时，模型报告继续标记估值。只有在街景图片许可允许相应用途时才做自动下载或 AI 上传。其他服务凭据和数据授权见 `data-sources-manifest.json` 的 `credentialChecklist`。
