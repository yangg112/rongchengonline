# 太古里目标占地 OSM 属性复核

日期为 2026-12-18。审计目标是已锁定 v8 建筑要素 `building-202753130-0-1101`。数据源为本地 BBBike OSM PBF，报告仅含游戏坐标派生的摘要，不包含经纬度。署名为 © OpenStreetMap contributors · ODbL-1.0。

## 范围与方法

将 PBF 中的建筑 way 以及 building relation 的 outer member 关系几何配准到 v8 游戏坐标，并按最短边界距离筛出目标周围 20 游戏单位内的候选。IoU 为源候选与锁定 v8 占地的交并比。way 与 relation 分开统计，因为两者可能描述同一建筑，合计值不应理解成去重后的物理建筑数。

PBF 中解析到 51 个带建筑标签的 relation，51 个均成功从 outer member 几何构建多边形。目标 20 单位范围内有 106 条建筑 way，没有 relation 候选。近邻 way 中 43 条带 `height`、`building:levels`、`building:min_level` 或 `min_height` 至少一个字段。

## IoU 与高度标签

| 候选类型 | 范围内数量 | 带高度/层数标签 | IoU > 0 | IoU ≥ 0.10 | IoU ≥ 0.25 | IoU ≥ 0.50 | IoU ≥ 0.75 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| building way | 106 | 43 | 2（1.9%） | 2（1.9%） | 1（0.9%） | 0 | 0 |
| building relation | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

两条正面积重叠 way 的 OSM ID 分别为 `653814106` 和 `653814107`。IoU 分别为 0.424 和 0.146，均没有高度或层数标签。最佳几何匹配的面积比约为 0.997，但轮廓交并比只有 0.424。这只支持它们是几何候选，不足以把相邻或其他对象的楼高标签转给目标。

本轮结论是该目标的 OSM 高度仍未知。近邻 43 条带标签 way 均不与目标占地重叠。瓦片中的渲染高度字段也没有被当作实测高度。立面照片目前没有证据能确认与该单体为同栋、同一侧，屋顶坡度、立面开间和楼层仍属于待估项。

## 街景与本地参考核查

扩展参考包中 8 张太古里/大慈寺照片和 8 张屋顶俯拍图完成了 EXIF 检查。16 张均无 GPS 标签，只有一张保留了相机类元数据，无法据此定位同一栋建筑。该包说明图像来自公开网页检索，并按建筑类型归类，不能据目录分类认定是同一对象的多角度组照。

另查询 KartaView 公开照片接口 23 次，包含 21 组不同的粗略位置/zoomLevel 组合，覆盖 zoomLevel 9–18，均未返回太古里周边照片。使用 KartaView 文档列出的示例控制位置检查接口，返回 5 条记录。没有下载这些照片。Mapillary API token 当前未配置，因此未调用它。细节见 [`kartaview-coverage-check.json`](kartaview-coverage-check.json)。

目前可用街拍只能支持太古里低层灰瓦、木格栅、玻璃和水景等类型特征，不能支持 26 号占地的单体立面精确复刻。

机器结果见 [`taikoo-footprint-tags.json`](taikoo-footprint-tags.json)，生成脚本为 [`audit-taikoo-footprint-tags.py`](../../tools/maps/audit-taikoo-footprint-tags.py)。

## Blender CLI 复现检查

用户提供的桌面快捷方式最终定位到 Blender CLI `E:\blender.exe`，版本为 5.2.2 LTS。使用 `scripts/blender/build-chengdu-slice.py --taikoo-only` 将生成结果输出到隔离目录 `outputs/taikoo-l2/round-6-repro/`，没有覆盖正式资产。

| GLB | 正式资产 SHA-256 | 隔离重生成 SHA-256 | 结果 |
| --- | --- | --- | --- |
| `taikoo.glb` | `BED1C37A8E569D7D192B50144FD5389FAAF1D509F8EA6EC345B9C81A58DE58CE` | 一致 | 字节完全相同 |
| `taikoo-street.glb` | `4DB2FEF6A6124EA9AD4E2D8B6DE1EE712E68BF0782D0A62A23B7F52C5A37076D` | 一致 | 字节完全相同 |

因此，这次使用 Blender 的结果是确认可复现性，并未产生新的视觉版本。正交审阅图在本地被忽略的 outputs 内。不能把本次检查描述为 L2 造型升级或外观验收通过。

## 下一步门禁

需要先获得可确认属于目标建筑的立面/屋顶多角度参考，或明确授权且可识别建筑身份的街景数据，再创建独立模型候选。新候选需要和现有 GLB、参考轮廓并排复核，形成可测量的几何/视觉差异后才进入浏览器接入。v8 几何、正式 GLB、玩法与其他片区均保持不变。
