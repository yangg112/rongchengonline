# 地图与资产来源审计

检查日期为 2026-12-18。详细来源、作者、许可、用途、下载位置和访问需求见仓库根目录的 [`data-sources-manifest.json`](../../data-sources-manifest.json)。

## 本轮已落地

- 沿用已锁定的 `data/processed/chengdu-core-v8/` 和 `work/osm-v8/`。地图来源标为 OpenFreeMap / OpenMapTiles 提供的 OpenStreetMap 数据，保留 ODbL 署名。没有替换或重写 v8 位置数据。
- 审计本地 36 个 z14 PBF 瓦片中的目标要素，文件合计 3,019,800 字节。`building` 图层 871 个要素。目标建筑瓦片属性只有 `render_height=5` 与 `render_min_height=0`，没有 `height`、`building:levels` 或 `levels`。这些字段不是已核实的建筑实测高度，当前不能用来宣称真实高度。
- `road-1002873020-0-24` 在 `transportation` 图层显示为 `class=path`、`subclass=pedestrian`、`surface=paved`。这是瓦片中的道路属性，不代表已获得最新原始 OSM 标签或完整步道关系。
- 从 Poly Haven 下载 `grey_roof_01` 的 1K diffuse、roughness、OpenGL normal 和 AO JPG。作者为 Rob Tuytel，许可为 CC0。文件总计 1,673,799 字节，哈希见来源 manifest。
- 将 PBR 材质接入太古里 26 栋的本地 Blender 审阅脚本，渲染输出放在被忽略的 `outputs/taikoo-exterior/iteration-4-pbr/`。它只改善通用灰瓦表面细节，没有证明目标楼实地瓦材完全相同。GLB 仍为本地试验，不接入线上场景。

## 网络访问结果

- Poly Haven API 和许可页可访问，材质文件下载成功，未使用凭据。
- Overpass 备用端点返回 HTTP 200，但响应体是服务端数据库错误页。另一个 Overpass 端点返回 406 或 502。OpenStreetMap API 请求超时。BBBike 的自定义 PBF 提取页可访问，但提交需要邮箱并会启动第三方任务和邮件通知。本轮未提交外部任务，也未用失效响应覆盖锁定数据。
- KartaView 网站首页可访问。API、图像许可和图片再分发权没有核实，未下载街景。
- Mapillary API 探测超时。其余商业地图、成都 GIS、建筑高度数据及 AI 建模服务没有账号、密钥或已确认的可再分发许可，未请求或导入受限数据。
- 所有用户提供的卫星图、GeoTIFF 和街拍留在本地私有目录或原始外置路径，没有复制到 Git 跟踪目录、`public/` 或构建包。

## 下一个有效数据检查点

先取得可用的原始 OSM 导出或可复核服务，并补充有来源与精度说明的建筑高度记录。无法取得实测高度时，模型报告将继续标记估值。只有在街景图片许可允许相应用途时才做自动下载或 AI 上传。明确缺少的服务凭据和数据授权列于 manifest 的 `credentialChecklist`。
