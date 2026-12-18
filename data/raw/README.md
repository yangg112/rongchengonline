# 成都核心区 OSM 输入

已取得一份约 22 km² 的 BBBike OSM 核心区 PBF，文件名为 `chengdu-core.osm.pbf`，本地位置为 `data/raw/bbbike/`。该文件被 `.gitignore` 忽略，只用于本地数据源审计与后续几何配准，不覆盖已锁定的 v8 分层成果。数据时间、大小和校验和记录在 `data-sources-manifest.json` 与 `docs/map-check/source-data-audit.md`。不要将原始边界坐标或 PBF 提交到 Git。

将 GeoJSON 放在本目录的 `chengdu_core_osm.geojson`。当前仓库忽略这个输入文件。导入仅使用本地原始地理坐标，后续导出换算为相对天府广场的游戏坐标。

在 [Overpass Turbo](https://overpass-turbo.eu/) 中平移和缩放到成都核心区。窗口覆盖天府广场、北侧体育中心、宽窄巷子、人民公园、春熙路、太古里、南侧锦里与华西坝、东门大桥、合江亭及九眼桥。粘贴下面的查询，运行后选择导出 GeoJSON。保留完整要素和多边形关系。窗口过大超时时可分区域导出，再按 OSM 要素类型及 ID 去重。

```overpass
[out:json][timeout:90];
(
  way["highway"~"^(primary|secondary|tertiary|unclassified|residential|living_street|pedestrian|service|footway)$"]({{bbox}});
  way["waterway"~"^(river|canal)$"]({{bbox}});
  nwr["natural"="water"]({{bbox}});
  nwr["leisure"~"^(park|garden|stadium|pitch)$"]({{bbox}});
  nwr["landuse"~"^(grass|recreation_ground)$"]({{bbox}});
  nwr["place"="square"]({{bbox}});
  nwr["tourism"~"^(attraction|museum)$"]({{bbox}});
  nwr["historic"]({{bbox}});
  way["building"]({{bbox}});
  relation["building"]({{bbox}});
);
out geom;
```

| 字段 | 用途 |
| --- | --- |
| GeoJSON `FeatureCollection`、`geometry.type`、`coordinates` | 支持 Point、LineString、MultiLineString、Polygon、MultiPolygon。保留内环 |
| `id` 或 `properties["@id"]` | 记录 OSM 类型与 ID，复核、去重 |
| `name`、`name:zh`、`highway`、`width`、`lanes`、`service`、`access` | 名称、道路等级、宽度和通行属性。缺测宽度标记为估计 |
| `bridge`、`tunnel`、`layer`、`oneway` | 区分立交、桥与平面路口 |
| `waterway`、`natural`、`water`、`leisure`、`landuse` | 水系及绿地 |
| `building`、`building:levels`、`height`、`place`、`tourism`、`historic` | 地标识别和建筑轮廓的线索。排除敏感细节和品牌属性 |

记录导出日期和覆盖区域。使用 OSM 数据制作的产物保留 © OpenStreetMap contributors，地图数据依据 [ODbL](https://www.openstreetmap.org/copyright) 提供。
