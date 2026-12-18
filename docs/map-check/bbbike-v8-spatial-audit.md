# BBBike PBF 与 v8 空间匹配复核

本检查点只验证新取得的本地 BBBike OSM PBF 是否能与已锁定的 v8 游戏坐标建立空间关系。它不替换 v8，不生成 3D，也不把原始地理坐标写入报告。

## 方法

- 读取本地忽略文件 `data/raw/bbbike/chengdu-core.osm.pbf`，使用 `osmium 4.4.0`。
- 以 PBF 中带名称的「天府广场」面作为局部原点，使用与 v8 相同的 Web Mercator 均匀缩放和北负 Z 方向转换。
- 道路按同名 OSM highway 要素做中心线质心近邻匹配。名称相同不代表同一段道路，因此结果用于诊断，不能当作逐段覆盖率。
- 水系按 v8 河流中心线顶点到 PBF waterway 线段的平均最近距离匹配，避免用单个河流质心掩盖弯曲差异。
- 建筑按建筑占地质心最近邻匹配，不能证明多边形重合，也不能识别同一物理建筑。
- 所有距离单位都是游戏单位。输出文件 `outputs/bbbike-v8-spatial-audit.json` 被 Git 忽略，报告只保留汇总值和游戏坐标范围。

## 结果

| 图层 | 样本 | 平均 | 中位数 | P90 | P95 | 备注 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 同名道路中心线 | 589 | 11.62 | 1.16 | 31.35 | 60.34 | 56.7% 在 2 单位内，84.4% 在 20 单位内。长尾来自名称重复、分段和 v8 与 PBF 的命名差异。 |
| 水系中心线 | 3 | 0.81 | 0.78 | 0.96 | 0.96 | 3 段 v8 主水系均在 2 单位内，100% 命中。该结果不覆盖未纳入 v8 的支流。 |
| 建筑质心，核心框 | 6,961 | 1.55 | 1.28 | 2.55 | 3.06 | 79.3% 在 2 单位内，98.2% 在 5 单位内。核心框为 `[-190,-210,245,245]` 游戏坐标。 |
| 建筑质心，v8 全部 | 22,550 | 55.21 | 41.57 | 136.89 | 153.42 | PBF 覆盖范围小于 v8 全图，不能把全图长尾解释成几何错误。 |

地标名称匹配结果同时写入审计 JSON。天府广场作为配准原点，体育中心、太古里、宽窄巷子和九眼桥等对象用于独立复核。名称对象可能是道路、商业用地或关系，不自动当作建筑外形证据。

当前名称锚点的 14 个有效匹配平均误差为 7.25 单位，中位数 2.81，P90 19.27。四川科技馆为 2.81，人民公园为 0.79，宽窄巷子为 1.06，九眼桥为 1.51。春熙路名称对象有多个候选且最小误差为 20.61，合江亭为 10.20。体育中心和太古里在该次名称键匹配中没有同名可直接配对对象，不能据此判定缺失。体育中心的关系与太古里商业用地仍需按几何轮廓或邻近要素做专门匹配。

对象级轮廓复核已经补做。体育中心使用 BBBike `multipolygon` relation 的外环，和 v8 `sports-center` 轮廓比较。质心误差为 1.23，外包框宽深分别为 21.05×23.16 与 22.70×23.50，面积比为 0.92。太古里使用 BBBike 的 `成都太古里` 商业用地面，和 v8 `taikoo` 街区轮廓比较。质心误差为 1.46，外包框宽深分别为 37.37×46.76 与 41.13×45.46，面积比为 0.84。两者的差异属于轮廓简化和配准基准差异，下一步保留源面与 v8 面做边界采样，暂不自动覆盖已验收轮廓。

边界采样以双向顶点到边界线段的最近距离计算。若核心地标边界的双向 P95 均低于 5 单位，则保留 v8 轮廓，避免用源数据的简化外环覆盖已验收描线。详细双向统计写入审计 JSON。

同名道路同时记录无向方向差。脚本会先按同名候选的中心质心选择最近段，再比较两端方向，避免把反向数字化误报为拓扑错误。该方向统计和前 80 条诊断行写入审计 JSON，最终道路是否更新仍需按核心路线逐段检查。

核心框内的同名道路有 448 个样本，中心质心误差中位数 1.14、P90 15.74、P95 21.21。方向差平均 2.86°，中位数 0.12°，P90 4.51°，P95 8.97°，90.8% 在 5° 内。方向拓扑整体稳定，但中心质心长尾仍来自同名分段和立交层级，暂不适合用最近质心自动改写道路中心线。

核心框道路端点与 PBF highway 节点的近邻检查共 896 个端点，平均距离 1.10，中位数 1.10，P90 为 1.71，P95 为 3.56。91.4% 在 2 单位内，98.8% 在 5 单位内。该结果支持保留当前 v8 道路连接关系，未发现需要整体平移或重建拓扑的证据。

核心路线名称语义复核现在优先完全同名，其次名称包含，最后才使用关键词交集，共 136 个样本。对称线距离中位数 1.03，P90 为 6.55，P95 为 10.71，83.8% 在 5 单位内。方向差中位数 0.17°，P90 为 3.34°。少数人民中路、红星路、蜀都大道大慈寺路和东大街分段仍有 8—16 单位长尾，原因是同名双幅道路、立交分层或 v8 分段标签与 OSM 对象粒度不同。它们已列入 JSON 的 outliers，不使用这套启发式自动改写 v8。

This pass adds candidate OSM way IDs, candidate centroids, lengths, orientations, and road tags to every core-route outlier. It also computes `allHighwayPointMatch`, which compares sampled v8 centerline points against all BBBike highway points without relying on names. Among the 40 outliers, the largest named-candidate distance is 16.37 game units, while the largest all-highway mean is 3.61 and the largest P95 is 5.59. The 16.37-unit Renmin Middle Road segment is a 1.57-unit short connector with a 79.98 degree orientation difference, yet all of its samples remain within a 1.15-unit P95 of the highway point cloud. This supports a name or way-segmentation mismatch and does not support moving or rebuilding v8 geometry. See [core-route outlier review](bbbike-v8-route-outliers.md) for row-level classifications.



基于当前边界与方向结果，本轮不更新 v8 几何。体育中心双向边界 P95 均低于 2，保持现有椭圆。太古里商业用地双向边界 P95 为 7.54 和 6.17，但它是商业用地面，不等于已验收街区外轮廓，因此保留 v8 轮廓并记录为待人工边界复核项。

## 结论与限制

核心范围内，PBF 与 v8 的建筑质心和主水系位置具备可继续复核的空间一致性。全图建筑统计受到 BBBike 边界小于 v8 范围的影响，不能用于宣称全域覆盖率。道路同名近邻的长尾必须在后续处理中按道路拓扑、几何方向和 OSM 对象关系拆分后再使用。

当前仍锁定 `data/processed/chengdu-core-v8/`。下一步是针对核心路线的道路段、体育中心椭圆、太古里街坊和建筑高度标签做对象级空间匹配，再决定是否生成独立候选派生层。

复现命令如下，原始 PBF 只从本机读取：

```powershell
$env:PATH = (Join-Path (Get-Location) 'work\\pyosmium\\osmium.libs') + ';' + $env:PATH
& 'work/python313/python.exe' tools/maps/audit-bbbike-v8.py `
  --pbf data/raw/bbbike/chengdu-core.osm.pbf `
  --output outputs/bbbike-v8-spatial-audit.json
```

OSM 数据保留 `© OpenStreetMap contributors · ODbL-1.0` 署名。\r\n
